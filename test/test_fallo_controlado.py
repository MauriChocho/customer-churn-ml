# Prueba que falla a proposito para verificar que el CI bloquea el build
# Solo existe en la rama feature/ci-fallo-controlado: no se mergea


def test_fallo_controlado():
    assert False, "Fallo controlado: el CI no debe construir la imagen"