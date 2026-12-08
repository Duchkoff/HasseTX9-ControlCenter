"""Entry point: the window, or a read-only hardware report for the log."""
import json
import sys


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--version" in args:
        from . import __version__
        print(__version__)
        return 0
    if "--probe" in args:
        from .hw import Hardware
        hardware = Hardware()
        if hardware.available:
            hardware.check()
        report = hardware.report()
        print(json.dumps(report, indent=2, ensure_ascii=False))
        path = hardware.save_report()
        if path:
            print("saved: %s" % path, file=sys.stderr)
            if sys.platform == "win32":
                import ctypes
                ctypes.windll.user32.MessageBoxW(
                    None, "Saved:\n%s" % path, "HasseTX9 ControlCenter", 0x40)
        return 0
    from .ui import run
    return run([sys.argv[0]] + args)


if __name__ == "__main__":
    raise SystemExit(main())
