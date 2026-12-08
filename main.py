"""Punto de entrada de la app del mostrador."""
import sys

from PyQt6.QtWidgets import QApplication

from fichas.vista import VentanaManager


def main():
    app = QApplication(sys.argv)
    ventana = VentanaManager()
    ventana.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
