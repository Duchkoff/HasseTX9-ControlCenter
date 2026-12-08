"""daemon: keeps the keyboard effect and the fan curve applied without a window open.

It reads ~/.config/hassetx9-cc/state.json every tick, so pressing a button in the window is enough: the
file is rewritten and the next tick picks it up. Started by hassetx9-controlcenter.service (a systemd user unit
installed by install.sh), or by the window directly when systemd is not there.
"""
import math
import os
import signal
import time

from . import core, fans


def _write_pid():
    try:
        os.makedirs(core.CACHE, exist_ok=True)
        with open(os.path.join(core.CACHE, "daemon.pid"), "w") as f:
            f.write(str(os.getpid()))
    except Exception:
        pass


def _drop_pid():
    try:
        os.remove(os.path.join(core.CACHE, "daemon.pid"))
    except Exception:
        pass


class Painter:
    """the software effects of a one-zone keyboard: rainbow and breathe"""

    def __init__(self):
        self.t0 = time.time()
        self.zones = []
        self.modef = ""
        self.zones_at = 0.0
        self.last = None
        self.last_brightness = None
        self.state_mode = None

    def _refresh_zones(self):
        now = time.time()
        if not self.zones or now - self.zones_at > 3.0:
            self.zones, _, self.modef = core.find_leds()
            self.zones_at = now
        return self.zones

    def frame(self, rgb):
        zones = self._refresh_zones()
        if not zones or self.modef:
            return                      # a three-zone firmware runs its own effects
        mode = rgb["mode"]
        if not rgb.get("on", True) or int(rgb.get("brightness", 0)) <= 0:
            return
        if mode == "rainbow":
            color = core.hsv_rgb((time.time() - self.t0) * 0.055)
        elif mode == "breathe":
            k = 0.3 + 0.7 * (0.5 + 0.5 * math.sin((time.time() - self.t0) * 1.7))
            color = tuple(int(round(v * k)) for v in core.rgb_of(rgb["color"]))
        else:
            return
        # the same frame twice is a wasted ACPI call
        if color == self.last:
            return
        self.last = color
        for z in zones:
            core.wr(z + "/multi_intensity", "%d %d %d" % color)


class FanKeeper:
    def __init__(self):
        self.last = 0.0
        self.last_speed = {}
        self.was_enabled = None
        self.backend = None

    def _open(self):
        if self.backend is None:
            bk, _ = fans.detect()
            self.backend = bk
        return self.backend

    def tick(self, st):
        now = time.time()
        if now - self.last < 1.0:
            return
        self.last = now
        cfg = st["fans"]
        bk = self._open()
        if bk is None:
            return
        try:
            live = bk.fans()
        except Exception:
            bk.close()
            self.backend = None
            return
        if not cfg.get("enabled", True):
            if self.was_enabled:
                try:
                    bk.auto()
                except Exception:
                    pass
                self.was_enabled = False
            return
        self.was_enabled = True
        speeds = []
        for i, f in enumerate(live[:3]):
            choice = cfg["fans"][i] if i < len(cfg["fans"]) else {"auto": True, "speed": 45}
            if choice.get("auto", True) and f["present"] and f["temp"] > 1:
                target = core.snap(core.curve_at(cfg["curve"], f["temp"]))
            elif choice.get("auto", True):
                target = 0
            else:
                target = choice.get("speed", 45)
            target = core.snap(core.step(self.last_speed.get(i, f["speed"]), target))
            self.last_speed[i] = target
            speeds.append(target)
        try:
            bk.set_speeds(speeds)
        except Exception:
            bk.close()
            self.backend = None


def run():
    if core.daemon_pid() not in (0, os.getpid()):
        return 1                      # one daemon per user is enough
    _write_pid()

    stop = {"v": False}

    def bye(*_):
        stop["v"] = True

    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        try:
            signal.signal(s, bye)
        except Exception:
            pass

    painter = Painter()
    keeper = FanKeeper()
    next_frame = 0.0
    while not stop["v"]:
        st = core.load_state()
        now = time.monotonic()
        if now >= next_frame:
            try:
                painter.frame(st["rgb"])
            except Exception:
                pass
            next_frame = now + 0.09
        try:
            keeper.tick(st)
        except Exception:
            pass
        time.sleep(0.05)
    _drop_pid()
    return 0
