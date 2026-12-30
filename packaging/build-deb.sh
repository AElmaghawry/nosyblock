#!/bin/bash
# Build nosyblock_<version>_all.deb into dist/. Usage: packaging/build-deb.sh
set -euo pipefail
cd "$(dirname "$0")/.."
VER=$(python3 -c "import re;print(re.search(r'__version__ = \"(.+?)\"', open('nosyblock/__main__.py').read()).group(1))")
STAGE=$(mktemp -d); trap 'rm -rf "$STAGE"' EXIT
PKG="$STAGE/nosyblock"
install -d "$PKG/DEBIAN" "$PKG/usr/bin" "$PKG/usr/lib/python3/dist-packages/nosyblock" \
  "$PKG/usr/share/applications" "$PKG/usr/share/icons/hicolor/scalable/apps" "$PKG/usr/share/doc/nosyblock"
install -m644 nosyblock/*.py nosyblock/quotes.json "$PKG/usr/lib/python3/dist-packages/nosyblock/"
printf '#!/bin/sh\nexec python3 -I -m nosyblock "$@"\n' > "$PKG/usr/bin/nosyblock"; chmod 755 "$PKG/usr/bin/nosyblock"
install -m644 data/nosyblock.desktop "$PKG/usr/share/applications/io.github.aelmaghawry.NosyBlock.desktop"
install -m644 data/nosyblock.svg "$PKG/usr/share/icons/hicolor/scalable/apps/nosyblock.svg"
install -m644 LICENSE "$PKG/usr/share/doc/nosyblock/copyright"
cat > "$PKG/DEBIAN/control" <<CTL
Package: nosyblock
Version: $VER
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.8), python3-gi, python3-gi-cairo, gir1.2-gtk-3.0, gir1.2-ayatanaappindicator3-0.1 | gir1.2-appindicator3-0.1, wireless-tools, network-manager
Recommends: gnome-screenshot
Maintainer: AElmaghawry <AElmaghawry@users.noreply.github.com>
Homepage: https://github.com/AElmaghawry/nosyblock
Description: Blur your screen from curious eyes with one shortcut
 NosyBlock covers chosen monitors with a blurred snapshot or a decoy
 screen at the press of a shortcut, can follow your mouse, only works on
 Wi-Fi networks you allow, and shows an optional message. GNOME on X11 or Wayland.
CTL
printf '#!/bin/sh\nset -e\ncommand -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -qtf /usr/share/icons/hicolor || true\n' > "$PKG/DEBIAN/postinst"
chmod 755 "$PKG/DEBIAN/postinst"
mkdir -p dist
fakeroot dpkg-deb --build "$PKG" "dist/nosyblock_${VER}_all.deb" 2>/dev/null || dpkg-deb --root-owner-group --build "$PKG" "dist/nosyblock_${VER}_all.deb"
echo "dist/nosyblock_${VER}_all.deb"
