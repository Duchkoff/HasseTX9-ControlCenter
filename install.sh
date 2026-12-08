#!/usr/bin/env bash
# HasseTX9 ControlCenter installer — one command, no manual dependencies.
#
#   sudo ./install.sh              everything: GTK4/libadwaita, the kernel modules
#                                  (built with DKMS), the app, the access rule, the service
#   sudo ./install.sh --no-driver  the same, but never touch the kernel modules
#   sudo ./install.sh --uninstall  remove the app (--purge also the modules and the rule)
#   ./install.sh --user            the app alone in ~/.local, without root
#
# On a system that already has tuxedo-drivers (AUR, TUXEDO OS, CachyOS) the
# modules are left alone: the installer only builds the bundled ones when the
# keyboard or /dev/tuxedo_io is missing.
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
EXE_NAME="hassetx9-controlcenter"
APP_ID="dev.hassetx9.ControlCenter"
DRIVER_NAME="hassetx9-drivers"
DRIVER_VERSION="4.25.2"

say()  { printf '\033[1;35m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m !!\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m!!\033[0m %s\n' "$*" >&2; exit 1; }

WANT_DRIVER=1
WANT_SETUP=1
MODE=system
PURGE=0
USER_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --user)        MODE=user; USER_INSTALL=1 ;;
    --system)      MODE=system ;;
    --uninstall)   MODE=uninstall ;;
    --purge)       PURGE=1 ;;
    --no-driver)   WANT_DRIVER=0 ;;
    --no-setup)    WANT_SETUP=0 ;;
    -h|--help)
      sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
      exit 0 ;;
    *) die "unknown option: $arg" ;;
  esac
done
[ "$PURGE" = 1 ] && MODE=uninstall

# ---------- which distribution ----------
PM=""
for c in pacman apt-get dnf zypper apk; do
  command -v "$c" >/dev/null 2>&1 && { PM="$c"; break; }
done

pm_install() {
  [ $# -gt 0 ] || return 0
  case "$PM" in
    pacman)  pacman -S --needed --noconfirm "$@" ;;
    apt-get) DEBIAN_FRONTEND=noninteractive apt-get install -y "$@" ;;
    dnf)     dnf install -y "$@" ;;
    zypper)  zypper --non-interactive install "$@" ;;
    apk)     apk add --no-cache "$@" ;;
    *)       return 1 ;;
  esac
}

have_gtk() {
  python3 - <<'EOF' >/dev/null 2>&1
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw
EOF
}

runtime_packages() {
  case "$PM" in
    pacman) echo "gtk4 libadwaita python-gobject" ;;
    apt-get) echo "python3-gi gir1.2-gtk-4.0 gir1.2-adw-1" ;;
    dnf|zypper) echo "python3-gobject gtk4 libadwaita" ;;
    apk) echo "py3-gobject3 gtk4.0 libadwaita" ;;
  esac
}

kernel_headers_ok() { [ -d "/lib/modules/$(uname -r)/build" ]; }

kernel_headers_packages() {
  local rel; rel="$(uname -r)"
  case "$PM" in
    pacman)
      local kpkg
      kpkg="$(pacman -Qo "/usr/lib/modules/$rel" 2>/dev/null | awk '{print $NF}')"
      [ -n "$kpkg" ] && echo "${kpkg}-headers" || echo "linux-headers" ;;
    apt-get)
      if apt-cache show "linux-headers-$rel" >/dev/null 2>&1; then
        echo "linux-headers-$rel"
      elif apt-cache show linux-headers-generic >/dev/null 2>&1; then
        echo linux-headers-generic
      else
        echo linux-headers-amd64
      fi ;;
    dnf)  echo "kernel-devel-$rel" ;;
    zypper) echo kernel-devel ;;
    apk)  echo "linux-lts-dev" ;;
  esac
}

build_packages() {           # dkms + compiler + headers
  local pkgs=""
  case "$PM" in
    pacman) pkgs="dkms base-devel" ;;
    apt-get) pkgs="dkms build-essential" ;;
    dnf) pkgs="dkms make gcc" ;;
    zypper) pkgs="dkms make gcc" ;;
    apk) pkgs="dkms build-base" ;;
  esac
  # a clang-built kernel (CachyOS, some Arch kernels) needs clang for modules
  if [ -f "/lib/modules/$(uname -r)/build/.config" ] && \
     grep -q '^CONFIG_CC_IS_CLANG=y' "/lib/modules/$(uname -r)/build/.config"; then
    case "$PM" in
      pacman) pkgs="$pkgs clang lld llvm" ;;
      apt-get) pkgs="$pkgs clang lld" ;;
      dnf|zypper) pkgs="$pkgs clang lld" ;;
      apk) pkgs="$pkgs clang lld" ;;
    esac
  fi
  if ! kernel_headers_ok; then
    pkgs="$pkgs $(kernel_headers_packages)"
  fi
  echo "$pkgs"
}

# ---------- the app itself ----------
install_files() {
  local prefix="$1" bin lib apps icons unit png
  bin="$prefix/bin"; lib="$prefix/lib/hassetx9-cc"; apps="$prefix/share/applications"
  icons="$prefix/share/icons/hicolor"; unit="$prefix/lib/systemd/user"
  say "Copying the app to $lib"
  mkdir -p "$bin" "$apps" "$icons/scalable/apps" "$unit"
  rm -rf "$lib/hassetx9_cc"
  mkdir -p "$lib"
  cp -a "$ROOT/hassetx9_cc" "$lib/"
  [ -d "$ROOT/driver" ] && cp -a "$ROOT/driver" "$lib/"
  install -m 644 "$ROOT/README.md" "$lib/README.md"
  [ -f "$ROOT/LICENSE" ] && install -m 644 "$ROOT/LICENSE" "$lib/LICENSE"
  install -m 755 "$ROOT/$EXE_NAME" "$bin/$EXE_NAME"
  install -m 644 "$ROOT/$APP_ID.desktop" "$apps/$APP_ID.desktop"
  install -m 644 "$ROOT/icons/hassetx9-controlcenter.svg" "$icons/scalable/apps/hassetx9-controlcenter.svg"
  for png in "$ROOT"/icons/png/hassetx9-controlcenter-*.png; do
    [ -f "$png" ] || continue
    local size; size="$(basename "$png" | sed 's/.*-\([0-9]*\)\.png/\1/')"
    mkdir -p "$icons/${size}x${size}/apps"
    install -m 644 "$png" "$icons/${size}x${size}/apps/hassetx9-controlcenter.png"
  done
  if [ "$prefix" = "/usr" ]; then
    install -m 644 "$ROOT/$EXE_NAME.service" "$unit/$EXE_NAME.service"
  fi
  update-desktop-database "$apps" >/dev/null 2>&1 || true
  gtk-update-icon-cache -f -t "$icons" >/dev/null 2>&1 || true
}

user_service_start() {        # after sudo: enable the unit in the caller's session
  local uid="$1" user="$2"
  [ -n "$uid" ] && [ -n "$user" ] || return 0
  sudo -u "$user" env XDG_RUNTIME_DIR="/run/user/$uid" \
       DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
       systemctl --user enable --now "$EXE_NAME.service" >/dev/null 2>&1 || true
}

driver_state() {              # "ok" or "missing"
  "$1/bin/$EXE_NAME" --driver-status 2>/dev/null | grep -q '"hardware": true' && echo ok || echo missing
}

# ---------- the modes ----------
uninstall() {
  local prefix="$1"
  say "Removing HasseTX9 ControlCenter from $prefix"
  if [ -x "$prefix/bin/$EXE_NAME" ] && [ "$prefix" != "/usr" ]; then
    "$prefix/bin/$EXE_NAME" --uninstall-service >/dev/null 2>&1 || true
  fi
  [ "$prefix" = "/usr" ] && systemctl --user disable --now "$EXE_NAME.service" >/dev/null 2>&1 || true
  rm -f "$prefix/bin/$EXE_NAME" "$prefix/share/applications/$APP_ID.desktop"
  rm -f "$prefix/lib/systemd/user/$EXE_NAME.service"
  rm -rf "$prefix/lib/hassetx9-cc"
  local icons="$prefix/share/icons/hicolor"
  rm -f "$icons/scalable/apps/hassetx9-controlcenter.svg"
  local size
  for size in 48 64 128 256 512; do
    rm -f "$icons/${size}x${size}/apps/hassetx9-controlcenter.png"
  done
  update-desktop-database "$prefix/share/applications" >/dev/null 2>&1 || true
  gtk-update-icon-cache -f -t "$icons" >/dev/null 2>&1 || true
  if [ "$PURGE" = 1 ]; then
    say "Removing the kernel modules and the access rule"
    dkms remove -m "$DRIVER_NAME" -v "$DRIVER_VERSION" --all >/dev/null 2>&1 || true
    rm -rf "/usr/src/$DRIVER_NAME-$DRIVER_VERSION"
    rm -f /etc/udev/rules.d/99-hassetx9-cc.rules /etc/modules-load.d/hassetx9-cc.conf
    rm -f /usr/local/lib/hassetx9-cc/perms.sh /etc/systemd/system/hassetx9-cc-perms.service
    systemctl disable --now hassetx9-cc-perms.service >/dev/null 2>&1 || true
    systemctl daemon-reload >/dev/null 2>&1 || true
    udevadm control --reload-rules >/dev/null 2>&1 || true
  else
    say "The kernel modules and the access rule stay. Run with --purge to remove them too."
  fi
  say "Done."
}

user_install() {
  local prefix="$HOME/.local"
  install_files "$prefix"
  say "Installing the background service"
  "$prefix/bin/$EXE_NAME" --install-service >/dev/null 2>&1 || \
    warn "Could not install the user service; the app still runs, just without the background helper."
  if [ "$WANT_SETUP" = 1 ]; then
    if ! "$prefix/bin/$EXE_NAME" --grant-check >/dev/null 2>&1; then
      say "Asking for the one-time access to the keyboard and the fans"
      if command -v pkexec >/dev/null; then
        pkexec "$prefix/bin/$EXE_NAME" --grant || \
          warn "Access was not granted. Press «Разрешить доступ» in the app, or: sudo $prefix/bin/$EXE_NAME --grant"
      else
        warn "Run once: sudo $prefix/bin/$EXE_NAME --grant"
      fi
    fi
  fi
  [ "$(driver_state "$prefix")" = ok ] || \
    warn "The keyboard/fan modules are missing. Run: sudo $prefix/bin/$EXE_NAME --install-driver"
  say "Installed into ~/.local. Start it from the menu or with $EXE_NAME."
}

system_install() {
  [ "$(id -u)" = 0 ] || die "run with sudo: sudo ./install.sh"

  say "Checking GTK4 and libadwaita"
  if ! have_gtk; then
    [ -n "$PM" ] || die "GTK4/libadwaita are missing and no package manager was found: install $(runtime_packages)"
    say "Installing $(runtime_packages)"
    pm_install $(runtime_packages) || die "could not install the runtime packages"
    have_gtk || die "GTK4/libadwaita are still missing after the install"
  fi

  local driver_needed=missing
  if "$ROOT/$EXE_NAME" --driver-status 2>/dev/null | grep -q '"hardware": true'; then
    driver_needed=ok
    say "The keyboard and the fans are already there"
  fi

  if [ "$WANT_DRIVER" = 1 ] && [ "$driver_needed" = missing ]; then
    say "The keyboard/fan modules are missing: installing what DKMS needs"
    if [ -n "$PM" ]; then
      pm_install $(build_packages) || warn "Some build packages did not install; trying anyway"
    fi
    if ! kernel_headers_ok; then
      warn "Headers for $(uname -r) are not in /lib/modules/$(uname -r)/build."
      warn "Install them first, then rerun: sudo ./install.sh"
    fi
  fi

  install_files /usr

  if [ "$WANT_SETUP" = 1 ]; then
    say "Setting up the access rule and the background service"
    SUDO_UID="${SUDO_UID:-}" SUDO_GID="${SUDO_GID:-}" /usr/bin/$EXE_NAME --grant || \
      warn "The access setup did not finish; open the app and press «Разрешить доступ»."
  fi

  if [ "$WANT_DRIVER" = 1 ] && [ "$driver_needed" = missing ]; then
    say "Building the bundled keyboard/fan modules with DKMS (this takes a minute)"
    /usr/bin/$EXE_NAME --install-driver || \
      warn "The modules did not build. The app still opens and will tell you what is missing."
  fi

  if [ -n "${SUDO_UID:-}" ] && [ -n "${SUDO_USER:-}" ]; then
    user_service_start "$SUDO_UID" "$SUDO_USER"
  fi

  if command -v mokutil >/dev/null 2>&1 && mokutil --sb-state 2>/dev/null | grep -qi enabled; then
    warn "Secure Boot is on: the first time, the kernel modules need the DKMS key enrolled (mokutil --import /var/lib/dkms/mok.pub)."
  fi

  [ "$(driver_state /usr)" = ok ] || \
    warn "The keyboard/fan devices did not appear. Check 'dmesg | tail' or install tuxedo-drivers for your kernel."

  say "Installed. Start it from the menu (HasseTX9 ControlCenter) or with $EXE_NAME."
}

case "$MODE" in
  uninstall) if [ "$USER_INSTALL" = 1 ]; then uninstall "$HOME/.local"; else uninstall /usr; fi ;;
  user)      user_install ;;
  system)
    if [ "$(id -u)" != 0 ]; then
      if command -v sudo >/dev/null 2>&1; then
        say "Root is needed for the dependencies and the kernel modules: asking for sudo"
        exec sudo -E "$0" "$@"
      elif command -v pkexec >/dev/null 2>&1; then
        exec pkexec "$0" "$@"
      else
        die "run as root: sudo ./install.sh   (or ./install.sh --user for ~/.local)"
      fi
    fi
    system_install ;;
esac
