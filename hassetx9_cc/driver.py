"""driver: the kernel modules this laptop needs, bundled with the app.

A Clevo/TUXEDO keyboard and its fans only show up in Linux through the
`tuxedo-drivers` modules (clevo_acpi, clevo_wmi, tuxedo_keyboard, tuxedo_io).
They are GPL-2.0 and are built against the running kernel, so a binary cannot
be shipped: the sources travel with the app and DKMS builds them on install,
then again after every kernel update.

`driver/` in the checkout (or /usr/lib/hassetx9-cc/driver in an installed
package) is the subset that a Clevo keyboard needs: the two firmware backends,
the keyboard driver with the multicolour LEDs, the fan ioctl and the small
compatibility check the keyboard driver links against.
"""
import glob
import os
import shutil
import subprocess

NAME = "hassetx9-drivers"
VERSION = "4.25.2"
MODULES = ("clevo_acpi", "clevo_wmi", "tuxedo_keyboard", "tuxedo_io")
SRC = "/usr/src/%s-%s" % (NAME, VERSION)

HERE = os.path.dirname(os.path.realpath(__file__))
CANDIDATES = (
    os.path.join(HERE, "..", "driver"),                       # a checkout
    "/usr/lib/hassetx9-cc/driver",                            # a package
    os.path.join(HERE, "..", "..", "lib", "hassetx9-cc", "driver"),
)


def driver_dir():
    for path in CANDIDATES:
        path = os.path.normpath(path)
        if os.path.isfile(os.path.join(path, "tuxedo_keyboard.c")):
            return path
    return None


def have_hardware():
    """the modules are loaded and the two devices are there"""
    return bool(glob.glob("/sys/class/leds/*kbd_backlight*")) and os.path.exists("/dev/tuxedo_io")


def kernel_uses_clang():
    release = os.uname().release
    for conf in ("/lib/modules/%s/build/.config" % release,
                 "/boot/config-%s" % release):
        try:
            with open(conf) as f:
                return "CONFIG_CC_IS_CLANG=y" in f.read()
        except Exception:
            pass
    return False


def _run(argv, timeout=900):
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except Exception as e:                      # noqa: BLE001
        return 127, str(e)
    return p.returncode, (p.stdout + p.stderr).strip()


def _dkms_conf(llvm):
    make = ("make -C ${kernel_source_dir} M=${dkms_tree}/${PACKAGE_NAME}/${PACKAGE_VERSION}/build"
            + (" LLVM=1" if llvm else "") + " modules")
    lines = [
        'PACKAGE_NAME="%s"' % NAME,
        'PACKAGE_VERSION="%s"' % VERSION,
        'AUTOINSTALL="yes"',
        'MAKE[0]="%s"' % make,
    ]
    for i, (mod, loc) in enumerate((("clevo_acpi", ""), ("clevo_wmi", ""),
                                    ("tuxedo_keyboard", ""), ("uniwill_wmi", ""),
                                    ("tuxedo_compatibility_check", "tuxedo_compatibility_check"),
                                    ("tuxedo_io", "tuxedo_io"))):
        lines.append('BUILT_MODULE_NAME[%d]="%s"' % (i, mod))
        if loc:
            lines.append('BUILT_MODULE_LOCATION[%d]="%s"' % (i, loc))
        lines.append('DEST_MODULE_LOCATION[%d]="/kernel/lib/"' % i)
    return "\n".join(lines) + "\n"


def _already_in_dkms():
    code, out = _run(["dkms", "status"])
    return code == 0 and "tuxedo-drivers" in out


def install(force=False):
    """build and install the bundled modules; returns (ok, message)"""
    if have_hardware() and not force:
        return True, "the hardware is already there"
    if os.geteuid() != 0:
        return False, "root is needed to install the kernel modules"
    src = driver_dir()
    if not src:
        return False, "the bundled driver sources are missing"
    if shutil.which("dkms") is None:
        return False, "dkms is not installed"

    if not force and _already_in_dkms():
        for mod in MODULES:
            _run(["modprobe", mod])
        if have_hardware():
            return True, "the tuxedo-drivers package already provides the modules"
        # it is installed for another kernel: let DKMS catch up
        _run(["dkms", "autoinstall"])

    llvm = kernel_uses_clang()
    if llvm and shutil.which("clang") is None:
        return False, "this kernel is built with clang and clang is not installed"

    try:
        if os.path.isdir(SRC):
            shutil.rmtree(SRC)
        shutil.copytree(src, SRC)
        with open(os.path.join(SRC, "dkms.conf"), "w") as f:
            f.write(_dkms_conf(llvm))
    except Exception as e:                      # noqa: BLE001
        return False, "cannot copy the driver to %s: %s" % (SRC, e)

    log = []
    for step in (["dkms", "add", "-m", NAME, "-v", VERSION],
                 ["dkms", "build", "-m", NAME, "-v", VERSION],
                 ["dkms", "install", "-m", NAME, "-v", VERSION, "--force"]):
        code, out = _run(step)
        log.append(out[-400:])
        if code != 0:
            # a second run of `dkms add` is an error, everything else is fatal
            if step[1] == "add" and "already" in out.lower():
                continue
            return False, "%s failed:\n%s" % (" ".join(step), out[-600:])

    _run(["depmod", "-a"])
    for mod in MODULES:
        _run(["modprobe", mod])
    if have_hardware():
        return True, "the bundled driver is built and loaded"
    return False, "the modules were installed but the devices did not appear (see dmesg)"
