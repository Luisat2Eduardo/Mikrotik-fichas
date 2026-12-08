#!/usr/bin/env bash
# Instala Mikro-Fichas en Linux Mint: dependencias, entorno virtual,
# acceso en el menú de aplicaciones y arranque automático al iniciar sesión.
# Uso:  bash instalar_linux.sh
set -e

CARPETA="$(cd "$(dirname "$0")" && pwd)"
PYTHON="$CARPETA/.venv/bin/python"
MENU="$HOME/.local/share/applications"
INICIO="$HOME/.config/autostart"

echo "==> Instalando paquetes del sistema (pedirá tu contraseña)"
sudo apt install -y python3-venv libxcb-cursor0 libnotify-bin

echo "==> Creando entorno virtual e instalando dependencias"
python3 -m venv "$CARPETA/.venv"
"$PYTHON" -m pip install --upgrade pip -q
"$PYTHON" -m pip install -r "$CARPETA/requirements.txt" -q

mkdir -p "$MENU" "$INICIO"

echo "==> Creando acceso en el menú de aplicaciones"
cat > "$MENU/mikro-fichas.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Wifi Papelería
Comment=Generar fichas de WiFi del MikroTik
Exec="$PYTHON" "$CARPETA/main.py"
Path=$CARPETA
Icon=$CARPETA/icono.png
Terminal=false
Categories=Network;Utility;
EOF

echo "==> Configurando arranque automático (app y vigilante)"
cp "$MENU/mikro-fichas.desktop" "$INICIO/mikro-fichas.desktop"
cat > "$INICIO/mikro-fichas-demonio.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Vigilante MikroTik
Comment=Avisa si el router se desconecta
Exec="$PYTHON" "$CARPETA/demonio.py"
Path=$CARPETA
Icon=$CARPETA/icono.png
Terminal=false
NoDisplay=true
EOF

echo
echo "Listo. Busca 'Wifi Papelería' en el menú de Mint."
echo "Al reiniciar sesión se abrirán solos la app y el vigilante."
echo "Para quitar el arranque automático: Menú > Aplicaciones al inicio."
