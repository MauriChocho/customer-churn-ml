# Monitoreo del modelo: data drift

Este documento resume el análisis de drift del modelo de churn: con qué datos se hizo, cómo se calculó, qué resultados dio y qué acción se recomienda.

El objetivo es responder si los clientes que llegan en producción se parecen a los que el modelo vio durante el entrenamiento, y qué impacto tiene eso en sus predicciones.

## Datos utilizados

| Lote | Archivo | Filas | Uso |
|---|---|---|---|
| Referencia | `data/raw/customer_churn_historical.csv` (partición de entrenamiento) | 5.634 | Lo que el modelo vio al entrenar |
| Actual | `data/production/customer_churn_current.csv` | 2.500 | Producción simulada, sin `Churn` |

Para la referencia se usa la partición de entrenamiento y no el histórico completo, con el mismo split que el modelo: `test_size=0.20`, `random_state=42`, `stratify=y`.

Los dos archivos están versionados con DVC. El lote de producción viene del paquete de datos oficial de la materia, y su SHA256 coincide con el del archivo `CHECKSUMS.sha256` del paquete:

```text
2EBACB127C4867F9046088E82959628F1C2938E904B6B22C6CCC41EFA3B787E9
```

**Nota sobre el histórico:** el archivo versionado en DVC no coincide byte a byte con el del paquete oficial (SHA256 distinto). La diferencia es de formato: 231 valores numéricos enteros están escritos sin decimal (`18` en lugar de `18.0`). La comparación del contenido con pandas confirma que los datos son idénticos: mismas 7.043 filas, mismas 21 columnas y mismos valores. El archivo se agregó a DVC una sola vez y no se modificó después.

Antes del análisis se verificó que los dos lotes sean comparables:

- tienen las mismas columnas y los mismos tipos, salvo `Churn`, que no está en producción;
- no aparecen categorías nuevas en producción;
- `TotalCharges` tiene faltantes en los dos lotes (26 en el histórico, 19 en producción).

## Método

El análisis usa Evidently 0.6.7, la misma versión del ejemplo de la clase, fijada en `requirements.txt`.

- Se comparan las 19 features que usa el pipeline del modelo. Se excluyen `customerID` y `Churn`.
- Las listas de columnas se toman de `src/features/preprocessing.py`, así que coinciden siempre con las del modelo.
- `SeniorCitizen` es 0/1, por lo que se declara como categórica. Si no, Evidently la trataría como numérica continua.
- Los faltantes de `TotalCharges` no se imputan: se dejan igual en los dos lotes, para comparar los datos tal como llegan.

Con más de 1.000 filas, Evidently usa por defecto:

| Tipo de variable | Test | Umbral |
|---|---|---|
| Numérica | Distancia de Wasserstein (normalizada) | 0,1 |
| Categórica | Distancia de Jensen-Shannon | 0,1 |

No son p-valores: miden cuánto se separan las distribuciones. Un valor por encima de 0,1 se considera drift. Evidently declara drift del dataset cuando la mitad o más de las variables tienen drift.

## Resultados del drift

**11 de 19 variables tienen drift (58%)**, por lo que Evidently detecta drift del dataset.

| Variable | Test | Score | Drift |
|---|---|---|---|
| `MonthlyCharges` | Wasserstein | 0,4846 | Sí |
| `tenure` | Wasserstein | 0,4827 | Sí |
| `TotalCharges` | Wasserstein | 0,1770 | Sí |
| `StreamingTV` | Jensen-Shannon | 0,1205 | Sí |
| `OnlineSecurity` | Jensen-Shannon | 0,1174 | Sí |
| `StreamingMovies` | Jensen-Shannon | 0,1165 | Sí |
| `InternetService` | Jensen-Shannon | 0,1149 | Sí |
| `TechSupport` | Jensen-Shannon | 0,1134 | Sí |
| `Contract` | Jensen-Shannon | 0,1059 | Sí |
| `DeviceProtection` | Jensen-Shannon | 0,1027 | Sí |
| `OnlineBackup` | Jensen-Shannon | 0,1019 | Sí |
| `PaymentMethod` | Jensen-Shannon | 0,0732 | No |
| `PaperlessBilling` | Jensen-Shannon | 0,0546 | No |
| `Dependents` | Jensen-Shannon | 0,0392 | No |
| `Partner` | Jensen-Shannon | 0,0355 | No |
| `MultipleLines` | Jensen-Shannon | 0,0251 | No |
| `PhoneService` | Jensen-Shannon | 0,0064 | No |
| `gender` | Jensen-Shannon | 0,0056 | No |
| `SeniorCitizen` | Jensen-Shannon | 0,0040 | No |

El drift de `tenure` y `MonthlyCharges` es fuerte, casi cinco veces el umbral. El de las categóricas que superan el umbral es moderado (entre 0,10 y 0,12).

![Resumen del reporte de drift](evidencias/monitoreo/25_drift_resumen.png)

![Detalle de tenure](evidencias/monitoreo/28_drift_tenure.png)

![Detalle de MonthlyCharges](evidencias/monitoreo/29_drift_monthlyCharges.png)

### Qué cambió

El reporte de Evidently indica qué variables cambiaron, pero no en qué dirección. Para eso, `monitoring/describir_cambios.py` compara los dos lotes:

| Variable | Entrenamiento | Producción |
|---|---|---|
| `tenure` (mediana) | 35 meses | 24 meses |
| Clientes con 12 meses o menos | 14,6% | 25,6% |
| Clientes con más de 48 meses | 29,0% | 11,5% |
| `MonthlyCharges` (mediana) | 74,1 | 86,1 |
| `TotalCharges` (mediana) | 2.031,6 | 1.725,6 |
| Fiber optic | 45,2% | 58,6% |
| Sin servicio de internet | 22,1% | 11,4% |
| Contrato mes a mes | 54,2% | 66,5% |
| Contrato a dos años | 24,4% | 13,5% |
| Pago con cheque electrónico | 34,0% | 43,5% |

El pago con cheque electrónico sube 9,5 puntos, pero no supera el umbral de drift (score 0,0732).

Las 11 variables con drift cuentan una sola historia: en producción hay **clientes más nuevos, con fibra óptica, contrato mes a mes y cuotas más altas**.

- Las seis variables de servicios (`OnlineSecurity`, `TechSupport`, `StreamingTV`, `StreamingMovies`, `DeviceProtection` y `OnlineBackup`) no cambiaron por separado. Todas tienen la categoría `No internet service`, que bajó del 22% al 11% porque hay menos clientes sin internet.
- `TotalCharges` cambia como consecuencia de `tenure`: los clientes más nuevos acumulan menos cargos.
- Las variables demográficas (`gender`, `SeniorCitizen`, `Partner`, `Dependents`) prácticamente no cambiaron.

## Impacto en las predicciones

Como el lote de producción no tiene `Churn`, no se puede medir la performance del modelo. Lo que sí se puede observar es cómo cambian sus predicciones: se pasaron los dos lotes por el modelo servido (versión 1) con los mismos umbrales de la API.

| Indicador | Referencia | Producción | Diferencia |
|---|---|---|---|
| Probabilidad media | 0,423 | 0,627 | +0,204 |
| Probabilidad mediana | 0,390 | 0,687 | +0,297 |
| Probabilidad percentil 90 | 0,826 | 0,917 | +0,091 |
| Predichos como CHURN | 39,7% | 68,8% | +29,1 puntos |
| Nivel LOW | 28,2% | 7,7% | −20,5 puntos |
| Nivel MEDIUM | 32,1% | 23,6% | −8,5 puntos |
| Nivel HIGH | 39,7% | 68,8% | +29,1 puntos |

De los 2.500 clientes de producción, unos 1.719 quedan en HIGH. Con la proporción de referencia serían unos 990.

El porcentaje de CHURN coincide con el de HIGH porque el modelo predice CHURN desde una probabilidad de 0,50, que es también el umbral de HIGH.

En entrenamiento el modelo marca como CHURN al 39,7% de los clientes, aunque la tasa real de abandono es del 26,4%. Esto es esperable con class_weight="balanced", elegido para priorizar el Recall, que da más peso a la clase minoritaria durante el entrenamiento. No evaluamos la calibración de las probabilidades (por ejemplo, con una curva de calibración o el Brier score), así que no podemos afirmar si están calibradas o no. Por eso se interpretan en términos relativos: subieron 0,30 en la mediana, pero una probabilidad de 0,69 no debe leerse como que se vaya el 69% de los clientes.

## Interpretación

Las variables que más cambiaron son las más asociadas al abandono en los datos de entrenamiento. La tasa de churn de cada perfil se calcula con el `Churn` real de la partición de entrenamiento (`monitoring/describir_cambios.py`); la tasa general es 26,4%:

| Perfil | Tasa de churn en entrenamiento |
|---|---|
| Contrato mes a mes | 38,7% (8,4% con contrato a dos años) |
| Fiber optic | 40,5% (7,7% sin internet) |
| 12 meses o menos de antigüedad | 39,8% (16,3% con más de 48 meses) |
| Pago con cheque electrónico | 30,7% (alrededor de 24% con los otros medios) |

En producción crece justamente la población de mayor riesgo, y el modelo responde subiendo sus probabilidades. Es un caso de **covariate drift**: cambió la distribución de las features.

Lo que no se puede saber sin las etiquetas reales:

- si esos clientes efectivamente abandonan más, con lo cual el modelo acierta;
- o si cambió la relación entre las variables y el abandono (**concept drift**), con lo cual muchas alertas serían falsos positivos.

Detectar drift no implica que el modelo haya empeorado.

## Acción recomendada

1. **No reentrenar por ahora.** No hay etiquetas que muestren pérdida de performance, y las variables siguen dentro de los rangos conocidos por el modelo.
2. **Informar el impacto operativo.** El volumen de clientes en HIGH casi se duplica. Si la campaña de retención tiene capacidad limitada, conviene priorizar dentro de HIGH por probabilidad (por ejemplo, el 10% más alto, que en producción supera 0,92).
3. **Investigar la causa con el negocio.** El perfil (fibra, mes a mes, clientes nuevos) sugiere una campaña de captación reciente.
4. **Conseguir etiquetas reales** de una muestra del lote de producción para medir Precision y Recall. Recién con eso decidir si recalibrar los umbrales o reentrenar con datos recientes.
5. **Seguir el porcentaje de clientes en HIGH** como indicador en cada lote nuevo, y revisar si se aleja mucho de la referencia.

## Limitaciones

- El lote de producción no tiene `Churn`: no se pueden calcular Accuracy, Precision, Recall ni F1.
- Es un único lote, comparado una vez. No muestra si el cambio es puntual o una tendencia.
- Los umbrales de drift (0,1) son los que Evidently usa por defecto, no fueron ajustados al negocio.
- No se evaluó la calibración de las probabilidades. Como el modelo se entrenó con `class_weight="balanced"`, no se asume que representen tasas reales de abandono, y se comparan de forma relativa entre referencia y producción.

## Cómo reproducirlo

Desde la raíz del proyecto, con los datos y el modelo descargados con DVC:

```bash
python -m dvc pull data/raw/customer_churn_historical.csv.dvc data/production/customer_churn_current.csv.dvc models/churn_pipeline.joblib.dvc
python -m monitoring.analizar_drift
python -m monitoring.describir_cambios
python -m monitoring.comparar_predicciones
```

Archivos que se generan en `monitoring/reports/`:

| Archivo | Script | Contenido |
|---|---|---|
| `drift_report.html` | `analizar_drift` | Reporte visual de Evidently (no se versiona: pesa 3,4 MB y se regenera) |
| `drift_report.json` | `analizar_drift` | Resultado completo del reporte |
| `drift_por_variable.csv` | `analizar_drift` | Resumen de drift por variable |
| `cambios_numericas.csv` | `describir_cambios` | Media y mediana de las variables numéricas |
| `cambios_categoricas.csv` | `describir_cambios` | Porcentaje de clientes por categoría |
| `churn_por_perfil.csv` | `describir_cambios` | Tasa de churn por perfil en entrenamiento |
| `comparacion_predicciones.csv` | `comparar_predicciones` | Comparación de las predicciones del modelo |

El análisis se ejecutó dos veces, el 5 y el 6 de diciembre, con resultados idénticos en `drift_por_variable.csv`.

## Relación con el resto del proyecto

- **Observabilidad de la API** ([api_testing_observabilidad.md](api_testing_observabilidad.md)): mide si el servicio responde, cuánto tarda y cuántos errores tiene. Este documento mide si los datos y las predicciones siguen siendo como los de entrenamiento. Son complementarios.
- **Reproducibilidad** ([reproducibilidad.md](reproducibilidad.md)): el lote de producción se versiona con DVC, igual que el histórico y el modelo.
- **Operación** ([runbook.md](runbook.md)): los tres comandos de monitoreo se pueden ejecutar con cada lote nuevo.
- **Próximo paso:** en un sistema real, el lote a monitorear saldría de las predicciones registradas por la API desplegada.