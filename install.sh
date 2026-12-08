#!/usr/bin/env bash
# HasseTX9 ControlCenter: installs the standalone app for the current user.
#
#   ./install.sh              install (and set up the one-time hardware access)
#   ./install.sh --no-setup   install, but do not touch udev/modules (the app can do it later)
#   ./install.sh --uninstall  remove everything this script put in place
#
# The app is just Python + GTK4 + libadwaita, so the same files work on any distribution.
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
BIN="$HOME/.local/bin"
LIB="$HOME/.local/lib/hassetx9-cc"
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor"
EXE="$BIN/hassetx9-controlcenter"

say() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m!!\033[0m %s\n' "$*" >&2; exit 1; }

if [ "${1:-}" = "--uninstall" ]; then
  say "Removing HasseTX9 ControlCenter"
  [ -x "$EXE" ] && "$EXE" --uninstall-service >/dev/null 2>&1 || true
  rm -f "$EXE" "$APPS/dev.hassetx9.ControlCenter.desktop"
  rm -rf "$LIB"
  for size in 48 64 128 256 512; do
    rm -f "$ICONS/${size}x${size}/apps/hassetx9-controlcenter.png"
  done
  rm -f "$ICONS/scalable/apps/hassetx9-controlcenter.svg"
  update-desktop-database "$APPS" >/dev/null 2>&1 || true
  gtk-update-icon-cache -f -t "$ICONS" >/dev/null 2>&1 || true
  say "Done. The udev rule and the small access service stay: hassetx9-controlcenter --grant wrote them."
  say "Remove them with: sudo rm /etc/udev/rules.d/99-hassetx9-cc.rules /etc/systemd/system/hassetx9-cc-perms.service"
  exit 0
fi

# ---------- what the app needs ----------
missing=""
python3 - <<'EOF' >/dev/null 2>&1 || missing=1
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw
EOF
if [ -n "$missing" ]; then
  if command -v pacman >/dev/null; then
    deps="python-gobject gtk4 libadwaita"
  elif command -v apt-get >/dev/null; then
    deps="python3-gi gir1.2-gtk-4.0 gir1.2-adw-1"
  elif command -v dnf >/dev/null; then
    deps="python3-gobject gtk4 libadwaita"
  elif command -v zypper >/dev/null; then
    deps="python3-gobject gtk4 libadwaita"
  else
    deps=""
  fi
  die "Python GTK4/libadwaita is not installed.${deps:+ Install it first: sudo <your package manager> install $deps}"
fi

say "Copying the app to ~/.local"
mkdir -p "$BIN" "$LIB" "$APPS" "$ICONS/scalable/apps"
rm -rf "$LIB/hassetx9_cc"
cp -a "$ROOT/hassetx9_cc" "$LIB/"
install -m 755 "$ROOT/hassetx9-controlcenter" "$EXE"
install -m 644 "$ROOT/dev.hassetx9.ControlCenter.desktop" "$APPS/dev.hassetx9.ControlCenter.desktop"
install -m 644 "$ROOT/icons/hassetx9-controlcenter.svg" "$ICONS/scalable/apps/hassetx9-controlcenter.svg"
for size in 48 64 128 256 512; do
  src="$ROOT/icons/png/hassetx9-controlcenter-$size.png"
  [ -f "$src" ] || continue
  mkdir -p "$ICONS/${size}x${size}/apps"
  install -m 644 "$src" "$ICONS/${size}x${size}/apps/hassetx9-controlcenter.png"
done
update-desktop-database "$APPS" >/dev/null 2>&1 || true
gtk-update-icon-cache -f -t "$ICONS" >/dev/null 2>&1 || true

say "Installing the background service (the effect and the fan curve keep working)"
"$EXE" --install-service >/dev/null || say "Could not install the user service; the app still runs, just without the background helper."

if [ "${1:-}" != "--no-setup" ]; then
  if ! "$EXE" --grant-check 2>/dev/null; then
    say "Asking for the one-time access to the keyboard and the fans"
    if command -v pkexec >/dev/null; then
      pkexec "$EXE" --grant || say "Access was not granted. Press \"Разрешить доступ\" in the app, or run: sudo $EXE --grant"
    else
      say "Run once: sudo $EXE --grant"
    fi
  fi
fi

say "Installed. Start it from your menu (HasseTX9 ControlCenter) or with: hassetx9-controlcenter"
