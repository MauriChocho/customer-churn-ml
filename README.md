# Customer Churn ML

Proyecto integrador de la materia **Laboratorio de Minería de Datos**
(ISTEA) — predicción de churn de clientes con un enfoque de
MLOps end-to-end.

## Problema de negocio

Una empresa de telecomunicaciones necesita identificar clientes
con riesgo de abandonar el servicio (Churn).

El sistema estima la probabilidad de abandono de un cliente y
devuelve un nivel de riesgo (LOW, MEDIUM o HIGH), permitiendo
orientar acciones de retención e integrar los resultados con
otros sistemas, como un CRM.

## Cómo funciona el sistema

```text
Cliente (19 variables en JSON)
    |
    v
Middleware: genera Request ID e inicia medicion de tiempo
    |
    v
POST /predict
    |
    v
Pydantic valida la entrada
    |
    +-- Entrada invalida --> HTTP 422
    |
    v
Pipeline del modelo registrado
    |-- Preprocessing
    |-- Logistic Regression
    |
    v
Probabilidad de abandono y nivel de riesgo
    |
    v
Respuesta HTTP + Request ID
    |
    v
Logs: resultado, latencia y version del modelo
```

El modelo se carga una sola vez al iniciar la API.

Las solicitudes posteriores reutilizan el pipeline entrenado.

El endpoint `/health` permite consultar la disponibilidad
del modelo y su versión.

## Dataset y preprocessing

El proyecto utiliza el dataset histórico:

`data/raw/customer_churn_historical.csv`

La variable objetivo es `Churn`, que indica si un cliente
abandonó o no el servicio.

El dataset y el modelo se gestionan mediante DVC y DagsHub.

El preprocessing realiza imputación de valores faltantes,
codificación de variables categóricas y escalado de variables
numéricas.

Las transformaciones se incorporan al pipeline entrenado
para garantizar su reutilización durante la inferencia.

Más información:

- [Análisis exploratorio de datos](src/data/reporte_eda.md).
- [Instalación y reproducibilidad](docs/reproducibilidad.md).

## Modelos evaluados

Se entrenaron y compararon cinco modelos:

- Baseline.
- Random Forest.
- Support Vector Machine (SVM).
- Decision Tree.
- Logistic Regression.

La métrica principal utilizada para la selección fue el F1-score.

El modelo seleccionado fue **Logistic Regression**, con los
siguientes resultados:

| Métrica | Resultado |
|---|---:|
| F1-score | 0.5779 |
| Recall | 0.7231 |
| ROC-AUC | 0.8118 |

La comparación completa y la justificación de la selección
se encuentran en:

[Comparación de modelos](src/evaluation/comparacion_modelos.md).

### Umbrales de riesgo

| Nivel | Probabilidad de abandono |
|---|---|
| LOW | Menor a 0.20 |
| MEDIUM | Desde 0.20 hasta menos de 0.50 |
| HIGH | Mayor o igual a 0.50 |

La clasificación CHURN utiliza un umbral de 0.50.

Un cliente puede clasificarse como NO_CHURN y presentar
un nivel de riesgo MEDIUM.

Consultar [Justificación de umbrales](src/evaluation/justificacion_umbrales.md).

## MLflow y Model Registry

Los experimentos se registran en MLflow integrado con DagsHub,
utilizando el experimento compartido `churn-classification`.

Se registran parámetros, métricas, etiquetas y pipelines
entrenados.

El modelo servido corresponde a:

| Elemento | Valor |
|---|---|
| Modelo | `churn_logistic_regression` |
| Versión | 1 |
| Experimento | `churn-classification` |
| Run ID | `a1033ab77d204947a0cd51e8eaafc3ae` |

La API utiliza una copia exportada del modelo registrado,
versionada mediante DVC.

Los metadatos de trazabilidad se encuentran en
`models/model_meta.json`.

Repositorio de experimentación:

[DagsHub](https://dagshub.com/MauriChocho/customer-churn-ml).

Para conocer los procedimientos de entrenamiento, registro,
exportación y trazabilidad:

[Entrenamiento y registro de modelos](docs/entrenamiento_modelos.md).

## Estructura del repositorio

```text
customer-churn-ml/
|-- .github/workflows/     # CI con GitHub Actions
|-- app/                   # API y contratos Pydantic
|-- data/                  # Dataset gestionado con DVC
|-- deploy/                # Despliegue con la imagen publicada en GHCR
|-- docs/                  # Documentacion tecnica y runbook
|   |-- evidencias/
|   |-- api_testing_observabilidad.md
|   |-- despliegue.md
|   |-- entrenamiento_modelos.md
|   |-- reproducibilidad.md
|   |-- runbook.md
|   |-- testing.md
|-- models/                # Modelo exportado y metadatos
|-- monitoring/            # Monitoreo del modelo
|-- notebooks/             # Analisis y experimentacion
|-- scripts/               # Exportacion y preparacion del modelo
|-- src/
|   |-- data/              # EDA
|   |-- evaluation/        # Comparacion y umbrales
|   |-- features/          # Preprocessing
|   |-- inference/         # Carga del modelo y predicciones
|   |-- training/          # Entrenamiento de modelos
|   |-- utils/             # Funciones compartidas
|-- test/                  # Pruebas automatizadas
|-- Dockerfile
|-- compose.yaml
|-- requirements.txt
|-- requirements-docker.txt
|-- README.md
```

## Instalación y ejecución local

### 1. Clonar el repositorio

```bash
git clone https://github.com/MauriChocho/customer-churn-ml.git
cd customer-churn-ml
```

### 2. Crear un entorno virtual

Versión recomendada: Python 3.12 (validada con 3.12.10 en Windows).
También es compatible con Python 3.11, que utiliza el CI. Con Python
3.13 la instalación falla en Windows: `evidently` 0.6.7 limita
`numpy` a una versión sin paquete compilado para 3.13.

En Windows:

```bash
py -3.12 -m venv .venv
```

En Linux o Mac:

```bash
python3.12 -m venv .venv
```

Activar en Windows PowerShell:
...

Activar en Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Activar en Linux o Mac:

```bash
source .venv/bin/activate
```

### 3. Instalar dependencias

```bash
python -m pip install -r requirements.txt
```

### 4. Recuperar el dataset y el modelo

Configurar las credenciales personales de DagsHub siguiendo
las instrucciones de [Reproducibilidad](docs/reproducibilidad.md).

Luego ejecutar el script de preparación:

```bash
python -m scripts.preparar_modelo
```

El script ejecuta `dvc pull` indicando explícitamente
`models/churn_pipeline.joblib.dvc` y
`data/raw/customer_churn_historical.csv.dvc`, y verifica que:

- El modelo y el dataset existan y no estén vacíos.
- Su huella MD5 coincida con la registrada en su archivo `.dvc`.
- Exista `models/model_meta.json`.

Si algún control falla, se detiene con un mensaje y código de
salida 1. Al terminar correctamente muestra:

```text
Listo: modelo, dataset y model_meta.json disponibles.
```

Los archivos se indican explícitamente porque un `dvc pull`
sin argumentos no los encuentra (ver
[Reproducibilidad](docs/reproducibilidad.md), punto 9.7).

### 5. Ejecutar las pruebas

```bash
python -m pytest -v
```

### 6. Levantar la API

```bash
python -m uvicorn app.main:app
```

Verificar el servicio:

- http://127.0.0.1:8000/health
- http://127.0.0.1:8000/docs

No es necesario reentrenar el modelo para utilizar la API.

## Entrenamiento y experimentación

Los scripts de entrenamiento deben ejecutarse desde la
carpeta raíz del repositorio.

Por ejemplo, para reproducir el entrenamiento del modelo
seleccionado:

```bash
python -m src.training.train_logistic_regression
```

Importante: este comando sobrescribe el archivo local del
modelo servido.

Consultar el procedimiento de recuperación del modelo registrado
antes de realizar nuevos entrenamientos.

Más información:

[Entrenamiento y registro de modelos](docs/entrenamiento_modelos.md).

## API de inferencia

La API está desarrollada con FastAPI y utiliza Pydantic para
validar los contratos de entrada y salida.

### Endpoints

| Método | Endpoint | Descripción |
|---|---|---|
| GET | `/health` | Disponibilidad del modelo y su versión. |
| POST | `/predict` | Predicción de abandono de un cliente. |
| GET | `/docs` | Documentación interactiva Swagger. |

El contrato de entrada contiene 19 variables, de las cuales
18 son obligatorias y TotalCharges es opcional.

Las solicitudes con datos inválidos o campos desconocidos
son rechazadas antes de ejecutar la inferencia.

La respuesta de una predicción incluye:

- `prediction`: CHURN o NO_CHURN.
- `probability`: probabilidad estimada de abandono.
- `risk_level`: LOW, MEDIUM o HIGH.
- `model_version`: versión del modelo utilizado.
- `request_id`: identificador único de la solicitud.

### Códigos HTTP

| Código | Descripción |
|---|---|
| 200 | Solicitud procesada correctamente. |
| 422 | Datos de entrada inválidos. |
| 500 | Error interno del servicio. |
| 503 | Modelo no disponible. |

Los contratos completos y los ejemplos de solicitudes
se encuentran en:

[API, testing y observabilidad](docs/api_testing_observabilidad.md).

## Pruebas automatizadas

El proyecto utiliza pytest para verificar:

- Estructura y calidad del dataset.
- Preprocessing.
- Integración de los entrenamientos con MLflow.
- Carga del modelo e inferencia.
- Contratos de entrada y salida.
- Endpoints y errores HTTP.
- Trazabilidad y observabilidad.

Resultado de las pruebas automatizadas sobre la rama main,
verificado el 08/12/2026, en el commit `f735a26`:

```text
99 passed, 4 warnings in 23.84s
```

Consultar [Pruebas automatizadas](docs/testing.md).

## Docker y Docker Compose

La imagen Docker incluye el código, las dependencias y
el modelo exportado.

La API no requiere conexión a DagsHub durante la inferencia.

Para construir y ejecutar el servicio localmente, primero
se recupera el modelo y luego se construye la imagen:

```bash
python -m scripts.preparar_modelo
docker compose up -d --build
```

El `Dockerfile` verifica que `models/churn_pipeline.joblib`
exista y no esté vacío: si falta, la construcción se detiene
con el mensaje `Falta el modelo: ejecutar python -m scripts.preparar_modelo`.

Verificar el estado del servicio:

```bash
docker compose ps
docker compose logs
```

Acceder a:

- http://localhost:8000/health
- http://localhost:8000/docs

Para detener el servicio:

```bash
docker compose down
```

Consultar el [Runbook](docs/runbook.md) para conocer
los procedimientos operativos y de diagnóstico.

## CI/CD, GHCR y despliegue

### Integración continua (CI)

El workflow `.github/workflows/ci.yml` se ejecuta en cada push
y en cada Pull Request hacia `main`. Sus pasos son:

1. Descargar el repositorio.
2. Configurar Python 3.11.
3. Instalar las dependencias de `requirements.txt`.
4. Configurar las credenciales de DVC desde los secrets
   `DAGSHUB_USER` y `DAGSHUB_TOKEN`.
5. Recuperar el modelo y el dataset con `python -m scripts.preparar_modelo`.
6. Ejecutar las pruebas con `python -m pytest test -q`.
7. Construir la imagen Docker.

Si un paso falla, los siguientes no se ejecutan: sin pruebas
aprobadas no se construye la imagen. Esto se verificó con una
prueba que falla a propósito en la rama `feature/ci-fallo-controlado`:
el paso de pruebas terminó con `1 failed` y la imagen no se
construyó. Luego se revirtió el cambio y el workflow volvió a
terminar correctamente.

Los secrets se cargan en GitHub, en Settings, Secrets and
variables, Actions. Sus valores no se incluyen en el código.

### Publicación en GHCR y despliegue

Al crear un tag de versión (`v*`), el mismo workflow publica la
imagen en GitHub Container Registry, solo si las pruebas y el
build finalizaron correctamente:

`ghcr.io/maurichocho/customer-churn-api:<versión>`

Cada publicación genera un tag de versión (por ejemplo,
`v1.0.0`) y un tag de commit (`sha-<commit>`). La imagen
incluye el commit de origen en sus etiquetas y el modelo
exportado del Model Registry.

El servicio se despliega en un host Linux con la carpeta
`deploy/`, que utiliza la imagen publicada sin construirla:

```bash
cp .env.example .env      # IMAGE_TAG define la versión
docker compose pull
docker compose up -d
```

El despliegue, la verificación con `request_id` en los logs y la
actualización entre versiones se documentan en
[Publicación en GHCR y despliegue](docs/despliegue.md).
La operación diaria se describe en el [Runbook](docs/runbook.md).

## Trazabilidad end-to-end

Dada una predicción, esta cadena permite saber qué la generó, de
dónde salió el modelo y cómo llegó al servidor.

| Eslabón | Valor | Dónde verificarlo |
|---|---|---|
| Dataset histórico | MD5 `026e0519053e9c810c8da233c7ad5449` (982176 bytes) | `data/raw/customer_churn_historical.csv.dvc` + DagsHub |
| Commit de entrenamiento | `ee6fd3bb68` | `git cat-file -t ee6fd3bb68` |
| Run de MLflow | `a1033ab77d204947a0cd51e8eaafc3ae` | DagsHub, Experiments |
| Modelo registrado | `churn_logistic_regression`, versión 1 | DagsHub, Models |
| Artefacto del modelo | `churn_pipeline.joblib`, MD5 `2657e6f63a25ceda66e407c2755abf79` (8570 bytes) | `models/churn_pipeline.joblib.dvc` |
| Metadatos del modelo | `models/model_meta.json` | repositorio |
| Commit de la aplicación | commit al que apunta el tag `v1.0.0` | `git rev-list -n 1 v1.0.0` |
| Imagen | `ghcr.io/maurichocho/customer-churn-api:v1.0.0` y `sha-<7 primeros caracteres del commit>` | GitHub Packages |
| Contenedor desplegado | etiqueta `org.opencontainers.image.revision` | `docker image inspect` en el host |
| Predicción | `request_id` de la respuesta y del log | `docker compose logs` |

Limitación: los hashes DVC y el commit de entrenamiento identifican
los artefactos, pero no prueban por sí solos que no hubo cambios
locales antes de entrenar.

## Operación rápida (runbook)

Desde la carpeta `deploy/` del host Linux:

| Operación | Comando |
|---|---|
| Levantar | `docker compose up -d` |
| Estado | `docker compose ps` |
| Logs | `docker compose logs` |
| Detener | `docker compose down` |
| Actualizar | `docker compose pull && docker compose up -d` |

Para actualizar, cambiar `IMAGE_TAG` en el archivo `.env`. El
procedimiento completo y el diagnóstico están en `docs/runbook.md`.

## Observabilidad

La API incorpora mecanismos de trazabilidad y monitoreo
operativo mediante logging de Python.

Cada solicitud recibe un UUID v4, disponible en el encabezado
HTTP `X-Request-ID` y, para predicciones exitosas, en el
campo `request_id` de la respuesta.

Los registros incluyen:

- Identificador de la solicitud.
- Método HTTP y ruta.
- Código de respuesta.
- Tiempo de procesamiento en milisegundos.
- Versión del modelo.
- Nivel de logging: INFO, WARNING o ERROR.

El endpoint `/health` permite verificar la disponibilidad
del modelo.

Los logs permiten investigar errores, correlacionar solicitudes
y detectar posibles incrementos de latencia.

Más información:

- [API, testing y observabilidad](docs/api_testing_observabilidad.md).
- [Runbook](docs/runbook.md).

## Model Monitoring y Data Drift

El proyecto incorpora un análisis de Data Drift para comparar los datos de referencia del entrenamiento con un lote de producción simulada.

El análisis detectó drift en 11 de las 19 variables evaluadas (58 %). Los cambios más importantes se observaron en `tenure` y `MonthlyCharges`, además de variaciones en algunos perfiles de clientes asociados a una mayor tasa de churn.

El monitoreo también permite identificar un incremento de clientes clasificados como de alto riesgo (HIGH).

La detección de drift no implica necesariamente una pérdida de rendimiento del modelo. Como el lote de producción no contiene etiquetas reales de churn, no es posible medir su precisión actual ni confirmar si las predicciones son correctas.

**Acción recomendada:** conseguir etiquetas reales, monitorear los siguientes lotes y evaluar el rendimiento antes de decidir un reentrenamiento.

Más información: [Monitoreo del modelo y análisis de Data Drift](docs/monitoreo.md).

## Documentación técnica

| Documento | Contenido |
|---|---|
| [Reproducibilidad](docs/reproducibilidad.md) | Instalación, DVC, recuperación del modelo e inferencia. |
| [Entrenamiento y registro de modelos](docs/entrenamiento_modelos.md) | Entrenamiento, MLflow, Model Registry y trazabilidad. |
| [Pruebas automatizadas](docs/testing.md) | Cobertura, ejecución y resultados de testing. |
| [API, testing y observabilidad](docs/api_testing_observabilidad.md) | Contratos, endpoints, Request ID, logs, latencia y evidencias. |
| [Runbook](docs/runbook.md) | Operación del servicio y diagnóstico de problemas. |
| [Reporte EDA](src/data/reporte_eda.md) | Análisis exploratorio de los datos. |
| [Comparación de modelos](src/evaluation/comparacion_modelos.md) | Resultados y selección del modelo. |
| [Justificación de umbrales](src/evaluation/justificacion_umbrales.md) | Metodología y niveles de riesgo. |
| [Publicación en GHCR y despliegue](docs/despliegue.md) | Publicación de la imagen, trazabilidad, despliegue en Linux y actualización. |

## Stack tecnológico

| Componente | Tecnologías |
|---|---|
| Datos y modelado | Python, pandas, NumPy, scikit-learn, joblib |
| Análisis y visualización | Jupyter, matplotlib, seaborn |
| Control de versiones | Git, GitHub |
| Versionado de datos y modelos | DVC, DagsHub |
| Experimentación y registro | MLflow |
| API | FastAPI, Uvicorn, Pydantic |
| Testing | pytest, httpx |
| Contenedores | Docker, Docker Compose |
| CI/CD y despliegue | GitHub Actions, GitHub Container Registry (GHCR) |

## Limitaciones conocidas

- Las pruebas de integración con MLflow utilizan llamadas simuladas y no verifican la conexión real con DagsHub.
- `dvc status` y `dvc pull` sin indicar archivos no encuentran los archivos versionados, por las reglas con excepción del `.gitignore`. Se indican los archivos `.dvc` explícitamente.
- Las mediciones individuales de latencia no constituyen pruebas de carga.
- La observabilidad implementada no incluye alertas automáticas ni plataformas externas de monitoreo.
- El despliegue se verificó en GitHub Codespaces, un entorno Linux temporal. Un servicio permanente requeriría una máquina virtual o un servidor dedicado; el procedimiento sería el mismo.

## Estado del proyecto

La solución cubre el recorrido completo del laboratorio: datos
versionados con DVC, experimentos y modelo registrado en MLflow,
API de inferencia con FastAPI, pruebas automatizadas, imagen Docker,
CI/CD con GitHub Actions, publicación en GHCR, despliegue en Linux
con Docker Compose y análisis de Data Drift con Evidently.

- Versión final: `v1.0.0`.
- Imagen: `ghcr.io/maurichocho/customer-churn-api:v1.0.0`.
- Modelo en producción: `churn_logistic_regression` versión 1.

Las versiones `v1.0.0-rc.1` y `v1.0.0-rc.2` son candidatas previas
y se conservan como evidencia del proceso de despliegue y
actualización (ver `docs/despliegue.md`).

## Integrantes

- Mauricio Chocholacek
- Paola Pierolivo
- Veronica Gonzalez
- Denise Valdivieso
- Daiana Marilyn Ruiz Díaz
