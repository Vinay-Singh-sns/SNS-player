#!/bin/sh
# Run inside the source tree. No root permission or network needed to build.
set -eu
cd "$(dirname "$0")"
out="${1:-$PWD/dist}"
version="${SNS_VERSION:-$(sed -n 's/^Version: //p' data/control)}"
if ! printf '%s\n' "$version" | grep -Eq '^(0|[1-9][0-9]{0,8})[.](0|[1-9][0-9]{0,8})[.](0|[1-9][0-9]{0,8})$' || [ "$(printf '%s' "$version" | wc -l)" != 0 ]; then
    echo 'Expected a version like 1.3.0' >&2
    exit 2
fi
mkdir -p "$out"
stage="$(mktemp -d)"
trap 'rm -rf -- "$stage"' EXIT
chmod 755 "$stage"
app="$stage/usr/share/sns-player"
docs="$stage/usr/share/doc/sns-player"
install -d -m755 "$stage/DEBIAN" "$app" "$docs"
install -m644 app/*.py app/sns-player.svg "$app/"
install -Dm755 data/sns-player "$stage/usr/bin/sns-player"
install -Dm644 data/sns-player.desktop "$stage/usr/share/applications/sns-player.desktop"
install -Dm644 app/sns-player.svg "$stage/usr/share/icons/hicolor/scalable/apps/sns-player.svg"
install -m644 data/copyright README.md "$docs/"
install -m644 data/control "$stage/DEBIAN/control"
sed -i "s/^Version: .*/Version: $version/" "$stage/DEBIAN/control"
sed -i "s/^VERSION = .*/VERSION = \"$version\"/" "$app/main.py"
sed -i "1s/.*/SNS Player $version/" "$docs/copyright"
sed -i "1s/.*/# SNS Player $version/;s/sns-player_[0-9][0-9]*[.][0-9][0-9]*[.][0-9][0-9]*_all[.]deb/sns-player_${version}_all.deb/g" "$docs/README.md"
printf 'Installed-Size: %s\n' "$(du -sk "$stage/usr" | cut -f1)" >> "$stage/DEBIAN/control"
if command -v desktop-file-validate >/dev/null; then
    desktop-file-validate "$stage/usr/share/applications/sns-player.desktop"
fi
(cd "$stage" && find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum > DEBIAN/md5sums)
export SOURCE_DATE_EPOCH=1767225600
find "$stage" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
deb="sns-player_${version}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$stage" "$out/$deb"
(cd "$out" && sha256sum "$deb" > SHA256SUMS)
