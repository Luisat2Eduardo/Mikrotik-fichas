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
  credenciales.py    Datos de conexión guardados en el registro de Windows
  alertas.py         Notificaciones de Windows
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
