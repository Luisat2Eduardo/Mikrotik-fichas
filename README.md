# Mikro-Fichas

App de mostrador para generar fichas gratuitas de WiFi (10 minutos) en un MikroTik hAP lite con Hotspot, para que los clientes de la papelería puedan enviar sus archivos por WhatsApp.

## Estructura

```
main.py              Punto de entrada de la app del mostrador
demonio.py           Punto de entrada del vigilante en segundo plano
fichas/
  config.py          Constantes (perfil, tiempos, caracteres, etc.)
  router.py          Comunicación con el MikroTik (crear y limpiar fichas)
  registro.py        Registro de fichas entregadas en SQLite
  credenciales.py    Datos de conexión (registro de Windows o ~/.config en Linux)
  alertas.py         Notificaciones (Windows o Linux)
  vigilante.py       Lógica del demonio (avisa cuando el router se cae o regresa)
  vista.py           Interfaz gráfica (PyQt6), sin lógica de negocio
z.py                 Organizador de fotos para impresión (herramienta aparte)
```

## Instalación

```
pip install -r requirements.txt
pyinstaller main.spec
pyinstaller demonio.spec
```

## Linux Mint

```
sudo apt install python3-venv libxcb-cursor0 libnotify-bin
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Los datos de conexión se guardan en `~/.config/MiPapeleria/GeneradorHotspot.conf` y el registro de fichas en `~/.local/share/MikroFichas/fichas.db`.
