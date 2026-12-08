"""
Registro de fichas entregadas en SQLite.
Windows: %APPDATA%\\MikroFichas\\fichas.db
Linux:   ~/.local/share/MikroFichas/fichas.db
"""
import os
import sqlite3
import sys
from datetime import datetime

from . import config


def ruta_base_datos():
    if sys.platform.startswith("win"):
        base = os.getenv("APPDATA") or os.path.expanduser("~")
    else:
        base = os.getenv("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    carpeta = os.path.join(base, "MikroFichas")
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
