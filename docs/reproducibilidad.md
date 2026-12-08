
# Instalación y reproducibilidad

## 1. Objetivo

Este documento describe los pasos necesarios para reproducir
el proyecto Customer Churn ML en un entorno local.

Incluye la instalación de dependencias, recuperación de datos
y modelos mediante DVC, ejecución de pruebas e inferencia.

## 2. Clonar el repositorio

```bash
git clone https://github.com/MauriChocho/customer-churn-ml.git
cd customer-churn-ml
```

Los comandos deben ejecutarse desde la carpeta raíz del proyecto,
para que Python reconozca correctamente los módulos de `src/`.

## 3. Crear y activar un entorno virtual

Requiere Python 3.11 o 3.12. En Windows, con varias versiones
instaladas: `py -3.12 -m venv .venv`. Ver el punto 9.9.

Crear el entorno:

```bash
python -m venv .venv
```

Activar en Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Activar en Linux o Mac:

```bash
source .venv/bin/activate
```

## 4. Instalar dependencias

```bash
python -m pip install -r requirements.txt
```

Para comprobar la consistencia de las dependencias instaladas:

```bash
python -m pip check
```

El proyecto cuenta con dos archivos de dependencias:

| Archivo | Finalidad |
|---|---|
| `requirements.txt` | Desarrollo, entrenamiento, testing y ejecución local. |
| `requirements-docker.txt` | Dependencias necesarias para ejecutar la API dentro del contenedor. |

## 5. Versionado de datos y modelos mediante DVC

El proyecto utiliza el dataset histórico:

`data/raw/customer_churn_historical.csv`

La variable objetivo es `Churn`, que indica si un cliente
abandonó o no el servicio.

El dataset y el pipeline entrenado no se versionan directamente
con Git. Se encuentran gestionados mediante DVC y almacenados
en el remote configurado en DagsHub.

### 5.1. Configurar el acceso a DagsHub

Cada integrante debe configurar sus propias credenciales:

1. Crear una cuenta en DagsHub, si no dispone de una.
2. Contar con acceso al repositorio del equipo.
3. Generar un token personal desde Settings, Tokens.
4. Consultar las credenciales desde el apartado Data,
   Setup Credentials.
5. Configurar la autenticación local.

```bash
dvc remote modify origin --local auth basic
dvc remote modify origin --local user <tu_usuario_dagshub>
dvc remote modify origin --local password <tu_token>
```

Reemplazar los valores de ejemplo por las credenciales propias.

No incluir credenciales reales en archivos versionados,
documentación, capturas ni mensajes de commit.

La opción `--local` permite mantener la configuración de
autenticación fuera de la configuración compartida del proyecto.

### 5.2. Recuperar los archivos versionados

El procedimiento documentado por el equipo utiliza los archivos
DVC explícitamente:

```bash
python -m dvc pull models/churn_pipeline.joblib.dvc data/raw/customer_churn_historical.csv.dvc
```

Este comando tiene como finalidad recuperar:

- `data/raw/customer_churn_historical.csv`
- `models/churn_pipeline.joblib`

Un `dvc pull` sin indicar los archivos no realiza la descarga.
La causa se explica en el punto 9.7.

El script `scripts/preparar_modelo.py` ejecuta este mismo comando
y además verifica los archivos recuperados:

```bash
python -m scripts.preparar_modelo
```

Comprueba que el modelo y el dataset existan, no estén vacíos y
que su huella MD5 coincida con la de su archivo `.dvc`, y que
exista `models/model_meta.json`. Si algún control falla, se
detiene con un mensaje y código de salida 1.

### 5.3. Verificar la existencia de los archivos

En Windows PowerShell:

```powershell
Test-Path data/raw/customer_churn_historical.csv
Test-Path models/churn_pipeline.joblib
```

Ambos resultados deben ser `True` para disponer del dataset
y el modelo local.

### 5.4. Verificar la huella del modelo

En Windows PowerShell:

```powershell
Get-FileHash models/churn_pipeline.joblib -Algorithm MD5
```

La huella esperada para la versión 1 es:

```text
2657E6F63A25CEDA66E407C2755ABF79
```

La huella del archivo permite comprobar que su contenido
coincide con la referencia esperada.

No demuestra por sí sola que la recuperación remota mediante
DVC funcione correctamente.

## 6. Reproducción del flujo

Una vez instaladas las dependencias y recuperados los archivos,
se puede ejecutar el proyecto.

### 6.1. Ejecutar las pruebas

```bash
python -m pytest -v
```

Consultar [Pruebas automatizadas](testing.md).

### 6.2. Levantar la API

```bash
python -m uvicorn app.main:app
```

Verificar en el navegador:

- http://127.0.0.1:8000/health
- http://127.0.0.1:8000/docs

El endpoint `/health` debe informar que el modelo está cargado
y qué versión está disponible.

Swagger permite realizar solicitudes de prueba a `/predict`.

Consultar [API, testing y observabilidad](api_testing_observabilidad.md).

## 7. Inferencia mediante Python

El módulo `src/inference/predict.py` permite cargar el pipeline
entrenado y obtener la predicción de un cliente sin utilizar
el servicio HTTP.

No repite ninguna transformación, porque el preprocessing
ya está incluido en el pipeline.

Antes de utilizarlo es necesario disponer del modelo local.

### 7.1. Ejemplo de uso

```python
from src.inference.predict import cargar_modelo, predecir

pipeline = cargar_modelo()

cliente = {
    "gender": "Female",
    "SeniorCitizen": 0,
    "Partner": "Yes",
    "Dependents": "No",
    "tenure": 12,
    "PhoneService": "Yes",
    "MultipleLines": "No",
    "InternetService": "Fiber optic",
    "OnlineSecurity": "No",
    "OnlineBackup": "No",
    "DeviceProtection": "No",
    "TechSupport": "No",
    "StreamingTV": "No",
    "StreamingMovies": "No",
    "Contract": "Month-to-month",
    "PaperlessBilling": "Yes",
    "PaymentMethod": "Electronic check",
    "MonthlyCharges": 70.5,
    "TotalCharges": 846.0
}

resultado = predecir(pipeline, cliente, model_version="1")
print(resultado)
```

El cliente es un diccionario con las 19 columnas que espera
el pipeline.

### 7.2. Respuesta de la función

| Campo | Tipo | Descripción |
|---|---|---|
| `prediction` | Texto | CHURN o NO_CHURN. |
| `probability` | Número | Probabilidad estimada de abandono, entre 0 y 1. |
| `risk_level` | Texto | LOW, MEDIUM o HIGH. |
| `model_version` | Texto | Versión del modelo informada a la función. |

El Request ID no forma parte de la función de inferencia.
Se incorpora en la capa HTTP de la API.

El nivel de riesgo se calcula mediante `UMBRAL_MEDIUM`
y `UMBRAL_HIGH`, definidos en `predict.py`.

Si se modifican los umbrales, se debe actualizar también
la prueba `test_umbrales_acordados_por_el_equipo`.

Consultar [Justificación de umbrales](../src/evaluation/justificacion_umbrales.md).

### 7.3. Manejo de errores

- Si falta una columna, `predecir()` lanza un ValueError que
  indica cuáles faltan.
- Si llegan columnas adicionales, la función interna las ignora.
- Si no está el modelo, `cargar_modelo()` lanza un
  FileNotFoundError que indica el comando de recuperación.

Importante: la función interna y el contrato HTTP no tienen
exactamente el mismo comportamiento.

La API rechaza los campos desconocidos mediante Pydantic y
devuelve HTTP 422, antes de ejecutar la función de inferencia.

### 7.4. Verificación

```bash
python -m pytest test/test_inferencia.py -v
python -m src.inference.predict
```

El segundo comando ejecuta una prueba manual utilizando el
primer cliente del dataset histórico, por lo que requiere
disponer del CSV.

## 8. Reentrenamiento opcional

No es necesario reentrenar el modelo para utilizar el proyecto.

La API utiliza la versión exportada desde el Model Registry.

Para reproducir el entrenamiento del modelo candidato:

```bash
python -m src.training.train_logistic_regression
```

Importante: este script sobrescribe el archivo:

`models/churn_pipeline.joblib`

Desde ese momento, el archivo local puede dejar de corresponder
a la versión indicada en `models/model_meta.json`.

El procedimiento de restauración documentado por el equipo es:

```bash
python -m dvc checkout models/churn_pipeline.joblib.dvc
```

Esto requiere disponer del contenido correspondiente en la
caché de DVC. Si no está disponible, será necesario recuperarlo
desde el almacenamiento remoto.

Verificar posteriormente la huella MD5 del modelo.

Para utilizar una nueva versión en la API, el modelo debe
registrarse en MLflow y repetirse el procedimiento de exportación.

Consultar [Entrenamiento y registro de modelos](entrenamiento_modelos.md).

## 9. Diagnóstico de reproducibilidad

### 9.1. Contexto

Durante el desarrollo de las mejoras de API y observabilidad,
se realizaron verificaciones sobre el entorno local y los
archivos administrados mediante DVC.

Fecha: 03/12/2026.

Rama: `fix/contrato-entrada-api`.

### 9.2. Entorno verificado

| Componente | Versión instalada |
|---|---|
| Python | 3.13.2 |
| DVC | 3.67.1 |
| FastAPI | 0.162.0 |
| Pydantic | 2.14.1 |
| Uvicorn | 0.54.0 |
| pytest | 9.1.1 |

El comando:

```bash
python -m pip check
```

informó:

```text
No broken requirements found.
```

Esto verifica la consistencia de las dependencias instaladas
en ese entorno, pero no garantiza que una instalación nueva
resuelva exactamente las mismas versiones.

### 9.3. Dependencias

Se observó que `requirements.txt` combina dependencias con
versiones fijadas y dependencias sin una versión específica.

Pydantic estaba instalado como dependencia de FastAPI, sin
estar declarado explícitamente en `requirements.txt`.

Se recomienda revisar durante la integración:

- La consistencia entre requirements.txt y requirements-docker.txt.
- Las versiones necesarias para reproducir el entorno.
- La compatibilidad entre FastAPI, Starlette, httpx y Pydantic.
- La advertencia de deprecación observada durante las pruebas.

No se modificaron los archivos de dependencias como parte
del desarrollo de API y observabilidad.

La revisión de dependencias se completó en la validación integral
(punto 9.9).

### 9.4. Verificaciones realizadas sobre DVC

Se comprobó que:

- El proyecto reconoce su directorio raíz.
- Existe la configuración de DVC y su remote de DagsHub.
- Los archivos de referencia `.dvc` están versionados en Git.
- El dataset y el modelo existen localmente.
- La huella MD5 del modelo coincide con la referencia esperada.
- El pipeline puede cargarse correctamente.
- La suite de pruebas funciona utilizando los archivos locales.

Sin embargo, se observaron resultados inesperados al consultar
el estado de los archivos mediante DVC.

El comando `dvc status` indicó que no había datos ni pipelines
rastreados, incluso al consultar referencias específicas.

El comando:

```bash
dvc list . --dvc-only --recursive
```

no devolvió los archivos esperados.

Por otra parte:

```bash
dvc data status --unchanged
```

informó los archivos del dataset y del modelo como eliminados
en la sección de cambios de DVC, aunque ambos estaban presentes
físicamente en el entorno local.

La revisión de `.dvcignore` y las comprobaciones mediante
`dvc check-ignore` no identificaron una regla que explicara
definitivamente el comportamiento.

### 9.5. Estado del diagnóstico

La recuperación del dataset y el modelo desde cero no fue
validada nuevamente en un clon limpio durante esta etapa.

No se determinó la causa definitiva del comportamiento de DVC.

La existencia de los archivos locales, la coincidencia de la
huella del modelo y la aprobación de las pruebas permiten
confirmar el funcionamiento del entorno utilizado.

Sin embargo, estas comprobaciones no garantizan por sí solas
la reproducibilidad desde un entorno nuevo.

### 9.6. Verificaciones pendientes para la integración

- Reproducir la instalación en un clon limpio.
- Configurar las credenciales de DagsHub.
- Revisar las referencias DVC y el estado de los archivos.
- Confirmar la recuperación de ambos archivos desde el remote.
- Comprobar sus huellas.
- Ejecutar las pruebas con las dependencias instaladas desde cero.

Estas verificaciones deben coordinarse con la integración
de reproducibilidad y CI/CD del proyecto.

No se modificaron las referencias DVC, su configuración
compartida ni los archivos de datos durante este diagnóstico.

### 9.7. Causa identificada y validación desde un clon limpio

Fecha: 04/12/2026.

Ramas: `feature/preparar-modelo` y `feature/ci-github-actions`.

**Causa del comportamiento de DVC.** El `.gitignore` contiene
reglas con excepción:

```text
models/*
!models/*.dvc
data/raw/*
!data/raw/*.dvc
```

Git respeta la excepción y versiona los archivos `.dvc`. DVC 3.67.1
no la respeta: considera ignorados los archivos `.dvc` y, por eso,
`dvc status`, `dvc list` y `dvc pull` sin argumentos no encuentran
nada. Indicando el archivo `.dvc` (por ejemplo,
`dvc status models/churn_pipeline.joblib.dvc`) funcionan
correctamente.

Se comprobó en un clon limpio en Linux: con esas reglas,
`dvc status` informa que no hay datos rastreados; al reemplazar
`models/*` por `models/*.joblib`, detecta los dos archivos.
No se modificó el `.gitignore`: el procedimiento indica los
archivos explícitamente.

**Credenciales.** Sin `.dvc/config.local`, DVC no informa un
error de autorización: indica que los archivos no existen en el
remote (`Missing cache files`).

**Modelo local desactualizado.** Antes de la corrección de
`test_integracion_modelos.py`, la suite completa podía
sobrescribir `models/churn_pipeline.joblib` con un modelo
reentrenado. En ese caso, `dvc pull` no reemplaza el archivo
(`Can't remove the following unsaved files`). Se detecta
comparando la huella con la del punto 5.4; el script de
preparación lo informa.

**Validación desde un clon limpio (Windows).**

1. Clon de la rama en una carpeta nueva.
2. Entorno virtual nuevo y `pip install -r requirements.txt`.
3. Credenciales en `.dvc/config.local`.
4. `python -m scripts.preparar_modelo`:
   `2 files fetched and 2 files added`, `Listo` y código 0.
5. `python -m pytest test -q`: `91 passed` (suite de ese momento).

**Validación en GitHub Actions.** El workflow
`.github/workflows/ci.yml` repite el procedimiento en un entorno
nuevo en cada ejecución: instala dependencias, recupera los
archivos con las credenciales de los secrets, ejecuta las
pruebas y construye la imagen Docker.

Con esto quedan cubiertas las verificaciones pendientes
del punto 9.6.

### 9.8. Evidencias de CI y de Docker

Fecha: 04/12/2026.

**Ejecuciones del workflow en GitHub Actions.**

Primera ejecución: pruebas y build de la imagen en verde.

![Run 1: pruebas y build en verde](evidencias/ci/15_ci_run1_pruebas_y_build_ok.png)

Fallo controlado: una prueba falla (`1 failed, 91 passed`) y el
paso de construcción de la imagen Docker se saltea. Los fallos de
las pruebas bloquean el build.

![Run 2: fallo controlado que bloquea el build](evidencias/ci/16_ci_run2_fallo_controlado_bloquea_build.png)

Revert del fallo controlado: el workflow vuelve a verde.

![Run 3: revert, el CI vuelve a verde](evidencias/ci/17_ci_run3_revert_vuelve_a_verde.png)

Corrección de la sintaxis del workflow.

![Run 5: corrección de la sintaxis del workflow](evidencias/ci/18_ci_run5_fix_sintaxis_workflow.png)

Ejecución sobre la rama del PR #45, que ya incluye las pruebas de
observabilidad de la API: pruebas y build en verde.

![Run 7: PR 45 en verde](evidencias/ci/19_ci_run7_pr45_documentacion_ok.png)

**Prueba con Docker desde un clon limpio.**

Entorno: Windows, Docker Desktop 29.10.1 con WSL 2 y Python 3.12.5,
en una computadora distinta de la habitual.

1. Clon nuevo del repositorio, entorno virtual nuevo y
   `pip install -r requirements.txt`.
2. Credenciales de DagsHub en `.dvc/config.local`.
3. `python -m scripts.preparar_modelo`: recupera el modelo y el
   dataset y termina en `Listo`.
4. `docker compose up --build -d`: construye la imagen y levanta
   el contenedor.

`docker compose ps` muestra el servicio `churn-api` en estado
`healthy`:

![Contenedor healthy](evidencias/reproducibilidad/20_docker_compose_ps_healthy.jpeg)

`GET /health` responde con el modelo cargado y la versión 1:

![Health con el modelo cargado](evidencias/reproducibilidad/21_docker_health_ok.jpeg)

`POST /predict` desde Swagger responde HTTP 200 con los cinco
campos del contrato y la versión 1 del modelo:

![Predicción con HTTP 200](evidencias/reproducibilidad/22_docker_predict_http_200.jpeg)

**Control del Dockerfile.** Se verificó que el build se detiene
cuando el modelo no está disponible:

- Sin `models/churn_pipeline.joblib`: el paso
  `RUN test -s models/churn_pipeline.joblib` falla con el mensaje
  `Falta el modelo: ejecutar python -m scripts.preparar_modelo`.

![Build sin el modelo](evidencias/reproducibilidad/23_docker_build_sin_modelo_falla.jpeg)

- Con el archivo vacío (0 bytes): el build falla con el mismo
  mensaje.

![Build con el modelo vacío](evidencias/reproducibilidad/24_docker_build_modelo_vacio_falla.jpeg)

Después de la prueba se restauró el modelo y su huella MD5
volvió a coincidir con la del punto 5.4
(`2657E6F63A25CEDA66E407C2755ABF79`).

### 9.9. Validación integral desde un clon limpio (entrega final)

Fecha: 08/12/2026. Commit validado: `f735a26`.

Entorno: Windows, Python 3.12.10, Docker 29.9.2, en una carpeta
nueva y sin archivos previos del proyecto. La validación la
realizó un integrante distinto del autor de la automatización.

| Paso | Comando | Resultado |
|---|---|---|
| Instalación | `pip install -r requirements.txt` | Correcta con Python 3.12 (ver hallazgo 1) |
| Preparación | `python -m scripts.preparar_modelo` | `Listo`: modelo, dataset y metadatos |
| Pruebas | `python -m pytest test -q` | 99 passed, 4 warnings, sin fallos |
| Docker | `docker compose up --build -d` | Contenedor `healthy` |
| `/health` | `curl` | Modelo cargado, versión 1 |
| `/predict` válido | `curl` | HTTP 200, `CHURN`, 0,946, `HIGH` |
| `/predict` inválido | `curl` | HTTP 422, registrado como `WARNING` |
| Logs | `docker compose logs` | Mismo `request_id`, `duration_ms` y versión del modelo |
| Drift | `monitoring.*` | 11 de 19 variables, resultados idénticos a los versionados (ver hallazgo 2) |

**Hallazgo 1: Python 3.13.** La instalación falla en Windows:
`evidently` 0.6.7 limita `numpy` a menos de 2.1, y la versión
resultante no tiene un paquete compilado para Python 3.13. Con
Python 3.12 la instalación es correcta. Se documentó el requisito
de Python 3.11 o 3.12 en el README.

**Hallazgo 2: pandas 3.** Sin una versión fijada, se instala
pandas 3, que es incompatible con `evidently` 0.6.7: los scripts de
monitoreo fallan al importar la librería. Se fijó `pandas<3` en
`requirements.txt`. Con pandas 2.x, el análisis reproduce los
resultados versionados y las 99 pruebas siguen aprobadas.

Se verificó con una instalación nueva desde el `requirements.txt`
corregido: se instala pandas 2.3.3 y el análisis de drift se ejecuta
sin pasos manuales.

Ninguno de los dos problemas afecta al CI ni a la imagen Docker:
el CI usa Python 3.11 y no ejecuta el monitoreo, y la imagen no
incluye `evidently`.

Al regenerar los reportes, `drift_por_variable.csv` y
`comparacion_predicciones.csv` resultan idénticos a los
versionados. `drift_report.json` solo difiere en la fecha de
ejecución que registra Evidently (05/12/2026 frente a 08/12/2026).

La primera predicción después de levantar el contenedor tardó
530 ms; las siguientes, decenas de milisegundos.

![Preparación del modelo](evidencias/reproducibilidad/33_validacion_clon_preparar_modelo.png)

![Pruebas](evidencias/reproducibilidad/34_validacion_clon_pytest_99_passed.png)

![Contenedor healthy](evidencias/reproducibilidad/35_validacion_clon_compose_healthy.png)

![Predicción y logs](evidencias/reproducibilidad/36_validacion_clon_predict_request_id_logs.png)

![Drift por variable](evidencias/reproducibilidad/37_validacion_clon_drift_11_de_19.png)

![Cambios por variable y comparación de predicciones](evidencias/reproducibilidad/38_validacion_clon_drift_cambios_y_predicciones.png)


## 10. Documentación relacionada

- [Entrenamiento de modelos](entrenamiento_modelos.md).
- [Pruebas automatizadas](testing.md).
- [API, testing y observabilidad](api_testing_observabilidad.md).
- [Runbook](runbook.md).
- [README principal](../README.md).