#!/usr/bin/env bash
# Builds .deb, .rpm, .apk and an Arch package with nfpm, one command:
#   packaging/build.sh              all four into dist/
#   packaging/build.sh deb rpm      only the ones you name
#
# nfpm is a single static binary; the script downloads it into packaging/.bin if it is not on PATH.
set -euo pipefail

HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
APP="$(cd "$HERE/.." && pwd)"
DIST="$APP/dist"
NFPM="${NFPM:-$(command -v nfpm || true)}"
NFPM_VERSION="2.43.0"

say() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }

if [ -z "$NFPM" ]; then
  mkdir -p "$HERE/.bin"
  NFPM="$HERE/.bin/nfpm"
  if [ ! -x "$NFPM" ]; then
    say "Downloading nfpm $NFPM_VERSION"
    tmp="$(mktemp -d)"
    curl -fsSL "https://github.com/goreleaser/nfpm/releases/download/v$NFPM_VERSION/nfpm_${NFPM_VERSION}_Linux_x86_64.tar.gz" \
      | tar -xz -C "$tmp" nfpm
    install -m 755 "$tmp/nfpm" "$NFPM"
    rm -rf "$tmp"
  fi
fi

VERSION="$(python3 - "$APP" <<'EOF'
import sys, os
sys.path.insert(0, sys.argv[1])
from hassetx9_cc import __version__
print(__version__, end="")
EOF
)"
ARCH="$(uname -m)"
case "$ARCH" in
  x86_64) DEB_ARCH=amd64; RPM_ARCH=x86_64 ;;
  aarch64) DEB_ARCH=arm64; RPM_ARCH=aarch64 ;;
  *) DEB_ARCH="$ARCH"; RPM_ARCH="$ARCH" ;;
esac

cd "$APP"
find hassetx9_cc -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
mkdir -p "$DIST"
targets=("$@")
[ ${#targets[@]} -eq 0 ] && targets=(deb rpm archlinux apk)

for kind in "${targets[@]}"; do
  case "$kind" in
    deb)
      out="$DIST/hassetx9-controlcenter_${VERSION}_${DEB_ARCH}.deb"
      say "deb  → $out"
      "$NFPM" package -f "$HERE/nfpm.yaml" -p deb -t "$out" ;;
    rpm)
      out="$DIST/hassetx9-controlcenter-${VERSION}-1.${RPM_ARCH}.rpm"
      say "rpm  → $out"
      "$NFPM" package -f "$HERE/nfpm.yaml" -p rpm -t "$out" ;;
    archlinux)
      out="$DIST/hassetx9-controlcenter-${VERSION}-1-${ARCH}.pkg.tar.zst"
      say "arch → $out"
      "$NFPM" package -f "$HERE/nfpm.yaml" -p archlinux -t "$out" ;;
    apk)
      out="$DIST/hassetx9-controlcenter-${VERSION}-${ARCH}.apk"
      say "apk  → $out"
      "$NFPM" package -f "$HERE/nfpm.yaml" -p apk -t "$out" ;;
    *)
      say "unknown target: $kind (deb, rpm, archlinux, apk)"; exit 2 ;;
  esac
done

say "done:"
ls -lh "$DIST"
