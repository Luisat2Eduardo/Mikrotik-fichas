import sys
import os
import math
from PyQt6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QVBoxLayout,
                             QPushButton, QLabel, QLineEdit, QFileDialog,
                             QScrollArea, QMessageBox)
from PyQt6.QtGui import QPixmap, QImage
from PyQt6.QtCore import Qt
from PIL import Image


class OrganizadorFotosApp(QWidget):
    def __init__(self):
        super().__init__()
        self.rutas_imagenes = []
        self.paginas_temporales_pil = []
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("Organizador de Fotos para Impresión - Mostrador")
        self.resize(1100, 700)

        layout_principal = QHBoxLayout(self)

        # --- PANEL IZQUIERDO (CONTROLES) ---
        panel_izquierdo = QVBoxLayout()
        panel_izquierdo.setSpacing(20)
        panel_izquierdo.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.btn_cargar = QPushButton("Boton Cargar Imagenes")
        self.btn_cargar.setStyleSheet("padding: 10px; font-weight: bold;")
        self.btn_cargar.clicked.connect(self.cargar_imagenes)

        self.lbl_cuantas_por_hoja = QLabel("TextBox cuantas por hora (hoja):")
        self.txt_cuantas_por_hoja = QLineEdit()
        self.txt_cuantas_por_hoja.setPlaceholderText("Ej. 2, 3, 4, 6...")
        self.txt_cuantas_por_hoja.setStyleSheet("padding: 8px;")

        self.btn_preview = QPushButton("Boton Preview")
        self.btn_preview.setStyleSheet("padding: 10px; background-color: #e0e0e0;")
        self.btn_preview.clicked.connect(self.generar_preview)

        self.btn_guardar = QPushButton("Boton guardar PDF")
        self.btn_guardar.setStyleSheet("padding: 12px; font-weight: bold; background-color: #4CAF50; color: white;")
        self.btn_guardar.clicked.connect(self.guardar_pdf)

        panel_izquierdo.addWidget(self.btn_cargar)
        panel_izquierdo.addWidget(self.lbl_cuantas_por_hoja)
        panel_izquierdo.addWidget(self.txt_cuantas_por_hoja)
        panel_izquierdo.addWidget(self.btn_preview)
        panel_izquierdo.addStretch()
        panel_izquierdo.addWidget(self.btn_guardar)

        # --- PANEL DERECHO (PREVIEW CON SCROLLBAR) ---
        panel_derecho = QVBoxLayout()

        self.lbl_numero_imagenes = QLabel("Numero de imagenes: 0")
        self.lbl_numero_imagenes.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_numero_imagenes.setStyleSheet("font-size: 18px; font-weight: bold; margin-bottom: 5px;")

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("background-color: #9e9e9e;")

        self.contenedor_hojas = QWidget()
        self.layout_hojas = QVBoxLayout(self.contenedor_hojas)
        self.layout_hojas.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.layout_hojas.setSpacing(15)

        # El label inicial en gris
        self.lbl_inicial = QLabel("Carga imágenes y genera el Preview para ver el diseño")
        self.lbl_inicial.setStyleSheet("color: white; font-size: 14px; font-weight: bold; margin-top: 50px;")
        self.layout_hojas.addWidget(self.lbl_inicial)

        self.scroll_area.setWidget(self.contenedor_hojas)

        panel_derecho.addWidget(self.lbl_numero_imagenes)
        panel_derecho.addWidget(self.scroll_area, 1)

        layout_principal.addLayout(panel_izquierdo, 25)
        layout_principal.addLayout(panel_derecho, 75)

    def cargar_imagenes(self):
        archivos, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar Imágenes", "", "Imágenes (*.jpg *.jpeg *.png *.bmp *.webp)"
        )
        if archivos:
            self.rutas_imagenes = archivos
            self.lbl_numero_imagenes.setText(f"Numero de imagenes: {len(self.rutas_imagenes)}")

            # 🟢 CAMBIO VISUAL: Cambiar el texto a verde de éxito esperando indicaciones
            self.lbl_inicial.setText("Imágenes cargadas con éxito, esperando las indicaciones.")
            self.lbl_inicial.setStyleSheet(
                "color: #00FF00; font-size: 16px; font-weight: bold; margin-top: 50px; text-align: center;")

            QMessageBox.information(self, "Éxito", f"Se cargaron {len(self.rutas_imagenes)} imágenes correctamente.")

    def calcular_distribucion(self, cantidad_por_hoja):
        """Calcula columnas y filas optimizadas sin romper el límite por hoja."""
        if cantidad_por_hoja <= 1:
            return 1, 1
        if cantidad_por_hoja == 2:
            return 1, 2
        if cantidad_por_hoja == 3:
            return 1, 3  # Tres filas en una sola columna aprovecha mejor el formato vertical

        # Para 4 o más, buscamos una cuadrícula equilibrada
        columnas = math.ceil(math.sqrt(cantidad_por_hoja * 0.75))
        columnas = max(1, columnas)
        filas = math.ceil(cantidad_por_hoja / columnas)
        return columnas, filas

    def procesar_hojas(self):
        if not self.rutas_imagenes:
            QMessageBox.warning(self, "Error", "Primero debes cargar imágenes.")
            return False

        try:
            fotos_por_hoja = int(self.txt_cuantas_por_hoja.text())
            if fotos_por_hoja <= 0:
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "Error", "Ingresa un número válido de imágenes por hoja.")
            return False

        # Obtener la estructura de la cuadrícula
        columnas, filas = self.calcular_distribucion(fotos_por_hoja)

        # Configuración del Lienzo Carta a 300 DPI
        ancho_hoja, alto_hoja = 2550, 3300
        margen = 100
        ancho_util = ancho_hoja - (margen * 2)
        alto_util = alto_hoja - (margen * 2)

        ancho_cuadro = ancho_util // columnas
        alto_cuadro = alto_util // filas
        espacio_entre = int(ancho_cuadro * 0.04)

        ancho_foto = ancho_cuadro - espacio_entre
        alto_foto = alto_cuadro - espacio_entre

        self.paginas_temporales_pil = []
        total_fotos = len(self.rutas_imagenes)
        idx_foto = 0

        while idx_foto < total_fotos:
            lienzo = Image.new("RGB", (ancho_hoja, alto_hoja), "white")
            cambio_en_hoja = False

            # 🛠️ SOLUCIÓN AL BUG: Llevar un contador estricto por hoja para jamás pasarnos del límite del usuario
            fotos_insertadas_en_esta_hoja = 0

            for f in range(filas):
                for c in range(columnas):
                    # Si ya alcanzamos el límite estricto de fotos por hoja o no hay más fotos
                    if fotos_insertadas_en_esta_hoja >= fotos_por_hoja or idx_foto >= total_fotos:
                        break

                    ruta_img = self.rutas_imagenes[idx_foto]
                    try:
                        with Image.open(ruta_img) as img:
                            img = img.convert("RGB")
                            img_redimensionada = img.resize((ancho_foto, alto_foto), Image.Resampling.LANCZOS)

                            pos_x = margen + (c * ancho_cuadro) + (espacio_entre // 2)
                            pos_y = margen + (f * alto_cuadro) + (espacio_entre // 2)

                            lienzo.paste(img_redimensionada, (pos_x, pos_y))
                            cambio_en_hoja = True
                            fotos_insertadas_en_esta_hoja += 1
                    except Exception as e:
                        print(f"Error procesando {ruta_img}: {e}")

                    idx_foto += 1

                if fotos_insertadas_en_esta_hoja >= fotos_por_hoja:
                    break

            if cambio_en_hoja:
                self.paginas_temporales_pil.append(lienzo)

        return True

    def generar_preview(self):
        if self.procesar_hojas():
            # Limpiar mensajes anteriores
            while self.layout_hojas.count():
                item = self.layout_hojas.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()

            # Renderizar las hojas en el ScrollArea
            for i, lienzo_actual in enumerate(self.paginas_temporales_pil):
                preview_copia = lienzo_actual.copy()
                preview_copia.thumbnail((500, 650), Image.Resampling.LANCZOS)

                bytes_img = preview_copia.tobytes("raw", "RGB")
                q_img = QImage(bytes_img, preview_copia.width, preview_copia.height, QImage.Format.Format_RGB888)
                pixmap = QPixmap.fromImage(q_img)

                lbl_hoja = QLabel()
                lbl_hoja.setPixmap(pixmap)
                lbl_hoja.setStyleSheet("border: 2px solid #555555; background-color: white;")

                lbl_titulo_hoja = QLabel(f"--- Hoja {i + 1} ---")
                lbl_titulo_hoja.setStyleSheet("color: white; font-weight: bold; font-size: 12px;")
                lbl_titulo_hoja.setAlignment(Qt.AlignmentFlag.AlignCenter)

                self.layout_hojas.addWidget(lbl_titulo_hoja)
                self.layout_hojas.addWidget(lbl_hoja)

            total_hojas = len(self.paginas_temporales_pil)
            texto_hojas = 'Hoja' if total_hojas == 1 else 'Hojas'
            self.lbl_numero_imagenes.setText(
                f"Numero de imagenes: {len(self.rutas_imagenes)} ({total_hojas} {texto_hojas} en total)"
            )

    def guardar_pdf(self):
        if not self.paginas_temporales_pil:
            if not self.procesar_hojas():
                return

        ruta_guardar, _ = QFileDialog.getSaveFileName(
            self, "Guardar PDF Listo para Imprimir",
            os.path.join(os.path.expanduser("~"), "Desktop", "impresion_collage.pdf"),
            "Archivos PDF (*.pdf)"
        )

        if ruta_guardar:
            try:
                primera_hoja = self.paginas_temporales_pil[0]
                resto_hojas = self.paginas_temporales_pil[1:]
                primera_hoja.save(ruta_guardar, "PDF", save_all=True, append_images=resto_hojas)
                QMessageBox.information(self, "¡Completado!", f"PDF guardado con éxito en:\n{ruta_guardar}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo compilar el archivo PDF: {e}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    ventana = OrganizadorFotosApp()
    ventana.show()
    sys.exit(app.exec())