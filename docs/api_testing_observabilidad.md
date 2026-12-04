
# API, testing y observabilidad

## 1. Objetivo y alcance

La API del proyecto Customer Churn ML permite obtener predicciones de
abandono de clientes mediante un servicio HTTP desarrollado con FastAPI.

Para la entrega final se fortalecieron los mecanismos de validación,
trazabilidad y observabilidad del servicio mediante:

- Validación estricta del contrato de entrada.
- Identificación única de cada solicitud.
- Correlación entre las respuestas HTTP y los logs.
- Registro de solicitudes exitosas y fallidas.
- Medición del tiempo de procesamiento.
- Registro de la versión del modelo.
- Ampliación de las pruebas automatizadas.

La implementación reutiliza el modelo seleccionado y exportado del
Model Registry en las etapas anteriores del proyecto.

No se modificaron el modelo, el preprocessing ni los umbrales de riesgo.

## 2. Componentes de la API

| Archivo | Responsabilidad |
|---|---|
| `app/main.py` | Inicialización de la API, carga del modelo, endpoints, middleware y logging. |
| `app/schemas.py` | Contratos de entrada y salida definidos con Pydantic. |
| `src/inference/predict.py` | Carga del pipeline y ejecución de las predicciones. |
| `models/model_meta.json` | Identificación y origen del modelo servido. |
| `test/` | Pruebas automatizadas del proyecto. |

El pipeline se carga una sola vez durante el inicio de la aplicación.
Las solicitudes posteriores reutilizan el modelo cargado, sin volver
a entrenarlo ni cargarlo para cada predicción.

## 3. Ejecución local de la API

Con las dependencias instaladas y el modelo recuperado mediante DVC,
ejecutar desde la raíz del repositorio:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Endpoints disponibles:

| Endpoint | Método | Finalidad |
|---|---|---|
| `/health` | GET | Verificar la disponibilidad del modelo y su versión. |
| `/predict` | POST | Obtener una predicción de churn. |
| `/docs` | GET | Consultar Swagger y probar los endpoints. |
| `/openapi.json` | GET | Consultar la especificación OpenAPI. |

Swagger está disponible en:

http://127.0.0.1:8000/docs

## 4. Contrato de entrada

El contrato está definido en la clase `PredictionRequest` de
`app/schemas.py`.

La API recibe 19 variables del cliente, de las cuales 18 son
obligatorias y `TotalCharges` es opcional.

### 4.1. Campos y validaciones

| Campo | Tipo | Valores permitidos |
|---|---|---|
| `gender` | Texto | Female, Male |
| `SeniorCitizen` | Entero | 0, 1 |
| `Partner` | Texto | No, Yes |
| `Dependents` | Texto | No, Yes |
| `tenure` | Entero | Mayor o igual a 0 |
| `PhoneService` | Texto | No, Yes |
| `MultipleLines` | Texto | No, No phone service, Yes |
| `InternetService` | Texto | DSL, Fiber optic, No |
| `OnlineSecurity` | Texto | No, No internet service, Yes |
| `OnlineBackup` | Texto | No, No internet service, Yes |
| `DeviceProtection` | Texto | No, No internet service, Yes |
| `TechSupport` | Texto | No, No internet service, Yes |
| `StreamingTV` | Texto | No, No internet service, Yes |
| `StreamingMovies` | Texto | No, No internet service, Yes |
| `Contract` | Texto | Month-to-month, One year, Two year |
| `PaperlessBilling` | Texto | No, Yes |
| `PaymentMethod` | Texto | Bank transfer (automatic), Credit card (automatic), Electronic check, Mailed check |
| `MonthlyCharges` | Decimal | Mayor que 0 |
| `TotalCharges` | Decimal opcional | Mayor o igual a 0, o null |

Consideraciones:

- `TotalCharges` puede omitirse o recibirse como `null`.
  El pipeline completa los valores faltantes mediante imputación
  con la mediana.
- `tenure` no tiene un límite máximo establecido.
- Pydantic admite determinadas conversiones de tipos en los campos
  numéricos, según las validaciones definidas.
- `SeniorCitizen` debe recibirse como un entero.
- Cuando se detectan varios datos incorrectos, se informan los
  errores de validación encontrados en la misma respuesta.
- Los datos inválidos generan una respuesta HTTP 422 antes de
  ejecutar la inferencia.

### 4.2. Rechazo de campos desconocidos

En la implementación anterior, Pydantic ignoraba los campos que
no pertenecían al contrato de entrada.

Para evitar aceptar silenciosamente solicitudes fuera del contrato,
se incorporó la siguiente configuración en `PredictionRequest`:

```python
model_config = ConfigDict(extra="forbid")
```

Si una solicitud incluye un campo adicional como `customerID`,
la API devuelve HTTP 422 con el tipo de error `extra_forbidden`.

Esta restricción se aplica al contrato HTTP de entrada.

La función interna `predecir()` conserva su comportamiento original:
selecciona las variables necesarias para el pipeline e ignora las
columnas adicionales.

## 5. Endpoint GET /health

Permite comprobar si la aplicación dispone del modelo necesario
para realizar predicciones.

Cuando el modelo está cargado, devuelve HTTP 200:

```json
{
    "status": "ok",
    "model_loaded": true,
    "model_version": "1"
}
```

Si el modelo no pudo cargarse, devuelve HTTP 503:

```json
{
    "status": "error",
    "model_loaded": false,
    "model_version": null
}
```

Este endpoint permite distinguir entre un servicio disponible y
una aplicación que responde, pero que no está lista para predecir.

## 6. Endpoint POST /predict

Recibe los datos de un cliente, valida el contrato de entrada
y ejecuta la predicción mediante el pipeline cargado.

### 6.1. Ejemplo de solicitud

```json
{
    "gender": "Male",
    "SeniorCitizen": 0,
    "Partner": "No",
    "Dependents": "No",
    "tenure": 32,
    "PhoneService": "Yes",
    "MultipleLines": "No",
    "InternetService": "Fiber optic",
    "OnlineSecurity": "No",
    "OnlineBackup": "Yes",
    "DeviceProtection": "No",
    "TechSupport": "No",
    "StreamingTV": "Yes",
    "StreamingMovies": "Yes",
    "Contract": "Month-to-month",
    "PaperlessBilling": "Yes",
    "PaymentMethod": "Mailed check",
    "MonthlyCharges": 101.35,
    "TotalCharges": 2865.88
}
```

La solicitud puede ejecutarse desde Swagger mediante
`POST /predict`, utilizando las opciones Try it out y Execute.

### 6.2. Contrato de salida

La respuesta está definida en `PredictionResponse`, en
`app/schemas.py`.

| Campo | Tipo | Descripción |
|---|---|---|
| `prediction` | Texto | Predicción: CHURN o NO_CHURN. |
| `probability` | Decimal | Probabilidad estimada de abandono, entre 0 y 1. |
| `risk_level` | Texto | Nivel de riesgo: LOW, MEDIUM o HIGH. |
| `model_version` | Texto | Versión del modelo utilizado. |
| `request_id` | Texto (UUID) | Identificador único de la solicitud. |

Ejemplo de una respuesta obtenida durante la verificación manual:

```json
{
    "prediction": "CHURN",
    "probability": 0.9032181482414381,
    "risk_level": "HIGH",
    "model_version": "1",
    "request_id": "97ab651b-0e46-4189-bfc0-d54ab9f1e540"
}
```

El identificador cambia en cada nueva solicitud.

### 6.3. Umbrales de riesgo

| Nivel | Probabilidad de abandono |
|---|---|
| LOW | Menor a 0.20 |
| MEDIUM | Desde 0.20 hasta menos de 0.50 |
| HIGH | Mayor o igual a 0.50 |

La clasificación `CHURN` utiliza un umbral de 0.50.

Un cliente puede tener una predicción `NO_CHURN` y, al mismo
tiempo, presentar un nivel de riesgo `MEDIUM`.

La justificación de los umbrales se encuentra en
[Justificación de umbrales](../src/evaluation/justificacion_umbrales.md).

### 6.4. Códigos HTTP

| Código | Situación |
|---|---|
| 200 | Predicción realizada correctamente. |
| 422 | Datos que no cumplen el contrato de entrada. |
| 500 | Error interno del servicio. |
| 503 | Modelo no disponible. |

Los errores internos devuelven mensajes controlados al consumidor
de la API, sin exponer directamente el detalle de la excepción.

## 7. Trazabilidad mediante Request ID

En la implementación anterior, el identificador se generaba dentro
del endpoint de predicción.

Esto impedía identificar las solicitudes rechazadas por Pydantic
antes de ingresar a dicho endpoint.

Para resolver esta limitación se incorporó un middleware HTTP
que genera un UUID v4 al comienzo de cada solicitud.

El identificador se almacena en:

```python
request.state.request_id
```

El middleware incorpora el identificador en el encabezado HTTP:

```text
X-Request-ID
```

En las predicciones exitosas también se incluye en el cuerpo
de la respuesta mediante el campo `request_id`.

Ambos valores corresponden al mismo identificador.

### 7.1. Flujo de una solicitud

```text
Solicitud HTTP
    |
    v
Middleware: genera request_id e inicia medicion de tiempo
    |
    v
Validacion Pydantic
    |
    +-- Datos invalidos --> HTTP 422
    |
    +-- Datos validos --> Inferencia --> Respuesta HTTP
    |
    v
Registro del resultado y la latencia
    |
    v
Respuesta con encabezado X-Request-ID
```

Los errores no manejados cuentan con un manejador general de
excepciones que conserva el identificador y devuelve HTTP 500
con una respuesta JSON genérica.

### 7.2. Correlación

El Request ID permite relacionar una respuesta HTTP con su registro
de aplicación sin depender de la hora exacta de ejecución.

Esto facilita la investigación de errores y el seguimiento de
solicitudes individuales.

## 8. Logging y observabilidad

La aplicación utiliza el módulo estándar `logging` de Python.

Se conservan los registros de inicio, carga del modelo y
detención de la aplicación.

Se incorporó la función `registrar_solicitud()` para centralizar
la generación de registros asociados a las solicitudes HTTP.

### 8.1. Información registrada

| Campo | Descripción |
|---|---|
| Fecha y hora | Momento en que se genera el registro. |
| Nivel | Severidad del evento. |
| `request_id` | Identificador único de la solicitud. |
| `method` | Método HTTP. |
| `path` | Ruta solicitada. |
| `status_code` | Código de respuesta HTTP. |
| `duration_ms` | Tiempo de procesamiento en milisegundos. |
| `model_version` | Versión del modelo informada por la aplicación. |

Los registros utilizan un formato de campos clave-valor que
facilita su lectura y búsqueda.

No se incorporaron dependencias externas para implementar
el logging.

### 8.2. Niveles de logging

| Código HTTP | Nivel |
|---|---|
| Menor a 400 | INFO |
| 400 a 499 | WARNING |
| 500 o superior | ERROR |

Los errores específicos de inferencia también se registran
utilizando el Request ID de la solicitud correspondiente.

El detalle completo de la excepción de inferencia no se incorpora
a ese registro para reducir el riesgo de exponer datos sensibles.

El nivel de logging puede configurarse mediante la variable de
entorno `LOG_LEVEL`. El valor predeterminado es `INFO`.

### 8.3. Medición de latencia

Se utiliza `perf_counter()` para medir el tiempo transcurrido
desde el comienzo del middleware hasta la obtención de la
respuesta o el manejo de una excepción.

```python
duracion_ms = (perf_counter() - request.state.inicio) * 1000
```

La duración se expresa en milisegundos.

Esta medición corresponde al procesamiento dentro de la aplicación.
No representa el tiempo total de comunicación entre el cliente
y el servidor.

### 8.4. Protección de datos

Los nuevos registros de aplicación no incorporan deliberadamente:

- El cuerpo completo de las solicitudes.
- Los valores de las variables del cliente.
- Los parámetros de consulta de la URL.
- Tokens ni contraseñas.

Las pruebas automatizadas verifican la ausencia de determinados
datos de entrada en los registros de `churn-api`.

Esta comprobación no constituye una auditoría integral de seguridad
ni garantiza la ausencia de información sensible en los registros
de todos los componentes del sistema.

Por ejemplo, los registros propios de Uvicorn pueden incluir
parámetros de consulta y detalles de excepciones no manejadas.
Estos aspectos deberán considerarse en una implementación productiva.

## 9. Testing

Las pruebas automatizadas se implementaron con pytest y TestClient.

### 9.1. Archivos relacionados con la API

| Archivo | Responsabilidad |
|---|---|
| `test_carga_modelo.py` | Carga del pipeline. |
| `test_inferencia.py` | Predicción, estructura de salida y umbrales. |
| `test_contrato_entrada.py` | Validaciones de entrada con Pydantic. |
| `test_contrato_salida.py` | Validaciones de la respuesta. |
| `test_contrato_http.py` | Consistencia entre endpoints, Request ID y OpenAPI. |
| `test_health.py` | Disponibilidad del modelo. |
| `test_predict.py` | Predicciones y respuestas de error. |
| `test_predict_validaciones.py` | Rechazo de solicitudes inválidas. |
| `test_observabilidad.py` | Logs, correlación, latencia y protección de datos. |

### 9.2. Pruebas de observabilidad

Se incorporaron siete pruebas específicas:

| Prueba | Comportamiento verificado |
|---|---|
| `test_log_prediccion_exitosa` | HTTP 200 y registro INFO. |
| `test_log_datos_invalidos` | HTTP 422 y registro WARNING. |
| `test_log_modelo_no_disponible` | HTTP 503 y registro ERROR. |
| `test_log_error_interno` | HTTP 500 y correlación del error. |
| `test_log_error_no_manejado` | Registro de excepciones no manejadas. |
| `test_log_health` | Registro de consultas de estado. |
| `test_logs_no_registran_datos_del_cliente` | Ausencia de determinados datos del cliente en los logs. |

Las pruebas utilizan un pipeline falso y `monkeypatch` para simular
el comportamiento del modelo sin depender del archivo real.

Mediante la fixture `caplog` se capturan los registros generados
durante cada prueba.

Se verifica:

- Formato UUID v4 del identificador.
- Coincidencia entre el encabezado HTTP y el log.
- Existencia de un único registro de resultado por solicitud.
- Nivel de logging correspondiente.
- Método HTTP y ruta.
- Código de respuesta.
- Versión del modelo.
- Latencia numérica y no negativa.

### 9.3. Ejecución de las pruebas específicas

Desde la raíz del repositorio:

```bash
python -m pytest -v test/test_observabilidad.py
```

Resultado obtenido el 03/12/2026:

```text
7 passed, 1 warning in 4.57s
```

Estas pruebas no requieren descargar el modelo ni el dataset real.

### 9.4. Ejecución de la suite completa

```bash
python -m pytest -v
```

Para ejecutar todas las pruebas es necesario disponer del dataset
histórico y del modelo versionado mediante DVC.

Evolución de las pruebas durante la implementación:

| Etapa | Pruebas aprobadas |
|---|---:|
| Estado inicial | 91 |
| Validación estricta de entrada | 92 |
| Implementación de Request ID | 92 |
| Logs y observabilidad | 99 |

Resultado obtenido el 03/12/2026:

```text
99 passed, 4 warnings in 21.76s
```

No se detectaron fallos en las funcionalidades cubiertas por la
suite ni se incorporaron nuevas advertencias.

Las advertencias existentes corresponden a:

- Deprecación relacionada con Starlette y httpx.
- Dos advertencias de Matplotlib por gráficos no interactivos.
- Precisión indefinida en el modelo baseline.

Los resultados corresponden a la rama de implementación
`fix/contrato-entrada-api`, ejecutada localmente con Python 3.13.2.

## 10. Verificaciones manuales

La API fue ejecutada mediante Uvicorn en Windows, utilizando
el modelo real `churn_logistic_regression`, versión 1.

Se realizaron solicitudes desde Swagger y se comprobaron los
registros generados en la terminal.

| Solicitud | HTTP | Nivel | Latencia |
|---|---:|---|---:|
| GET /health | 200 | INFO | 4.09 ms |
| POST /predict válido | 200 | INFO | 234.07 ms |
| POST /predict inválido | 422 | WARNING | 1.61 ms |

En los tres escenarios se verificó la coincidencia del Request ID
entre los encabezados HTTP y los registros de aplicación.

En la predicción exitosa también se verificó su coincidencia
con el identificador del cuerpo de la respuesta.

Los escenarios HTTP 500 y 503 fueron comprobados mediante
pruebas automatizadas.

Las latencias corresponden a solicitudes individuales.
No constituyen una prueba de carga ni un benchmark.

### 10.1. Evidencias

Las siguientes capturas corresponden a las verificaciones realizadas
el 03/12/2026 en un entorno local Windows, utilizando Uvicorn,
Swagger y la versión 1 del modelo registrado.

#### Suite completa de pruebas e inicio de la API

Se verificó la ejecución de las 99 pruebas automatizadas sin fallos
y la carga correcta del modelo al iniciar Uvicorn.

![Suite completa de pruebas e inicio de Uvicorn](evidencias/observabilidad/07_observabilidad_suite_completa.png)

#### Disponibilidad del servicio: GET /health

El endpoint devuelve HTTP 200, confirma que el modelo está cargado
e informa su versión. El encabezado `X-Request-ID` permite identificar
la solicitud.

![Respuesta de GET /health](evidencias/observabilidad/08_observabilidad_health_swagger.png)

#### Predicción exitosa: POST /predict

La solicitud válida devuelve HTTP 200. El identificador del cuerpo
de la respuesta coincide con el encabezado `X-Request-ID`.

![Predicción exitosa HTTP 200](evidencias/observabilidad/10_observabilidad_predict_http_200.png)

#### Solicitud inválida: POST /predict

La incorporación del campo adicional `customerID` produce una
respuesta HTTP 422 con el error `extra_forbidden`.

La solicitud rechazada conserva su identificador en el encabezado
`X-Request-ID`.

![Rechazo de campos desconocidos HTTP 422](evidencias/observabilidad/12_observabilidad_predict_http_422.png)

#### Logs, trazabilidad y latencia

Los registros de aplicación permiten correlacionar las tres
solicitudes anteriores mediante sus identificadores.

Se observan los códigos HTTP, los niveles de logging, los tiempos
de procesamiento y la versión del modelo.

![Registros de observabilidad de la API](evidencias/observabilidad/13_observabilidad_predict_http_422_log.png)

## 11. Monitoreo operativo

La información registrada permite investigar el estado y
el comportamiento de la aplicación.

### 11.1. Disponibilidad del servicio

Consultar el endpoint `/health`.

- HTTP 200: la aplicación informa que el modelo está cargado.
- HTTP 503: la aplicación responde, pero el modelo no está disponible.
- Sin respuesta: investigar una posible caída del servicio
  o un problema de conectividad.

### 11.2. Incremento de errores HTTP

Analizar los códigos HTTP registrados.

Un incremento de respuestas 422 puede indicar que un sistema
consumidor está enviando datos incompatibles con el contrato.

Un incremento de respuestas 500 puede indicar problemas internos
de procesamiento o inferencia.

Las respuestas 503 pueden indicar indisponibilidad del modelo.

El Request ID permite localizar el registro correspondiente
a una solicitud específica.

### 11.3. Incremento de latencia

Analizar la evolución de `duration_ms` para un mismo endpoint
y bajo condiciones de ejecución comparables.

Un aumento sostenido puede indicar problemas de recursos,
carga de trabajo o degradación del servicio.

No se establecieron umbrales de alerta, ya que las mediciones
realizadas no constituyen una línea base de rendimiento.

### 11.4. Versión del modelo

El campo `model_version` permite investigar si los errores
o cambios de latencia están asociados a una determinada
versión del modelo.

La relación entre el modelo servido y el Run de origen se
encuentra en `models/model_meta.json`.

### 11.5. Consulta de logs

Durante la ejecución local con Uvicorn, los registros se
visualizan directamente en la terminal.

Para un despliegue mediante Docker Compose, los comandos
operativos correspondientes son:

```bash
docker compose ps
docker compose logs api
docker compose logs -f api
```

El primer comando permite consultar el estado del servicio.

El segundo muestra los registros del servicio `api`.

El tercero permite seguir los nuevos registros en tiempo real.

Estas instrucciones forman parte del aporte de observabilidad
al runbook del proyecto. La implementación final en Docker
y Linux debe verificarse durante la integración grupal.

## 12. Trazabilidad del desarrollo

Los cambios funcionales se realizaron en la rama
`fix/contrato-entrada-api`.

| Commit | Descripción |
|---|---|
| [4041b77](https://github.com/MauriChocho/customer-churn-ml/commit/4041b77) | fix: rechaza campos desconocidos en el contrato de entrada |
| [64bceee](https://github.com/MauriChocho/customer-churn-ml/commit/64bceee) | feat: incorpora request_id al inicio de las solicitudes |
| [4523430](https://github.com/MauriChocho/customer-churn-ml/commit/4523430) | feat: registra solicitudes errores y latencia |

Cada commit incluye los cambios funcionales y las pruebas
relacionadas con su objetivo.

### 12.1. Evidencia del historial de commits

Se verificó la publicación de los tres commits funcionales y la
sincronización de la rama de trabajo con el repositorio remoto.

Al finalizar la implementación y antes de incorporar la
documentación, el directorio de trabajo no presentaba cambios
pendientes.

![Historial de commits funcionales](evidencias/observabilidad/14_historial_final_commits.png)

## 13. Alcance y limitaciones

- Se conserva el modelo registrado en la versión 1.
- No se modificaron los datos, el entrenamiento ni el preprocessing.
- No se modificaron los umbrales de clasificación y riesgo.
- No se incorporaron plataformas externas de observabilidad.
- No se implementaron alertas automáticas.
- No se realizaron pruebas de carga ni de concurrencia.
- La protección de datos en logs fue verificada en escenarios
  concretos, sin realizar una auditoría integral de seguridad.
- Las verificaciones manuales corresponden a una ejecución
  local en Windows.
- La recuperación desde cero mediante DVC y las verificaciones
  finales de CI/CD y deployment deben validarse durante
  la integración del proyecto.

La observabilidad operativa de la API no debe confundirse con
el monitoreo del comportamiento predictivo del modelo.

El análisis de Data Drift corresponde al componente de
Model Monitoring del proyecto.

## 14. Conclusión

La implementación incorpora mecanismos de validación,
trazabilidad y observabilidad que permiten comprender el
estado y comportamiento de la API.

El Request ID relaciona las respuestas HTTP con los registros
de aplicación, incluyendo las solicitudes rechazadas.

Los logs permiten identificar resultados, errores, tiempos
de procesamiento y versiones del modelo.

La implementación fue validada mediante siete nuevas pruebas
de observabilidad, la ejecución de la suite completa con
99 pruebas aprobadas y verificaciones manuales con el modelo real.