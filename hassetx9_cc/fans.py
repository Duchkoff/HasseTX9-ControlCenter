"""fans: reading and setting the fans of a Clevo/TUXEDO laptop.

The tuxedo_io driver gives one ioctl device for all three fans, with a packed 0..255 speed per fan and a
"let the firmware decide" command. On a laptop without that driver we fall back to any hwmon device that
exposes pwm* files. The same numbers as the kernel's tuxedo_io_ioctl.h are used here, so no headers are
needed at run time.
"""
import array
import fcntl
import glob
import os
import re

from . import core

DEV = "/dev/tuxedo_io"
NAMES = ["CPU", "GPU", "VRM"]


def _ioc(direction, kind, nr, size=8):
    return (direction << 30) | ((size & 0x3fff) << 16) | ((kind & 0xff) << 8) | (nr & 0xff)


R_HWCHECK = _ioc(2, 0xEC, 0x05)
R_FAN = [_ioc(2, 0xED, 0x10), _ioc(2, 0xED, 0x11), _ioc(2, 0xED, 0x12)]
W_FANSPEED = _ioc(1, 0xEE, 0x10)
W_FANAUTO = _ioc(1, 0xEE, 0x11)


def _read_int(fd, request):
    buf = array.array("i", [0])
    fcntl.ioctl(fd, request, buf, True)
    return int(buf[0]) & 0xffffffff


def _write_int(fd, request, value):
    buf = array.array("i", [int(value) & 0xffffffff])
    fcntl.ioctl(fd, request, buf)


class Tuxedo:
    kind = "tuxedo"

    def __init__(self, fd):
        self.fd = fd

    def fans(self):
        out = []
        for i in range(3):
            info = _read_int(self.fd, R_FAN[i])
            raw = info & 0xff
            temp = (info >> 16) & 0xff
            if temp >= 128:
                temp -= 256
            present = info != 0 and (temp > 1 or raw > 0)
            out.append({"index": i, "name": NAMES[i], "present": present,
                        "speed": core.snap(raw * 100.0 / 255.0),
                        "temp": temp if temp > 1 else -1, "rpm": -1})
        return out

    def set_speeds(self, percents):
        raw = [int(max(0, min(100, p)) * 255 // 100) for p in list(percents)[:3]]
        while len(raw) < 3:
            raw.append(0)
        _write_int(self.fd, W_FANSPEED, raw[0] | (raw[1] << 8) | (raw[2] << 16))

    def auto(self):
        _write_int(self.fd, W_FANAUTO, 0xF)

    def close(self):
        try:
            os.close(self.fd)
        except Exception:
            pass


class Hwmon:
    kind = "hwmon"

    def __init__(self, root):
        self.root = root
        self.pwms = sorted([p for p in glob.glob(root + "/pwm[0-9]*")
                            if re.search(r"/pwm\d+$", p)], key=lambda p: int(p.rsplit("pwm", 1)[1]))

    def _max_temp(self):
        best = -1
        for p in glob.glob(self.root + "/temp[0-9]*_input"):
            try:
                best = max(best, int(core.rd(p, "0")) // 1000)
            except Exception:
                pass
        return best

    def fans(self):
        out = []
        fallback = self._max_temp()
        for i, pwm in enumerate(self.pwms):
            n = int(pwm.rsplit("pwm", 1)[1])
            speed = core.snap(int(core.rd(pwm, "0") or 0) * 100.0 / 255.0)
            rpm = core.rd(self.root + "/fan%d_input" % n, "-1")
            temp = core.rd(self.root + "/temp%d_input" % n, "")
            try:
                t = int(temp) // 1000 if temp != "" else fallback
            except Exception:
                t = fallback
            out.append({"index": i, "name": core.rd(self.root + "/fan%d_label" % n, "Fan %d" % (n + 1)),
                        "present": True, "speed": speed, "temp": t,
                        "rpm": int(rpm) if rpm.lstrip("-").isdigit() else -1})
        return out

    def set_speeds(self, percents):
        for i, pwm in enumerate(self.pwms):
            n = int(pwm.rsplit("pwm", 1)[1])
            enable = self.root + "/pwm%d_enable" % n
            if os.path.exists(enable):
                core.wr(enable, 1)
            core.wr(pwm, int(max(0, min(100, percents[i] if i < len(percents) else 0)) * 255 / 100))

    def auto(self):
        for pwm in self.pwms:
            n = int(pwm.rsplit("pwm", 1)[1])
            enable = self.root + "/pwm%d_enable" % n
            if os.path.exists(enable):
                core.wr(enable, 2)

    def close(self):
        pass


def detect():
    """(backend, reason): tuxedo_io first, then any hwmon with pwm files"""
    if os.path.exists(DEV):
        try:
            fd = os.open(DEV, os.O_RDWR)
        except PermissionError:
            return None, "permission"
        except OSError:
            fd = -1
        if fd >= 0:
            try:
                if _read_int(fd, R_HWCHECK) == 1:
                    return Tuxedo(fd), ""
                os.close(fd)
            except OSError:
                try:
                    os.close(fd)
                except Exception:
                    pass
    for d in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        if glob.glob(d + "/pwm[0-9]*"):
            return Hwmon(d), ""
    if os.path.exists(DEV):
        return None, "nohw"
    return None, "nodriver"


def snapshot():
    """what the window shows: availability plus one entry per fan"""
    bk, reason = detect()
    if bk is None:
        return {"available": False, "reason": reason, "fans": []}
    try:
        fans = bk.fans()
    except Exception:
        fans = []
        reason = "nohw"
    finally:
        bk.close()
    if not fans:
        return {"available": False, "reason": reason or "nohw", "fans": []}
    return {"available": True, "reason": "", "fans": fans}


def _with_backend(fn):
    bk, reason = detect()
    if bk is None:
        return reason or "nodriver"
    try:
        fn(bk)
        return ""
    except Exception as e:
        return "io:%s" % e
    finally:
        bk.close()


def set_speed(index, percent):
    return _with_backend(lambda bk: bk.set_speeds(_packed(bk, index, percent)))


def _packed(bk, index, percent):
    """keep the other fans where they are, change only this one"""
    try:
        cur = [f["speed"] for f in bk.fans()]
    except Exception:
        cur = [0, 0, 0]
    while len(cur) < 3:
        cur.append(0)
    if 0 <= index < 3:
        cur[index] = percent
    return cur


def set_auto(index):
    return _with_backend(lambda bk: _auto_one(bk, index))


def _auto_one(bk, index):
    """the ioctl sends "firmware decides" for all fans at once; that is what the switch means"""
    bk.auto()
