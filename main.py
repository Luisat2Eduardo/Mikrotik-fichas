import sys
import os
import random
import string
import qrcode
import subprocess
from io import BytesIO
from datetime import datetime, timedelta
from PIL import Image

# Librerías de PyQt6
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QMessageBox, QStackedWidget)
from PyQt6.QtCore import Qt, QTimer, QSettings
from PyQt6.QtGui import QFont, QPixmap, QImage, QIcon


# 🛠️ TRUCO PARA PYINSTALLER: Encuentra archivos empaquetados dentro del .exe
def ruta_recurso(ruta_relativa):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, ruta_relativa)


PERFIL_FICHA = '10m_Corrido'
PREFIJO_COMENTARIO = 'App PyQt6 | '
FORMATO_FECHA = '%Y-%m-%d %H:%M'
HORAS_ABANDONO = 24  # Fichas sin usar se borran después de este tiempo


def fecha_de_comentario(comentario):
    """Lee la fecha de creación guardada en el comentario de la ficha (o None si no tiene)."""
    if not comentario.startswith(PREFIJO_COMENTARIO):
        return None
    try:
        return datetime.strptime(comentario[len(PREFIJO_COMENTARIO):], FORMATO_FECHA)
    except ValueError:
        return None


class VentanaManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Wifi Papeleria")
        self.setFixedSize(450, 600)

        # Carga el ícono directamente desde el interior del .exe
        self.setWindowIcon(QIcon(ruta_recurso("icono.ico")))

        # Inicialización de QSettings (Registro del Sistema Operativo)
        self.config = QSettings("MiPapeleria", "GeneradorHotspot")

        # Contador para los 10 segundos de bloqueo
        self.tiempo_bloqueo = 0
        self.timer = QTimer()
        self.timer.timeout.connect(self.actualizar_contador_boton)

        # Usamos un StackedWidget para cambiar entre la pantalla de login y el mostrador
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        # Inicializar pantallas
        self.pantalla_conexion = QWidget()
        self.pantalla_principal = QWidget()

        self.crear_pantalla_conexion()
        self.crear_pantalla_principal()

        self.stack.addWidget(self.pantalla_conexion)
        self.stack.addWidget(self.pantalla_principal)

        # Verificar si existen los tres datos guardados en el registro interno
        if self.config.contains("ip") and self.config.contains("user") and self.config.contains("pass"):
            self.stack.setCurrentWidget(self.pantalla_principal)
        else:
            self.stack.setCurrentWidget(self.pantalla_conexion)

    # -------------------------------------------------------------------------
    # GUARDIÁN DE ALERTAS: Sistema nativo invisible vía PowerShell
    # -------------------------------------------------------------------------
    def enviar_alerta_windows(self, titulo, mensaje):
        """Muestra una notificación nativa de Windows usando PowerShell en segundo plano"""
        try:
            comando_ps = (
                f"[void] [System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms'); "
                f"$objNotifyIcon = New-Object System.Windows.Forms.NotifyIcon; "
                f"$objNotifyIcon.Icon = [System.Drawing.SystemIcons]::Information; "
                f"$objNotifyIcon.BalloonTipText = '{mensaje}'; "
                f"$objNotifyIcon.BalloonTipTitle = '{titulo}'; "
                f"$objNotifyIcon.Visible = $True; "
                f"$objNotifyIcon.ShowBalloonTip(5000)"
            )
            subprocess.run(["powershell", "-Command", comando_ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=True)
        except Exception as e:
            print(f"Error al mandar alerta: {e}")

    # -------------------------------------------------------------------------
    # VENTANA 1: CONFIGURACIÓN / CONEXIÓN
    # -------------------------------------------------------------------------
    def crear_pantalla_conexion(self):
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        titulo = QLabel("CONFIGURACIÓN DEL ROUTER")
        titulo.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(titulo)
        layout.addSpacing(20)

        self.txt_ip = QLineEdit()
        self.txt_ip.setPlaceholderText("IP (Ej: 192.168.88.1)")
        self.txt_ip.setFixedWidth(280)
        layout.addWidget(self.txt_ip)

        self.txt_user = QLineEdit()
        self.txt_user.setPlaceholderText("Usuario API (Ej: api_mostrador)")
        self.txt_user.setFixedWidth(280)
        layout.addWidget(self.txt_user)

        self.txt_pass = QLineEdit()
        self.txt_pass.setPlaceholderText("Contraseña API")
        self.txt_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_pass.setFixedWidth(280)
        layout.addWidget(self.txt_pass)

        layout.addSpacing(20)
        btn_validar = QPushButton("Validar y Guardar")
        btn_validar.setFixedWidth(280)
        btn_validar.setStyleSheet("background-color: #0078D4; color: white; font-weight: bold; padding: 8px;")
        btn_validar.clicked.connect(self.guardar_y_conectar)
        layout.addWidget(btn_validar)

        self.pantalla_conexion.setLayout(layout)

    def guardar_y_conectar(self):
        ip = self.txt_ip.text()
        user = self.txt_user.text()
        pwd = self.txt_pass.text()

        if not ip or not user or not pwd:
            QMessageBox.warning(self, "Campos Vacíos", "Por favor llena todos los campos.")
            return

        try:
            import routeros_api
            connection = routeros_api.RouterOsApiPool(ip, username=user, password=pwd, port=8728, plaintext_login=True)
            connection.get_api()
            connection.disconnect()

            self.config.setValue("ip", ip)
            self.config.setValue("user", user)
            self.config.setValue("pass", pwd)

            QMessageBox.information(self, "Éxito", "Conexión exitosa con el hAP lite.")
            self.stack.setCurrentWidget(self.pantalla_principal)

        except Exception as e:
            QMessageBox.critical(self, "Error de Conexión",
                                 f"No se pudo hablar con el router por la API.\nDetalle: {str(e)}")

    # -------------------------------------------------------------------------
    # VENTANA 2: PANEL DEL MOSTRADOR (GENERADOR + QR)
    # -------------------------------------------------------------------------
    def crear_pantalla_principal(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(30, 20, 30, 20)

        self.lbl_estado_boton = QLabel("Listo para generar un nuevo usuario")
        self.lbl_estado_boton.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        self.lbl_estado_boton.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_estado_boton.setStyleSheet("color: #2EA44F; margin-bottom: 2px;")
        layout.addWidget(self.lbl_estado_boton)

        self.btn_generar = QPushButton("[ GENERAR ACCESO 10 MIN ]")
        self.btn_generar.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.btn_generar.setStyleSheet("background-color: #2EA44F; color: white; padding: 15px; border-radius: 5px;")
        self.btn_generar.clicked.connect(self.inyectar_ficha_mikrotik)
        layout.addWidget(self.btn_generar)
        layout.addSpacing(15)

        self.lbl_usuario = QLabel("USUARIO: ----")
        self.lbl_usuario.setFont(QFont("Consolas", 22, QFont.Weight.Bold))
        self.lbl_usuario.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_usuario.setStyleSheet("border: 1px solid #CCC; padding: 10px; background-color: #F9F9F9;")
        layout.addWidget(self.lbl_usuario)

        self.lbl_pass = QLabel("CONTRASEÑA: ----")
        self.lbl_pass.setFont(QFont("Consolas", 22, QFont.Weight.Bold))
        self.lbl_pass.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_pass.setStyleSheet("border: 1px solid #CCC; padding: 10px; background-color: #F9F9F9;")
        layout.addWidget(self.lbl_pass)
        layout.addSpacing(15)

        lbl_info_qr = QLabel("Escanea para conectarte automáticamente:")
        lbl_info_qr.setFont(QFont("Arial", 11))
        lbl_info_qr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_info_qr)

        self.lbl_qr = QLabel("[ CÓDIGO QR ]")
        self.lbl_qr.setFixedSize(220, 220)
        self.lbl_qr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_qr.setStyleSheet("border: 2px dashed #AAA; background-color: #FFF;")

        qr_layout = QHBoxLayout()
        qr_layout.addStretch()
        qr_layout.addWidget(self.lbl_qr)
        qr_layout.addStretch()
        layout.addLayout(qr_layout)

        self.pantalla_principal.setLayout(layout)

    def inyectar_ficha_mikrotik(self):
        self.btn_generar.setEnabled(False)
        self.lbl_estado_boton.setText("Procesando en hAP lite...")
        self.lbl_estado_boton.setStyleSheet("color: #0078D4; font-weight: bold;")
        QApplication.processEvents()

        router_ip = self.config.value("ip")
        router_user = self.config.value("user")
        router_pass = self.config.value("pass")

        nuevo_usuario = ''.join(random.choice(string.ascii_lowercase) for _ in range(4))
        nueva_contrasena = ''.join(random.choice(string.digits) for _ in range(4))

        try:
            import routeros_api
            connection = routeros_api.RouterOsApiPool(router_ip, username=router_user, password=router_pass,
                                                      port=8728, plaintext_login=True)
            api = connection.get_api()
            hotspot_users = api.get_resource('/ip/hotspot/user')

            # 🧹 LIMPIEZA DE FICHAS ABANDONADAS
            # Las fichas usadas ya las borra el router (script On Logout del perfil 10m_Corrido).
            # Aquí solo se borran fichas que se vendieron pero nadie usó en HORAS_ABANDONO horas.
            # OJO: el "uptime" de /ip/hotspot/user solo se actualiza al cerrar sesión, así que
            # no sirve para saber si una ficha está en uso; por eso se revisa /ip/hotspot/active.
            try:
                activos = {a.get('user') for a in api.get_resource('/ip/hotspot/active').get()}
                ahora = datetime.now()
                for u in hotspot_users.get():
                    if u.get('profile') != PERFIL_FICHA or u.get('name') in activos:
                        continue
                    creada = fecha_de_comentario(u.get('comment', ''))
                    if creada and ahora - creada > timedelta(hours=HORAS_ABANDONO):
                        hotspot_users.remove(id=u.get('id'))
            except Exception as err_limpieza:
                print(f"Aviso de limpieza: {err_limpieza}")

            # Inyectar el nuevo usuario de forma limpia
            hotspot_users.add(
                name=nuevo_usuario,
                password=nueva_contrasena,
                profile=PERFIL_FICHA,
                comment=f"{PREFIJO_COMENTARIO}{datetime.now().strftime(FORMATO_FECHA)}",
                limit_uptime='00:10:00'
            )
            connection.disconnect()

            self.lbl_usuario.setText(f"USUARIO: {nuevo_usuario.lower()}")
            self.lbl_pass.setText(f"CONTRASEÑA: {nueva_contrasena}")

            # SSID exacto de tu red local
            texto_wifi_qr = "WIFI:S:Papeleria_Internet;T:nopass;P:;H:false;;"

            qr = qrcode.QRCode(version=1, box_size=10, border=1)
            qr.add_data(texto_wifi_qr)
            qr.make(fit=True)
            img_qr = qr.make_image(fill_color="black", back_color="white")
            img_qr = img_qr.resize((210, 210), Image.Resampling.NEAREST)

            buffer = BytesIO()
            img_qr.save(buffer, format="PNG")
            qimage = QImage.fromData(buffer.getvalue())
            pixmap = QPixmap.fromImage(qimage)
            self.lbl_qr.setPixmap(pixmap)

            self.tiempo_bloqueo = 10
            self.lbl_estado_boton.setText(f"Ficha creada. Podrá generar otra en: {self.tiempo_bloqueo}s")
            self.lbl_estado_boton.setStyleSheet("color: #D32F2F; font-weight: bold;")
            self.btn_generar.setText("[ BOTÓN BLOQUEADO ]")
            self.btn_generar.setStyleSheet(
                "background-color: #A0A0A0; color: #E0E0E0; padding: 15px; border-radius: 5px;")
            self.timer.start(1000)

        except Exception as e:
            self.lbl_estado_boton.setText("Error de conexión")
            self.lbl_estado_boton.setStyleSheet("color: #D32F2F; font-weight: bold;")

            # Lanza la alerta en la barra de tareas si falla la inyección
            self.enviar_alerta_windows(
                "🚨 Fallo del Sistema de Fichas",
                "El router hAP lite rechazó la petición API o se encuentra desconectado."
            )

            QMessageBox.critical(self, "Error de Inyección", f"El router rechazó la petición API.\nDetalle: {str(e)}")

            self.btn_generar.setEnabled(True)
            self.btn_generar.setText("[ GENERAR ACCESO 10 MIN ]")
            self.btn_generar.setStyleSheet(
                "background-color: #2EA44F; color: white; padding: 15px; border-radius: 5px;")

    def actualizar_contador_boton(self):
        self.tiempo_bloqueo -= 1
        if self.tiempo_bloqueo > 0:
            self.lbl_estado_boton.setText(f"Ficha creada. Podrá generar otra en: {self.tiempo_bloqueo}s")
        else:
            self.timer.stop()
            self.lbl_estado_boton.setText("Listo para generar un nuevo usuario")
            self.lbl_estado_boton.setStyleSheet("color: #2EA44F; font-weight: bold;")
            self.btn_generar.setEnabled(True)
            self.btn_generar.setText("[ GENERAR ACCESO 10 MIN ]")
            self.btn_generar.setStyleSheet(
                "background-color: #2EA44F; color: white; padding: 15px; border-radius: 5px;")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    ventana = VentanaManager()
    ventana.show()
    sys.exit(app.exec())