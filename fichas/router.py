"""Comunicación con el MikroTik por la API. No depende de la interfaz gráfica."""
import secrets
from datetime import datetime, timedelta

from . import config


def generar_credenciales(nombres_existentes=()):
    """Regresa (usuario, contraseña) aleatorios; el usuario no repite uno existente."""
    while True:
        usuario = ''.join(secrets.choice(config.LETRAS_USUARIO) for _ in range(config.LARGO_USUARIO))
        if usuario not in nombres_existentes:
            break
    contrasena = ''.join(secrets.choice(config.DIGITOS_CONTRASENA) for _ in range(config.LARGO_CONTRASENA))
    return usuario, contrasena


def comentario_para(fecha):
    return f"{config.PREFIJO_COMENTARIO}{fecha.strftime(config.FORMATO_FECHA)}"


def fecha_de_comentario(comentario):
    """Lee la fecha de creación guardada en el comentario de la ficha (o None si no tiene)."""
    if not comentario.startswith(config.PREFIJO_COMENTARIO):
        return None
    try:
        return datetime.strptime(comentario[len(config.PREFIJO_COMENTARIO):], config.FORMATO_FECHA)
    except ValueError:
        return None


def conectar(ip, usuario, contrasena):
    import routeros_api
    return routeros_api.RouterOsApiPool(ip, username=usuario, password=contrasena,
                                        port=config.PUERTO_API, plaintext_login=True)


def probar_conexion(ip, usuario, contrasena):
    """Lanza una excepción si no se puede entrar al router."""
    connection = conectar(ip, usuario, contrasena)
    try:
        connection.get_api()
    finally:
        connection.disconnect()
    return True


def router_responde(ip, usuario, contrasena):
    """True si el router contesta y puede leer la lista de fichas (para el demonio)."""
    try:
        connection = conectar(ip, usuario, contrasena)
        try:
            connection.get_api().get_resource('/ip/hotspot/user').get()
        finally:
            connection.disconnect()
        return True
    except Exception:
        return False


def limpiar_fichas_abandonadas(api, usuarios, ahora=None):
    """
    Borra fichas que se dieron pero nadie usó en MINUTOS_ABANDONO minutos.
    Las fichas usadas ya las borra el router (script On Logout del perfil).
    OJO: el "uptime" de /ip/hotspot/user solo se actualiza al cerrar sesión, así que
    no sirve para saber si una ficha está en uso; por eso se revisa /ip/hotspot/active.
    Regresa la lista de nombres borrados.
    """
    ahora = ahora or datetime.now()
    hotspot_users = api.get_resource('/ip/hotspot/user')
    activos = {a.get('user') for a in api.get_resource('/ip/hotspot/active').get()}
    borrados = []
    for u in usuarios:
        if u.get('profile') != config.PERFIL_FICHA or u.get('name') in activos:
            continue
        creada = fecha_de_comentario(u.get('comment', ''))
        if creada and ahora - creada > timedelta(minutes=config.MINUTOS_ABANDONO):
            hotspot_users.remove(id=u.get('id'))
            borrados.append(u.get('name'))
    return borrados


def limpiar(ip, usuario, contrasena):
    """Se conecta al router solo para borrar fichas abandonadas (limpieza periódica)."""
    connection = conectar(ip, usuario, contrasena)
    try:
        api = connection.get_api()
        return limpiar_fichas_abandonadas(api, api.get_resource('/ip/hotspot/user').get())
    finally:
        connection.disconnect()


def crear_ficha(ip, usuario, contrasena):
    """Limpia fichas abandonadas, crea una ficha nueva y regresa (usuario, contraseña)."""
    connection = conectar(ip, usuario, contrasena)
    try:
        api = connection.get_api()
        hotspot_users = api.get_resource('/ip/hotspot/user')
        usuarios = hotspot_users.get()

        try:
            limpiar_fichas_abandonadas(api, usuarios)
        except Exception as err_limpieza:
            print(f"Aviso de limpieza: {err_limpieza}")

        nuevo_usuario, nueva_contrasena = generar_credenciales({u.get('name') for u in usuarios})
        hotspot_users.add(
            name=nuevo_usuario,
            password=nueva_contrasena,
            profile=config.PERFIL_FICHA,
            comment=comentario_para(datetime.now()),
            limit_uptime=config.TIEMPO_FICHA
        )
        return nuevo_usuario, nueva_contrasena
    finally:
        connection.disconnect()
