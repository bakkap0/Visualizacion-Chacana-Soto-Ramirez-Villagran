# Presentación final · Solución predictiva en Streamlit

Desde la raíz del repositorio:

```powershell
pip install -r requirements.txt -r requirements-avance3.txt
python src/final_modelo.py          # entrena el Random Forest (~30 s) y guarda models/
python -m streamlit run app/app.py  # abrir la página "Modelo predictivo" en el menú lateral
```

`models/modelo_rf.joblib` ya viene entrenado con scikit-learn 1.9.1. Esa versión está fijada en `requirements.txt`. Si usan otra versión, vuelvan a ejecutar `src/final_modelo.py` en ese entorno antes de abrir Streamlit.

## Power BI

Para la exposición, abran `powerbi/Tablero_CQP.pbix` en Power BI Desktop. Incluye los datos importados y cuatro páginas de motivación, datos, hallazgos y conclusiones.

Si reciben el archivo con el nombre `Tablero_CQP.pbix.zip`, cambien su nombre a `Tablero_CQP.pbix`. Es el mismo tablero que está en esta carpeta.

El origen del Excel conserva la ruta del computador donde se creó el tablero. Para actualizar el PBIX, cambien ese origen desde **Transformar datos > Configuración de origen de datos > Cambiar origen** y seleccionen `powerbi/datos_powerbi_cqp.xlsx`.

También incluimos el proyecto editable `powerbi/Tablero_CQP.pbip`. Antes de abrirlo, ajusten sus rutas desde la raíz del repositorio:

```powershell
python powerbi/configurar_rutas.py
```

Ese comando conecta las tablas del proyecto PBIP con el Excel de esta copia del repositorio. Ejecútenlo otra vez si mueven la carpeta. Los archivos locales de Power BI quedan excluidos de Git.

## Qué agrega

- `src/final_modelo.py`: entrena el modelo final del Avance 3 con 2023–2024 y lo evalúa en 2025 (32.645 registros) junto a las referencias de la rúbrica: media de entrenamiento y regresión lineal de una variable (MP2.5 t−1), además de Ridge y persistencia. Calcula MAE, RMSE, MAPE y R².
- `app/pages/3_Modelo_predictivo.py`:
  - Pestaña **Rendimiento**: tabla de métricas, comparación de RMSE y la limitación en la cola alta.
  - Pestaña **Predicción en vivo**: controles para la estación, la fecha, la hora y los rezagos. Muestra el valor en µg/m³ y su interpretación. Permite cargar una hora real de 2025 para comparar con la medición.

## Resultados (prueba 2025)

| Modelo | MAE | RMSE | MAPE % | R² |
|---|---|---|---|---|
| Random Forest | 2,87 | 4,81 | 24,5 | 0,848 |
| Ridge | 2,98 | 4,91 | 26,0 | 0,842 |
| Regresión 1 variable (MP2.5 t−1) | 3,07 | 5,13 | 25,8 | 0,827 |
| Media de entrenamiento | 8,85 | 12,33 | 99,9 | 0,000 |
| Persistencia | 3,03 | 5,25 | 22,4 | 0,819 |

El MAPE excluye 12 horas con MP2.5 = 0.

La prueba usa las mismas 32.645 observaciones para todos los modelos. El MAPE usa las mismas 32.633 observaciones con MP2.5 mayor que cero en todas las comparaciones. El MAE describe el error absoluto medio y no constituye un intervalo de confianza para cada predicción.
