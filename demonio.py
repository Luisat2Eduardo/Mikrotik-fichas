"""Punto de entrada del demonio que vigila la conexión con el MikroTik."""
from fichas.vigilante import vigilar_enlace_mikrotik

if __name__ == "__main__":
    vigilar_enlace_mikrotik()
