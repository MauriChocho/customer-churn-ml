# Publicación en GHCR y despliegue

## 1. Objetivo

Este documento describe cómo se publica la imagen de la API en
GitHub Container Registry (GHCR) y cómo se despliega el servicio
en un host Linux distinto del entorno de desarrollo.

El flujo completo es:

```text
tag de versión → GitHub Actions (pruebas + build) → GHCR → host Linux → Docker Compose
```

El host de despliegue no necesita el código fuente, DVC ni
credenciales de DagsHub: descarga la imagen publicada, que ya
incluye la API y el modelo.

Los procedimientos de operación diaria (levantar, consultar
estado, logs, detener) se encuentran en el [Runbook](runbook.md).

## 2. Entorno de despliegue

### 2.1. Selección del host

La consigna requiere un host Linux distinto del entorno habitual
de desarrollo, con Docker Engine y Docker Compose, sin necesidad
de Kubernetes ni de una plataforma cloud gestionada.

Se evaluaron las siguientes alternativas:

| Alternativa | Resultado |
|---|---|
| Azure for Students | No disponible: el correo institucional no fue aceptado en la verificación de estudiante. |
| Google Cloud (e2-micro, free tier) | Descartada: requiere registrar un medio de pago para verificar la cuenta. |
| PC con Ubuntu/Linux | Descartada: no se contaba con un equipo disponible para dedicarlo a esta función. |
| GitHub Codespaces | Seleccionada. |

Se eligió GitHub Codespaces por los siguientes motivos:

- Ofrece un host Linux x86_64 con Docker Engine y Docker Compose
  disponibles, sin costo dentro de las horas mensuales incluidas.
- Se creó a partir de una plantilla en blanco, no desde el
  repositorio del proyecto. De esta forma, el host no contiene el
  código fuente ni DVC, y reproduce la situación de un servidor
  que solo ejecuta la imagen publicada.
- Es independiente de las computadoras de desarrollo del equipo.

Limitaciones del entorno elegido:

- Es un entorno temporal: se detiene tras un período de
  inactividad y cuenta con horas de uso limitadas por mes.
- No está pensado para un servicio permanente. En un escenario
  productivo real se utilizaría una máquina virtual o un servidor
  con disponibilidad continua; el procedimiento de despliegue
  descrito en este documento sería el mismo.

### 2.2. Características del host

Verificación realizada el 05/12/2026:

```text
$ cat /etc/os-release | head -4
PRETTY_NAME="Ubuntu 24.04.5 LTS"
NAME="Ubuntu"
VERSION_ID="24.04"
VERSION="24.04.5 LTS (Noble Numbat)"

$ uname -m
x86_64

$ docker --version
Docker version 29.9.2-2, build a82e528901260c8df6073311379eac65f92db204

$ docker compose version
Docker Compose version v5.6.1
```

| Componente | Valor |
|---|---|
| Sistema operativo | Ubuntu 24.04.5 LTS |
| Arquitectura | x86_64 (compatible con la imagen linux/amd64) |
| Docker Engine | 29.9.2 |
| Docker Compose | v5.6.1 |

### 2.3. Funcionamiento de Docker

```text
$ docker run hello-world
Unable to find image 'hello-world:latest' locally
latest: Pulling from library/hello-world
...
Status: Downloaded newer image for hello-world:latest

Hello from Docker!
This message shows that your installation appears to be working correctly.
```

El resultado confirma que el daemon de Docker funciona y que el
host puede descargar imágenes desde un registro externo.

### 2.4. Conectividad y puerto

Se verificó el acceso al registro de imágenes y la publicación
de puertos mediante un contenedor temporal de prueba (nginx),
eliminado al finalizar:

```text
$ curl -sI https://ghcr.io | head -1
HTTP/2 405

$ docker run -d --name prueba-puerto -p 8000:80 nginx
$ curl -sI http://localhost:8000 | head -1
HTTP/1.1 200 OK

$ docker rm -f prueba-puerto
```

| Verificación | Resultado | Interpretación |
|---|---|---|
| Acceso a `ghcr.io` | HTTP 405 | El host alcanza GHCR. El código 405 indica que el servidor respondió, pero no admite ese tipo de consulta sin un recurso; no es un error de conectividad. |
| Puerto 8000 | HTTP 200 | Docker publica correctamente el puerto 8000 del contenedor en el host, el mismo que utilizará la API. |

## 3. Publicación de la imagen en GHCR

La publicación se agregó al workflow de integración continua
existente (`.github/workflows/ci.yml`), como pasos finales del
mismo job. De esta forma, la imagen que se publica es la misma
que ya superó la recuperación del modelo, las pruebas y el build.

### 3.1. Cuándo se publica

La publicación se ejecuta únicamente cuando se crea un tag de
versión con el formato `v*` (por ejemplo, `v1.0.0`). En los push
y Pull Requests habituales, el workflow ejecuta las pruebas y el
build, y omite los pasos de publicación.

| Evento | Pruebas y build | Publicación en GHCR |
|---|---|---|
| Push o Pull Request | Sí | No (paso omitido) |
| Tag de versión `v*` | Sí | Sí, solo si los pasos anteriores finalizan correctamente |

Si una prueba falla, el workflow se detiene y la imagen no se
publica.

### 3.2. Autenticación y permisos

El workflow se autentica en GHCR con el token que GitHub genera
automáticamente en cada ejecución (`GITHUB_TOKEN`). No se crearon
tokens personales ni se almacenan contraseñas en el repositorio.

Los permisos del token se limitan a lo necesario:

```yaml
permissions:
  contents: read     # leer el repositorio
  packages: write    # publicar la imagen en GHCR
```

### 3.3. Nombre y estrategia de tags

| Elemento | Valor |
|---|---|
| Imagen | `ghcr.io/maurichocho/customer-churn-api` |
| Tag de versión | El nombre del tag de Git, por ejemplo `v1.0.0` |
| Tag de commit | `sha-` seguido de los primeros 7 caracteres del commit |

Cada publicación genera ambos tags. El tag de versión se utiliza
para desplegar y actualizar el servicio; el tag de commit
identifica de forma inequívoca el código que originó la imagen.
No se publica únicamente `latest`, para que cada despliegue
apunte a una versión explícita.

### 3.4. Etiquetas de la imagen

Durante el build se agregan etiquetas estándar OCI que quedan
guardadas dentro de la imagen:

| Etiqueta | Contenido |
|---|---|
| `org.opencontainers.image.source` | URL del repositorio en GitHub |
| `org.opencontainers.image.revision` | Commit completo que originó la imagen |
| `org.opencontainers.image.version` | Tag de versión |

La etiqueta `source` vincula además el paquete de GHCR con el
repositorio.


### 3.5. Publicación verificada

La primera publicación se realizó el 05/12/2026 con el tag
`v1.0.0-rc.1`, una versión candidata creada sobre el commit
`b2bd919` de `main`.

El workflow ejecutó la recuperación del modelo, las pruebas y el
build, y luego publicó la imagen en GHCR:

![Workflow del tag v1.0.0-rc.1 con la publicación en GHCR](evidencias/despliegue/25_ghcr_ci_tag_publicacion_ok.png)

La imagen quedó disponible en GitHub Packages con ambos tags,
vinculada al repositorio:

![Paquete customer-churn-api en GHCR con sus tags](evidencias/despliegue/26_ghcr_package_tags.png)

| Verificación | Resultado |
|---|---|
| Tags publicados | `v1.0.0-rc.1` y `sha-b2bd919` |
| Repositorio vinculado | `MauriChocho/customer-churn-ml` |
| Visibilidad | Pública |

El paquete se configuró como público para que el host de
despliegue pueda descargar la imagen sin credenciales. La imagen
no contiene secretos: incluye el código de la aplicación, que ya
es público en el repositorio, y el modelo exportado.


### 3.6. Trazabilidad de la imagen

La trazabilidad se verificó desde el host de despliegue, a partir
de la imagen descargada de GHCR, sin acceso al código fuente.

**Descarga desde otro entorno.** Al ser un paquete público, la
imagen se descarga sin credenciales:

```text
$ docker pull ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1
...
Digest: sha256:3e0195f3eb2230c2270bac547193e8870939da1723ac3d8170f0d60ed2717041
Status: Downloaded newer image for ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1
```

**Commit y versión desde la imagen.** Las etiquetas OCI agregadas
en el build identifican el commit, la versión y el repositorio:

```text
$ docker image inspect ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1 \
    --format '{{ json .Config.Labels }}' | python3 -m json.tool
{
    "org.opencontainers.image.revision": "b2bd9191b7b4c9a7410484f1f00426f508f5a2cb",
    "org.opencontainers.image.source": "https://github.com/MauriChocho/customer-churn-ml",
    "org.opencontainers.image.version": "v1.0.0-rc.1"
}
```

El commit coincide con el del tag `v1.0.0-rc.1` en el repositorio.

**Tag de versión y tag de commit.** Ambos tags apuntan a la misma
imagen, con el mismo digest:

```text
$ docker images --digests ghcr.io/maurichocho/customer-churn-api
TAG           DIGEST                                                                    IMAGE ID
sha-b2bd919   sha256:3e0195f3eb2230c2270bac547193e8870939da1723ac3d8170f0d60ed2717041   3e0195f3eb22
v1.0.0-rc.1   sha256:3e0195f3eb2230c2270bac547193e8870939da1723ac3d8170f0d60ed2717041   3e0195f3eb22
```

**Modelo incluido en la imagen.** La imagen contiene los metadatos
del modelo exportado del Model Registry:

```text
$ docker run --rm ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1 cat models/model_meta.json
{
  "model_name": "churn_logistic_regression",
  "model_version": "1",
  "run_id": "a1033ab77d204947a0cd51e8eaafc3ae"
}
```

**Release.** El tag se publicó como pre-release en GitHub,
indicando la imagen asociada:

![Pre-release v1.0.0-rc.1 en GitHub](evidencias/despliegue/27_release_v1.0.0-rc.1.png)

La cadena completa queda así:

| Elemento | Valor | Cómo se verifica |
|---|---|---|
| Imagen | `ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1` | GitHub Packages |
| Digest | `sha256:3e0195f3…` | `docker images --digests` |
| Commit | `b2bd919` | Etiqueta `org.opencontainers.image.revision` |
| Release | `v1.0.0-rc.1` (pre-release) | GitHub Releases |
| Modelo | `churn_logistic_regression` versión 1 | `models/model_meta.json` dentro de la imagen |
| Run de MLflow | `a1033ab77d204947a0cd51e8eaafc3ae` | DagsHub MLflow (ver [README](../README.md)) |

De esta forma, a partir de la imagen que ejecuta el servidor se
puede identificar el código, la versión publicada y el modelo
utilizado.


## 4. Despliegue en el host

### 4.1. Archivos de despliegue

El despliegue utiliza la carpeta [`deploy/`](../deploy/), separada
del `compose.yaml` de la raíz del proyecto:

| Archivo | Función |
|---|---|
| `deploy/compose.yaml` | Define el servicio a partir de la imagen publicada en GHCR. No incluye `build`: el host nunca construye la imagen. |
| `deploy/.env.example` | Plantilla de configuración: versión de la imagen (`IMAGE_TAG`) y nivel de logs (`LOG_LEVEL`). |
| `deploy/ejemplo_cliente.json` | Solicitud de ejemplo para verificar `POST /predict` desde el host. |

El `compose.yaml` de la raíz sigue utilizándose para el
desarrollo local, porque construye la imagen a partir del código.
El de `deploy/` mantiene la misma configuración de puerto,
healthcheck, logs y reinicio, pero toma la imagen publicada.

La versión a desplegar es obligatoria: si `IMAGE_TAG` no está
definida, Docker Compose no inicia el servicio. De esta forma, cada
despliegue apunta a una versión explícita.

El archivo `.env` con la configuración real no se versiona; está
excluido por `.gitignore`.

### 4.2. Preparación del host

El host no clona el repositorio. Descarga únicamente los archivos
de `deploy/`:

```bash
mkdir -p ~/deploy && cd ~/deploy
BASE=https://raw.githubusercontent.com/MauriChocho/customer-churn-ml/main/deploy
curl -fsSLO $BASE/compose.yaml
curl -fsSLO $BASE/.env.example
curl -fsSLO $BASE/ejemplo_cliente.json
cp .env.example .env
```

### 4.3. Configuración resuelta

`docker compose config` muestra la configuración final con las
variables del `.env` ya aplicadas:

```text
$ docker compose config
name: deploy
services:
  api:
    restart: unless-stopped
    container_name: churn-api
    environment:
      LOG_LEVEL: INFO
    image: ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - import urllib.request; urllib.request.urlopen('http://localhost:8000/health')
      timeout: 5s
      interval: 30s
      retries: 3
      start_period: 15s
    ports:
      - mode: ingress
        target: 8000
        published: "8000"
        protocol: tcp
```

La configuración utiliza la imagen publicada en GHCR con una
versión explícita y no contiene instrucciones de build.

### 4.4. Arranque del servicio

```text
$ docker compose pull
 ✔ Image ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1 Pulled

$ docker compose up -d
 ✔ Network deploy_default Created
 ✔ Container churn-api    Started

$ docker compose ps
NAME        IMAGE                                                STATUS
churn-api   ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1   Up 17 seconds (healthy)
```

A los pocos segundos del arranque, el healthcheck consulta
`/health` y el contenedor pasa a estado `healthy`, lo que indica
que la API inició y cargó el modelo.

![Servicio desplegado en estado healthy](evidencias/despliegue/28_deploy_compose_ps_healthy.png)


## 5. Verificación del servicio desplegado

La verificación se realizó desde el host de despliegue, con el
servicio levantado a partir de la imagen `v1.0.0-rc.1`.

### 5.1. Estado del contenedor

```text
$ docker compose ps
NAME        IMAGE                                                STATUS
churn-api   ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1   Up 9 minutes (healthy)
```

### 5.2. Estado de la API

```text
$ curl -s http://localhost:8000/health | python3 -m json.tool
{
    "status": "ok",
    "model_loaded": true,
    "model_version": "1"
}
```

### 5.3. Predicción y correlación con los logs

Se envió la solicitud de ejemplo de `deploy/ejemplo_cliente.json`
y se buscó en los logs el `request_id` devuelto por la API:

```text
$ RESP=$(curl -s -X POST http://localhost:8000/predict \
    -H "Content-Type: application/json" \
    -d @ejemplo_cliente.json)
$ echo "$RESP" | python3 -m json.tool
{
    "prediction": "CHURN",
    "probability": 0.9462894976918009,
    "risk_level": "HIGH",
    "model_version": "1",
    "request_id": "2b6e2d45-fb5b-43f0-a8bd-7f0e1d3cac52"
}

$ RID=$(echo "$RESP" | python3 -c "import sys, json; print(json.load(sys.stdin)['request_id'])")
$ docker compose logs api | grep "$RID"
churn-api  | 2026-12-06 11:54:39,499 INFO churn-api - request_id=2b6e2d45-fb5b-43f0-a8bd-7f0e1d3cac52 method=POST path=/predict status_code=200 duration_ms=34.85 model_version=1
```

![Predicción en el servicio desplegado y su registro en los logs](evidencias/despliegue/29_deploy_predict_request_id_logs.png)

El `request_id` de la respuesta coincide con el registrado en los
logs. La línea de log identifica además la ruta, el código HTTP,
el tiempo de procesamiento y la versión del modelo utilizada.

### 5.4. Solicitud inválida

```text
$ curl -s -o /dev/null -w "HTTP %{http_code}\n" -X POST http://localhost:8000/predict \
    -H "Content-Type: application/json" \
    -d '{"tenure": -1}'
HTTP 422

$ docker compose logs api | tail -3
churn-api  | INFO:     127.0.0.1:53116 - "GET /health HTTP/1.1" 200 OK
churn-api  | 2026-12-06 11:56:42,089 WARNING churn-api - request_id=987db5f5-5020-4899-b7d3-27a86817eebe method=POST path=/predict status_code=422 duration_ms=1.04 model_version=1
churn-api  | INFO:     172.18.0.1:33828 - "POST /predict HTTP/1.1" 422 Unprocessable Content
```

La solicitud inválida es rechazada antes de llegar al modelo y
queda registrada con su propio `request_id`. La consulta a
`/health` desde `127.0.0.1` corresponde al healthcheck que Docker
ejecuta cada 30 segundos.

### 5.5. Resumen

| Verificación | Resultado esperado | Resultado obtenido |
|---|---|---|
| Estado del contenedor | `healthy` | `Up 9 minutes (healthy)` |
| `GET /health` | `status: ok`, modelo cargado, versión 1 | Correcto |
| `POST /predict` válido | HTTP 200 con predicción, probabilidad, riesgo, versión y `request_id` | Correcto (`CHURN`, 0,946, `HIGH`) |
| Correlación con logs | Mismo `request_id` en respuesta y log | Coincide (`2b6e2d45…`), 34,85 ms |
| `POST /predict` inválido | HTTP 422 registrado en logs | HTTP 422, registrado como `WARNING` |

Los horarios de los logs están expresados en UTC.

## 6. Actualización del servicio

Se verificó el procedimiento de actualización pasando el servicio
desplegado de `v1.0.0-rc.1` a `v1.0.0-rc.2`.

### 6.1. Publicación de la nueva versión

La versión `v1.0.0-rc.2` se generó a partir del commit `4092d9d`,
que actualiza `docker/login-action` a v4 en el workflow (ver
sección 7). No modifica la API ni el modelo, por lo que permite
validar el procedimiento de actualización de forma aislada.

El workflow del tag finalizó correctamente y sin advertencias:

![Workflow del tag v1.0.0-rc.2](evidencias/despliegue/30_ghcr_ci_tag_rc2_ok.png)

La nueva versión quedó disponible en GHCR junto a la anterior:

![Paquete con la versión v1.0.0-rc.2](evidencias/despliegue/31_ghcr_package_rc2.png)

### 6.2. Procedimiento

La actualización se realiza cambiando una sola línea de `.env` y
volviendo a descargar e iniciar el servicio:

```text
$ grep IMAGE_TAG .env
IMAGE_TAG=v1.0.0-rc.1

$ docker compose ps
NAME        IMAGE                                                STATUS
churn-api   ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.1   Up 11 minutes (healthy)

$ sed -i 's/^IMAGE_TAG=.*/IMAGE_TAG=v1.0.0-rc.2/' .env

$ docker compose pull
 ✔ Image ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.2 Pulled

$ docker compose up -d
 ✔ Container churn-api Started
```

Docker Compose detecta que la imagen cambió y reemplaza el
contenedor por uno nuevo con la versión indicada.

### 6.3. Verificación

```text
$ docker compose ps
NAME        IMAGE                                                CREATED          STATUS
churn-api   ghcr.io/maurichocho/customer-churn-api:v1.0.0-rc.2   28 seconds ago   Up 19 seconds (healthy)

$ docker inspect churn-api --format '{{ index .Config.Labels "org.opencontainers.image.version" }} {{ index .Config.Labels "org.opencontainers.image.revision" }}'
v1.0.0-rc.2 4092d9d97d4be6757bc99d133332ec44249fb1bc

$ curl -s http://localhost:8000/health | python3 -m json.tool
{
    "status": "ok",
    "model_loaded": true,
    "model_version": "1"
}

$ curl -s -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d @ejemplo_cliente.json | python3 -m json.tool
{
    "prediction": "CHURN",
    "probability": 0.9462894976918009,
    "risk_level": "HIGH",
    "model_version": "1",
    "request_id": "719daaf8-3401-4156-af88-49b4557a79ee"
}
```

![Servicio actualizado a v1.0.0-rc.2](evidencias/despliegue/32_deploy_actualizacion_rc2.png)

| Verificación | Antes | Después |
|---|---|---|
| Versión configurada | `v1.0.0-rc.1` | `v1.0.0-rc.2` |
| Contenedor | Creado aprox. 1 hora antes | Recreado (28 segundos) |
| Estado | `healthy` | `healthy` |
| Commit de la imagen | `b2bd919` | `4092d9d` |
| Predicción del cliente de ejemplo | `CHURN`, 0,946, `HIGH` | `CHURN`, 0,946, `HIGH` |

La predicción es idéntica antes y después de la actualización, lo
que confirma que el cambio de versión no alteró el comportamiento
del modelo.

### 6.4. Vuelta a la versión anterior

Si una versión nueva presentara problemas, se vuelve a la anterior
con el mismo procedimiento, indicando el tag previo en `.env`:

```bash
sed -i 's/^IMAGE_TAG=.*/IMAGE_TAG=v1.0.0-rc.1/' .env
docker compose pull
docker compose up -d
```

Esto es posible porque cada versión se conserva en GHCR con su tag.

## 7. Problemas encontrados y soluciones

| Problema | Solución |
|---|---|
| No fue posible obtener un host en Azure for Students ni en Google Cloud sin medio de pago. | Se utilizó GitHub Codespaces desde una plantilla en blanco (ver punto 2.1). |
| La primera ejecución del tag falló al publicar con `denied`: las capas se subieron y el paquete se creó, pero GHCR rechazó el registro de la imagen durante esa primera creación. | Se verificó en *Package settings* que el paquete quedó vinculado al repositorio con acceso de Actions. Se reejecutó el workflow del mismo tag (*Re-run failed jobs*) y la publicación finalizó correctamente. |
| El workflow advierte que `docker/login-action@v3` utiliza Node.js 20, en proceso de retiro en GitHub Actions. | Actualizado `docker/login-action@v4`, que utiliza Node.js 24. |

## 8. Documentación relacionada

- [README principal](../README.md).
- [Runbook](runbook.md).
- [Reproducibilidad](reproducibilidad.md).
- [API, testing y observabilidad](api_testing_observabilidad.md).