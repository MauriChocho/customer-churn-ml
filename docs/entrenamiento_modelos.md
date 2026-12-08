# Entrenamiento, experimentación y registro de modelos

## 1. Objetivo

El proyecto utiliza distintos modelos de clasificación para estimar
la probabilidad de abandono de clientes de una empresa de telecomunicaciones.

Se utiliza un preprocessing común y se registran los experimentos
mediante MLflow integrado con DagsHub.

Los modelos evaluados son:

- Baseline (DummyClassifier).
- Random Forest.
- Support Vector Machine (SVM).
- Decision Tree.
- Logistic Regression.

La comparación utiliza F1-score como métrica principal y considera
también Precision, Recall, ROC-AUC y Accuracy.

## 2. Análisis exploratorio de datos

El diagnóstico inicial de los datos se encuentra modularizado en
`src/data/01_eda.py`.

Para ejecutar la inspección por consola:

```bash
python -m src.data.01_eda
```

El análisis completo se encuentra en:

[Reporte EDA](../src/data/reporte_eda.md).

## 3. Preprocessing

Para ejecutar y validar el preprocessing común:

```bash
python -m src.features.preprocessing
```

Este módulo aplica las transformaciones definidas para las variables
numéricas, categóricas y binarias.

El preprocessing forma parte del pipeline entrenado, por lo que
las mismas transformaciones se reutilizan durante la inferencia.

## 4. Seguimiento de experimentos con MLflow y DagsHub

El proyecto utiliza MLflow integrado con DagsHub para registrar y
comparar los resultados de los modelos de clasificación de churn.

Para evitar repetir código en cada script de entrenamiento, se
crearon dos funciones compartidas en `src/utils/mlflow_utils.py`:

- `configurar_mlflow()`: configura la conexión con DagsHub y
  selecciona el experimento compartido `churn-classification`.
- `registrar_experimento()`: registra el nombre de la ejecución,
  los parámetros, las métricas, las etiquetas y el pipeline entrenado.

Los cinco modelos utilizan el mismo experimento para facilitar
la comparación de sus resultados.

### 4.1. Configurar MLflow

Cada script de entrenamiento importa las funciones compartidas:

```python
from src.utils.mlflow_utils import configurar_mlflow, registrar_experimento
```

Antes de comenzar el entrenamiento:

```python
configurar_mlflow()
```

Esta función utiliza el repositorio `MauriChocho/customer-churn-ml`
y selecciona el experimento `churn-classification`.

La primera vez que se ejecute, DagsHub puede solicitar autorización
desde el navegador. Cada integrante debe utilizar su propia cuenta
y contar con los permisos correspondientes.

No se deben incluir contraseñas ni tokens de acceso en el código.

### 4.2. Registrar un entrenamiento

Después de entrenar el modelo y calcular las métricas, se preparan
los parámetros, las métricas y las etiquetas que se enviarán a MLflow.

Ejemplo:

```python
parametros = model_pipeline.named_steps["model"].get_params()

metricas = {
    "precision": precision,
    "recall": recall,
    "f1": f1,
    "roc_auc": roc_auc,
    "accuracy": accuracy
}

etiquetas = {
    "modelo": "RandomForest"
}
```

Luego se utiliza la función compartida:

```python
registrar_experimento(
    nombre_run="random_forest",
    parametros=parametros,
    metricas=metricas,
    etiquetas=etiquetas,
    pipeline=model_pipeline
)
```

Cada integrante debe adaptar `nombre_run` y la etiqueta `modelo`
a su algoritmo, conservando los mismos nombres de métricas.

La función registra el pipeline completo, incluyendo el preprocessing
y el modelo entrenado, utilizando el formato `cloudpickle`.

Se utiliza cloudpickle porque, durante las pruebas con Random Forest,
el formato skops presentó un error al serializar algunos componentes
del modelo.

Con cloudpickle se pudo registrar correctamente el pipeline completo
en DagsHub.

**Evidencia de los experimentos registrados en MLflow/DagsHub:**

![Experimentos registrados en MLflow](evidencias/entrenamiento/01_mlflow_experimentos_registrados.png)

## 5. Entrenamiento de modelos

Los comandos deben ejecutarse desde la carpeta raíz del repositorio.

Esto permite que Python reconozca correctamente los módulos internos
dentro de `src/`.

Es necesario contar con el dataset histórico recuperado mediante DVC.

### 5.1. Baseline

```bash
python -m src.training.train_baseline
```

El script:

- Carga el dataset.
- Separa las variables predictoras y la variable objetivo.
- Realiza la división train/test.
- Aplica el preprocessing común.
- Entrena un DummyClassifier como referencia mínima.
- Calcula las métricas de evaluación.
- Muestra la matriz de confusión.
- Registra los parámetros, las métricas, las etiquetas y el pipeline
  entrenado en MLflow/DagsHub.

Este modelo se utiliza como referencia mínima para comparar el
rendimiento de los demás modelos.

### 5.2. Random Forest

```bash
python -m src.training.train_random_forest
```

El script:

- Carga el dataset.
- Separa las variables predictoras y la variable objetivo.
- Realiza la división train/test.
- Aplica el preprocessing común.
- Entrena el modelo.
- Calcula las métricas de evaluación.
- Muestra la matriz de confusión.
- Registra los parámetros, las métricas, las etiquetas y el pipeline
  entrenado en MLflow/DagsHub.

### 5.3. Exploración de configuraciones de SVM

Para probar distintas configuraciones de SVM utilizando el mismo
split y preprocessing:

```bash
python -m src.training.pre_train_svm
```

Este script:

- Carga el dataset.
- Realiza la división train/test.
- Aplica el preprocessing común.
- Prueba distintas configuraciones de SVM.
- Muestra la matriz de confusión de cada configuración.

### 5.4. Entrenamiento de SVM

```bash
python -m src.training.train_svm
```

El script:

- Carga el dataset.
- Separa las variables predictoras y la variable objetivo.
- Realiza la división train/test.
- Aplica el preprocessing común.
- Entrena la configuración seleccionada de SVM:
  `kernel="rbf"`, `C=1.0`, `class_weight="balanced"`.
- Calcula Precision, Recall, F1-score, ROC-AUC y Accuracy.
- Muestra la matriz de confusión.
- Registra los parámetros, las métricas, las etiquetas y el pipeline
  entrenado en MLflow/DagsHub mediante el run `svm`.

### 5.5. Decision Tree Classifier

```bash
python -m src.training.train_decision_tree
```

El script:

- Carga el dataset.
- Separa las variables predictoras y la variable objetivo.
- Realiza la división train/test.
- Aplica el preprocessing común.
- Entrena un DecisionTreeClassifier con `max_depth=10`
  y `class_weight="balanced"`.
- Calcula Precision, F1-score, Accuracy, Recall y ROC-AUC sobre test.
- Calcula F1-score y Accuracy sobre train para evaluar posible
  overfitting.
- Muestra y genera el gráfico de la matriz de confusión.
- Registra los parámetros, las métricas, las etiquetas y el pipeline
  entrenado en MLflow/DagsHub.

### 5.6. Logistic Regression

```bash
python -m src.training.train_logistic_regression
```

El script:

- Carga el dataset.
- Separa las variables predictoras y la variable objetivo.
- Realiza la división train/test.
- Aplica el preprocessing común.
- Entrena Logistic Regression con la configuración seleccionada.
- Calcula Precision, Recall, F1-score, ROC-AUC y Accuracy.
- Muestra la matriz de confusión.
- Guarda el pipeline completo entrenado en
  `models/churn_pipeline.joblib`.
- Registra los parámetros, las métricas, las etiquetas y el pipeline
  entrenado en MLflow/DagsHub.

Este modelo fue seleccionado como modelo candidato del proyecto.

Importante: ejecutar este entrenamiento sobrescribe el archivo
del modelo utilizado por la API.

Consultar las instrucciones de recuperación del modelo registrado
en [Reproducibilidad](reproducibilidad.md).

## 6. Resultados y selección del modelo

Luego de comparar los cinco modelos, se seleccionó Logistic Regression
como modelo candidato.

La métrica principal utilizada para la selección fue el F1-score.

La configuración seleccionada obtuvo:

| Métrica | Resultado |
|---|---:|
| F1-score | 0.5779 |
| Recall | 0.7231 |
| ROC-AUC | 0.8118 |

El detalle completo de la comparación y la justificación de la
selección se encuentra en:

[Comparación de modelos](../src/evaluation/comparacion_modelos.md).

**Evidencia del experimento seleccionado, sus parámetros, métricas
y commit de entrenamiento:**

![Experimento de Logistic Regression](evidencias/entrenamiento/03_mlflow_experimento_modelo_seleccionado.png)

## 7. Model Registry

El modelo candidato está registrado en el Model Registry de MLflow,
en el DagsHub del equipo.

| Elemento | Valor |
|---|---|
| Nombre | `churn_logistic_regression` |
| Versión | 1 |
| Experimento | `churn-classification` |
| Run | `logistic_regression` |
| Run ID | `a1033ab77d204947a0cd51e8eaafc3ae` |
| Commit de entrenamiento | `ee6fd3bb68` |

**Evidencia del modelo registrado y su versión:**

![Modelo registrado en MLflow](evidencias/entrenamiento/02_mlflow_model_registry.png)

Para cargar esta versión desde Python:

```python
import dagshub
import mlflow

dagshub.init(
    repo_owner="MauriChocho",
    repo_name="customer-churn-ml",
    mlflow=True
)

modelo = mlflow.sklearn.load_model(
    "models:/churn_logistic_regression/1"
)
```

El resultado es el pipeline completo, con los pasos `preprocessing`
y `model`.

Para conectarse a DagsHub hay que contar con acceso al repositorio.

La primera vez puede solicitar autorización desde el navegador.

No se deben incluir contraseñas ni tokens en el código.

## 8. Exportación del modelo registrado

La API y los contenedores no se conectan a DagsHub.

Utilizan una copia local de la versión registrada, exportada desde
el Model Registry y versionada con DVC.

De esta manera, la aplicación utiliza una versión identificable
del modelo sin necesitar tokens ni conexión a internet durante
la inferencia.

Para exportar el modelo, desde la carpeta raíz del proyecto:

```bash
python -m scripts.exportar_modelo
```

Este comando requiere acceso a DagsHub.

El script:

- Descarga `churn_logistic_regression`, versión 1, desde el
  Model Registry.
- Guarda el pipeline en `models/churn_pipeline.joblib`.
- Genera `models/model_meta.json` con el origen del modelo.

Contenido del archivo de metadatos:

```json
{
    "model_name": "churn_logistic_regression",
    "model_version": "1",
    "run_id": "a1033ab77d204947a0cd51e8eaafc3ae"
}
```

Luego se versiona el modelo con DVC y se sube al remote de DagsHub:

```bash
python -m dvc add models/churn_pipeline.joblib
python -m dvc push models/churn_pipeline.joblib.dvc
```

Para comprobar que el modelo quedó subido:

```bash
python -m dvc status -c models/churn_pipeline.joblib.dvc
```

Importante: después de exportar, ejecutar `dvc push` y subir a Git
en el mismo commit:

- `models/churn_pipeline.joblib.dvc`
- `models/model_meta.json`

Así, la versión indicada en el JSON corresponde al modelo
referenciado mediante DVC.

Para obtener el modelo exportado en otra computadora:

```bash
git pull
python -m dvc pull models/churn_pipeline.joblib.dvc
```

## 9. Trazabilidad del modelo servido

| Elemento | Valor |
|---|---|
| Modelo registrado | `churn_logistic_regression`, versión 1 |
| Run de MLflow | `a1033ab77d204947a0cd51e8eaafc3ae` |
| Experimento | `churn-classification` |
| Commit de entrenamiento | `ee6fd3bb68` |
| MD5 del dataset | `026e0519053e9c810c8da233c7ad5449` |
| MD5 del modelo servido | `2657e6f63a25ceda66e407c2755abf79` |

Recorrido de trazabilidad:

```text
API: model_version
        |
        v
models/model_meta.json
        |
        v
Run de MLflow en DagsHub
        |
        v
Parametros, metricas y commit de entrenamiento
        |
        v
Referencia DVC del dataset
```

Límite: la relación con los datos se reconstruye a partir del commit
y su referencia DVC. Esto no demuestra retrospectivamente que el
entrenamiento se ejecutara sin cambios locales.

## 10. Análisis de umbrales de riesgo

Para definir los niveles LOW, MEDIUM y HIGH, se compararon tres
propuestas utilizando las probabilidades de Logistic Regression
obtenidas mediante validación cruzada sobre los datos de entrenamiento.

| Propuesta | MEDIUM desde | HIGH desde | Abandonos en LOW | Abandonos en HIGH |
|---|---:|---:|---:|---:|
| A | 0.30 | 0.50 | 126 | 1135 |
| B | 0.20 | 0.50 | 68 | 1135 |
| C | 0.30 | 0.60 | 126 | 979 |

Se seleccionó la propuesta B (0.20 / 0.50), priorizando reducir
los abandonos reales clasificados como LOW, sin disminuir los
abandonos identificados en HIGH.

Los niveles definidos son:

| Nivel | Probabilidad |
|---|---|
| LOW | Menor a 0.20 |
| MEDIUM | Desde 0.20 hasta menos de 0.50 |
| HIGH | Mayor o igual a 0.50 |

Para reproducir el análisis:

```bash
python -m src.evaluation.analisis_umbrales
```

La metodología, los resultados completos y las limitaciones se
encuentran en:

[Justificación de umbrales](../src/evaluation/justificacion_umbrales.md).

## 11. Documentación relacionada

- [Reproducibilidad](reproducibilidad.md).
- [Pruebas automatizadas](testing.md).
- [API, testing y observabilidad](api_testing_observabilidad.md).
- [README principal](../README.md).