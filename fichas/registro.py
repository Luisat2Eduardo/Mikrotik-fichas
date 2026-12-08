"""Registro de fichas entregadas en SQLite (%APPDATA%\\MikroFichas\\fichas.db)."""
import os
import sqlite3
from datetime import datetime

from . import config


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

    def registrar(self, usuario, perfil=config.PERFIL_FICHA):
        with sqlite3.connect(self.ruta) as con:
            con.execute("INSERT INTO fichas (fecha, usuario, perfil) VALUES (?, ?, ?)",
                        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), usuario, perfil))

    def contar_hoy(self):
        hoy = datetime.now().strftime("%Y-%m-%d")
        with sqlite3.connect(self.ruta) as con:
            return con.execute("SELECT COUNT(*) FROM fichas WHERE fecha LIKE ?", (hoy + "%",)).fetchone()[0]
