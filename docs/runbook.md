
# Runbook: operación y diagnóstico del servicio

## 1. Objetivo

Este documento describe los procedimientos operativos necesarios
para ejecutar, verificar, detener y diagnosticar el servicio
Customer Churn ML.

La aplicación expone un modelo de predicción de abandono mediante
una API desarrollada con FastAPI.

## 2. Requisitos

Para la ejecución local mediante Docker:

- Docker instalado y en funcionamiento.
- Docker Compose disponible.
- Puerto 8000 libre.
- Modelo recuperado mediante DVC antes de construir la imagen local.

En Windows, el entorno utilizado durante la segunda entrega
fue Docker Desktop con WSL 2 y virtualización habilitada.

Consultar [Reproducibilidad](reproducibilidad.md) para conocer
los procedimientos de instalación y recuperación del modelo.

## 3. Componentes del contenedor

| Archivo | Función |
|---|---|
| `Dockerfile` | Construye la imagen utilizando python:3.13-slim, las dependencias, el código y el modelo. |
| `requirements-docker.txt` | Dependencias necesarias para ejecutar la API. |
| `.dockerignore` | Excluye archivos innecesarios del contexto de construcción. |
| `compose.yaml` | Define el servicio api, su puerto y el healthcheck. |

La imagen incluye el código de la aplicación, el pipeline exportado
del Model Registry y sus metadatos.

El contenedor no necesita conectarse a DagsHub para realizar
predicciones.

## 4. Construcción y ejecución local

### 4.1. Recuperar el modelo

Desde la raíz del repositorio:

```bash
python -m dvc pull models/churn_pipeline.joblib.dvc
```

Verificar la existencia y la huella del modelo.

En Windows PowerShell:

```powershell
Test-Path models/churn_pipeline.joblib
Get-FileHash models/churn_pipeline.joblib -Algorithm MD5
```

La huella esperada para la versión 1 es:

```text
2657E6F63A25CEDA66E407C2755ABF79
```

### 4.2. Construir y levantar el servicio

En primer plano:

```bash
docker compose up --build
```

Para construir y ejecutar en segundo plano:

```bash
docker compose up -d --build
```

Durante el inicio se esperan mensajes asociados a la carga
del modelo y al inicio de Uvicorn.

Ejemplo documentado durante la segunda entrega:

```text
Modelo cargado correctamente. Version: 1
Uvicorn running on http://0.0.0.0:8000
```

### 4.3. Levantar un servicio previamente configurado

```bash
docker compose up -d
```

Este comando ejecuta los servicios en segundo plano según
la configuración de Docker Compose.

## 5. Verificar el estado del servicio

### 5.1. Estado de los contenedores

```bash
docker compose ps
```

Cuando el servicio y el modelo están disponibles, se espera
que el contenedor figure como healthy después de las
comprobaciones de salud configuradas.

### 5.2. Consultar el endpoint de salud

Desde el navegador:

http://localhost:8000/health

También puede consultarse desde la terminal:

```bash
curl -i http://localhost:8000/health
```

En Windows PowerShell puede utilizarse:

```powershell
Invoke-WebRequest -Uri "http://localhost:8000/health"
```

Respuesta esperada con el modelo disponible:

```json
{
    "status": "ok",
    "model_loaded": true,
    "model_version": "1"
}
```

Interpretación:

| Resultado | Significado |
|---|---|
| HTTP 200 | La aplicación responde y el modelo está cargado. |
| HTTP 503 | La aplicación responde, pero el modelo no está disponible. |
| Sin respuesta | Posible caída del servicio o problema de conectividad. |

### 5.3. Verificar una predicción

Acceder a Swagger:

http://localhost:8000/docs

1. Desplegar POST /predict.
2. Seleccionar Try it out.
3. Introducir una solicitud válida.
4. Seleccionar Execute.
5. Verificar que la respuesta sea HTTP 200.
6. Comprobar la versión del modelo y el Request ID.

El ejemplo completo de solicitud se encuentra en:

[API, testing y observabilidad](api_testing_observabilidad.md#61-ejemplo-de-solicitud).

## 6. Consultar los registros

Mostrar los logs de todos los servicios:

```bash
docker compose logs
```

Mostrar los registros del servicio api:

```bash
docker compose logs api
```

Consultar los últimos registros:

```bash
docker compose logs --tail 100 api
```

Seguir los registros en tiempo real:

```bash
docker compose logs -f api
```

Presionar Ctrl + C para finalizar el seguimiento de logs.

Esto no detiene el contenedor que está ejecutándose en
segundo plano.

## 7. Observabilidad

La aplicación registra eventos de inicio, carga del modelo,
solicitudes HTTP, errores y tiempos de procesamiento.

Cada solicitud recibe un identificador único UUID v4.

El identificador se encuentra en el encabezado HTTP:

`X-Request-ID`

En las predicciones exitosas también está disponible en el
campo `request_id` del cuerpo de la respuesta.

Los registros de aplicación incluyen:

| Campo | Significado |
|---|---|
| `request_id` | Identificador de la solicitud. |
| `method` | Método HTTP. |
| `path` | Ruta solicitada. |
| `status_code` | Código de respuesta. |
| `duration_ms` | Tiempo de procesamiento en milisegundos. |
| `model_version` | Versión del modelo informada por la aplicación. |

Los niveles de logging permiten distinguir:

- INFO: operaciones procesadas sin errores HTTP.
- WARNING: respuestas HTTP 4xx.
- ERROR: respuestas HTTP 5xx.

### 7.1. Localizar una solicitud

Obtener el valor de X-Request-ID desde la respuesta HTTP.

En Linux:

```bash
docker compose logs api | grep "<request_id>"
```

En Windows PowerShell:

```powershell
docker compose logs api | Select-String "<request_id>"
```

Reemplazar `<request_id>` por el identificador real.

Esto permite localizar los registros relacionados con una
solicitud específica.

### 7.2. Investigar errores HTTP

| Código | Posible causa | Acción inicial |
|---|---|---|
| 422 | Entrada incompatible con el contrato. | Revisar campos, tipos y valores enviados. |
| 500 | Error interno de procesamiento. | Localizar el Request ID y revisar los logs. |
| 503 | Modelo no disponible. | Consultar /health y revisar la carga del modelo. |

Un incremento sostenido de errores 422 puede indicar problemas
de integración con los sistemas consumidores.

Un incremento de errores 500 puede indicar problemas internos
del servicio.

### 7.3. Investigar aumentos de latencia

Revisar el campo `duration_ms` de los registros.

Comparar solicitudes:

- Del mismo endpoint.
- Con la misma versión del modelo.
- Bajo condiciones de ejecución comparables.

Un aumento sostenido puede indicar problemas de recursos,
sobrecarga o degradación del servicio.

Las mediciones individuales obtenidas durante las pruebas
locales no constituyen una línea base de rendimiento.

No se definieron umbrales de alerta automática.

### 7.4. Interpretar la versión del modelo

El campo `model_version` permite relacionar los resultados
del servicio con la versión informada por la aplicación.

La identificación del modelo registrado y su run de MLflow
se encuentran en:

`models/model_meta.json`

Consultar [Entrenamiento y registro de modelos](entrenamiento_modelos.md#9-trazabilidad-del-modelo-servido).

## 8. Diagnóstico de problemas frecuentes

### 8.1. El servicio no responde

Verificar el estado de Docker y los contenedores:

```bash
docker compose ps
docker compose logs --tail 100 api
```

Comprobar si:

- El contenedor está detenido.
- El servicio terminó con errores.
- El puerto 8000 está ocupado.
- Docker se encuentra en funcionamiento.
- Existe un problema de conectividad.

### 8.2. El contenedor figura como unhealthy

Consultar `/health` y los logs de inicio.

Si el modelo no está disponible:

- Verificar que el pipeline exista.
- Comprobar la huella MD5.
- Revisar los errores de carga.
- Confirmar que el modelo se encontraba disponible antes del build.

Si corresponde a una construcción local y se recuperó el
modelo faltante, reconstruir el servicio:

```bash
docker compose up -d --build
```

### 8.3. La API devuelve HTTP 422

Revisar:

- Campos obligatorios.
- Nombres de las variables.
- Tipos y valores permitidos.
- Campos adicionales no definidos en el contrato.

La API rechaza los campos desconocidos, incluido customerID.

Consultar el detalle del error HTTP y el contrato de entrada
documentado en:

[API, testing y observabilidad](api_testing_observabilidad.md#4-contrato-de-entrada).

### 8.4. La API devuelve HTTP 500

Obtener el X-Request-ID de la respuesta y localizarlo
en los registros.

Revisar la versión del modelo y los errores de procesamiento.

No exponer credenciales, datos personales ni información
sensible durante la investigación.

### 8.5. Problemas al recuperar archivos mediante DVC

Consultar el diagnóstico y las comprobaciones documentadas en:

[Reproducibilidad](reproducibilidad.md#9-diagnóstico-de-reproducibilidad).

Evitar modificar las referencias del modelo o realizar un
nuevo `dvc add` sin confirmar previamente la versión que
debe servir la aplicación.

## 9. Detener el servicio

```bash
docker compose down
```

Este comando detiene y elimina los contenedores y las redes
administradas por el proyecto Compose, según su configuración.

## 10. Despliegue y actualización con la imagen publicada

En el host de despliegue, el servicio se ejecuta a partir de la
imagen publicada en GHCR, con la configuración de la carpeta
`deploy/`. El host no necesita el código fuente ni DVC.

El procedimiento completo y su verificación se documentan en
[Publicación en GHCR y despliegue](despliegue.md).

### 10.1. Primera instalación

Desde la carpeta que contiene `compose.yaml`, `.env.example` y
`ejemplo_cliente.json`:

```bash
cp .env.example .env
docker compose pull
docker compose up -d
```

La versión a desplegar se define en `.env` mediante `IMAGE_TAG`.
Si no está definida, el servicio no inicia.

### 10.2. Actualizar a una nueva versión

1. Indicar la nueva versión en `.env`:

   ```bash
   sed -i 's/^IMAGE_TAG=.*/IMAGE_TAG=<nueva_version>/' .env
   ```

2. Descargar la imagen y reemplazar el contenedor:

   ```bash
   docker compose pull
   docker compose up -d
   ```

3. Verificar:

   ```bash
   docker compose ps
   docker inspect churn-api --format '{{ index .Config.Labels "org.opencontainers.image.version" }} {{ index .Config.Labels "org.opencontainers.image.revision" }}'
   curl -s http://localhost:8000/health
   curl -s -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d @ejemplo_cliente.json
   ```

   El contenedor debe figurar como `healthy`, con la versión y el
   commit esperados, y la API debe responder normalmente.

### 10.3. Volver a la versión anterior

Indicar en `.env` el tag de la versión anterior y repetir el paso 2.
Cada versión se conserva en GHCR con su tag.

Este procedimiento se verificó actualizando el servicio de
`v1.0.0-rc.1` a `v1.0.0-rc.2` (ver
[Publicación en GHCR y despliegue](despliegue.md), sección 6).

## 11. Verificaciones realizadas

### 11.1. Segunda entrega

Según el registro de la segunda entrega, se realizó una
verificación desde un clon nuevo, en Windows con Docker
Desktop y WSL 2.

Se documentaron los siguientes resultados:

- Construcción correcta de la imagen.
- GET /health con HTTP 200 y versión 1.
- POST /predict válido con HTTP 200.
- Entrada inválida con HTTP 422.
- Contenedor en estado healthy.

### 11.2. Entrega final: API y observabilidad

El 03/12/2026 se realizaron verificaciones locales utilizando
Uvicorn y Swagger, con el modelo real.

| Solicitud | Código HTTP | Nivel | Latencia |
|---|---:|---|---:|
| GET /health | 200 | INFO | 4.09 ms |
| POST /predict válido | 200 | INFO | 234.07 ms |
| POST /predict inválido | 422 | WARNING | 1.61 ms |

Se verificó la correlación mediante Request ID.

Los escenarios HTTP 500 y 503 fueron verificados mediante
pruebas automatizadas.

![Registros de solicitudes](evidencias/observabilidad/13_observabilidad_predict_http_422_log.png)

La suite completa de la rama de API y observabilidad finalizó
con 99 pruebas aprobadas y 4 advertencias.

Las verificaciones de esta etapa no sustituyen las pruebas
definitivas de la imagen Docker, CI/CD y despliegue integrado.

### 11.3. Entrega final: despliegue en host Linux

El 06/12/2026 se desplegó el servicio en un host Linux
(GitHub Codespaces, Ubuntu 24.04) a partir de la imagen publicada
en GHCR:

- Contenedor en estado `healthy` con la imagen `v1.0.0-rc.1`.
- `GET /health` con versión de modelo 1.
- `POST /predict` válido con HTTP 200 y el mismo `request_id`
  en la respuesta y en los logs.
- Entrada inválida con HTTP 422, registrada en los logs.
- Actualización a `v1.0.0-rc.2` verificada.

El detalle y las evidencias se encuentran en
[Publicación en GHCR y despliegue](despliegue.md).

## 12. Monitoreo del modelo

La observabilidad operativa permite investigar la disponibilidad,
los errores y la latencia del servicio.

El monitoreo del comportamiento predictivo y el análisis de
Data Drift corresponden al componente de Model Monitoring.

La metodología, los resultados del análisis de Data Drift,
sus limitaciones y las acciones recomendadas se documentan en
[Monitoreo del modelo y análisis de Data Drift](monitoreo.md).

## 13. Documentación relacionada

- [README principal](../README.md).
- [Reproducibilidad](reproducibilidad.md).
- [Entrenamiento y registro de modelos](entrenamiento_modelos.md).
- [Pruebas automatizadas](testing.md).
- [API, testing y observabilidad](api_testing_observabilidad.md).
- [Publicación en GHCR y despliegue](despliegue.md).
- [Monitoreo del modelo y análisis de Data Drift](monitoreo.md).