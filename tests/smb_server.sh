#!/bin/bash
# Arranca un servidor Samba de PRUEBA en un puerto alto, con un usuario y un
# recurso propios, para las pruebas de integracion de smb:// (Linux o macOS
# con Samba instalado con brew; como root).
# Uso: sudo -E bash tests/smb_server.sh start|stop  [DIR] [PUERTO]
# Recurso "datos" (lectura/escritura) para el usuario CR_SMB_USER (cruser
# por defecto; en Linux se crea si no existe, en macOS debe existir).
# La clave se toma de CR_SMB_PASSWORD (por defecto una de prueba).
set -eu
ACTION="${1:-start}"
DIR="${2:-/tmp/cr-smb}"
PORT="${3:-4445}"
USER_NAME="${CR_SMB_USER:-cruser}"
PASS="${CR_SMB_PASSWORD:-Prueba.1234}"
CONF="$DIR/smb.conf"
if [ "$(uname -s)" = "Darwin" ]; then
    # macOS trae su propio smbd: se usa el de Samba instalado con brew.
    P="$(brew --prefix samba)"
    SMBD="$(ls "$P"/sbin/samba-dot-org-smbd "$P"/sbin/smbd 2>/dev/null | head -1)"
    SMBPASSWD="$(ls "$P"/bin/samba-dot-org-smbpasswd "$P"/bin/smbpasswd 2>/dev/null | head -1)"
else
    SMBD="$(command -v smbd)"
    SMBPASSWD="$(command -v smbpasswd)"
fi

stop() {
    if [ -f "$DIR/run/smbd.pid" ]; then
        kill "$(cat "$DIR/run/smbd.pid")" 2>/dev/null || true
    fi
    pkill -f "smbd.*$CONF" 2>/dev/null || true
}

if [ "$ACTION" = "stop" ]; then
    stop
    exit 0
fi

stop
mkdir -p "$DIR/share" "$DIR/run" "$DIR/lock" "$DIR/state" "$DIR/cache" \
         "$DIR/private" "$DIR/ncalrpc"
chmod 0777 "$DIR/share"
if ! id "$USER_NAME" >/dev/null 2>&1; then
    useradd -M -s /usr/sbin/nologin "$USER_NAME"
fi
cat > "$CONF" <<EOF
[global]
    workgroup = WORKGROUP
    server role = standalone server
    smb ports = $PORT
    disable netbios = yes
    map to guest = never
    server min protocol = SMB2_02
    pid directory = $DIR/run
    lock directory = $DIR/lock
    state directory = $DIR/state
    cache directory = $DIR/cache
    private dir = $DIR/private
    ncalrpc dir = $DIR/ncalrpc
    passdb backend = tdbsam:$DIR/private/passdb.tdb
    log file = $DIR/log.%m
    log level = 1
    load printers = no
    printing = bsd
    printcap name = /dev/null
    disable spoolss = yes
[datos]
    path = $DIR/share
    read only = no
    valid users = $USER_NAME
    force user = root
    create mask = 0644
    directory mask = 0755
EOF
printf '%s\n%s\n' "$PASS" "$PASS" | "$SMBPASSWD" -c "$CONF" -s -a "$USER_NAME" >/dev/null
"$SMBD" -s "$CONF" -D
for _ in $(seq 1 20); do
    if (echo > "/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; then
        echo "smbd escuchando en el puerto $PORT (recurso datos, usuario $USER_NAME)"
        exit 0
    fi
    sleep 1
done
echo "smbd no arranco; log:" >&2
tail -40 "$DIR"/log.* >&2 2>/dev/null || true
exit 1
