"""Notificaciones del sistema: Windows (PowerShell) o Linux (notify-send)."""
import subprocess
import sys

# Icono -> (icono de Linux, urgencia de notify-send)
_ICONOS_LINUX = {
    "Information": ("dialog-information", "normal"),
    "Warning": ("dialog-warning", "critical"),
    "Error": ("dialog-error", "critical"),
}


def enviar_alerta(titulo, mensaje, icono="Information"):
    """Muestra una notificación nativa. icono: 'Information', 'Warning' o 'Error'."""
    try:
        if sys.platform.startswith("win"):
            _alerta_windows(titulo, mensaje, icono)
        else:
            _alerta_linux(titulo, mensaje, icono)
    except Exception as e:
        print(f"Error al mandar alerta: {e}")


def _alerta_linux(titulo, mensaje, icono):
    nombre_icono, urgencia = _ICONOS_LINUX.get(icono, _ICONOS_LINUX["Information"])
    subprocess.Popen(["notify-send", "-a", "Mikro-Fichas", "-u", urgencia, "-i", nombre_icono,
                      titulo, mensaje],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _alerta_windows(titulo, mensaje, icono):
    # En PowerShell una comilla simple dentro de '...' se escribe doble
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
    # Popen para no esperar; CREATE_NO_WINDOW evita el parpadeo de consola
    subprocess.Popen(["powershell", "-NoProfile", "-Command", comando_ps],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
