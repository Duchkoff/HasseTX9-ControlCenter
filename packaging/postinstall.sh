#!/bin/sh
# Build the bundled Clevo/TUXEDO kernel modules for the running kernel when the
# keyboard or the fans are not there yet. Runs after the package files are in
# place, so it only asks the app to do the work (DKMS, clang detection, modprobe).
# A failure must not fail the installation: the app still opens and says what is
# missing, and "Разрешить доступ" retries it.
if [ -e /dev/tuxedo_io ]; then
    exit 0
fi
if ! command -v dkms >/dev/null 2>&1; then
    echo "hassetx9-controlcenter: DKMS is not installed, the keyboard/fan modules were not built."
    exit 0
fi
/usr/bin/hassetx9-controlcenter --install-driver || true
exit 0
