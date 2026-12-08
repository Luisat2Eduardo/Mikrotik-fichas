import sys
import os
import secrets
import sqlite3
import subprocess
from datetime import datetime, timedelta

# Librerías de PyQt6
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QMessageBox, QStackedWidget)
from PyQt6.QtCore import Qt, QTimer, QSettings, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QIcon

# -----------------------------------------------------------------------------
# CONFIGURACIÓN GENERAL
# -----------------------------------------------------------------------------
PERFIL_FICHA = '10m_Corrido'
TIEMPO_FICHA = '00:10:00'
PREFIJO_COMENTARIO = 'App PyQt6 | '
FORMATO_FECHA = '%Y-%m-%d %H:%M'
HORAS_ABANDONO = 24      # Fichas sin usar se borran después de este tiempo
SEGUNDOS_BLOQUEO = 10    # Espera entre una ficha y otra

# Caracteres fáciles de dictar: sin i, l, o (se confunden con 1, 0) ni 0 y 1
LETRAS_USUARIO = 'abcdefghjkmnpqrstuvwxyz'
DIGITOS_CONTRASENA = '23456789'
LARGO_USUARIO = 4
LARGO_CONTRASENA = 4

ESTILO_BOTON_VERDE = "background-color: #2EA44F; color: white; padding: 15px; border-radius: 5px;"
ESTILO_BOTON_GRIS = "background-color: #A0A0A0; color: #E0E0E0; padding: 15px; border-radius: 5px;"
TEXTO_BOTON = "[ GENERAR ACCESO 10 MIN ]"


# 🛠️ TRUCO PARA PYINSTALLER: Encuentra archivos empaquetados dentro del .exe
def ruta_recurso(ruta_relativa):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, ruta_relativa)


# -----------------------------------------------------------------------------
# ALERTAS DE WINDOWS (notificación nativa vía PowerShell, sin ventana de consola)
# -----------------------------------------------------------------------------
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
        # Popen para no esperar a que termine; CREATE_NO_WINDOW evita el parpadeo de consola
        subprocess.Popen(["powershell", "-NoProfile", "-Command", comando_ps],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        print(f"Error al mandar alerta: {e}")


# -----------------------------------------------------------------------------
# REGISTRO DE FICHAS (SQLite en %APPDATA%\MikroFichas\fichas.db)
# -----------------------------------------------------------------------------
def ruta_base_datos():
    carpeta = os.path.join(os.getenv("APPDATA") or os.path.expanduser("~"), "MikroFichas")
    os.makedirs(carpeta, exist_ok=True)
    return os.path.join(carpeta, "fichas.db")


class RegistroFichas:
    def __init__(self, ruta=None):
        self.ruta = ruta or ruta_base_datos()
        with sqlite3.connect(self.ruta) as con:
            con.execute("""CREATE TABLE IF NOT EXISTS fichas (
                               id INTEGER PRIMARY KEY AUTOINCREMENT,
                               fecha TEXT NOT NULL,
                               usuario TEXT NOT NULL,
                               perfil TEXT NOT NULL)""")

    def registrar(self, usuario, perfil=PERFIL_FICHA):
        with sqlite3.connect(self.ruta) as con:
            con.execute("INSERT INTO fichas (fecha, usuario, perfil) VALUES (?, ?, ?)",
                        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), usuario, perfil))

    def contar_hoy(self):
        hoy = datetime.now().strftime("%Y-%m-%d")
        with sqlite3.connect(self.ruta) as con:
            return con.execute("SELECT COUNT(*) FROM fichas WHERE fecha LIKE ?", (hoy + "%",)).fetchone()[0]


# -----------------------------------------------------------------------------
# LÓGICA DEL ROUTER (sin interfaz gráfica, se ejecuta en un hilo aparte)
# -----------------------------------------------------------------------------
def generar_credenciales(nombres_existentes=()):
    while True:
        usuario = ''.join(secrets.choice(LETRAS_USUARIO) for _ in range(LARGO_USUARIO))
        if usuario not in nombres_existentes:
            break
    contrasena = ''.join(secrets.choice(DIGITOS_CONTRASENA) for _ in range(LARGO_CONTRASENA))
    return usuario, contrasena


def fecha_de_comentario(comentario):
    """Lee la fecha de creación guardada en el comentario de la ficha (o None si no tiene)."""
    if not comentario.startswith(PREFIJO_COMENTARIO):
        return None
    try:
        return datetime.strptime(comentario[len(PREFIJO_COMENTARIO):], FORMATO_FECHA)
    except ValueError:
        return None


def conectar_router(ip, usuario, contrasena):
    import routeros_api
    return routeros_api.RouterOsApiPool(ip, username=usuario, password=contrasena,
                                        port=8728, plaintext_login=True)


def probar_conexion(ip, usuario, contrasena):
    connection = conectar_router(ip, usuario, contrasena)
    try:
        connection.get_api()
    finally:
        connection.disconnect()
    return True


def crear_ficha(ip, usuario, contrasena):
    """Limpia fichas abandonadas, crea una ficha nueva y regresa (usuario, contraseña)."""
    connection = conectar_router(ip, usuario, contrasena)
    try:
        api = connection.get_api()
        hotspot_users = api.get_resource('/ip/hotspot/user')
        usuarios = hotspot_users.get()

        # 🧹 LIMPIEZA DE FICHAS ABANDONADAS
        # Las fichas usadas ya las borra el router (script On Logout del perfil 10m_Corrido).
        # Aquí solo se borran fichas que se dieron pero nadie usó en HORAS_ABANDONO horas.
        # OJO: el "uptime" de /ip/hotspot/user solo se actualiza al cerrar sesión, así que
        # no sirve para saber si una ficha está en uso; por eso se revisa /ip/hotspot/active.
        try:
            activos = {a.get('user') for a in api.get_resource('/ip/hotspot/active').get()}
            ahora = datetime.now()
            for u in usuarios:
                if u.get('profile') != PERFIL_FICHA or u.get('name') in activos:
                    continue
                creada = fecha_de_comentario(u.get('comment', ''))
                if creada and ahora - creada > timedelta(hours=HORAS_ABANDONO):
                    hotspot_users.remove(id=u.get('id'))
        except Exception as err_limpieza:
            print(f"Aviso de limpieza: {err_limpieza}")

        nuevo_usuario, nueva_contrasena = generar_credenciales({u.get('name') for u in usuarios})
        hotspot_users.add(
            name=nuevo_usuario,
            password=nueva_contrasena,
            profile=PERFIL_FICHA,
            comment=f"{PREFIJO_COMENTARIO}{datetime.now().strftime(FORMATO_FECHA)}",
            limit_uptime=TIEMPO_FICHA
        )
        return nuevo_usuario, nueva_contrasena
    finally:
        connection.disconnect()


class Tarea(QThread):
    """Ejecuta una función en segundo plano para que la ventana no se congele."""
    exito = pyqtSignal(object)
    fallo = pyqtSignal(str)

    def __init__(self, funcion, *args):
        super().__init__()
        self.funcion = funcion
        self.args = args

    def run(self):
        try:
            self.exito.emit(self.funcion(*self.args))
        except Exception as e:
            self.fallo.emit(str(e))


# -----------------------------------------------------------------------------
# VENTANA PRINCIPAL
# -----------------------------------------------------------------------------
class VentanaManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Wifi Papeleria")
        self.setFixedSize(450, 370)

        # Carga el ícono directamente desde el interior del .exe
        self.setWindowIcon(QIcon(ruta_recurso("icono.ico")))

        # Inicialización de QSettings (Registro del Sistema Operativo)
        self.config = QSettings("MiPapeleria", "GeneradorHotspot")
        self.registro = RegistroFichas()
        self.tarea = None  # Referencia al hilo en curso

        # Contador para el bloqueo entre fichas
        self.tiempo_bloqueo = 0
        self.timer = QTimer()
        self.timer.timeout.connect(self.actualizar_contador_boton)

        # Usamos un StackedWidget para cambiar entre la pantalla de conexión y el mostrador
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.pantalla_conexion = QWidget()
        self.pantalla_principal = QWidget()

        self.crear_pantalla_conexion()
        self.crear_pantalla_principal()

        self.stack.addWidget(self.pantalla_conexion)
        self.stack.addWidget(self.pantalla_principal)

        if self.hay_configuracion():
            self.stack.setCurrentWidget(self.pantalla_principal)
        else:
            self.mostrar_configuracion()

    def hay_configuracion(self):
        return all(self.config.contains(k) for k in ("ip", "user", "pass"))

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
        self.btn_validar = QPushButton("Validar y Guardar")
        self.btn_validar.setFixedWidth(280)
        self.btn_validar.setStyleSheet("background-color: #0078D4; color: white; font-weight: bold; padding: 8px;")
        self.btn_validar.clicked.connect(self.guardar_y_conectar)
        layout.addWidget(self.btn_validar)

        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setFixedWidth(280)
        self.btn_cancelar.clicked.connect(lambda: self.stack.setCurrentWidget(self.pantalla_principal))
        layout.addWidget(self.btn_cancelar)

        self.pantalla_conexion.setLayout(layout)

    def mostrar_configuracion(self):
        # Rellena con lo guardado para no reescribir todo; la contraseña se deja vacía
        self.txt_ip.setText(self.config.value("ip", ""))
        self.txt_user.setText(self.config.value("user", ""))
        self.txt_pass.clear()
        self.btn_cancelar.setVisible(self.hay_configuracion())
        self.stack.setCurrentWidget(self.pantalla_conexion)

    def guardar_y_conectar(self):
        ip = self.txt_ip.text().strip()
        user = self.txt_user.text().strip()
        pwd = self.txt_pass.text()

        if not ip or not user or not pwd:
            QMessageBox.warning(self, "Campos Vacíos", "Por favor llena todos los campos.")
            return

        self.btn_validar.setEnabled(False)
        self.btn_validar.setText("Conectando...")

        def al_terminar(_):
            self.config.setValue("ip", ip)
            self.config.setValue("user", user)
            self.config.setValue("pass", pwd)
            self.restaurar_boton_validar()
            QMessageBox.information(self, "Éxito", "Conexión exitosa con el hAP lite.")
            self.stack.setCurrentWidget(self.pantalla_principal)

        def al_fallar(error):
            self.restaurar_boton_validar()
            QMessageBox.critical(self, "Error de Conexión",
                                 f"No se pudo hablar con el router por la API.\nDetalle: {error}")

        self.ejecutar_en_segundo_plano(probar_conexion, (ip, user, pwd), al_terminar, al_fallar)

    def restaurar_boton_validar(self):
        self.btn_validar.setEnabled(True)
        self.btn_validar.setText("Validar y Guardar")

    # -------------------------------------------------------------------------
    # VENTANA 2: PANEL DEL MOSTRADOR
    # -------------------------------------------------------------------------
    def crear_pantalla_principal(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(30, 20, 30, 20)

        self.lbl_estado_boton = QLabel("Listo para generar un nuevo usuario")
        self.lbl_estado_boton.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        self.lbl_estado_boton.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_estado_boton.setStyleSheet("color: #2EA44F; margin-bottom: 2px;")
        layout.addWidget(self.lbl_estado_boton)

        self.btn_generar = QPushButton(TEXTO_BOTON)
        self.btn_generar.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.btn_generar.setStyleSheet(ESTILO_BOTON_VERDE)
        self.btn_generar.clicked.connect(self.inyectar_ficha_mikrotik)
        layout.addWidget(self.btn_generar)
        layout.addSpacing(15)

        estilo_dato = "border: 1px solid #CCC; padding: 10px; background-color: #F9F9F9;"

        self.lbl_usuario = QLabel("USUARIO: ----")
        self.lbl_usuario.setFont(QFont("Consolas", 22, QFont.Weight.Bold))
        self.lbl_usuario.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_usuario.setStyleSheet(estilo_dato)
        layout.addWidget(self.lbl_usuario)

        self.lbl_pass = QLabel("CONTRASEÑA: ----")
        self.lbl_pass.setFont(QFont("Consolas", 22, QFont.Weight.Bold))
        self.lbl_pass.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_pass.setStyleSheet(estilo_dato)
        layout.addWidget(self.lbl_pass)
        layout.addSpacing(15)

        self.lbl_contador = QLabel()
        self.lbl_contador.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        self.lbl_contador.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_contador.setStyleSheet("color: #555;")
        layout.addWidget(self.lbl_contador)
        self.actualizar_contador_fichas()

        layout.addStretch()

        fila_config = QHBoxLayout()
        fila_config.addStretch()
        btn_config = QPushButton("⚙ Configurar router")
        btn_config.setStyleSheet("padding: 4px 10px;")
        btn_config.clicked.connect(self.mostrar_configuracion)
        fila_config.addWidget(btn_config)
        layout.addLayout(fila_config)

        self.pantalla_principal.setLayout(layout)

    def actualizar_contador_fichas(self):
        try:
            total = self.registro.contar_hoy()
            self.lbl_contador.setText(f"Fichas entregadas hoy: {total}")
        except Exception as e:
            self.lbl_contador.setText("Fichas entregadas hoy: --")
            print(f"Error leyendo el registro: {e}")

    def inyectar_ficha_mikrotik(self):
        self.btn_generar.setEnabled(False)
        self.lbl_estado_boton.setText("Procesando en hAP lite...")
        self.lbl_estado_boton.setStyleSheet("color: #0078D4; font-weight: bold;")

        datos = (self.config.value("ip"), self.config.value("user"), self.config.value("pass"))
        self.ejecutar_en_segundo_plano(crear_ficha, datos, self.ficha_creada, self.ficha_fallida)

    def ficha_creada(self, resultado):
        nuevo_usuario, nueva_contrasena = resultado
        self.lbl_usuario.setText(f"USUARIO: {nuevo_usuario}")
        self.lbl_pass.setText(f"CONTRASEÑA: {nueva_contrasena}")

        try:
            self.registro.registrar(nuevo_usuario)
        except Exception as e:
            print(f"No se pudo registrar la ficha: {e}")
        self.actualizar_contador_fichas()

        self.tiempo_bloqueo = SEGUNDOS_BLOQUEO
        self.lbl_estado_boton.setText(f"Ficha creada. Podrá generar otra en: {self.tiempo_bloqueo}s")
        self.lbl_estado_boton.setStyleSheet("color: #D32F2F; font-weight: bold;")
        self.btn_generar.setText("[ BOTÓN BLOQUEADO ]")
        self.btn_generar.setStyleSheet(ESTILO_BOTON_GRIS)
        self.timer.start(1000)

    def ficha_fallida(self, error):
        self.lbl_estado_boton.setText("Error de conexión")
        self.lbl_estado_boton.setStyleSheet("color: #D32F2F; font-weight: bold;")

        enviar_alerta_windows(
            "Fallo del Sistema de Fichas",
            "El router hAP lite rechazó la petición API o se encuentra desconectado.",
            icono="Error"
        )
        QMessageBox.critical(self, "Error de Inyección", f"El router rechazó la petición API.\nDetalle: {error}")
        self.habilitar_boton_generar()

    def actualizar_contador_boton(self):
        self.tiempo_bloqueo -= 1
        if self.tiempo_bloqueo > 0:
            self.lbl_estado_boton.setText(f"Ficha creada. Podrá generar otra en: {self.tiempo_bloqueo}s")
        else:
            self.timer.stop()
            self.habilitar_boton_generar()

    def habilitar_boton_generar(self):
        self.lbl_estado_boton.setText("Listo para generar un nuevo usuario")
        self.lbl_estado_boton.setStyleSheet("color: #2EA44F; font-weight: bold;")
        self.btn_generar.setEnabled(True)
        self.btn_generar.setText(TEXTO_BOTON)
        self.btn_generar.setStyleSheet(ESTILO_BOTON_VERDE)

    # -------------------------------------------------------------------------
    # HILOS
    # -------------------------------------------------------------------------
    def ejecutar_en_segundo_plano(self, funcion, args, al_terminar, al_fallar):
        self.tarea = Tarea(funcion, *args)
        self.tarea.exito.connect(al_terminar)
        self.tarea.fallo.connect(al_fallar)
        self.tarea.start()

    def closeEvent(self, event):
        # Espera a que termine una petición en curso para no cerrar a medias
        if self.tarea is not None and self.tarea.isRunning():
            self.tarea.wait(5000)
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    ventana = VentanaManager()
    ventana.show()
    sys.exit(app.exec())
