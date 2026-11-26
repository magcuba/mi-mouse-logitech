#!/usr/bin/env bash
set -euo pipefail

prefix=/opt/mi-mouse-ratbag
override=/etc/systemd/system/ratbagd.service.d/60-mi-mouse-logitech.conf
revision=f9d1574

case "${1:-}" in
    --revertir)
        sudo rm -f -- "$override"
        sudo systemctl daemon-reload
        sudo systemctl restart ratbagd.service
        echo "Ratbagd de Ubuntu restaurado. Los archivos compilados quedan en $prefix."
        exit
        ;;
    --instalar) ;;
    *)
        echo "Uso: bash compatibilidad-g502.sh --instalar | --revertir"
        exit 0
        ;;
esac

if (( EUID == 0 )); then
    echo "Ejecuta el script como tu usuario habitual. Pedirá sudo cuando haga falta." >&2
    exit 1
fi

if [[ -e "$override" || -e "$prefix" ]]; then
    echo "Ya existen archivos en $override o $prefix. Consulta LEEME.md antes de reinstalar." >&2
    exit 1
fi

sudo apt-get update
sudo apt-get install build-essential git meson ninja-build pkg-config libudev-dev \
    libevdev-dev libglib2.0-dev libjson-glib-dev libunistring-dev libsystemd-dev \
    swig python3-dev ratbagd gir1.2-gtk-3.0 python3-gi

build_dir=$(mktemp -d)
trap 'rm -rf -- "$build_dir"' EXIT
git clone --quiet https://github.com/libratbag/libratbag.git "$build_dir/src"
git -C "$build_dir/src" checkout --quiet --detach "$revision"
git -C "$build_dir/src" submodule update --init --recursive
meson setup "$build_dir/build" "$build_dir/src" --prefix="$prefix" \
    --datadir=share -Dtests=false -Dsystemd=false
ninja -C "$build_dir/build" ratbagd

test -x "$build_dir/build/ratbagd"
test -f "$build_dir/src/data/devices/logitech-g502-x-plus.device"
sudo install -Dm755 "$build_dir/build/ratbagd" "$prefix/sbin/ratbagd"
sudo install -d "$prefix/share/libratbag"
sudo install -m644 "$build_dir/src/data/devices/"*.device "$prefix/share/libratbag/"
printf '[Service]\nExecStart=\nExecStart=%s/sbin/ratbagd\n' "$prefix" > "$build_dir/override.conf"
sudo install -Dm644 "$build_dir/override.conf" "$override"

sudo systemctl daemon-reload
if ! sudo systemctl restart ratbagd.service; then
    sudo journalctl -u ratbagd.service -n 20 --no-pager
    bash "$0" --revertir
    exit 1
fi

if listing=$(ratbagctl list) && [[ ${listing^^} == *'G502 X PLUS'* ]]; then
    printf '%s\n' "$listing"
    echo 'G502 X PLUS detectado. Abre Mi mouse Logitech y pulsa «Buscar mouse y leer botones».'
else
    printf '%s\n' "${listing:-}"
    echo 'El servicio inició, pero el G502 X PLUS no aparece. Apaga y enciende el mouse y vuelve a ejecutar ratbagctl list.' >&2
    echo 'Si sigue sin aparecer, consulta LEEME.md para ver el registro o volver al servicio anterior.' >&2
    exit 1
fi
