# Recupera con DVC el modelo y el dataset historico, y verifica que esten listos
# Se ejecuta antes de "docker compose up --build" y en GitHub Actions
# Uso: python -m scripts.preparar_modelo
import hashlib
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

MODELO = RAIZ / "models" / "churn_pipeline.joblib"
DATASET = RAIZ / "data" / "raw" / "customer_churn_historical.csv"
META = RAIZ / "models" / "model_meta.json"

# Se indican los .dvc de forma explicita: un "dvc pull" sin archivos
# no los encuentra por las reglas con "!" del .gitignore
ARCHIVOS_DVC = [
    "models/churn_pipeline.joblib.dvc",
    "data/raw/customer_churn_historical.csv.dvc",
]


def detener(mensaje):
    print(f"ERROR: {mensaje}")
    sys.exit(1)


def md5_esperado(archivo_dvc):
    # Lee la linea "- md5: ..." del archivo .dvc
    for linea in archivo_dvc.read_text().splitlines():
        if "md5:" in linea:
            return linea.split("md5:")[1].strip()
    detener(f"{archivo_dvc.name} no tiene la huella md5")


def md5_de(archivo):
    return hashlib.md5(archivo.read_bytes()).hexdigest()


def main():
    print("Recuperando el modelo y el dataset con DVC...")
    resultado = subprocess.run(
        [sys.executable, "-m", "dvc", "pull", *ARCHIVOS_DVC], cwd=RAIZ
    )
    if resultado.returncode != 0:
        # El detalle esta en el mensaje de DVC que aparece arriba
        detener(
            "dvc pull fallo. Puede faltar configurar las credenciales de "
            "DagsHub (.dvc/config.local) o haber un archivo local distinto "
            "del versionado."
        )

    for archivo in (MODELO, DATASET):
        if not archivo.exists() or archivo.stat().st_size == 0:
            detener(f"falta o esta vacio: {archivo.relative_to(RAIZ)}")

        # Control extra: el archivo coincide con el registrado en su .dvc
        archivo_dvc = archivo.with_name(archivo.name + ".dvc")
        if md5_de(archivo) != md5_esperado(archivo_dvc):
            detener(f"{archivo.name} no coincide con {archivo_dvc.name}")

    if not META.exists():
        detener("falta models/model_meta.json")

    print("Listo: modelo, dataset y model_meta.json disponibles.")


if __name__ == "__main__":
    main()