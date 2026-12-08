import time
import subprocess
from PyQt6.QtCore import QSettings  # Usamos QSettings para jalar las llaves ya guardadas

SEGUNDOS_ENTRE_REVISIONES = 30


def enviar_alerta_windows(titulo, mensaje, icono="Warning"):
    """Lanza la notificación nativa de Windows sin abrir ventana de consola"""
    titulo = titulo.replace("'", "''")
    mensaje = mensaje.replace("'", "''")
    comando_ps = (
        "[void] [System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms'); "
        "$n = New-Object System.Windows.Forms.NotifyIcon; "
        f"$n.Icon = [System.Drawing.SystemIcons]::{icono}; "
        f"$n.BalloonTipText = '{mensaje}'; "
        f"$n.BalloonTipTitle = '{titulo}'; "
        "$n.Visible = $True; "
        "$n.ShowBalloonTip(5000); Start-Sleep -Seconds 6; $n.Dispose()"
    )
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-Command", comando_ps],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        pass  # En un demonio invisible los errores se manejan en silencio


def router_responde(ip, usuario, contrasena):
    """True si el MikroTik contesta por la API y puede leer la lista de fichas."""
    try:
        import routeros_api
        connection = routeros_api.RouterOsApiPool(
            ip, username=usuario, password=contrasena, port=8728, plaintext_login=True
        )
        try:
            connection.get_api().get_resource('/ip/hotspot/user').get()
        finally:
            connection.disconnect()
        return True
    except Exception:
        return False


def vigilar_enlace_mikrotik():
    config = QSettings("MiPapeleria", "GeneradorHotspot")
    estaba_conectado = True  # Así, si arranca sin router, avisa de inmediato

    while True:
        config.sync()  # Relee el registro por si se cambió la configuración en la app

        # Si la app todavía no ha sido configurada por primera vez, espera
        if not (config.contains("ip") and config.contains("user") and config.contains("pass")):
            time.sleep(10)
            continue

        conectado = router_responde(config.value("ip"), config.value("user"), config.value("pass"))

        # Solo avisa cuando cambia el estado, no en cada revisión
        if estaba_conectado and not conectado:
            enviar_alerta_windows(
                "Servidor Wi-Fi Desconectado",
                "No hay comunicación con el MikroTik. Verifique los cables y la energía del router."
            )
        elif not estaba_conectado and conectado:
            enviar_alerta_windows(
                "Servidor Wi-Fi Restablecido",
                "La comunicación con el MikroTik volvió a la normalidad.",
                icono="Information"
            )

        estaba_conectado = conectado
        time.sleep(SEGUNDOS_ENTRE_REVISIONES)


if __name__ == "__main__":
    vigilar_enlace_mikrotik()
