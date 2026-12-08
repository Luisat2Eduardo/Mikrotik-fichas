"""Interfaz gráfica (PyQt6). Solo muestra datos y delega la lógica a los otros módulos."""
import os
import sys

from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QMessageBox, QStackedWidget)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QIcon

from . import config, router
from .alertas import enviar_alerta
from .credenciales import CredencialesRouter
from .registro import RegistroFichas

ESTILO_BOTON_VERDE = "background-color: #2EA44F; color: white; padding: 15px; border-radius: 5px;"
ESTILO_BOTON_GRIS = "background-color: #A0A0A0; color: #E0E0E0; padding: 15px; border-radius: 5px;"
TEXTO_BOTON = "[ GENERAR ACCESO 10 MIN ]"


def fuente_monoespaciada():
    """Consolas en Windows; en Linux usa la monoespaciada del sistema (p. ej. DejaVu Sans Mono)."""
    fuente = QFont("Consolas", 22, QFont.Weight.Bold)
    fuente.setStyleHint(QFont.StyleHint.Monospace)
    return fuente


# 🛠️ TRUCO PARA PYINSTALLER: Encuentra archivos empaquetados dentro del .exe
def ruta_recurso(ruta_relativa):
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, ruta_relativa)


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

        # Datos de conexión guardados (registro de Windows o ~/.config en Linux)
        self.credenciales = CredencialesRouter()
        self.registro = RegistroFichas()
        self.tarea = None  # Hilo de la petición en curso (ficha o configuración)
        self.tarea_limpieza = None  # Hilo de la limpieza periódica

        # Limpieza automática de fichas abandonadas cada MINUTOS_ENTRE_LIMPIEZAS
        self.timer_limpieza = QTimer()
        self.timer_limpieza.timeout.connect(self.limpiar_fichas_abandonadas)
        self.timer_limpieza.start(config.MINUTOS_ENTRE_LIMPIEZAS * 60 * 1000)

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

        if self.credenciales.existen():
            self.stack.setCurrentWidget(self.pantalla_principal)
        else:
            self.mostrar_configuracion()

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
        ip, usuario, _ = self.credenciales.obtener()
        self.txt_ip.setText(ip)
        self.txt_user.setText(usuario)
        self.txt_pass.clear()
        self.btn_cancelar.setVisible(self.credenciales.existen())
        self.stack.setCurrentWidget(self.pantalla_conexion)

    def guardar_y_conectar(self):
        ip = self.txt_ip.text().strip()
        user = self.txt_user.text().strip()
        pwd = self.txt_pass.text()

        if self.ocupado():
            return
        if not ip or not user or not pwd:
            QMessageBox.warning(self, "Campos Vacíos", "Por favor llena todos los campos.")
            return

        self.btn_validar.setEnabled(False)
        self.btn_validar.setText("Conectando...")

        def al_terminar(_):
            self.credenciales.guardar(ip, user, pwd)
            self.restaurar_boton_validar()
            QMessageBox.information(self, "Éxito", "Conexión exitosa con el hAP lite.")
            self.stack.setCurrentWidget(self.pantalla_principal)

        def al_fallar(error):
            self.restaurar_boton_validar()
            QMessageBox.critical(self, "Error de Conexión",
                                 f"No se pudo hablar con el router por la API.\nDetalle: {error}")

        self.ejecutar_en_segundo_plano(router.probar_conexion, (ip, user, pwd), al_terminar, al_fallar)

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
        self.lbl_usuario.setFont(fuente_monoespaciada())
        self.lbl_usuario.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_usuario.setStyleSheet(estilo_dato)
        layout.addWidget(self.lbl_usuario)

        self.lbl_pass = QLabel("CONTRASEÑA: ----")
        self.lbl_pass.setFont(fuente_monoespaciada())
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
        self.btn_config = QPushButton("⚙ Configurar router")
        self.btn_config.setStyleSheet("padding: 4px 10px;")
        self.btn_config.clicked.connect(self.mostrar_configuracion)
        fila_config.addWidget(self.btn_config)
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
        # Si ya hay una petición en curso, se ignora el clic
        if self.ocupado():
            return
        self.btn_generar.setEnabled(False)
        self.btn_generar.setText("[ PROCESANDO... ]")
        self.btn_generar.setStyleSheet(ESTILO_BOTON_GRIS)
        self.btn_config.setEnabled(False)
        self.lbl_estado_boton.setText("Procesando en hAP lite...")
        self.lbl_estado_boton.setStyleSheet("color: #0078D4; font-weight: bold;")

        datos = self.credenciales.obtener()
        self.ejecutar_en_segundo_plano(router.crear_ficha, datos, self.ficha_creada, self.ficha_fallida)

    def ficha_creada(self, resultado):
        self.btn_config.setEnabled(True)
        nuevo_usuario, nueva_contrasena = resultado
        self.lbl_usuario.setText(f"USUARIO: {nuevo_usuario}")
        self.lbl_pass.setText(f"CONTRASEÑA: {nueva_contrasena}")

        try:
            self.registro.registrar(nuevo_usuario)
        except Exception as e:
            print(f"No se pudo registrar la ficha: {e}")
        self.actualizar_contador_fichas()

        self.tiempo_bloqueo = config.SEGUNDOS_BLOQUEO
        self.lbl_estado_boton.setText(f"Ficha creada. Podrá generar otra en: {self.tiempo_bloqueo}s")
        self.lbl_estado_boton.setStyleSheet("color: #D32F2F; font-weight: bold;")
        self.btn_generar.setText("[ BOTÓN BLOQUEADO ]")
        self.btn_generar.setStyleSheet(ESTILO_BOTON_GRIS)
        self.timer.start(1000)

    def ficha_fallida(self, error):
        self.btn_config.setEnabled(True)
        self.lbl_estado_boton.setText("Error de conexión")
        self.lbl_estado_boton.setStyleSheet("color: #D32F2F; font-weight: bold;")

        enviar_alerta(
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
    def limpiar_fichas_abandonadas(self):
        # Se salta la vuelta si falta configuración, si hay otra limpieza o si se está creando una ficha
        if not self.credenciales.existen() or self.ocupado():
            return
        if self.tarea_limpieza is not None and self.tarea_limpieza.isRunning():
            return
        self.tarea_limpieza = Tarea(router.limpiar, *self.credenciales.obtener())
        self.tarea_limpieza.fallo.connect(lambda error: print(f"Aviso de limpieza: {error}"))
        self.tarea_limpieza.start()

    def ocupado(self):
        return self.tarea is not None and self.tarea.isRunning()

    def ejecutar_en_segundo_plano(self, funcion, args, al_terminar, al_fallar):
        self.tarea = Tarea(funcion, *args)
        self.tarea.exito.connect(al_terminar)
        self.tarea.fallo.connect(al_fallar)
        self.tarea.start()

    def closeEvent(self, event):
        # Espera a que termine una petición en curso para no cerrar a medias
        if self.ocupado():
            self.tarea.wait(5000)
        if self.tarea_limpieza is not None and self.tarea_limpieza.isRunning():
            self.tarea_limpieza.wait(5000)
        super().closeEvent(event)
