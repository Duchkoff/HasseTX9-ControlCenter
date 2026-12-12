"""i18n: two languages, no gettext.

The language is picked from the saved preference first, then from the system locale.
The menu writes the preference to ~/.config/hassetx9-cc/state.json, so the choice
survives restarts and is the same for the window and the daemon.
"""
import json
import os

RU = {
    "app.name": "HasseTX9 ControlCenter",
    "app.comment": "Подсветка клавиатуры и вентиляторы ноутбуков Clevo/TUXEDO",
    "page.keyboard": "Клавиатура",
    "page.fans": "Вентиляторы",
    "rgb.title": "Подсветка клавиатуры",
    "rgb.color": "Цвет",
    "rgb.brightness": "Яркость",
    "rgb.power": "Подсветка",
    "rgb.on": "Вкл.",
    "rgb.off": "Выкл.",
    "rgb.effects": "Эффекты",
    "rgb.static": "Статичный",
    "rgb.rainbow": "Радуга",
    "rgb.breathe": "Дыхание",
    "rgb.drag": "Тяните по колесу — цвет применяется сразу",
    "rgb.static_hint": "Один цвет на всей клавиатуре",
    "rgb.rainbow_hint": "Цвета плавно перетекают",
    "rgb.breathe_hint": "Цвет мягко пульсирует",
    "rgb.onezone": "Одна зона: цвет и эффекты — на всю клавиатуру",
    "rgb.keep_hint": "Цвет и эффект сохраняются после перезагрузки.",
    "rgb.soft_note": "У этой клавиатуры одна зона подсветки, поэтому радугу и дыхание рисует приложение.",
    "rgb.missing": "Подсветка клавиатуры не найдена.",
    "rgb.missing_hint": "Нужны модули ядра для клавиатуры. Нажмите «Разрешить доступ» — приложение соберёт их само через DKMS (около минуты).",
    "rgb.cant_write": "Клавиатура есть, но писать может только администратор. Разреши доступ ниже.",
    "fans.title": "Вентиляторы",
    "fans.curve": "Кривая вентиляторов",
    "fans.curve_hint": "Авто-вентиляторы идут по этой кривой: температура → скорость",
    "fans.our_curve": "Наша кривая",
    "fans.firmware": "Прошивка",
    "fans.auto": "По кривой",
    "fans.manual": "Вручную",
    "fans.speed": "Скорость",
    "fans.temp": "Температура",
    "fans.missing": "Вентиляторы не найдены.",
    "fans.missing_hint": "Нужен модуль tuxedo_io для вентиляторов. Нажмите «Разрешить доступ» — приложение соберёт его само через DKMS (около минуты).",
    "fans.permission": "Вентиляторы есть, но /dev/tuxedo_io доступен только администратору. Разреши доступ ниже.",
    "fans.nohw": "Драйвер загружен, но не отвечает. Попробуй перезагрузиться.",
    "fans.present": "есть",
    "fans.per_fan_hint": "Каждый вентилятор можно оставить на кривой или задать ему свою скорость.",
    "setup.title": "Нужен доступ к железу",
    "setup.body": "Подсветка и вентиляторы принадлежат root. Один раз разреши доступ: правило udev и маленький сервис отдадут их твоей группе, пароль больше не понадобится.",
    "setup.button": "Разрешить доступ",
    "setup.working": "Запрашиваю права и собираю модули…",
    "setup.done": "Доступ настроен",
    "setup.failed": "Не удалось получить доступ",
    "setup.cancelled": "Запрос прав отменён",
    "setup.manual": "Можно и вручную: sudo hassetx9-controlcenter --grant",
    "app.about": "О программе",
    "app.quit": "Закрыть",
    "app.footer": "Подсветка и вентиляторы Clevo/TUXEDO · работает в любом окружении",
    "app.start": "Запускать в фоне",
    "app.start_hint": "Эффект подсветки и кривая вентиляторов работают, даже когда окно закрыто",
    "app.no_display": "Нет графического окружения",
    "page.keyboard.subtitle": "Цвет, яркость и эффект — сразу на клавиатуре",
    "page.fans.subtitle": "Кривая, температуры и скорость каждого вентилятора",
    "rgb.presets": "Быстрый выбор",
    "rgb.preset_ice": "Лёд",
    "rgb.preset_mint": "Мята",
    "rgb.preset_lime": "Лайм",
    "rgb.preset_gold": "Золото",
    "rgb.preset_coral": "Коралл",
    "rgb.preset_rose": "Роза",
    "rgb.preset_violet": "Фиалка",
    "rgb.preset_blue": "Синий",
    "fans.help.title": "Как это работает",
    "fans.help.curve": "Тяните точки мышью, двойной клик — новая точка, правый клик — убрать.",
    "fans.help.profile": "«По кривой» — вентилятор идёт за температурой, «Вручную» — держит свою скорость.",
    "fans.help.keep": "Настройки сохраняются и работают в фоне, даже когда окно закрыто.",
    "lang.menu": "Язык",
    "lang.system": "Как в системе",
    "lang.ru": "Русский",
    "lang.en": "English",
    "lang.changed": "Язык переключён",
    "tray.show": "Показать окно",
    "tray.autostart": "Запускать с системой",
    "tray.quit": "Выход",
    "tray.tooltip": "Подсветка и вентиляторы",
    "tray.hint": "Свернулось в трей: значок в баре, клик — открыть окно.",
}

EN = {
    "app.name": "HasseTX9 ControlCenter",
    "app.comment": "Keyboard lighting and fans for Clevo/TUXEDO laptops",
    "page.keyboard": "Keyboard",
    "page.fans": "Fans",
    "rgb.title": "Keyboard lighting",
    "rgb.color": "Colour",
    "rgb.brightness": "Brightness",
    "rgb.power": "Backlight",
    "rgb.on": "On",
    "rgb.off": "Off",
    "rgb.effects": "Effects",
    "rgb.static": "Static",
    "rgb.rainbow": "Rainbow",
    "rgb.breathe": "Breathe",
    "rgb.drag": "Drag around the wheel — the colour is applied right away",
    "rgb.static_hint": "One colour across the keyboard",
    "rgb.rainbow_hint": "The colours flow into each other",
    "rgb.breathe_hint": "The colour softly pulses",
    "rgb.onezone": "One zone: the colour and the effects cover the whole keyboard",
    "rgb.keep_hint": "The colour and the effect survive a reboot.",
    "rgb.soft_note": "This keyboard has one lighting zone, so rainbow and breathe are animated by the app.",
    "rgb.missing": "No keyboard backlight was found.",
    "rgb.missing_hint": "The kernel modules for the keyboard are missing. Press “Allow access”: the app builds them itself with DKMS (about a minute).",
    "rgb.cant_write": "The keyboard is there, but only the administrator can write it. Grant access below.",
    "fans.title": "Fans",
    "fans.curve": "Fan curve",
    "fans.curve_hint": "Auto fans follow this curve: temperature → speed",
    "fans.our_curve": "Our curve",
    "fans.firmware": "Firmware",
    "fans.auto": "Follows the curve",
    "fans.manual": "Fixed speed",
    "fans.speed": "Speed",
    "fans.temp": "Temperature",
    "fans.missing": "No fans were found.",
    "fans.missing_hint": "The tuxedo_io module for the fans is missing. Press “Allow access”: the app builds it itself with DKMS (about a minute).",
    "fans.permission": "The fans are there, but /dev/tuxedo_io is for the administrator. Grant access below.",
    "fans.nohw": "The driver is loaded but does not answer. Try a reboot.",
    "fans.present": "present",
    "fans.per_fan_hint": "Every fan can follow the curve or keep a speed of its own.",
    "setup.title": "Access to the hardware is needed",
    "setup.body": "The backlight and the fans belong to root. Allow access once: a udev rule and a small service hand them to your group, and no password is asked again.",
    "setup.button": "Allow access",
    "setup.working": "Asking for permission and building the modules…",
    "setup.done": "Access is set up",
    "setup.failed": "Could not get access",
    "setup.cancelled": "The request was cancelled",
    "setup.manual": "Or by hand: sudo hassetx9-controlcenter --grant",
    "app.about": "About",
    "app.quit": "Quit",
    "app.footer": "Keyboard lighting and fans for Clevo/TUXEDO · works in any desktop",
    "app.start": "Keep running in the background",
    "app.start_hint": "The effect and the fan curve keep working while the window is closed",
    "app.no_display": "No graphical session",
    "page.keyboard.subtitle": "Colour, brightness and effect — live on the keyboard",
    "page.fans.subtitle": "The curve, the temperatures and the speed of every fan",
    "rgb.presets": "Quick colours",
    "rgb.preset_ice": "Ice",
    "rgb.preset_mint": "Mint",
    "rgb.preset_lime": "Lime",
    "rgb.preset_gold": "Gold",
    "rgb.preset_coral": "Coral",
    "rgb.preset_rose": "Rose",
    "rgb.preset_violet": "Violet",
    "rgb.preset_blue": "Blue",
    "fans.help.title": "How it works",
    "fans.help.curve": "Drag the points with the mouse, double-click to add one, right-click to remove.",
    "fans.help.profile": "“Follows the curve” tracks the temperature, “Fixed speed” holds a speed of its own.",
    "fans.help.keep": "The settings are saved and keep working in the background while the window is closed.",
    "lang.menu": "Language",
    "lang.system": "Same as the system",
    "lang.ru": "Русский",
    "lang.en": "English",
    "lang.changed": "Language switched",
    "tray.show": "Show window",
    "tray.autostart": "Start with the system",
    "tray.quit": "Quit",
    "tray.tooltip": "Lighting and fans",
    "tray.hint": "Minimised to the tray: click the icon in the bar to open the window.",
}


_preference = None


def _saved():
    """the language chosen in the menu, "" when the system decides"""
    global _preference
    if _preference is None:
        try:
            with open(os.path.join(os.path.expanduser("~"), ".config", "hassetx9-cc",
                                   "state.json")) as f:
                _preference = (json.load(f).get("lang") or "").strip()
        except Exception:
            _preference = ""
    return _preference


def set_language(value):
    """remember the choice in the state file, so the daemon and the next run use it too"""
    global _preference
    _preference = value or ""
    try:
        from . import core
        st = core.load_state()
        st["lang"] = _preference
        core.save_state(st)
    except Exception:
        pass


def preference():
    """the saved choice: "ru", "en" or "" for the system locale"""
    return _saved()


def language():
    pref = _saved()
    if pref in ("ru", "en"):
        return pref
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var, "")
        if v:
            return "ru" if v.lower().startswith("ru") else "en"
    return "en"


TABLE = {"ru": RU, "en": EN}

# the short names the menu shows
NAMES = {"ru": "Русский", "en": "English"}


def tr(key, lang=None):
    lang = lang or language()
    return TABLE.get(lang, EN).get(key) or EN.get(key) or key
