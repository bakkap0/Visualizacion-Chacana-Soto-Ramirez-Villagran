"""Genera las páginas del tablero (formato PBIR) y ajusta el modelo TMDL del proyecto Tablero_CQP."""
import json, re, shutil, sys
from pathlib import Path

ROOT = Path(sys.argv[1])
REP = ROOT / "Tablero_CQP.Report/definition"
SM = ROOT / "Tablero_CQP.SemanticModel/definition/tables"
VS = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json"
PS = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"

# ───────────── Modelo ─────────────
DATES = {"cobertura_mensual": ("periodo", "mmm yyyy"), "serie_diaria": ("fecha", "dd-mm-yyyy"),
         "pred_diaria_2025": ("fecha", "dd-mm-yyyy")}
FMT = {("metricas_modelo", "R2"): "0.000", ("metricas_modelo", "MAE"): "0.00",
       ("metricas_modelo", "RMSE"): "0.00", ("metricas_modelo", "MAPE"): "0.0",
       ("viento_spearman", "spearman"): "0.00"}
NOSUM = {"hora", "mes", "orden", "periodo", "fecha"}

# ───────────── Informe ─────────────
pages_dir = REP / "pages"
pages_dir.mkdir(exist_ok=True)

INK, TEAL, ORANGE, SOFT = "#172E3A", "#007E70", "#B4552D", "#4A5A63"


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def proj(entity, prop, agg=None, name=None):
    field = col(entity, prop)
    ref = f"{entity}.{prop}"
    if agg is not None:
        field = {"Aggregation": {"Expression": field, "Function": agg}}
        ref = f"Avg({entity}.{prop})"
    p = {"field": field, "queryRef": ref, "nativeQueryRef": name or prop}
    if name:
        p["displayName"] = name
    if agg is None:
        p["active"] = True
    return p


def title_objs(text):
    return {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{text}'"),
                                       "fontSize": lit("14D"), "bold": lit("true")}}]}


def visual(name, vtype, pos, roles=None, title=None, objects=None, sort=None, filters=None):
    v = {"visualType": vtype}
    if roles:
        v["query"] = {"queryState": {r: {"projections": ps} for r, ps in roles.items()}}
        if sort:
            v["query"]["sortDefinition"] = {"sort": sort, "isDefaultSort": False}
    if objects:
        v["objects"] = objects
    if title:
        v["visualContainerObjects"] = title_objs(title)
    v["drillFilterOtherVisuals"] = True
    x, y, w, h = pos
    d = {"$schema": VS, "name": name, "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0}, "visual": v}
    if filters:
        d["filterConfig"] = {"filters": filters}
    return d


def textbox(name, pos, paras):
    """paras: list of lists of (text, size, bold, color)."""
    ps = []
    for runs in paras:
        tr = []
        for text, size, bold, color in runs:
            st = {"fontSize": f"{round(size*1.3)}pt", "color": color, "fontFamily": "Segoe UI"}
            if bold:
                st["fontWeight"] = "bold"
            tr.append({"value": text, "textStyle": st})
        ps.append({"textRuns": tr})
    x, y, w, h = pos
    return {"$schema": VS, "name": name, "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0},
            "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": ps}}]},
                       "drillFilterOtherVisuals": True}}


def slicer(name, pos, entity, prop, title, single=False):
    objs = {"data": [{"properties": {"mode": lit("'Basic'")}}],
            "header": [{"properties": {"show": lit("true"), "text": lit(f"'{title}'"), "fontSize": lit("12D")}}]}
    if single:
        objs["selection"] = [{"properties": {"singleSelect": lit("true"), "strictSingleSelect": lit("true")}}]
    return visual(name, "slicer", pos, roles={"Values": [proj(entity, prop)]}, objects=objs)


def filter_in(name, entity, prop, value):
    return {"name": name, "field": col(entity, prop), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "d", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [
                           {"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": prop}}],
                           "Values": [[{"Literal": {"Value": f"'{value}'"}}]]}}}]}}


def sort_asc(entity, prop):
    return [{"field": col(entity, prop), "direction": "Ascending"}]


def header(page, t, sub):
    return [textbox(f"{page}_tit", (40, 24, 1840, 64), [[(t, 26, True, INK)]]),
            textbox(f"{page}_sub", (40, 86, 1840, 44), [[(sub, 13, False, SOFT)]])]


EST = ("dim_estacion", "estacion")
MATRIX = {"subTotals": [{"properties": {"rowSubtotals": lit("false"), "columnSubtotals": lit("false")}}],
          "values": [{"properties": {"fontSize": lit("13D")}}],
          "columnHeaders": [{"properties": {"fontSize": lit("13D"), "bold": lit("true")}}],
          "rowHeaders": [{"properties": {"fontSize": lit("13D")}}]}
def color(ref, hexv):
    return {"properties": {"fill": {"solid": {"color": lit(f"'{hexv}'")}}}, "selector": {"metadata": ref}}
pages = []

# 1 · Motivación
p = "p1motivacion"
vis = header(p, "Calidad del aire en Concón, Quintero y Puchuncaví",
             "¿Cómo varía el MP2.5 entre estaciones, horas y épocas del año (2023–2025)? ¿Podemos anticiparlo una hora antes?")
for i, (big, small) in enumerate([("105.216", "posiciones hora-estación medidas entre 2023 y 2025"),
                                  ("4", "estaciones históricas SINCA: Ventanas, La Greda, Centro Quintero y Concón"),
                                  ("16 µg/m³", "mediana de MP2.5 en Ventanas, la más alta de las cuatro")]):
    vis.append(textbox(f"{p}_kpi{i}", (40 + i * 620, 160, 580, 170),
                       [[(big, 36, True, TEAL if i < 2 else ORANGE)], [(small, 13, False, SOFT)]]))
vis.append(visual(f"{p}_bar", "clusteredBarChart", (40, 370, 1100, 660),
                  roles={"Category": [proj(*EST, name="Estación")],
                         "Y": [proj("resumen_estacion", "mediana", 1, "Mediana MP2.5 (µg/m³)")]},
                  title="Mediana de MP2.5 por estación (µg/m³, 22.671 horas comunes)",
                  objects={"labels": [{"properties": {"show": lit("true")}}]},
                  filters=[filter_in(f"{p}_f1", "dim_contaminante", "contaminante", "MP2.5")]))
vis.append(textbox(f"{p}_why", (1180, 370, 700, 660), [
    [("Por qué importa", 18, True, INK)],
    [("Zona industrial costera con termoeléctricas, refinerías y fundiciones.", 13, False, SOFT)],
    [("Episodios recurrentes de contaminación e intoxicaciones masivas desde 2018.", 13, False, SOFT)],
    [("Plan de Descontaminación (PPDA) vigente desde 2019.", 13, False, SOFT)],
    [("", 10, False, SOFT)],
    [("Variables", 18, True, INK)],
    [("X: estación, hora, mes, rezagos de MP2.5, MP10, SO₂ y viento.", 13, False, SOFT)],
    [("Y: MP2.5 horario en µg/m³.", 13, False, SOFT)],
    [("Fuente: SINCA (MMA), descarga del 4-10-2026. Datos no validados.", 11, False, SOFT)]]))
pages.append((p, "1 · Motivación", vis))

# 2 · Datos
p = "p2datos"
vis = header(p, "Datos y calidad: ¿cuánto se midió en cada estación?",
             "Cobertura mensual por contaminante. Los faltantes no se imputan y todos los registros figuran como no validados.")
vis.append(slicer(f"{p}_sc", (40, 150, 340, 230), "dim_contaminante", "contaminante", "Contaminante", single=True))
vis.append(slicer(f"{p}_se", (40, 400, 340, 290), *EST, "Estación"))
vis.append(visual(f"{p}_cov", "lineChart", (410, 150, 1470, 540),
                  roles={"Category": [proj("cobertura_mensual", "periodo", name="Mes")],
                         "Y": [proj("cobertura_mensual", "cobertura_pct", 1, "Cobertura (%)")],
                         "Series": [proj(*EST, name="Estación")]},
                  title="Cobertura mensual de mediciones (%)", sort=sort_asc("cobertura_mensual", "periodo")))
vis.append(visual(f"{p}_tab", "pivotTable", (410, 720, 1470, 320),
                  objects=MATRIX,
                  roles={"Rows": [proj(*EST, name="Estación")], "Values": [proj("resumen_estacion", "n", 1, "Horas comunes"),
                                    proj("resumen_estacion", "media", 1, "Media"),
                                    proj("resumen_estacion", "mediana", 1, "Mediana"),
                                    proj("resumen_estacion", "p95", 1, "P95"),
                                    proj("resumen_estacion", "maximo", 1, "Máximo")]},
                  title="Resumen sobre horas comunes a las cuatro estaciones"))
vis.append(textbox(f"{p}_nota", (40, 720, 340, 320), [
    [("Lectura", 16, True, INK)],
    [("Ventanas tiene la menor cobertura de MP2.5: 72,4 % en noviembre de 2025.", 12, False, SOFT)],
    [("Los máximos son registros puntuales para revisar, no episodios oficiales.", 12, False, SOFT)]]))
pages.append((p, "2 · Datos", vis))

# 3 · Hallazgos
p = "p3hallazgos"
vis = header(p, "Hallazgos: Ventanas concentra más MP2.5 y el patrón cambia con la hora",
             "Elige un contaminante y haz clic en una estación: los demás gráficos se filtran.")
vis.append(slicer(f"{p}_sc", (40, 150, 300, 230), "dim_contaminante", "contaminante", "Contaminante", single=True))
vis.append(textbox(f"{p}_hint", (40, 400, 300, 640), [
    [("Cómo leerlo", 16, True, INK)],
    [("MP2.5: Ventanas 16, La Greda y Centro Quintero 13, Concón 12 µg/m³.", 12, False, SOFT)],
    [("En Ventanas la mediana sube de 10 (07:00) a 24 µg/m³ (14:00).", 12, False, SOFT)],
    [("Con SO₂ el primer lugar pasa a Concón (3,62 ppb).", 12, False, SOFT)],
    [("El viento se asocia en sentidos opuestos según estación: no es causa.", 12, False, SOFT)]]))
vis.append(visual(f"{p}_bar", "clusteredBarChart", (370, 150, 720, 430),
                  roles={"Category": [proj(*EST, name="Estación")],
                         "Y": [proj("resumen_estacion", "mediana", 1, "Mediana")]},
                  title="Mediana por estación (horas comunes)",
                  objects={"labels": [{"properties": {"show": lit("true")}}]}))
vis.append(visual(f"{p}_perf", "lineChart", (1110, 150, 770, 430),
                  roles={"Category": [proj("perfil_horario", "hora", name="Hora")],
                         "Y": [proj("perfil_horario", "mediana", 1, "Mediana")],
                         "Series": [proj(*EST, name="Estación")]},
                  title="Perfil horario: mediana por hora del día", sort=sort_asc("perfil_horario", "hora")))
vis.append(visual(f"{p}_dia", "lineChart", (370, 600, 1080, 440),
                  roles={"Category": [proj("serie_diaria", "fecha", name="Fecha")],
                         "Y": [proj("serie_diaria", "media", 1, "Media diaria")],
                         "Series": [proj(*EST, name="Estación")]},
                  title="Media diaria (días con al menos 18 horas medidas)", sort=sort_asc("serie_diaria", "fecha")))
vis.append(visual(f"{p}_vto", "clusteredBarChart", (1470, 600, 410, 440),
                  roles={"Category": [proj(*EST, name="Estación")],
                         "Y": [proj("viento_spearman", "spearman", 1, "Spearman")]},
                  title="Correlación con velocidad del viento",
                  objects={"labels": [{"properties": {"show": lit("true")}}]}))
pages.append((p, "3 · Hallazgos", vis))

# 4 · Conclusiones
p = "p4cierre"
vis = header(p, "Conclusiones y puente al modelo predictivo",
             "La medición de la hora anterior explica casi todo el MP2.5 de la hora siguiente: esa es la base del pronóstico en Streamlit.")
for i, (h, body) in enumerate([
        ("Qué revelan los datos", "Ventanas tiene el MP2.5 más alto y un pico a mediodía. Cada contaminante ordena distinto a las estaciones."),
        ("Qué logra el modelo", "Random Forest: MAE 2,87 µg/m³ en 2025. RMSE 61 % menor que la media y 6 % menor que una regresión de una variable."),
        ("Qué limita", "Subestima los picos (≥ 40 µg/m³) y los datos de MP2.5 no están validados. Sirve para priorizar estaciones, no para alertas.")]):
    vis.append(textbox(f"{p}_c{i}", (40 + i * 620, 150, 580, 220),
                       [[(h, 16, True, TEAL if i < 2 else ORANGE)], [(body, 12, False, SOFT)]]))
vis.append(visual(f"{p}_met", "pivotTable", (40, 400, 900, 380),
                  objects=MATRIX,
                  roles={"Rows": [proj("metricas_modelo", "modelo", name="Modelo")], "Values": [proj("metricas_modelo", "MAE", 1, "MAE (µg/m³)"),
                                    proj("metricas_modelo", "RMSE", 1, "RMSE (µg/m³)"),
                                    proj("metricas_modelo", "MAPE", 1, "MAPE (%)"),
                                    proj("metricas_modelo", "R2", 1, "R²")]},
                  title="Prueba 2025 (32.645 registros): modelo frente a referencias",
                  sort=[{"field": {"Aggregation": {"Expression": col("metricas_modelo", "RMSE"), "Function": 1}}, "direction": "Ascending"}]))
vis.append(slicer(f"{p}_se", (40, 800, 900, 240), *EST, "Estación", single=True))
vis.append(visual(f"{p}_pred", "lineChart", (970, 400, 910, 640),
                  roles={"Category": [proj("pred_diaria_2025", "fecha", name="Fecha")],
                         "Y": [proj("pred_diaria_2025", "real", 1, "Real"),
                               proj("pred_diaria_2025", "predicho", 1, "Predicho (RF)")]},
                  title="MP2.5 real frente a predicho, promedio diario 2025 (µg/m³)",
                  objects={"dataPoint": [color("Avg(pred_diaria_2025.real)", "#9AA9AD"), color("Avg(pred_diaria_2025.predicho)", "#B4552D")]},
                  sort=sort_asc("pred_diaria_2025", "fecha")))
pages.append((p, "4 · Conclusiones", vis))

for name, display, vis in pages:
    d = pages_dir / name
    (d / "visuals").mkdir(parents=True)
    (d / "page.json").write_text(json.dumps({"$schema": PS, "name": name, "displayName": display,
                                              "displayOption": "FitToPage", "height": 1080, "width": 1920},
                                             ensure_ascii=False, indent=2), encoding="utf-8")
    for i, v in enumerate(vis):
        v["position"]["tabOrder"] = i
        v["position"]["z"] = i
        vd = d / "visuals" / v["name"]
        vd.mkdir()
        (vd / "visual.json").write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
(pages_dir / "pages.json").write_text(json.dumps({
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
    "pageOrder": [p[0] for p in pages], "activePageName": pages[0][0]}, indent=2), encoding="utf-8")
print("ok", [(p[0], len(p[2])) for p in pages])
