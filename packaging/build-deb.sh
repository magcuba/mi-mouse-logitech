#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT
package="$build/package"
version=$(awk '/^Version: / {print $2}' "$repo/packaging/control")
test -n "$version"

install -Dm644 "$repo/packaging/control" "$package/DEBIAN/control"
install -Dm755 "$repo/mi-mouse.py" "$package/usr/share/mi-mouse-logitech/mi-mouse.py"
install -Dm644 "$repo/mapa-g502.png" "$package/usr/share/mi-mouse-logitech/mapa-g502.png"
install -Dm644 "$repo/packaging/mi-mouse-logitech.desktop" "$package/usr/share/applications/mi-mouse-logitech.desktop"
install -Dm644 "$repo/packaging/mi-mouse-logitech.png" "$package/usr/share/icons/hicolor/128x128/apps/mi-mouse-logitech.png"
install -Dm644 "$repo/README.md" "$package/usr/share/doc/mi-mouse-logitech/README.es.md"
install -Dm644 "$repo/LICENSE" "$package/usr/share/doc/mi-mouse-logitech/copyright"
install -d "$package/usr/bin"
ln -s ../share/mi-mouse-logitech/mi-mouse.py "$package/usr/bin/mi-mouse-logitech"
install -d "$repo/dist"
dpkg-deb --root-owner-group --build "$package" "$repo/dist/mi-mouse-logitech_${version}_all.deb"
