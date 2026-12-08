"""Datos de conexión al router guardados en el registro de Windows (QSettings)."""
from PyQt6.QtCore import QSettings

from . import config


class CredencialesRouter:
    def __init__(self):
        self._settings = QSettings(config.ORGANIZACION_CONFIG, config.APLICACION_CONFIG)

    def existen(self):
        self._settings.sync()
        return all(self._settings.contains(k) for k in ("ip", "user", "pass"))

    def obtener(self):
        """Regresa (ip, usuario, contraseña)."""
        self._settings.sync()
        return (self._settings.value("ip", ""), self._settings.value("user", ""),
                self._settings.value("pass", ""))

    def guardar(self, ip, usuario, contrasena):
        self._settings.setValue("ip", ip)
        self._settings.setValue("user", usuario)
        self._settings.setValue("pass", contrasena)
        self._settings.sync()
