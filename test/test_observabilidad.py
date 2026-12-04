
# Pruebas de observabilidad de la API
# Verifican los logs, el request_id, la latencia y la version del modelo
# Se utiliza un pipeline falso para no depender del modelo real

import logging
from uuid import UUID

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.main as api


# Cliente valido: es el ejemplo predict_request_valid.json que entrego el profesor
CLIENTE_VALIDO = {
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
    "TotalCharges": 2865.88,
}


# Pipeline falso: devuelve siempre la misma prediccion y probabilidad
class PipelineFalso:
    def predict(self, X):
        return np.array([1])

    def predict_proba(self, X):
        return np.array([[0.2, 0.8]])


# Inicia la API con el pipeline falso y captura los logs de la aplicacion
@pytest.fixture
def client(monkeypatch, caplog):
    monkeypatch.setattr(api, "cargar_modelo", lambda: PipelineFalso())
    caplog.set_level(logging.INFO, logger="churn-api")

    with TestClient(api.app, raise_server_exceptions=False) as c:
        yield c


# Comprueba que exista un registro asociado a la respuesta HTTP
def verificar_log(caplog, respuesta, metodo, endpoint, nivel):
    request_id = respuesta.headers["X-Request-ID"]

    assert UUID(request_id).version == 4

    # Buscamos el registro de la solicitud mediante su identificador
    registros = [
        registro
        for registro in caplog.records
        if registro.name == "churn-api"
        and registro.getMessage().startswith(f"request_id={request_id} ")
    ]

    # Cada solicitud debe tener un unico registro de resultado
    assert len(registros) == 1

    registro = registros[0]
    mensaje = registro.getMessage()

    assert registro.levelno == nivel
    assert f"method={metodo}" in mensaje
    assert f"path={endpoint}" in mensaje
    assert f"status_code={respuesta.status_code}" in mensaje
    assert f"model_version={api.app.state.model_version}" in mensaje

    # La duracion debe estar expresada en milisegundos y no ser negativa
    duracion = float(mensaje.split("duration_ms=")[1].split()[0])
    assert duracion >= 0

    return mensaje


def test_log_prediccion_exitosa(client, caplog):
    respuesta = client.post("/predict", json=CLIENTE_VALIDO)

    assert respuesta.status_code == 200
    assert respuesta.json()["request_id"] == respuesta.headers["X-Request-ID"]

    verificar_log(caplog, respuesta, "POST", "/predict", logging.INFO)


def test_log_datos_invalidos(client, caplog):
    cliente = dict(CLIENTE_VALIDO, customerID="0000-TEST")

    respuesta = client.post("/predict", json=cliente)

    assert respuesta.status_code == 422

    verificar_log(caplog, respuesta, "POST", "/predict", logging.WARNING)


def test_log_modelo_no_disponible(client, caplog):
    api.app.state.pipeline = None

    respuesta = client.post("/predict", json=CLIENTE_VALIDO)

    assert respuesta.status_code == 503

    verificar_log(caplog, respuesta, "POST", "/predict", logging.ERROR)


def test_log_error_interno(client, caplog, monkeypatch):
    # Simulamos un error durante la inferencia
    def predecir_con_error(*args, **kwargs):
        raise RuntimeError("Fallo simulado del modelo")

    monkeypatch.setattr(api, "predecir", predecir_con_error)

    respuesta = client.post("/predict", json=CLIENTE_VALIDO)

    assert respuesta.status_code == 500

    verificar_log(caplog, respuesta, "POST", "/predict", logging.ERROR)

    # El log especifico del error debe contener el mismo request_id
    request_id = respuesta.headers["X-Request-ID"]
    assert f"Error al realizar la prediccion. request_id={request_id}" in caplog.text


def test_log_error_no_manejado(client, caplog, monkeypatch):
    # Simulamos una respuesta que no cumple el contrato de salida
    def predecir_con_probabilidad_invalida(*args, **kwargs):
        return {
            "prediction": "CHURN",
            "probability": 1.5,
            "risk_level": "HIGH",
            "model_version": "1",
        }

    monkeypatch.setattr(api, "predecir", predecir_con_probabilidad_invalida)

    respuesta = client.post("/predict", json=CLIENTE_VALIDO)

    assert respuesta.status_code == 500

    verificar_log(caplog, respuesta, "POST", "/predict", logging.ERROR)


def test_log_health(client, caplog):
    respuesta = client.get("/health")

    assert respuesta.status_code == 200

    verificar_log(caplog, respuesta, "GET", "/health", logging.INFO)


def test_logs_no_registran_datos_del_cliente(client, caplog):
    # Usamos un dato de prueba para comprobar que no aparezca en los logs
    cliente = dict(CLIENTE_VALIDO, customerID="DATO-PRIVADO-DE-PRUEBA")

    respuesta = client.post("/predict", json=cliente)

    assert respuesta.status_code == 422

    verificar_log(caplog, respuesta, "POST", "/predict", logging.WARNING)

    # Los logs de la aplicacion no deben contener el dato enviado
    registros = [
        registro.getMessage()
        for registro in caplog.records
        if registro.name == "churn-api"
    ]

    assert "DATO-PRIVADO-DE-PRUEBA" not in "\n".join(registros)
    assert "MonthlyCharges" not in "\n".join(registros)
    assert "TotalCharges" not in "\n".join(registros)
