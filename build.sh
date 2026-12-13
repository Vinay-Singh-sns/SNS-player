#!/bin/sh
set -eu
cd "$(dirname "$0")"
out="${1:-$PWD/dist}"
version="${SNS_VERSION:-$(sed -n 's/^Version: //p' data/control)}"
if ! printf '%s\n' "$version" | grep -Eq '^(0|[1-9][0-9]{0,8})[.](0|[1-9][0-9]{0,8})[.](0|[1-9][0-9]{0,8})$' || [ "$(printf '%s' "$version" | wc -l)" != 0 ]; then
    echo 'Expected a version like 2.0.0' >&2
    exit 2
fi
arch=$(dpkg --print-architecture)
mkdir -p "$out"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
chmod 755 "$stage"
docs="$stage/usr/share/doc/sns-player"
install -d -m755 "$stage/DEBIAN" "$docs" "$stage/usr/bin"
install -m644 data/control "$stage/DEBIAN/control"
if [ "${SNS_BUNDLE:-0}" = 1 ]; then
    # Version 1 checks for Architecture: all. Ship the tested executables
    # together for migration, with the original player for other CPUs.
    arch=all
    for cpu in amd64 arm64; do
        native="$out/sns-player_${version}_${cpu}.deb"
        test "$(dpkg-deb -f "$native" Architecture)" = "$cpu"
        test "$(dpkg-deb -f "$native" Version)" = "$version"
        dpkg-deb -x "$native" "$stage/input"
        install -Dm755 "$stage/input/usr/bin/sns-player" "$stage/usr/lib/sns-player/$cpu/sns-player"
        rm -rf "$stage/input"
    done
    install -m755 data/sns-player "$stage/usr/bin/"
    app="$stage/usr/share/sns-player"
    install -d -m755 "$app"
    install -m644 app/*.py app/sns-player.svg "$app/"
    sed -i "s/^VERSION = .*/VERSION = \"$version\"/" "$app/main.py"
    sed -i '/^Depends:/s/$/, python3 (>= 3.10), python3-pyqt5, python3-pyqt5.qtsvg, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, gstreamer1.0-plugins-bad, gstreamer1.0-plugins-ugly, gstreamer1.0-libav, gstreamer1.0-x/' "$stage/DEBIAN/control"
else
    modules="Qt5Widgets Qt5Concurrent Qt5Network mpv"
    cflags=${CXXFLAGS:-$(pkg-config --cflags $modules)}
    libs=${LDLIBS:-$(pkg-config --libs $modules)}
    compile() {
        # Compiler and pkg-config flags consist of separate arguments.
        ${CXX:-g++} -std=c++17 -fPIC -O2 -Wall -Wextra -D_FORTIFY_SOURCE=2 -fstack-protector-strong \
          -Wl,-z,relro,-z,now "-DSNS_VERSION=\"$version\"" "-DSNS_ARCH=\"$arch\"" \
          $cflags "$1" -o "$2" $libs
    }
    compile app/main.cpp "$stage/usr/bin/sns-player"
    strip "$stage/usr/bin/sns-player"
    if [ "${SNS_TESTS:-0}" = 1 ]; then
        compile tests/native.cpp "$out/native-tests"
    fi
fi
install -Dm644 data/sns-player.desktop "$stage/usr/share/applications/sns-player.desktop"
install -Dm644 app/sns-player.svg "$stage/usr/share/icons/hicolor/scalable/apps/sns-player.svg"
install -m644 data/copyright README.md "$docs/"
sed -i "s/^Version: .*/Version: $version/;s/^Architecture: .*/Architecture: $arch/" "$stage/DEBIAN/control"
sed -i "1s/.*/SNS Player $version/" "$docs/copyright"
sed -i "1s/.*/# SNS Player $version/" "$docs/README.md"
printf 'Installed-Size: %s\n' "$(du -sk "$stage/usr" | cut -f1)" >> "$stage/DEBIAN/control"
if command -v desktop-file-validate >/dev/null; then
    desktop-file-validate "$stage/usr/share/applications/sns-player.desktop"
fi
(cd "$stage" && find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum > DEBIAN/md5sums)
dpkg-deb --root-owner-group -Zxz --build "$stage" "$out/sns-player_${version}_${arch}.deb"
(cd "$out" && sha256sum sns-player_"${version}"_*.deb > SHA256SUMS)
