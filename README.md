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
git clone https://github.com/Luisat2Eduardo/Mikrotik-fichas.git
cd Mikrotik-fichas
bash instalar_linux.sh
```

El script instala las dependencias, crea el acceso "Wifi Papelería" en el menú y configura el arranque automático de la app y del vigilante.

Los datos de conexión se guardan en `~/.config/MiPapeleria/GeneradorHotspot.conf` y el registro de fichas en `~/.local/share/MikroFichas/fichas.db`.
