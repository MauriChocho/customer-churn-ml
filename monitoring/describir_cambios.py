# Descripción de los cambios entre referencia y producción
# Complementa el reporte de Evidently: muestra en qué dirección cambió cada variable
# y qué tasa de abandono tenía cada perfil en los datos de entrenamiento.
# Ejecutar desde la raíz del proyecto con: python -m monitoring.describir_cambios

from pathlib import Path

import pandas as pd

from monitoring.analizar_drift import RUTA_HISTORICO, cargar_actual, cargar_referencia
from src.features.preprocessing import NUMERIC_FEATURES, TARGET

CARPETA_REPORTES = Path("monitoring/reports")

# Variables categóricas con drift que se describen en el informe
CATEGORICAS_A_DESCRIBIR = ["InternetService", "Contract", "PaymentMethod"]

# Tramos de antigüedad en meses
TRAMOS_TENURE = [-1, 12, 24, 48, 100]
NOMBRES_TRAMOS = ["0-12", "13-24", "25-48", "49+"]


def tramos_de_antiguedad(datos):
    return pd.cut(datos["tenure"], bins=TRAMOS_TENURE, labels=NOMBRES_TRAMOS)


# Media y mediana de las variables numéricas en cada lote
def cambios_numericas(referencia, actual):
    filas = []
    for variable in NUMERIC_FEATURES:
        filas.append({
            "variable": variable,
            "media_referencia": referencia[variable].mean(),
            "media_produccion": actual[variable].mean(),
            "mediana_referencia": referencia[variable].median(),
            "mediana_produccion": actual[variable].median(),
        })
    return pd.DataFrame(filas).round(1)


# Porcentaje de clientes en cada categoría, en cada lote
def cambios_categoricas(referencia, actual):
    tablas = []

    columnas = {variable: (referencia[variable], actual[variable]) for variable in CATEGORICAS_A_DESCRIBIR}
    columnas["tramo_tenure"] = (tramos_de_antiguedad(referencia), tramos_de_antiguedad(actual))

    for variable, (valores_referencia, valores_actual) in columnas.items():
        tabla = pd.DataFrame({
            "porcentaje_referencia": valores_referencia.value_counts(normalize=True) * 100,
            "porcentaje_produccion": valores_actual.value_counts(normalize=True) * 100,
        }).fillna(0)
        tabla["diferencia"] = tabla["porcentaje_produccion"] - tabla["porcentaje_referencia"]
        tabla.insert(0, "categoria", tabla.index.astype(str))
        tabla.insert(0, "variable", variable)
        tablas.append(tabla)

    return pd.concat(tablas, ignore_index=True).round(1)


# Tasa de abandono real de cada perfil en la partición de entrenamiento
def churn_por_perfil(referencia):
    historico = pd.read_csv(RUTA_HISTORICO)

    # La referencia conserva el índice del histórico, así se recupera su Churn real
    abandono = historico.loc[referencia.index, TARGET].eq("Yes")

    perfiles = {variable: referencia[variable] for variable in CATEGORICAS_A_DESCRIBIR}
    perfiles["tramo_tenure"] = tramos_de_antiguedad(referencia)

    tablas = []
    for variable, valores in perfiles.items():
        tabla = abandono.groupby(valores, observed=True).agg(["mean", "size"])
        tabla = tabla.rename(columns={"mean": "tasa_churn", "size": "clientes"})
        tabla["tasa_churn"] = tabla["tasa_churn"] * 100
        tabla.insert(0, "categoria", tabla.index.astype(str))
        tabla.insert(0, "variable", variable)
        tablas.append(tabla)

    resultado = pd.concat(tablas, ignore_index=True).round(1)
    tasa_general = round(abandono.mean() * 100, 1)

    return resultado, tasa_general


def main():
    referencia = cargar_referencia()
    actual = cargar_actual()

    numericas = cambios_numericas(referencia, actual)
    categoricas = cambios_categoricas(referencia, actual)
    perfiles, tasa_general = churn_por_perfil(referencia)

    CARPETA_REPORTES.mkdir(parents=True, exist_ok=True)
    numericas.to_csv(CARPETA_REPORTES / "cambios_numericas.csv", index=False)
    categoricas.to_csv(CARPETA_REPORTES / "cambios_categoricas.csv", index=False)
    perfiles.to_csv(CARPETA_REPORTES / "churn_por_perfil.csv", index=False)

    print("Variables numéricas\n")
    print(numericas.to_string(index=False))
    print("\nVariables categóricas (% de clientes)\n")
    print(categoricas.to_string(index=False))
    print(f"\nTasa de churn por perfil en entrenamiento (general: {tasa_general}%)\n")
    print(perfiles.to_string(index=False))
    print(f"\nResultados guardados en {CARPETA_REPORTES}/")


if __name__ == "__main__":
    main()