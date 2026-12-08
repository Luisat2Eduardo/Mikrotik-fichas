"""Notificaciones nativas de Windows vía PowerShell, sin ventana de consola."""
import subprocess


def enviar_alerta_windows(titulo, mensaje, icono="Information"):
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
    try:
        # Popen para no esperar; CREATE_NO_WINDOW evita el parpadeo de consola
        subprocess.Popen(["powershell", "-NoProfile", "-Command", comando_ps],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        print(f"Error al mandar alerta: {e}")
