"""Hardware access for the Windows build.

Windows has neither sysfs nor /dev/tuxedo_io.  The laptop talks to its firmware
through Clevo's ACPI _DSM (UUID 93f224e4-fbdc-4bbf-add6-db71bdc0afad on
ACPI\\CLV0001), and the only user-mode way in is the signed Insyde "AcpiBridge"
driver, which the machine already has as an oem*.inf.  It exposes a device
interface and the private IOCTL 0x322400; inside, the driver turns a small
request into the same _DSM call the Linux clevo_acpi module makes.

The request layout below comes from static analysis of InsydeDCHU.dll and
AcpiBridge.sys (see windows/README.md).  It is verified by --probe on the real
machine: the driver answers every call with a buffer that starts with the magic
0x426F6541, and the probe prints the exact bytes.
"""
from __future__ import annotations

import ctypes
import json
import os
import struct
import uuid

GUID = "{86994c74-ad43-4812-b7e7-0c420b5c5fd7}"
IOCTL_DSM = 0x322400
IOCTL_SETTINGS = 0x32240C
ANSWER_MAGIC = 0x426F6541

# the Clevo commands, from driver/clevo_interfaces.h
CMD_GET_SPECS = 0x0D
CMD_SET_KB_RGB = 0x67
CMD_SET_FANSPEED = 0x68
CMD_SET_FANSPEED_AUTO = 0x69
SUB_RGB_ZONE_0 = 0xF0000000
SUB_RGB_BRIGHTNESS = 0xF4000000
MODE_VALUES = {
    "static": 0x00000000,
    "breathe": 0x1002A000,
    "rainbow": 0x33010000,
}
PACKAGE_FAN_TELEMETRY = 0x0C
PACKAGE_FAN_TABLE = 0x0D


class HardwareError(Exception):
    pass


def _rgb_word(color):
    """#RRGGBB -> the byte order the Clevo firmware expects."""
    color = color.lstrip("#")
    red, green, blue = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return ((blue & 0xFF) << 16) | ((red & 0xFF) << 8) | (green & 0xFF)


if os.name == "nt":
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _cfgmgr32 = ctypes.WinDLL("cfgmgr32")

    _kernel32.CreateFileW.restype = ctypes.c_void_p
    _kernel32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
                                      ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32,
                                      ctypes.c_void_p]
    _kernel32.DeviceIoControl.restype = ctypes.c_int
    _kernel32.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
                                          ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                                          ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
    _kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    _cfgmgr32.CM_Get_Device_Interface_List_SizeW.restype = ctypes.c_uint32
    _cfgmgr32.CM_Get_Device_Interface_List_SizeW.argtypes = [
        ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]
    _cfgmgr32.CM_Get_Device_Interface_ListW.restype = ctypes.c_uint32
    _cfgmgr32.CM_Get_Device_Interface_ListW.argtypes = [
        ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32]


def _guid_bytes():
    return (ctypes.c_ubyte * 16)(*uuid.UUID(GUID.strip("{}")).bytes_le)


def find_interfaces():
    """Every device interface path of the AcpiBridge (usually exactly one)."""
    if os.name != "nt":
        return []
    guid = _guid_bytes()
    length = ctypes.c_uint32(0)
    if _cfgmgr32.CM_Get_Device_Interface_List_SizeW(
            ctypes.byref(length), guid, None, 0) != 0 or length.value < 2:
        return []
    buf = ctypes.create_unicode_buffer(length.value)
    if _cfgmgr32.CM_Get_Device_Interface_ListW(
            guid, None, buf, length.value, 0) != 0:
        return []
    return [p for p in buf[:].split("\0") if p]


def _payload(cmd, arg, variant):
    """The 20-byte request the bridge wants.

    dword 0  the argument of the _DSM package (0 for the getters)
    dword 1  the "_DSM" marker
    dword 2  the Clevo command / function index
    then     the package description (0x0104, 0x01000002)
    """
    head = struct.pack("<III", arg & 0xFFFFFFFF, 0x4D53445F, cmd & 0xFF)
    tail = struct.pack("<HI", 0x0104, 0x01000002)
    if variant == 0:
        return head + tail + b"\x00\x00"                 # the dword sits at 0x0E
    if variant == 1:
        return head + tail[:2] + b"\x00\x00" + tail[2:]  # aligned at 0x10
    return head + tail + b"\x00\x00"


class AcpiBridge:
    """The Insyde AcpiBridge device, one handle and one IOCTL."""

    def __init__(self):
        self.paths = find_interfaces()
        self.path = None
        self.handle = None
        self.variant = None
        self.error = None
        if os.name != "nt":
            self.error = "not windows"
            return
        if not self.paths:
            self.error = "interface not found"
            return
        self.path = self.paths[0]
        self.handle = _kernel32.CreateFileW(
            self.path, 0xC0000000, 3, None, 3, 0x80, None)
        if not self.handle or self.handle == ctypes.c_void_p(-1).value:
            self.handle = None
            self.error = "open failed: %d" % ctypes.get_last_error()

    @property
    def open(self):
        return bool(self.handle)

    def close(self):
        if self.handle:
            _kernel32.CloseHandle(self.handle)
            self.handle = None

    def _ioctl(self, payload, size=0x4000, padded=False):
        out = ctypes.create_string_buffer(size)
        returned = ctypes.c_uint32(0)
        ok = _kernel32.DeviceIoControl(
            self.handle, IOCTL_DSM, payload, len(payload),
            out, size, ctypes.byref(returned), None)
        if not ok:
            # the answer includes the driver's header, so the old 0x420 buffer
            # was too short; grow it and retry
            error = ctypes.get_last_error()
            if error == 122 and size < 0x10000:
                bigger = min(max(returned.value, size * 2), 0x10000)
                if bigger > size:
                    return self._ioctl(payload, bigger, padded)
            # some firmware wants the request buffer itself to be padded; a
            # zero tail costs nothing and is ignored by the driver
            if error == 122 and not padded and len(payload) < 0x200:
                return self._ioctl(payload.ljust(0x200, b"\x00"), 0x4000, True)
            raise HardwareError("DeviceIoControl failed: %d" % error)
        return out.raw[:returned.value]

    def call(self, cmd, arg=0):
        """One _DSM call; returns the raw answer, magic included."""
        if not self.open:
            raise HardwareError(self.error or "bridge is closed")
        variants = [self.variant] if self.variant is not None else [0, 1]
        last = None
        for variant in variants:
            try:
                raw = self._ioctl(_payload(cmd, arg, variant))
            except HardwareError as exc:
                last = exc
                continue
            if len(raw) >= 4 and struct.unpack_from("<I", raw)[0] == ANSWER_MAGIC:
                self.variant = variant
                return raw
            last = HardwareError("unexpected answer: %s" % raw[:16].hex())
        raise last or HardwareError("no answer")

    # ---- decoding -------------------------------------------------------
    @staticmethod
    def answer_bytes(raw):
        """The ACPI package that follows the driver's 0x14-byte header."""
        if len(raw) <= 0x14:
            return b""
        return raw[0x14:]

    @staticmethod
    def answer_int(raw):
        for offset in (0x14, 0x18, 0x10):
            if len(raw) >= offset + 4:
                value = struct.unpack_from("<I", raw, offset)[0]
                if 0 < value < 0x7FFFFFFF:
                    return value
        return None

    def probe(self, commands=None):
        """Read-only report for the diagnostics page and --probe."""
        report = {
            "windows": os.name == "nt",
            "interfaces": self.paths,
            "open": self.open,
            "error": self.error,
            "variant": self.variant,
            "calls": {},
        }
        if not self.open:
            return report
        # every package here only answers questions: 0x67 is a setter and
        # must never be poked just to see whether the bridge is alive.
        for cmd in (commands or [CMD_GET_SPECS, 0x63, 0x52, 0x3D,
                                 PACKAGE_FAN_TELEMETRY]):
            entry = {"arg": 0}
            try:
                raw = self.call(cmd, 0)
                entry["answer"] = raw.hex()
                entry["length"] = len(raw)
                entry["int"] = self.answer_int(raw)
                entry["bytes"] = self.answer_bytes(raw)[:64].hex()
            except HardwareError as exc:
                entry["error"] = str(exc)
            report["calls"]["0x%02X" % cmd] = entry
        return report


class Hardware:
    """The facade the window talks to; every call is best-effort."""

    def __init__(self):
        self.bridge = AcpiBridge()
        self.error = self.bridge.error
        self.confirmed = False

    @property
    def available(self):
        return self.bridge.open

    def check(self):
        """Ask one harmless question to see whether the protocol really works."""
        try:
            self.bridge.call(CMD_GET_SPECS, 0)
            self.confirmed = True
            return True
        except HardwareError as exc:
            self.error = str(exc)
            return False

    # ---- keyboard -------------------------------------------------------
    def set_color(self, color):
        self.bridge.call(CMD_SET_KB_RGB, SUB_RGB_ZONE_0 | _rgb_word(color))
        return True

    def set_brightness(self, brightness):
        self.bridge.call(CMD_SET_KB_RGB,
                         SUB_RGB_BRIGHTNESS | (max(0, min(255, int(brightness))) & 0xFF))
        return True

    def set_effect(self, mode):
        self.bridge.call(CMD_SET_KB_RGB, MODE_VALUES.get(mode, 0))
        return True

    def apply_keyboard(self, on, brightness, color, mode):
        if not on:
            return self.set_brightness(0)
        if mode in MODE_VALUES and mode != "static":
            return self.set_effect(mode)
        self.set_color(color)
        return self.set_brightness(brightness)

    # ---- fans -----------------------------------------------------------
    def read_fans(self):
        """Temperatures and speeds from the live telemetry package."""
        try:
            raw = self.bridge.call(PACKAGE_FAN_TELEMETRY, 0)
        except HardwareError:
            return None
        return parse_telemetry(self.bridge.answer_bytes(raw))

    def set_fan_duty(self, duties):
        """duties: four 0..255 values, channel 1 first."""
        value = 0
        for index, duty in enumerate(duties[:4]):
            value |= (max(0, min(255, int(duty))) & 0xFF) << (8 * index)
        self.bridge.call(CMD_SET_FANSPEED, value)
        return True

    def set_fan_auto(self, mask=0x0F):
        self.bridge.call(CMD_SET_FANSPEED_AUTO, mask)
        return True

    def report(self):
        return self.bridge.probe()

    def save_report(self, directory=None):
        report = self.report()
        directory = directory or os.path.join(os.path.expanduser("~"), "Desktop")
        try:
            os.makedirs(directory, exist_ok=True)
            path = os.path.join(directory, "hassetx9-bridge.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2)
            return path
        except Exception:
            return None


def parse_telemetry(data):
    """Package 12, as decoded from FanSpeedSetting.exe (see README)."""
    if not data or len(data) < 32:
        return None
    cpu_raw = data[2] | (data[3] << 8)
    gpu_raw = data[4] | (data[5] << 8)

    def rpm(field):
        # the firmware field is a period, not a literal count
        if not field:
            return 0
        return int(round((60.0 / (0.00005565217391304348 * field)) * 2))

    return {
        "cpu": {"temp": data[18], "duty": data[16], "rpm": rpm(cpu_raw)},
        "gpu": {"temp": data[21], "duty": data[19], "rpm": rpm(gpu_raw)},
    }
