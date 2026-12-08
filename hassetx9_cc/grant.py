"""grant: the one-time root setup that hands the hardware to the user's group.

Run as `hassetx9-controlcenter --grant` through pkexec (the window does that). It writes one udev rule, the
modules-load lines and a oneshot service that chmods the sysfs attributes at boot (udev cannot change
permissions inside /sys from its sandbox), then fixes the devices that exist right now.
"""
import grp
import json
import os
import pwd
import shutil
import subprocess

from . import core

RULE = "/etc/udev/rules.d/99-hassetx9-cc.rules"
MODLOAD = "/etc/modules-load.d/hassetx9-cc.conf"
PERMS_SH = "/usr/local/lib/hassetx9-cc/perms.sh"
PERMS_UNIT = "/etc/systemd/system/hassetx9-cc-perms.service"
MODE_FILE = "/sys/devices/platform/tuxedo_keyboard/kbd_backlight_mode"


def _wr(path, text, mode=None):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        if mode is not None:
            os.chmod(path, mode)
        return True
    except Exception:
        return False


def _run(argv):
    try:
        subprocess.run(argv, capture_output=True, timeout=30)
    except Exception:
        pass


def _caller():
    """the user who asked, not root (pkexec keeps the id)"""
    uid = os.environ.get("PKEXEC_UID") or os.environ.get("SUDO_UID") or str(os.getuid())
    try:
        pw = pwd.getpwuid(int(uid))
        grp.getgrgid(pw.pw_gid)
        return pw.pw_name, grp.getgrgid(pw.pw_gid).gr_name
    except Exception:
        return os.environ.get("USER", "root"), "root"


def fix_now(group):
    import glob
    for p in glob.glob("/sys/class/leds/*kbd_backlight*"):
        for root, _dirs, files in os.walk(p):
            for name in files:
                f = os.path.join(root, name)
                try:
                    shutil.chown(f, group=group)
                    os.chmod(f, 0o660)
                except Exception:
                    pass
    for f in (MODE_FILE, "/dev/tuxedo_io"):
        try:
            if os.path.exists(f):
                shutil.chown(f, group=group)
                os.chmod(f, 0o660)
        except Exception:
            pass


def root_setup():
    user, group = _caller()
    if os.geteuid() != 0:
        print(json.dumps({"ok": False, "error": "not root"}))
        return 1

    rule = (
        "# HasseTX9 ControlCenter: keyboard backlight and fans\n"
        'SUBSYSTEM=="leds", KERNEL=="*kbd_backlight*", GROUP="%s", MODE="0660"\n'
        'KERNEL=="tuxedo_io", GROUP="%s", MODE="0660"\n' % (group, group)
    )
    if not _wr(RULE, rule):
        print(json.dumps({"ok": False, "error": "cannot write " + RULE}))
        return 1

    _wr(MODLOAD, "clevo_acpi\nclevo_wmi\ntuxedo_keyboard\ntuxedo_io\n")

    perms = (
        "#!/bin/sh\n"
        "# HasseTX9 ControlCenter: hand the keyboard backlight, the fans and the fan ioctl to the user's group.\n"
        "# udev's RUN sandbox mounts /sys read-only, so this runs from a oneshot service instead.\n"
        "for i in 1 2 3 4 5 6 7 8 9 10 11 12; do\n"
        "  [ -e /sys/class/leds/rgb:kbd_backlight ] && break\n"
        "  sleep 0.5\n"
        "done\n"
        "for d in /sys/class/leds/*kbd_backlight*; do\n"
        '  [ -e "$d" ] || continue\n'
        '  chgrp -R %s "$d" 2>/dev/null\n'
        '  chmod -R g+rw "$d" 2>/dev/null\n'
        "done\n"
        "f=/sys/devices/platform/tuxedo_keyboard/kbd_backlight_mode\n"
        'if [ -e "$f" ]; then chgrp %s "$f" 2>/dev/null; chmod 0660 "$f" 2>/dev/null; fi\n'
        "if [ -e /dev/tuxedo_io ]; then chgrp %s /dev/tuxedo_io 2>/dev/null; chmod 0660 /dev/tuxedo_io 2>/dev/null; fi\n"
        "exit 0\n" % (group, group, group)
    )
    if not _wr(PERMS_SH, perms, 0o755):
        print(json.dumps({"ok": False, "error": "cannot write " + PERMS_SH}))
        return 1

    unit = (
        "[Unit]\n"
        "Description=HasseTX9 ControlCenter: access to the keyboard backlight and the fans\n"
        "After=systemd-modules-load.service systemd-udevd.service\n"
        "Wants=systemd-modules-load.service\n"
        "\n[Service]\n"
        "Type=oneshot\n"
        "ExecStart=%s\n"
        "RemainAfterExit=yes\n"
        "\n[Install]\n"
        "WantedBy=multi-user.target\n" % PERMS_SH
    )
    if not _wr(PERMS_UNIT, unit):
        print(json.dumps({"ok": False, "error": "cannot write " + PERMS_UNIT}))
        return 1

    _run(["udevadm", "control", "--reload-rules"])
    _run(["systemctl", "daemon-reload"])

    # no modules at all? build the ones that travel with the app
    drv = None
    from . import driver
    if not driver.have_hardware():
        done, msg = driver.install()
        drv = {"ok": done, "message": msg}
        _run(["udevadm", "trigger", "--subsystem-match=leds"])
        _run(["udevadm", "trigger", "--subsystem-match=usb"])

    _run(["systemctl", "enable", "--now", "hassetx9-cc-perms.service"])
    if drv and drv["ok"]:
        _run(["systemctl", "restart", "hassetx9-cc-perms.service"])
    fix_now(group)

    ok = core.writable()
    print(json.dumps({"ok": True, "user": user, "group": group, "writable": ok,
                      "driver": drv}))
    return 0


def grant_command():
    """the argument list the window runs to ask for root, or None without pkexec"""
    exe = shutil.which("pkexec")
    app = os.environ.get("HASSETX9_CC_APP") or shutil.which("hassetx9-controlcenter")
    if not exe or not app:
        return None
    return [exe, app, "--grant"]
