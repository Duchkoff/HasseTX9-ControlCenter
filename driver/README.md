# Bundled kernel modules

A Clevo/TUXEDO keyboard and its fans appear in Linux only through the
`tuxedo-drivers` modules. They are kernel modules, so they cannot be shipped
prebuilt: this folder carries the sources and DKMS builds them for the kernel
that is running, then for every kernel update.

This is a **subset of tuxedo-drivers 4.25.2**, GPL-2.0-or-later, © TUXEDO
Computers GmbH — the parts a Clevo laptop needs:

| file | module | what it does |
| --- | --- | --- |
| `clevo_acpi.c`, `clevo_wmi.c` | `clevo_acpi`, `clevo_wmi` | the two firmware backends (ACPI and WMI) |
| `tuxedo_keyboard.c` | `tuxedo_keyboard` | the keyboard, its colour LEDs and brightness |
| `uniwill_*.c/h` | `uniwill_wmi` | the same keyboard driver for Uniwill boards |
| `tuxedo_io/` | `tuxedo_io` | `/dev/tuxedo_io`: fan speeds, temperatures, fan control |
| `tuxedo_compatibility_check/` | `tuxedo_compatibility_check` | the board check the keyboard driver links against |

Taken from <https://github.com/tuxedo-computers/tuxedo-drivers>. The upstream
tree also carries drivers for other TUXEDO models (ITE controllers, sensors,
NVIDIA power control) which a Clevo keyboard does not use and which are not
here.

`hassetx9-controlcenter --install-driver` (root) copies this folder to
`/usr/src/hassetx9-drivers-4.25.2`, writes a `dkms.conf` that matches the
kernel's compiler and runs `dkms add/build/install`. The app's
«Разрешить доступ» button does the same when the devices are missing.
