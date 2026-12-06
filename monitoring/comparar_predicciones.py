# Comparación de las predicciones del modelo entre referencia y producción
# El lote de producción no tiene Churn, así que no se puede medir la performance.
# En su lugar se compara la salida del modelo (probabilidad, clase y nivel de riesgo),
# que es la señal disponible mientras no lleguen las etiquetas reales.
# Ejecutar desde la raíz del proyecto con: python -m monitoring.comparar_predicciones

from pathlib import Path

import pandas as pd

from monitoring.analizar_drift import cargar_actual, cargar_referencia
from src.inference.predict import (
    COLUMNAS_ENTRADA,
    ETIQUETA_CHURN,
    ETIQUETA_NO_CHURN,
    calcular_risk_level,
    cargar_modelo,
)

CARPETA_REPORTES = Path("monitoring/reports")
NIVELES = ["LOW", "MEDIUM", "HIGH"]


# Predicciones del modelo servido para un lote completo, con las mismas reglas que la API
def predecir_lote(pipeline, datos):
    datos = datos[COLUMNAS_ENTRADA]

    clases = pipeline.predict(datos)
    probabilidades = pipeline.predict_proba(datos)[:, 1]

    return pd.DataFrame({
        "prediction": [ETIQUETA_CHURN if c == 1 else ETIQUETA_NO_CHURN for c in clases],
        "probability": probabilidades,
        "risk_level": [calcular_risk_level(p) for p in probabilidades],
    })


# Indicadores de la salida del modelo para un lote
def resumir(predicciones):
    probabilidad = predicciones["probability"]
    niveles = predicciones["risk_level"].value_counts(normalize=True)

    resumen = {
        "clientes": len(predicciones),
        "probabilidad_media": probabilidad.mean(),
        "probabilidad_mediana": probabilidad.median(),
        "probabilidad_p90": probabilidad.quantile(0.90),
        "porcentaje_churn": (predicciones["prediction"] == ETIQUETA_CHURN).mean() * 100,
    }
    for nivel in NIVELES:
        resumen[f"porcentaje_{nivel}"] = niveles.get(nivel, 0) * 100

    return resumen


def main():
    pipeline = cargar_modelo()

    resumen_referencia = resumir(predecir_lote(pipeline, cargar_referencia()))
    resumen_actual = resumir(predecir_lote(pipeline, cargar_actual()))

    comparacion = pd.DataFrame({
        "referencia": resumen_referencia,
        "produccion": resumen_actual,
    })
    comparacion["diferencia"] = comparacion["produccion"] - comparacion["referencia"]
    comparacion = comparacion.round(3)

    CARPETA_REPORTES.mkdir(parents=True, exist_ok=True)
    comparacion.to_csv(CARPETA_REPORTES / "comparacion_predicciones.csv", index_label="indicador")

    print(comparacion.to_string())
    print(f"\nResultado guardado en {CARPETA_REPORTES / 'comparacion_predicciones.csv'}")


if __name__ == "__main__":
    main()