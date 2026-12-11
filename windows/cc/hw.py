"""Hardware access for the Windows build.

Windows has neither sysfs nor /dev/tuxedo_io.  The laptop talks to its firmware
through Clevo's ACPI _DSM (UUID 93f224e4-fbdc-4bbf-add6-db71bdc0afad on
ACPI\\CLV0001), and the only user-mode way in is the signed Insyde "AcpiBridge"
driver, which the machine already has as an oem*.inf.  It exposes a device
interface and the private IOCTL 0x322400; inside, the driver turns a 0x420-byte
request into the same _DSM call the Linux clevo_acpi module makes.

The request layout comes from the driver itself (AcpiBridge.sys, handler
0x140006000) and matches the notes on InsydeDCHU.dll: the _DSM UUID, revision,
"_DSM", the command, and one package holding a 256-byte buffer.  A successful
answer is an ACPI_EVAL_OUTPUT_BUFFER: magic 0x426F6541, length, count, then the
256-byte buffer with the firmware data.
"""
from __future__ import annotations

import ctypes
import json
import os
import struct
import uuid

GUID = "{86994c74-ad43-4812-b7e7-0c420b5c5fd7}"
DSM_UUID_STRING = "93f224e4-fbdc-4bbf-add6-db71bdc0afad"
IOCTL_DSM = 0x322400
IOCTL_SETTINGS = 0x32240C
ANSWER_MAGIC = 0x426F6541
DSM_UUID = uuid.UUID(DSM_UUID_STRING)
REQUEST_SIZE = 0x420          # the driver refuses a smaller input buffer
ARG_BUFFER_HEADER = 0x01000002  # ACPI argument: 256-byte buffer

# the Clevo commands, from driver/clevo_interfaces.h
CMD_GET_SPECS = 0x0D
CMD_SET_KB_RGB = 0x67
CMD_SET_FANSPEED = 0x68
CMD_SET_FANSPEED_AUTO = 0x69
SUB_RGB_ZONE_0 = 0xF0000000
SUB_RGB_BRIGHTNESS = 0xF4000000
MODE_VALUES = {
    # The firmware of this one-zone keyboard only knows a plain colour: rainbow
    # and breathe are painted by the window itself (as the Linux daemon does),
    # so they must never be sent as an effect command here.
    "static": 0x00000000,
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


def _payload(cmd, arg=0):
    """The request AcpiBridge expects (290 meaningful bytes, 0x420 in total).

    0x00  the ACPI _DSM UUID, GUID memory layout
    0x10  revision, unused by Clevo
    0x14  "_DSM"
    0x18  the Clevo command
    0x1C  length of the package that follows (260)
    0x1E  one argument: header 0x01000002 (buffer, 256 bytes) and the data

    The firmware always takes a package with a single 256-byte buffer; the
    command arguments go at the start of that buffer.
    """
    buf = bytearray(REQUEST_SIZE)
    buf[0:16] = DSM_UUID.bytes_le
    struct.pack_into("<II", buf, 0x10, 0, 0x4D53445F)
    struct.pack_into("<I", buf, 0x18, cmd & 0xFFFFFFFF)
    struct.pack_into("<H", buf, 0x1C, 0x0104)
    struct.pack_into("<I", buf, 0x1E, ARG_BUFFER_HEADER)
    struct.pack_into("<I", buf, 0x22, arg & 0xFFFFFFFF)
    return bytes(buf)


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

    def _ioctl(self, payload, size=0x4000):
        out = ctypes.create_string_buffer(size)
        returned = ctypes.c_uint32(0)
        ok = _kernel32.DeviceIoControl(
            self.handle, IOCTL_DSM, payload, len(payload),
            out, size, ctypes.byref(returned), None)
        if not ok:
            error = ctypes.get_last_error()
            if error == 122 and size < 0x10000:
                # the driver reports how many bytes it wants to return
                bigger = min(max(returned.value, size * 2), 0x10000)
                if bigger > size:
                    return self._ioctl(payload, bigger)
            raise HardwareError("DeviceIoControl failed: %d" % error)
        return out.raw[:returned.value]

    def call(self, cmd, arg=0):
        """One _DSM call; returns the raw answer, magic included."""
        if not self.open:
            raise HardwareError(self.error or "bridge is closed")
        raw = self._ioctl(_payload(cmd, arg))
        if len(raw) < 4 or struct.unpack_from("<I", raw)[0] != ANSWER_MAGIC:
            raise HardwareError("unexpected answer: %s" % raw[:16].hex())
        return raw

    # ---- decoding -------------------------------------------------------
    @staticmethod
    def answer_bytes(raw):
        """The 256-byte argument that follows the ACPI output header.

        ACPI_EVAL_OUTPUT_BUFFER is signature, length, count, and then one
        ACPI_METHOD_ARGUMENT (type, length, data).
        """
        if len(raw) < 0x14:
            return b""
        if struct.unpack_from("<I", raw, 0x0C)[0] == ARG_BUFFER_HEADER:
            start = 0x10
        elif struct.unpack_from("<I", raw, 0x10)[0] == ARG_BUFFER_HEADER:
            start = 0x14
        else:
            start = 0x10
        return raw[start:start + 256]

    @staticmethod
    def answer_int(raw):
        data = AcpiBridge.answer_bytes(raw)
        if len(data) >= 4:
            value = struct.unpack_from("<I", data)[0]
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
        for cmd in (commands or [PACKAGE_FAN_TELEMETRY, PACKAGE_FAN_TABLE, 0x3D]):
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
    cpu_raw = (data[2] << 8) | data[3]
    gpu_raw = (data[4] << 8) | data[5]

    def rpm(field):
        # the firmware field is a period, not a literal count
        if not field:
            return 0
        return int(round((60.0 / (0.00005565217391304348 * field)) * 2))

    return {
        "cpu": {"temp": data[18], "duty": data[16], "rpm": rpm(cpu_raw)},
        "gpu": {"temp": data[21], "duty": data[19], "rpm": rpm(gpu_raw)},
    }
