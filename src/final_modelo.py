"""Presentación final: entrena el modelo elegido en el Avance 3 y lo compara con
las referencias que pide la rúbrica, sobre los mismos registros de prueba (2025).

Referencias:
  - Media: predicción constante igual a la media de MP2.5 en entrenamiento (2023–2024).
  - Regresión de una característica: regresión lineal sobre mp25_lag_1h.
  - Persistencia (se mantiene del Avance 3): repetir el MP2.5 de la hora anterior.

Salida en models/: modelo_rf.joblib, metricas_finales.json, metricas_finales.csv,
predicciones_2025.csv y valores_tipicos.json (para los controles de Streamlit).

Uso:  python src/final_modelo.py
"""

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avance3_pipeline import DATA, FEATURES, LAG, STATION, TARGET, TIME, construir_modelos, preparar_datos

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models"


def metricas(real, pred):
    real, pred = np.asarray(real, float), np.asarray(pred, float)
    positive = real > 0  # MAPE no está definido cuando la medición es 0
    return {
        "MAE": float(mean_absolute_error(real, pred)),
        "RMSE": float(np.sqrt(mean_squared_error(real, pred))),
        "MAPE": float(np.mean(np.abs((real[positive] - pred[positive]) / real[positive])) * 100),
        "R2": float(r2_score(real, pred)),
        "n": int(len(real)),
        "n_mape": int(positive.sum()),
    }


def main():
    OUT.mkdir(exist_ok=True)
    frame, _ = preparar_datos(DATA)
    train = frame.loc[frame[TIME].dt.year.isin([2023, 2024])].reset_index(drop=True)
    test = frame.loc[frame[TIME].dt.year.eq(2025)].reset_index(drop=True)
    y = test[TARGET]

    models = construir_modelos(jobs=-1)
    preds = {}
    for name, model in models.items():
        model.fit(train[FEATURES], train[TARGET])
        preds[name] = model.predict(test[FEATURES])

    preds["Persistencia (MP2.5 t−1)"] = test[LAG].to_numpy()
    preds["Media de entrenamiento"] = np.full(len(test), train[TARGET].mean())
    one = LinearRegression().fit(train[[LAG]], train[TARGET])
    preds["Regresión 1 variable (MP2.5 t−1)"] = one.predict(test[[LAG]])

    order = ["Random Forest", "Ridge", "Persistencia (MP2.5 t−1)",
             "Regresión 1 variable (MP2.5 t−1)", "Media de entrenamiento"]
    scores = {name: metricas(y, preds[name]) for name in order}

    # Desempeño en la cola alta (≥ P95 de la prueba), para la limitación de uso.
    p95 = float(y.quantile(.95))
    upper = y.ge(p95).to_numpy()
    tail = {name: {"MAE": float(np.abs(y[upper] - preds[name][upper]).mean()),
                   "sesgo": float((y[upper] - preds[name][upper]).mean())} for name in order}

    joblib.dump(models["Random Forest"], OUT / "modelo_rf.joblib", compress=3)
    pd.DataFrame(scores).T.rename_axis("modelo").to_csv(OUT / "metricas_finales.csv")
    out = test[[TIME, STATION, TARGET]].copy()
    out["pred_rf"] = preds["Random Forest"]
    out.to_csv(OUT / "predicciones_2025.csv", index=False)

    typical = {
        st: {col: float(train.loc[train[STATION].eq(st), col].median())
             for col in FEATURES if col != STATION}
        for st in sorted(train[STATION].unique())
    }
    (OUT / "valores_tipicos.json").write_text(json.dumps(typical, ensure_ascii=False, indent=2), encoding="utf-8")
    result = {
        "train_n": len(train), "test_n": len(test), "train_mean": float(train[TARGET].mean()),
        "one_feature": {"variable": LAG, "intercepto": float(one.intercept_), "pendiente": float(one.coef_[0])},
        "scores": scores, "p95_test": p95, "n_p95": int(upper.sum()), "tail": tail,
        "y_zero_test": int((y <= 0).sum()),
    }
    (OUT / "metricas_finales.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
