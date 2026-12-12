"""hassetx9-controlcenter: one command for the window, the daemon and the root setup."""
import os
import json
import sys

from . import __version__


def _need_display():
    return bool(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"))


def _value(args, name):
    """--name value or --name=value"""
    for i, a in enumerate(args):
        if a == name and i + 1 < len(args):
            return args[i + 1]
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return ""


def _quick(args):
    """the one-line commands: turn the light off, set a colour, choose an effect"""
    from . import core, services

    want = any(a in args for a in ("--off", "--on", "--toggle", "--color", "--brightness", "--mode"))
    if not want:
        return None
    st = core.load_state()
    rgb = st["rgb"]
    color = _value(args, "--color")
    if color:
        parsed = core.parse_color(color)
        if not parsed:
            sys.stderr.write("hassetx9-controlcenter: %s is not a colour like #7C4DFF\n" % color)
            return 2
        rgb["color"] = parsed
        rgb["mode"] = "static"
        rgb["on"] = True
    level = _value(args, "--brightness")
    if level:
        try:
            rgb["brightness"] = max(0, min(100, int(round(float(level)))))
        except Exception:
            sys.stderr.write("hassetx9-controlcenter: the brightness must be 0..100\n")
            return 2
        rgb["on"] = rgb["brightness"] > 0
    mode = _value(args, "--mode")
    if mode:
        mode = core.norm_mode(mode)
        if not mode:
            sys.stderr.write("hassetx9-controlcenter: the effect is static, rainbow or breathe\n")
            return 2
        rgb["mode"] = mode
        rgb["on"] = True
    # the power flags come last, so "--brightness 50 --off" really ends up off
    if "--off" in args:
        rgb["on"] = False
    if "--on" in args:
        rgb["on"] = True
        if int(rgb.get("brightness", 0)) <= 0:
            rgb["brightness"] = 80
    if "--toggle" in args:
        rgb["on"] = rgb.get("on") is False
        if rgb["on"] and int(rgb.get("brightness", 0)) <= 0:
            rgb["brightness"] = 80
    core.save_state(st)
    ok, why = core.apply_rgb(rgb)
    if rgb["mode"] in core.SOFT and rgb["on"]:
        services.ensure_running()
    if "--quiet" not in args:
        if not ok:
            sys.stderr.write("hassetx9-controlcenter: cannot write the backlight (%s)\n" % why)
            return 1
        print("off" if rgb["on"] is False else "%s %s %d%%" % (rgb["mode"], rgb["color"], rgb["brightness"]))
    return 0 if ok else 1


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    args = argv[1:]

    if "--grant" in args:
        from . import grant
        return grant.root_setup()
    if "--install-driver" in args:
        from . import driver
        ok, msg = driver.install(force="--force" in args)
        print(msg)
        return 0 if ok else 1
    if "--driver-status" in args:
        from . import driver
        print(json.dumps({"hardware": driver.have_hardware(),
                          "sources": driver.driver_dir()}, ensure_ascii=False))
        return 0
    if "--grant-check" in args:
        from . import core
        return 0 if core.access_ok() else 1
    if "--daemon" in args:
        from . import daemon
        return daemon.run()
    if "--install-service" in args:
        from . import services
        ok = services.install()
        services.ensure_running()
        print("service installed" if ok else "could not install the user service")
        return 0 if ok else 1
    if "--uninstall-service" in args:
        from . import services
        services.uninstall()
        print("service removed")
        return 0
    if "--version" in args:
        print(__version__)
        return 0
    if "--help" in args or "-h" in args:
        print(__doc__)
        print(
            "  hassetx9-controlcenter                 the window\n"
            "  hassetx9-controlcenter --fans          the window, on the fan page\n"
            "  hassetx9-controlcenter --daemon        the effect and the fan curve, no window\n"
            "  hassetx9-controlcenter --grant         root setup: udev rule, access and the driver if it is missing\n"
            "  hassetx9-controlcenter --install-driver root: build the bundled tuxedo modules with DKMS\n"
            "  hassetx9-controlcenter --off / --on / --toggle\n"
            "  hassetx9-controlcenter --color '#7C4DFF' --brightness 80 --mode static|rainbow|breathe\n"
            "  hassetx9-controlcenter --install-service / --uninstall-service\n"
            "  hassetx9-controlcenter --version\n"
        )
        return 0

    quick = _quick(args)
    if quick is not None:
        return quick

    if not _need_display():
        sys.stderr.write("hassetx9-controlcenter: no Wayland or X display\n")
        return 1

    from .ui.window import App
    page = "fans" if ("--fans" in args or "--page=fans" in args) else "keyboard"
    app = App(page, minimized="--minimized" in args)
    return app.run([argv[0]])


if __name__ == "__main__":
    sys.exit(main())
