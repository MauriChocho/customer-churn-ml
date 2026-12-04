
# Pruebas automatizadas del proyecto

## 1. Objetivo

El proyecto utiliza pytest para verificar el funcionamiento de
los componentes de datos, entrenamiento, inferencia y servicio HTTP.

Las pruebas permiten detectar errores y regresiones durante el
desarrollo y la integración de cambios.

## 2. Ejecución de la suite completa

Desde la carpeta raíz del repositorio, con el entorno virtual
activado y las dependencias instaladas:

```bash
python -m pytest -v
```

Algunas pruebas utilizan el dataset histórico y el modelo real,
por lo que es necesario disponer de ambos archivos.

Consultar [Reproducibilidad](reproducibilidad.md) para conocer
el procedimiento de recuperación mediante DVC.

## 3. Pruebas de datos y preprocessing

Verifican que el dataset tenga la estructura esperada y que
el preprocessing maneje correctamente los valores faltantes.

Para ejecutarlas:

```bash
python -m pytest test/test_dataset.py test/test_valores_faltantes.py test/test_preprocessing.py -v
```

### 3.1. Estructura del dataset

Archivo: `test/test_dataset.py`.

Utiliza el dataset local:

`data/raw/customer_churn_historical.csv`

| Prueba | Verificación |
|---|---|
| `test_columnas_obligatorias` | Existen las columnas utilizadas por el preprocessing, más customerID y Churn. |
| `test_tipos_numericos` | tenure, MonthlyCharges, TotalCharges y SeniorCitizen son numéricas. |
| `test_valores_target` | Churn solo contiene Yes y No. |
| `test_senior_citizen_binaria` | SeniorCitizen está codificada como 0/1. |
| `test_customer_id_unico` | No hay clientes duplicados. |

Si el archivo no está disponible, la prueba indica qué archivo falta.

### 3.2. Manejo de valores faltantes

Archivo: `test/test_valores_faltantes.py`.

Utiliza un pequeño conjunto de clientes construido dentro de la
prueba, por lo que no depende del CSV.

| Prueba | Verificación |
|---|---|
| `test_total_charges_faltante` | Completa un TotalCharges vacío, caso detectado en el EDA (26 nulos). |
| `test_varios_numericos_faltantes` | Completa nulos en varias columnas numéricas. |
| `test_faltante_en_datos_nuevos` | Un preprocesador entrenado completa nulos en un cliente nuevo. |

En todos los casos se verifica que no queden valores nulos y
que no se pierdan registros.

### 3.3. Transformaciones del preprocessing

Archivo: `test/test_preprocessing.py`.

Utiliza una muestra de 200 clientes del dataset real.

| Prueba | Verificación |
|---|---|
| `test_preprocesamiento_conserva_registros_y_salida_valida` | Transforma la muestra sin perder registros y genera una matriz numérica sin nulos ni infinitos. |
| `test_preprocesamiento_mantiene_columnas_en_datos_nuevos` | Mantiene la cantidad de columnas al transformar clientes nuevos. |

Esta última comprobación es importante porque el modelo necesita
recibir la misma estructura de variables durante el entrenamiento
y la inferencia.

Resultado histórico de estas pruebas:

```text
10 passed
```

## 4. Pruebas de MLflow

### 4.1. Funciones compartidas

Archivo: `test/test_mlflow_utils.py`.

```bash
python -m pytest test/test_mlflow_utils.py -v
```

Se realizan dos pruebas:

- `test_configurar_mlflow`: verifica la configuración del repositorio
  de DagsHub y del experimento compartido.
- `test_registrar_experimento`: verifica el registro de parámetros,
  métricas, etiquetas y pipeline, incluyendo el formato cloudpickle.

Las pruebas utilizan monkeypatch para simular las llamadas a MLflow.

Por lo tanto, no necesitan conectarse realmente a DagsHub.

Resultado histórico:

```text
2 passed
```

### 4.2. Integración de los modelos con MLflow

Archivo: `test/test_integracion_modelos.py`.

Mientras `test_mlflow_utils.py` prueba las funciones compartidas
con datos de ejemplo, `test_integracion_modelos.py` verifica que
cada script de entrenamiento les pase correctamente la información.

La prueba ejecuta cada script de entrenamiento completo, pero
reemplaza `configurar_mlflow()` y `registrar_experimento()` por
versiones simuladas que guardan lo que reciben.

Por eso no se conecta a DagsHub ni crea runs nuevos.

También simula `joblib.dump`.

El script de regresión logística guarda el pipeline en
`models/churn_pipeline.joblib`, que es el mismo archivo del
modelo exportado del Model Registry que utiliza la API.

Sin esa simulación, ejecutar la prueba reemplazaba el modelo
servido por uno reentrenado localmente, con otra huella MD5.

La prueba compara la huella del modelo antes y después de cada
script para asegurarse de que no cambie.

Para cada modelo se verifica que:

- El modelo utilizado por la API no se modifique.
- Se llame a `configurar_mlflow()`.
- El `nombre_run` sea el esperado.
- Se envíen exactamente las cinco métricas acordadas:
  precision, recall, f1, roc_auc y accuracy.
- Las métricas tengan valores entre 0 y 1.
- Se envíen parámetros y la etiqueta modelo.
- Se registre el pipeline completo, con preprocessing,
  modelo y `predict_proba`.

Es una prueba parametrizada.

Los modelos cubiertos se encuentran en la lista `MODELOS`:

| Script | Run esperado |
|---|---|
| `src.training.train_svm` | svm |
| `src.training.train_random_forest` | random_forest |
| `src.training.train_baseline` | baseline |
| `src.training.train_logistic_regression` | logistic_regression |
| `src.training.train_decision_tree` | decision_tree |

Si se agrega un modelo nuevo, se puede incorporar una línea
a la lista `MODELOS`, respetando las condiciones de la prueba.

Esta prueba utiliza el dataset real.

Durante la ejecución se fija `MPLBACKEND=Agg` para evitar
que los gráficos de los scripts abran ventanas.

```bash
python -m pytest test/test_integracion_modelos.py -v
```

Resultado histórico:

```text
5 passed
```

## 5. Pruebas de inferencia, contratos y API

La documentación detallada de estas pruebas se encuentra en:

[API, testing y observabilidad](api_testing_observabilidad.md).

Incluye las validaciones de Pydantic, los contratos de entrada
y salida, los endpoints, Swagger, los errores HTTP, la correlación
mediante Request ID y los registros de observabilidad.

### 5.1. Pruebas específicas de observabilidad

```bash
python -m pytest -v test/test_observabilidad.py
```

Resultado verificado el 03/12/2026:

```text
7 passed, 1 warning in 4.57s
```

Estas pruebas utilizan un pipeline simulado y no requieren
descargar el dataset ni el modelo real.

## 6. Archivos de prueba

| Archivo | Qué prueba | Necesita archivos DVC |
|---|---|---|
| `test_dataset.py` | Estructura y tipos del dataset histórico. | Sí, dataset. |
| `test_valores_faltantes.py` | Imputación de nulos. | No. |
| `test_preprocessing.py` | Transformaciones y consistencia de columnas. | Sí, dataset. |
| `test_mlflow_utils.py` | Funciones compartidas de MLflow. | No. |
| `test_integracion_modelos.py` | Integración de los scripts con MLflow. | Sí, dataset. |
| `test_carga_modelo.py` | Carga del pipeline serializado. | Solo la prueba del modelo real. |
| `test_inferencia.py` | Predicción, estructura y umbrales. | Sí, salvo las pruebas de umbrales. |
| `test_contrato_entrada.py` | Validaciones de PredictionRequest. | No. |
| `test_contrato_salida.py` | Validaciones de PredictionResponse. | No. |
| `test_health.py` | Disponibilidad del modelo. | Solo test_health_ok. |
| `test_predict.py` | Predicción y errores HTTP. | Sí, en los casos que utilizan el modelo real. |
| `test_predict_validaciones.py` | Errores HTTP 422. | No. |
| `test_contrato_http.py` | Consistencia entre endpoints y OpenAPI. | No. |
| `test_observabilidad.py` | Logs, Request ID y latencia. | No. |

## 7. Cobertura de las pruebas obligatorias

| Prueba obligatoria | Dónde se cubre |
|---|---|
| Carga del modelo o pipeline | `test_carga_modelo.py` |
| Ejecución de una predicción válida | `test_inferencia.py`, `test_predict.py` |
| Estructura y tipos de la respuesta | `test_inferencia.py`, `test_contrato_salida.py`, `test_predict.py`, `test_contrato_http.py` |
| Endpoint /health | `test_health.py` |
| Endpoint /predict | `test_predict.py`, `test_contrato_http.py` |
| Entradas inválidas y errores | `test_contrato_entrada.py`, `test_predict_validaciones.py`, `test_predict.py`, `test_inferencia.py` |
| Trazabilidad y observabilidad | `test_contrato_http.py`, `test_observabilidad.py` |

## 8. Resultados de la suite completa

### 8.1. Segunda entrega

Resultado documentado para el commit `0b894ff`:

```text
91 passed, 4 warnings
```

Tiempo registrado: 35,85 segundos.

La huella MD5 de `models/churn_pipeline.joblib` coincidió
antes y después de ejecutar la suite completa.

### 8.2. Entrega final: API y observabilidad

Evolución de las pruebas en la rama `fix/contrato-entrada-api`:

| Etapa | Pruebas aprobadas |
|---|---:|
| Estado inicial | 91 |
| Validación estricta de entrada | 92 |
| Incorporación de Request ID | 92 |
| Logs y observabilidad | 99 |

Resultado verificado el 03/12/2026:

```text
99 passed, 4 warnings in 21.76s
```

La ejecución se realizó localmente en Windows con Python 3.13.2,
en el commit funcional `4523430`.

No se detectaron fallos ni se incorporaron nuevas advertencias.

![Resultado de la suite completa](evidencias/observabilidad/07_observabilidad_suite_completa.png)

Este resultado corresponde a la rama de API y observabilidad,
no a la integración definitiva de todos los componentes de
la entrega final.

## 9. Advertencias conocidas

Durante la ejecución pueden aparecer:

- Una advertencia de deprecación relacionada con Starlette y httpx.
- Dos advertencias `FigureCanvasAgg is non-interactive`, generadas
  por los gráficos de Random Forest y Decision Tree.
- Una advertencia `UndefinedMetricWarning` del baseline, que
  no predice churn y por eso presenta precisión indefinida.

Estas advertencias fueron observadas durante las ejecuciones
documentadas y no produjeron fallos en las pruebas.

## 10. Límites de la suite

- Las pruebas de MLflow simulan las llamadas, por lo que no
  verifican la conexión real con DagsHub.
- La conexión real se comprueba ejecutando los scripts de
  entrenamiento y revisando los runs del experimento
  `churn-classification`.
- Las pruebas de integración entrenan los cinco modelos y
  constituyen una de las partes más lentas de la suite.
- Docker y Docker Compose se verifican mediante la construcción
  y ejecución del contenedor y solicitudes reales a la API.
- Las pruebas de observabilidad no constituyen una auditoría
  integral de seguridad ni una prueba de carga.
- Los resultados definitivos deben verificarse nuevamente
  cuando se integren los cambios de todos los integrantes.

## 11. Documentación relacionada

- [Entrenamiento de modelos](entrenamiento_modelos.md).
- [API, testing y observabilidad](api_testing_observabilidad.md).
- [Reproducibilidad](reproducibilidad.md).
- [Runbook](runbook.md).
- [README principal](../README.md).