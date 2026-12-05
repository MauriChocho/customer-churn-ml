# Publicación en GHCR y despliegue

## 1. Objetivo

Este documento describe cómo se publica la imagen de la API en GitHub Container Registry (GHCR) y cómo se despliega el servicio en un host Linux distinto del entorno de desarrollo.

El flujo completo es:

text
tag de versión → GitHub Actions (pruebas + build) → GHCR → host Linux → Docker Compose

El host de despliegue no necesita el código fuente, DVC ni credenciales de DagsHub: descarga la imagen publicada, que ya incluye la API y el modelo.

Los procedimientos de operación diaria (levantar, consultar estado, logs, detener) se encuentran en el Runbook.

## 2. Entorno de despliegue

### 2.1. Selección del host

Se evaluaron las siguientes alternativas:

- Azure for Students	No disponible: el correo institucional no fue aceptado.
- Google Cloud (e2-micro, free tier)	Descartada: requiere registrar un medio de pago para verificar la cuenta.
- Pc con Ubuntu/Linux Descartada.
- GitHub Codespaces	Seleccionada.

Se eligió GitHub Codespaces por los siguientes motivos:

- Ofrece un host Linux x86_64 con Docker Engine y Docker Compose disponibles, sin costo dentro de las horas mensuales incluidas.
- Se creó a partir de una plantilla en blanco, no desde el repositorio del proyecto. De esta forma, el host no contiene el código fuente ni DVC, y reproduce la situación de un servidor que solo ejecuta la imagen publicada.
- Es independiente de las computadoras de desarrollo del equipo.

Limitaciones del entorno elegido:

- Es un entorno temporal: se detiene tras un período de inactividad y cuenta con horas de uso limitadas por mes.
- No está pensado para un servicio permanente. En un escenario productivo real se utilizaría una máquina virtual o un servidor con disponibilidad continua; el procedimiento de despliegue descrito en este documento sería el mismo.

### 2.2. Características del host

Verificación realizada el 05/12/2026:


```bash
$ cat /etc/os-release | head -4
PRETTY_NAME="Ubuntu 24.04.5 LTS"
NAME="Ubuntu"
VERSION_ID="24.04"
VERSION="24.04.5 LTS (Noble Numbat)"
```

```bash 
$ uname -m
x86_64
```

```bash 
$ docker --version
Docker version 29.9.2-2, build a82e528901260c8df6073311379eac65f92db204
```

```bash 
$ docker compose version
Docker Compose version v5.6.1
Componente	Valor
Sistema operativo	Ubuntu 24.04.5 LTS
Arquitectura	x86_64 (compatible con la imagen linux/amd64)
Docker Engine	29.9.2
Docker Compose	v5.6.1
```

### 2.3. Funcionamiento de Docker

```bash
$ docker run hello-world
Unable to find image 'hello-world:latest' locally
latest: Pulling from library/hello-world
...
Status: Downloaded newer image for hello-world:latest

Hello from Docker!
This message shows that your installation appears to be working correctly.
```

El resultado confirma que el daemon de Docker funciona y que el host puede descargar imágenes desde un registro externo.


### 2.4 Conectividad y puerto

``` bash
$ curl -sI https://ghcr.io | head -1
HTTP/2 405
``` 

``` bash
$ docker run -d --name prueba-puerto -p 8000:80 nginx
``` 

``` bash
$ curl -sI http://localhost:8000 | head -1
HTTP/1.1 200 OK
``` 

``` bash
$ docker rm -f prueba-puerto
``` 

| Verificación | Resultado | Interpretación |
|---|---|---|
| Acceso a `ghcr.io` | HTTP 405 | El host alcanza GHCR. El código 405 indica que el servidor respondió... |
| Puerto 8000 | HTTP 200 | Docker publica correctamente el puerto 8000... |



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

<!-- Completar después de la primera publicación: tag utilizado, resultado del workflow, tags visibles en Packages y visibilidad del paquete. Incluir capturas 25 y 26. -->
