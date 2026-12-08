import time
import subprocess
from PyQt6.QtCore import QSettings  # Usamos QSettings para jalar las llaves ya guardadas


def enviar_alerta_windows(titulo, mensaje):
    """Lanza la notificación nativa de Windows de forma 100% invisible"""
    try:
        comando_ps = (
            f"[void] [System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms'); "
            f"$objNotifyIcon = New-Object System.Windows.Forms.NotifyIcon; "
            f"$objNotifyIcon.Icon = [System.Drawing.SystemIcons]::Warning; "
            f"$objNotifyIcon.BalloonTipText = '{mensaje}'; "
            f"$objNotifyIcon.BalloonTipTitle = '{titulo}'; "
            f"$objNotifyIcon.Visible = $True; "
            f"$objNotifyIcon.ShowBalloonTip(5000)"
        )
        subprocess.run(["powershell", "-Command", comando_ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       shell=True)
    except Exception:
        pass  # En un demonio invisible los errores lógicos se manejan en silencio


def vigilar_enlace_mikrotik():
    # Accedemos de manera limpia a los mismos datos de conexión que usa la ventana
    config = QSettings("MiPapeleria", "GeneradorHotspot")

    while True:
        # Si la ventana todavía no ha sido configurada por primera vez, espera
        if not (config.contains("ip") and config.contains("user") and config.contains("pass")):
            time.sleep(10)
            continue

        router_ip = config.value("ip")
        router_user = config.value("user")
        router_pass = config.value("pass")

        try:
            import routeros_api
            # Intento de negociación rápido con el puerto de la API del hAP lite
            connection = routeros_api.RouterOsApiPool(
                router_ip, username=router_user, password=router_pass, port=8728, plaintext_login=True
            )
            api = connection.get_api()
            # Si logra pedir la lista de usuarios, el puente de red está sano
            api.get_resource('/ip/hotspot/user').get()
            connection.disconnect()

        except Exception:
            # ¡Alerta roja! El guardián detectó una anomalía en el cable o en el hAP lite
            enviar_alerta_windows(
                "⚠️ Servidor Wi-Fi Desconectado",
                "El demonio de red no puede comunicarse con el MikroTik. Verifique los cables."
            )

        # Frecuencia de muestreo: Inspecciona el hardware cada 30 segundos
        time.sleep(30)


if __name__ == "__main__":
    vigilar_enlace_mikrotik()