"""The state file of the Windows build.

Same shape as the Linux one, so a state.json can be copied between the two:
"rgb" with the colour, the brightness and the effect, "fans" with the curve and
the per-fan mode, and "lang".  On Windows it lives in %APPDATA%\\HasseTX9CC.
"""
import json
import os

DEFAULT_COLOR = "#7C4DFF"
DEFAULT_CURVE = [[35, 0], [45, 25], [55, 35], [65, 50], [75, 65], [85, 82], [95, 100]]


def state_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "HasseTX9CC")


def state_path():
    return os.path.join(state_dir(), "state.json")


def default_state():
    return {
        "rgb": {"on": True, "brightness": 80, "color": DEFAULT_COLOR, "mode": "static"},
        "fans": {"enabled": True, "curve": [list(p) for p in DEFAULT_CURVE],
                 "fans": [{"auto": True, "speed": 45} for _ in range(3)]},
        "lang": "",
    }


def _merge(base, extra):
    out = json.loads(json.dumps(base))
    if isinstance(extra, dict):
        for key, value in extra.items():
            if key in out and isinstance(out[key], dict) and isinstance(value, dict):
                out[key] = _merge(out[key], value)
            else:
                out[key] = value
    return out


def load_state():
    try:
        with open(state_path()) as f:
            return _merge(default_state(), json.load(f))
    except Exception:
        return default_state()


def save_state(state):
    try:
        os.makedirs(state_dir(), exist_ok=True)
        tmp = state_path() + ".tmp"
        with open(tmp, "w") as f:
            json.dump(state, f, indent=2)
        os.replace(tmp, state_path())
    except Exception:
        pass
