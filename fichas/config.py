"""Constantes de la aplicación. Cambia aquí los valores del negocio."""

# Perfil y duración de las fichas en el Hotspot del MikroTik
PERFIL_FICHA = '10m_Corrido'
TIEMPO_FICHA = '00:10:00'

# Comentario que se guarda en cada ficha (incluye la fecha de creación)
PREFIJO_COMENTARIO = 'App PyQt6 | '
FORMATO_FECHA = '%Y-%m-%d %H:%M'

# Fichas que nadie usó se borran después de este tiempo (en minutos)
MINUTOS_ABANDONO = 30

# Cada cuánto revisa la app si hay fichas abandonadas (en minutos)
MINUTOS_ENTRE_LIMPIEZAS = 5

# Espera en segundos entre una ficha y otra
SEGUNDOS_BLOQUEO = 10

# Caracteres fáciles de dictar: sin i, l, o (se confunden con 1, 0) ni 0 y 1
LETRAS_USUARIO = 'abcdefghjkmnpqrstuvwxyz'
DIGITOS_CONTRASENA = '23456789'
LARGO_USUARIO = 4
LARGO_CONTRASENA = 4

# Conexión a la API del router
PUERTO_API = 8728

# Dónde se guardan los datos de conexión en el registro de Windows (QSettings)
ORGANIZACION_CONFIG = "MiPapeleria"
APLICACION_CONFIG = "GeneradorHotspot"

# Vigilancia del demonio
SEGUNDOS_ENTRE_REVISIONES = 30
