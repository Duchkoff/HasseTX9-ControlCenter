"""services: the little user service that keeps the effect and the fan curve running.

A systemd user unit is the portable way: it works under Hyprland, niri, GNOME, KDE and a plain session, and
starts at login without a terminal. When systemd is not around, the window starts the daemon itself.
"""
import os
import shutil
import subprocess
import sys

from . import core

UNIT_DIR = os.path.join(core.HOME, ".config", "systemd", "user")
UNIT = os.path.join(UNIT_DIR, "hassetx9-controlcenter.service")


def launcher_path():
    """where the hassetx9-controlcenter command is, for the unit's ExecStart"""
    for p in (shutil.which("hassetx9-controlcenter"),
              os.path.join(core.HOME, ".local", "bin", "hassetx9-controlcenter")):
        if p and os.path.exists(p):
            return os.path.realpath(p)
    argv0 = os.path.realpath(sys.argv[0]) if sys.argv else ""
    if os.path.basename(argv0) in ("hassetx9-controlcenter", "hassetx9_cc"):
        return argv0
    return ""


def unit_text(exe):
    return (
        "[Unit]\n"
        "Description=HasseTX9 ControlCenter: keyboard effect and fan curve\n"
        "After=graphical-session.target\n"
        "PartOf=graphical-session.target\n"
        "StartLimitIntervalSec=0\n"
        "\n[Service]\n"
        "Type=simple\n"
        "ExecStart=%s --daemon\n"
        "Restart=on-failure\n"
        "RestartSec=3\n"
        "\n[Install]\n"
        "WantedBy=default.target\n" % exe
    )


def _systemctl(*args):
    try:
        return subprocess.run(["systemctl", "--user", *args], capture_output=True, timeout=20).returncode == 0
    except Exception:
        return False


def install(exe=None):
    exe = exe or launcher_path()
    if not exe:
        return False
    try:
        os.makedirs(UNIT_DIR, exist_ok=True)
        with open(UNIT, "w") as f:
            f.write(unit_text(exe))
    except Exception:
        return False
    _systemctl("daemon-reload")
    _systemctl("enable", "hassetx9-controlcenter.service")
    return True


def _system_unit_exists():
    """a package may ship the unit in /usr/lib/systemd/user instead of ~/.config"""
    try:
        return subprocess.run(["systemctl", "--user", "cat", "hassetx9-controlcenter.service"],
                              capture_output=True, timeout=10).returncode == 0
    except Exception:
        return False


def ensure_running():
    """start the daemon now: through systemd if the unit is there, otherwise detached"""
    if os.path.exists(UNIT) or _system_unit_exists():
        _systemctl("start", "hassetx9-controlcenter.service")
        return
    if core.daemon_pid():
        return
    exe = launcher_path()
    if not exe:
        return
    try:
        subprocess.Popen([exe, "--daemon"], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, close_fds=True)
    except Exception:
        pass


def installed():
    return os.path.exists(UNIT) or _system_unit_exists()


def active():
    return _systemctl("is-active", "hassetx9-controlcenter.service") and True or bool(core.daemon_pid())


def stop():
    if installed():
        _systemctl("stop", "hassetx9-controlcenter.service")
    pid = core.daemon_pid()
    if pid:
        try:
            os.kill(pid, 15)
        except Exception:
            pass


def uninstall():
    stop()
    _systemctl("disable", "hassetx9-controlcenter.service")
    try:
        os.remove(UNIT)
        _systemctl("daemon-reload")
    except Exception:
        pass


AUTOSTART_DIR = os.path.join(core.HOME, ".config", "autostart")
AUTOSTART = os.path.join(AUTOSTART_DIR, "hassetx9-controlcenter.desktop")


def autostart_text(exe):
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=HasseTX9 ControlCenter\n"
        "Name[ru]=HasseTX9 ControlCenter\n"
        "Comment=Keyboard lighting and fans for Clevo/TUXEDO laptops\n"
        "Comment[ru]=Подсветка клавиатуры и вентиляторы ноутбуков Clevo/TUXEDO\n"
        "Exec=%s --minimized\n"
        "Icon=hassetx9-controlcenter\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n" % exe
    )


def autostart_enabled():
    return os.path.exists(AUTOSTART)


def set_autostart(on):
    """put the window into ~/.config/autostart, where every desktop looks for it"""
    if on:
        exe = launcher_path()
        if not exe:
            return False
        try:
            os.makedirs(AUTOSTART_DIR, exist_ok=True)
            with open(AUTOSTART, "w") as f:
                f.write(autostart_text(exe))
        except Exception:
            return False
        return True
    try:
        os.unlink(AUTOSTART)
    except FileNotFoundError:
        return True
    except Exception:
        return False
    return True
