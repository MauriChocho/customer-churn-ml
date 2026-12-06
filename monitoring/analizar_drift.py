# Análisis de data drift con Evidently
# Compara los datos con los que se entrenó el modelo (referencia)
# contra el lote de producción simulada (actual).
# Ejecutar desde la raíz del proyecto con: python -m monitoring.analizar_drift

from pathlib import Path

import pandas as pd
from evidently import ColumnMapping
from evidently.metric_preset import DataDriftPreset, DataQualityPreset
from evidently.report import Report
from sklearn.model_selection import train_test_split

from src.features.preprocessing import (
    BINARY_FEATURES,
    CATEGORICAL_FEATURES,
    ID_COL,
    NUMERIC_FEATURES,
    TARGET,
)

RUTA_HISTORICO = Path("data/raw/customer_churn_historical.csv")
RUTA_PRODUCCION = Path("data/production/customer_churn_current.csv")
CARPETA_REPORTES = Path("monitoring/reports")

# Las mismas 19 features que usa el pipeline del modelo
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES + BINARY_FEATURES


# Referencia: la partición de entrenamiento, con el mismo split que usó el equipo
def cargar_referencia():
    historico = pd.read_csv(RUTA_HISTORICO)

    X = historico.drop(columns=[TARGET, ID_COL])
    y = historico[TARGET].map({"Yes": 1, "No": 0})

    X_train, _, _, _ = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y,
    )

    return X_train[FEATURES]


# Actual: el lote de producción, sin customerID (no tiene Churn)
def cargar_actual():
    produccion = pd.read_csv(RUTA_PRODUCCION)
    return produccion[FEATURES]


def generar_reporte(referencia, actual):
    # SeniorCitizen es 0/1: se declara categórica para que Evidently
    # no la trate como un número continuo
    column_mapping = ColumnMapping(
        numerical_features=NUMERIC_FEATURES,
        categorical_features=CATEGORICAL_FEATURES + BINARY_FEATURES,
    )

    reporte = Report(metrics=[
        DataDriftPreset(),
        DataQualityPreset(),
    ])
    reporte.run(
        reference_data=referencia,
        current_data=actual,
        column_mapping=column_mapping,
    )

    return reporte


# Extraer del reporte el resultado de drift de cada variable
def resumen_por_variable(reporte):
    for metrica in reporte.as_dict()["metrics"]:
        if metrica["metric"] == "DataDriftTable":
            columnas = metrica["result"]["drift_by_columns"]
            filas = [
                {
                    "variable": nombre,
                    "tipo": datos["column_type"],
                    "test": datos["stattest_name"],
                    "score": round(datos["drift_score"], 4),
                    "umbral": datos["stattest_threshold"],
                    "drift": datos["drift_detected"],
                }
                for nombre, datos in columnas.items()
            ]
            return pd.DataFrame(filas).sort_values("score", ascending=False)

    raise ValueError("El reporte no contiene la tabla de drift por variable")


def main():
    referencia = cargar_referencia()
    actual = cargar_actual()

    print(f"Referencia (train): {len(referencia)} filas")
    print(f"Actual (producción): {len(actual)} filas")

    reporte = generar_reporte(referencia, actual)

    CARPETA_REPORTES.mkdir(parents=True, exist_ok=True)
    reporte.save_html(str(CARPETA_REPORTES / "drift_report.html"))
    reporte.save_json(str(CARPETA_REPORTES / "drift_report.json"))

    resumen = resumen_por_variable(reporte)
    resumen.to_csv(CARPETA_REPORTES / "drift_por_variable.csv", index=False)

    con_drift = resumen[resumen["drift"]]
    print(f"\nVariables con drift: {len(con_drift)} de {len(resumen)}")
    print(resumen.to_string(index=False))
    print(f"\nReportes guardados en {CARPETA_REPORTES}/")


if __name__ == "__main__":
    main()