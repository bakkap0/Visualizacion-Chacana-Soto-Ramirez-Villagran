"""Presentación final · Solución predictiva: métricas frente a referencias y predicción en vivo."""

import json
import sys
from datetime import date, datetime, time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from avance3_pipeline import DATA, FEATURES, LAG, STATION, TARGET, TIME, preparar_datos  # noqa: E402

MODELS = ROOT / "models"
st.set_page_config(page_title="Modelo predictivo · Aire CQP", page_icon="🌊", layout="wide")

if not (MODELS / "modelo_rf.joblib").exists():
    st.error("Falta el modelo entrenado. Ejecuta primero:  python src/final_modelo.py")
    st.stop()


@st.cache_resource
def modelo():
    return joblib.load(MODELS / "modelo_rf.joblib")


@st.cache_data
def resultados():
    return json.loads((MODELS / "metricas_finales.json").read_text(encoding="utf-8"))


@st.cache_data
def tipicos():
    return json.loads((MODELS / "valores_tipicos.json").read_text(encoding="utf-8"))


@st.cache_data
def prueba_2025():
    frame, _ = preparar_datos(DATA)
    return frame.loc[frame[TIME].dt.year.eq(2025)].reset_index(drop=True)


def fila_modelo(v):
    """Convierte las entradas de la interfaz en las columnas que espera el pipeline."""
    when = datetime.combine(v["fecha"], time(v["hora"]))
    wind = np.deg2rad(v["viento_dir"])
    return pd.DataFrame([{
        LAG: v["lag1"], "mp25_lag_3h": v["lag3"], "mp25_lag_24h": v["lag24"],
        "mp25_media_6h": v["media6"], "mp10_lag_1h": v["mp10"], "so2_lag_1h": v["so2"],
        "viento_vel_lag_1h": v["viento_vel"], "viento_sin": np.sin(wind), "viento_cos": np.cos(wind),
        "hora_sin": np.sin(2 * np.pi * when.hour / 24), "hora_cos": np.cos(2 * np.pi * when.hour / 24),
        "mes_sin": np.sin(2 * np.pi * (when.month - 1) / 12), "mes_cos": np.cos(2 * np.pi * (when.month - 1) / 12),
        "fin_semana": int(when.weekday() >= 5), STATION: v["estacion"],
    }])[FEATURES]


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


res = resultados()
model = modelo()
P95 = res["p95_test"]

st.title("Solución predictiva · MP2.5 en la próxima hora")
st.caption("Calidad del aire · Concón, Quintero y Puchuncaví · Random Forest entrenado con 2023–2024")
st.info("Pregunta: ¿cuánto MP2.5 (µg/m³) se medirá en una estación dentro de una hora, "
        "a partir de la medición previa, rezagos de MP10, SO₂ y viento, la estación y el calendario?")

tab_m, tab_p = st.tabs(["① Rendimiento frente a referencias", "② Predicción en vivo"])

# ───────────────────────────── Métricas ─────────────────────────────
with tab_m:
    st.subheader("Mismo conjunto de prueba para todos: año 2025")
    c1, c2, c3 = st.columns(3)
    c1.metric("Entrenamiento (2023–2024)", f"{res['train_n']:,}".replace(",", "."))
    c2.metric("Prueba (2025)", f"{res['test_n']:,}".replace(",", "."))
    c3.metric("Media de MP2.5 en entrenamiento", f"{fmt(res['train_mean'])} µg/m³")

    rows = []
    for name, s in res["scores"].items():
        rows.append({"Modelo": name, "MAE (µg/m³)": s["MAE"], "RMSE (µg/m³)": s["RMSE"],
                     "MAPE (%)": s["MAPE"], "R²": s["R2"]})
    table = pd.DataFrame(rows)
    st.dataframe(
        table.style.format({"MAE (µg/m³)": "{:.2f}", "RMSE (µg/m³)": "{:.2f}", "MAPE (%)": "{:.1f}", "R²": "{:.3f}"})
        .apply(lambda r: ["font-weight: bold; background-color: #e6f2ef" if r.name == 0 else "" for _ in r], axis=1),
        hide_index=True, width="stretch",
    )
    rf, mean, one, pers = (res["scores"][k] for k in [
        "Random Forest", "Media de entrenamiento", "Regresión 1 variable (MP2.5 t−1)", "Persistencia (MP2.5 t−1)"])
    st.caption(f"MAPE excluye {res['y_zero_test']} horas con MP2.5 = 0 (división por cero). "
               f"Regresión de una variable: ŷ = {fmt(res['one_feature']['intercepto'])} + "
               f"{fmt(res['one_feature']['pendiente'], 3)} · MP2.5(t−1).")

    fig = go.Figure(go.Bar(
        x=[s["RMSE"] for s in res["scores"].values()], y=list(res["scores"].keys()), orientation="h",
        marker_color=["#007e70", "#326a9b", "#9aa9ad", "#9aa9ad", "#c9d2d4"],
        text=[fmt(s["RMSE"]) for s in res["scores"].values()], textposition="outside",
    ))
    fig.update_layout(height=280, margin=dict(l=10, r=40, t=10, b=30), xaxis_title="RMSE 2025 (µg/m³) · menor es mejor",
                      yaxis=dict(autorange="reversed"), plot_bgcolor="white")
    st.plotly_chart(fig, width="stretch")

    a, b, c = st.columns(3)
    a.metric("Frente a la media", f"−{fmt(100 * (1 - rf['RMSE'] / mean['RMSE']), 0)}% RMSE",
             help="Un valor constante no sigue la hora a hora; R² ≈ 0.")
    b.metric("Frente a regresión de 1 variable", f"−{fmt(100 * (1 - rf['RMSE'] / one['RMSE']), 1)}% RMSE")
    c.metric("Frente a persistencia", f"−{fmt(100 * (1 - rf['RMSE'] / pers['RMSE']), 1)}% RMSE")
    st.markdown(
        f"**Lectura.** La mayor parte de la señal está en la medición de la hora anterior: con solo esa variable "
        f"el R² ya llega a {fmt(one['R2'], 3)}. El Random Forest agrega estación, calendario, MP10, SO₂ y viento y "
        f"baja el error medio a **{fmt(rf['MAE'])} µg/m³**. Su MAPE ({fmt(rf['MAPE'], 1)}%) es algo peor que el de la "
        f"persistencia ({fmt(pers['MAPE'], 1)}%) porque en horas muy limpias, de pocos µg/m³, un error chico pesa mucho en porcentaje."
    )
    t = res["tail"]["Random Forest"]
    st.warning(f"**Limitación.** En las {fmt(res['n_p95'], 0)} horas con MP2.5 ≥ {fmt(P95, 0)} µg/m³ (P95 de 2025) el modelo "
               f"subestima en promedio {fmt(t['sesgo'])} µg/m³ (MAE {fmt(t['MAE'])}). No sirve para anticipar picos bruscos "
               "y los datos de MP2.5 de SINCA aún no están validados.")

# ───────────────────────────── Predicción ─────────────────────────────
with tab_p:
    typ = tipicos()
    stations = list(typ)

    def cargar(estacion, fecha, hora, vals):
        st.session_state.update({
            "estacion": estacion, "fecha": fecha, "hora": hora,
            "lag1": round(vals[LAG], 1), "lag3": round(vals["mp25_lag_3h"], 1),
            "lag24": round(vals["mp25_lag_24h"], 1), "media6": round(vals["mp25_media_6h"], 1),
            "mp10": round(vals["mp10_lag_1h"], 1), "so2": round(vals["so2_lag_1h"], 2),
            "viento_vel": round(vals["viento_vel_lag_1h"], 2), "viento_dir": int(round(vals["viento_dir"])) % 360,
        })

    def valores_tipicos():
        s = st.session_state.get("estacion", stations[-1])
        v = dict(typ[s])
        v["viento_dir"] = np.rad2deg(np.arctan2(v["viento_sin"], v["viento_cos"])) % 360
        cargar(s, date(2025, 6, 15), 14, v)
        st.session_state["caso_real"] = None

    if "lag1" not in st.session_state:
        st.session_state["estacion"] = "Ventanas"
        valores_tipicos()

    with st.expander("Cargar una hora real de 2025 (para comparar con la medición)", expanded=False):
        test = prueba_2025()
        ce, cf, ch, cb = st.columns([1.2, 1.2, .8, 1])
        e = ce.selectbox("Estación", stations, index=stations.index("Ventanas"), key="real_est")
        f = cf.date_input("Fecha", value=date(2025, 1, 5), min_value=date(2025, 1, 1), max_value=date(2025, 12, 31), key="real_fecha")
        h = ch.number_input("Hora", 0, 23, 16, key="real_hora")
        if cb.button("Cargar valores", width="stretch"):
            hit = test[test[STATION].eq(e) & test[TIME].eq(pd.Timestamp(datetime.combine(f, time(int(h)))))]
            if hit.empty:
                st.warning("No hay una medición válida de MP2.5 para esa hora y la anterior. Prueba otra hora.")
            else:
                r = hit.iloc[0].copy()
                filled = {c: (typ[e][c] if pd.isna(r[c]) else float(r[c])) for c in FEATURES if c != STATION}
                filled["viento_dir"] = np.rad2deg(np.arctan2(filled["viento_sin"], filled["viento_cos"])) % 360
                cargar(e, f, int(h), filled)
                st.session_state["caso_real"] = float(r[TARGET])
                st.session_state["caso_vals"] = {k: st.session_state[k] for k in
                    ["estacion", "fecha", "hora", "lag1", "lag3", "lag24", "media6", "mp10", "so2", "viento_vel", "viento_dir"]}
                st.rerun()
        st.caption("Ejemplos: Ventanas 05-01-2025 16:00 (pico de 107 µg/m³ que el modelo no anticipa) · "
                   "Ventanas 19-10-2025 12:00 (acierto).")

    left, right = st.columns([1.35, 1])
    with left:
        st.markdown("##### Entradas: lo que se midió hasta la hora anterior")
        c1, c2, c3 = st.columns(3)
        c1.selectbox("Estación", stations, key="estacion")
        c2.date_input("Fecha a pronosticar", key="fecha")
        c3.slider("Hora a pronosticar", 0, 23, key="hora")
        c1, c2 = st.columns(2)
        c1.slider("MP2.5 hace 1 h (µg/m³)", 0.0, 150.0, step=0.5, key="lag1",
                  help="La variable más influyente del modelo (SHAP).")
        c2.slider("Media MP2.5 últimas 6 h (µg/m³)", 0.0, 150.0, step=0.5, key="media6")
        c1.number_input("MP2.5 hace 3 h (µg/m³)", 0.0, 300.0, step=1.0, key="lag3")
        c2.number_input("MP2.5 hace 24 h (µg/m³)", 0.0, 300.0, step=1.0, key="lag24")
        c1.number_input("MP10 hace 1 h (µg/m³N)", 0.0, 600.0, step=1.0, key="mp10")
        c2.number_input("SO₂ hace 1 h (ppb)", 0.0, 250.0, step=0.5, key="so2")
        c1.slider("Velocidad del viento (m/s)", 0.0, 10.0, step=0.1, key="viento_vel")
        c2.slider("Dirección del viento (°, desde donde sopla)", 0, 359, key="viento_dir")
        st.button("Restablecer valores típicos de la estación", on_click=valores_tipicos)

    v = {k: st.session_state[k] for k in
         ["estacion", "fecha", "hora", "lag1", "lag3", "lag24", "media6", "mp10", "so2", "viento_vel", "viento_dir"]}
    pred = float(model.predict(fila_modelo(v))[0])

    with right:
        st.markdown("##### Pronóstico")
        st.metric(f"MP2.5 estimado · {v['estacion']} · {v['fecha']:%d-%m-%Y} {v['hora']:02d}:00",
                  f"{fmt(pred, 1)} µg/m³", delta=f"{fmt(pred - v['lag1'], 1)} vs. hora anterior", delta_color="inverse")
        real = st.session_state.get("caso_real")
        if real is not None and st.session_state.get("caso_vals") != v:
            st.caption("Modificaste las entradas: la medición real cargada ya no corresponde a este escenario.")
            real = None
        if real is not None:
            st.metric("Medición real registrada", f"{fmt(real, 1)} µg/m³", delta=f"error {fmt(real - pred, 1)} µg/m³",
                      delta_color="off")
        mae = res["scores"]["Random Forest"]["MAE"]
        st.caption(f"Error típico del modelo en 2025: ±{fmt(mae)} µg/m³ (MAE).")

        gauge = go.Figure(go.Indicator(
            mode="gauge+number", value=pred, number={"suffix": " µg/m³", "valueformat": ".1f"},
            gauge={"axis": {"range": [0, 80]}, "bar": {"color": "#172e3a"},
                   "steps": [{"range": [0, 16], "color": "#d8eee9"}, {"range": [16, P95], "color": "#f3ead2"},
                             {"range": [P95, 80], "color": "#f3d6c9"}],
                   "threshold": {"line": {"color": "#b95a32", "width": 3}, "value": P95}}))
        gauge.update_layout(height=230, margin=dict(l=20, r=20, t=10, b=0))
        st.plotly_chart(gauge, width="stretch")
        st.caption("Franjas: hasta la mediana histórica de Ventanas (16) · hasta el P95 de 2025 (40) · sobre P95. "
                   "Son referencias descriptivas, no categorías normativas.")

        if pred >= P95 or v["lag1"] >= P95:
            st.error("Zona de cola alta: aquí el modelo tiende a **subestimar**. Revisar la estación en tiempo real.")
        elif pred - v["lag1"] > 5:
            st.warning("El modelo anticipa un alza respecto de la hora anterior: conviene priorizar esta estación.")
        else:
            st.success("Condición estable: el pronóstico sigue de cerca a la última medición.")

        st.markdown("**Uso real:** priorizar qué estaciones revisar en la próxima hora. "
                    "**No** reemplaza un sistema de alerta ni acredita incumplimientos de norma.")
