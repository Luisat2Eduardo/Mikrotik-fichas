"""Lógica del demonio: revisa el router y avisa solo cuando cambia de estado."""
import time

from . import config
from .alertas import enviar_alerta_windows
from .credenciales import CredencialesRouter
from .router import router_responde


def vigilar_enlace_mikrotik():
    credenciales = CredencialesRouter()
    estaba_conectado = True  # Así, si arranca sin router, avisa de inmediato

    while True:
        # Si la app todavía no ha sido configurada por primera vez, espera
        if not credenciales.existen():
            time.sleep(10)
            continue

        conectado = router_responde(*credenciales.obtener())

        if estaba_conectado and not conectado:
            enviar_alerta_windows(
                "Servidor Wi-Fi Desconectado",
                "No hay comunicación con el MikroTik. Verifique los cables y la energía del router.",
                icono="Warning"
            )
        elif not estaba_conectado and conectado:
            enviar_alerta_windows(
                "Servidor Wi-Fi Restablecido",
                "La comunicación con el MikroTik volvió a la normalidad."
            )

        estaba_conectado = conectado
        time.sleep(config.SEGUNDOS_ENTRE_REVISIONES)
