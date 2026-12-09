"""Two languages for the Windows build.

The tables mirror hassetx9_cc/i18n.py and add the few strings that only make
sense here (the hardware layer is different on Windows).  The choice is saved in
the "lang" key of state.json; "" means "follow the system".
"""
import os

RU = {
    "app.name": "HasseTX9 ControlCenter",
    "app.comment": "Подсветка клавиатуры и вентиляторы ноутбуков Clevo/TUXEDO",
    "page.keyboard": "Клавиатура",
    "page.fans": "Вентиляторы",
    "page.keyboard.subtitle": "Цвет, яркость и эффект — сразу на клавиатуре",
    "page.fans.subtitle": "Кривая, температуры и скорость каждого вентилятора",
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
    "rgb.static_hint": "Один цвет на всей клавиатуре",
    "rgb.rainbow_hint": "Цвета плавно перетекают",
    "rgb.breathe_hint": "Цвет мягко пульсирует",
    "rgb.drag": "Тяните по колесу — цвет применяется сразу",
    "rgb.soft_note": "У этой клавиатуры одна зона подсветки, поэтому радугу и дыхание рисует приложение.",
    "rgb.keep_hint": "Цвет, яркость и эффект сохраняются и применяются при следующем запуске.",
    "rgb.presets": "Быстрый выбор",
    "rgb.preset_ice": "Лёд",
    "rgb.preset_mint": "Мята",
    "rgb.preset_lime": "Лайм",
    "rgb.preset_gold": "Золото",
    "rgb.preset_coral": "Коралл",
    "rgb.preset_rose": "Роза",
    "rgb.preset_violet": "Фиалка",
    "rgb.preset_blue": "Синий",
    "fans.title": "Вентиляторы",
    "fans.curve": "Кривая вентиляторов",
    "fans.curve_hint": "Авто-вентиляторы идут по этой кривой: температура → скорость",
    "fans.auto": "По кривой",
    "fans.manual": "Вручную",
    "fans.speed": "Скорость",
    "fans.temp": "Температура",
    "fans.per_fan_hint": "Каждый вентилятор можно оставить на кривой или задать ему свою скорость.",
    "fans.help.title": "Как это работает",
    "fans.help.curve": "Тяните точки мышью, двойной клик — новая точка, правый клик — убрать.",
    "fans.help.profile": "«По кривой» — вентилятор идёт за температурой, «Вручную» — держит свою скорость.",
    "fans.help.keep": "Настройки сохраняются между запусками.",
    "fans.help.windows": "Когда приложение закрыто, вентиляторами управляет прошивка ноутбука.",
    "fans.no_data": "нет данных",
    "fans.auto_mode": "Авто",
    "fans.firmware_on": "Управление прошивки",
    "fans.app_on": "Управление приложением",
    "fans.our_curve": "Наша кривая",
    "fans.firmware": "Прошивка",
    "hw.preview_only": "настройки пока только в предпросмотре",
    "lang.menu": "Язык",
    "lang.system": "Как в системе",
    "lang.ru": "Русский",
    "lang.en": "English",
    "lang.changed": "Язык переключён",
    "app.about": "О программе",
    "app.quit": "Закрыть",
    "app.footer": "Подсветка и вентиляторы Clevo/TUXEDO",
    "hw.title": "Железо",
    "hw.ready": "Мост ACPI найден, доступ есть",
    "hw.no_bridge": "Драйвер AcpiBridge не найден",
    "hw.no_bridge_hint": "В Windows должен быть установлен драйвер Insyde для ACPI\\CLV0001 (oem*.inf). Обычно он ставится вместе с системой; если его нет — установите пакет драйверов Clevo/TUXEDO.",
    "hw.no_protocol": "Мост есть, но протокол не подтвердился",
    "hw.no_protocol_hint": "Запустите диагностику: приложение запишет ответ моста в JSON, и по нему протокол будет доделан.",
    "hw.diagnostics": "Диагностика",
    "hw.saved": "Сохранено:",
    "hw.copy": "Скопировать",
    "hw.copied": "Скопировано",
    "hw.needs_admin": "Похоже, нужны права администратора. Запустите приложение от имени администратора и повторите.",
    "hw.not_windows": "Это сборка для Windows; здесь доступ к железу недоступен.",
}

EN = {
    "app.name": "HasseTX9 ControlCenter",
    "app.comment": "Keyboard lighting and fans for Clevo/TUXEDO laptops",
    "page.keyboard": "Keyboard",
    "page.fans": "Fans",
    "page.keyboard.subtitle": "Colour, brightness and effect — live on the keyboard",
    "page.fans.subtitle": "The curve, the temperatures and the speed of every fan",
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
    "rgb.static_hint": "One colour across the keyboard",
    "rgb.rainbow_hint": "The colours flow into each other",
    "rgb.breathe_hint": "The colour softly pulses",
    "rgb.drag": "Drag around the wheel — the colour is applied right away",
    "rgb.soft_note": "This keyboard has one lighting zone, so rainbow and breathe are animated by the app.",
    "rgb.keep_hint": "The colour, the brightness and the effect are saved and applied on the next start.",
    "rgb.presets": "Quick colours",
    "rgb.preset_ice": "Ice",
    "rgb.preset_mint": "Mint",
    "rgb.preset_lime": "Lime",
    "rgb.preset_gold": "Gold",
    "rgb.preset_coral": "Coral",
    "rgb.preset_rose": "Rose",
    "rgb.preset_violet": "Violet",
    "rgb.preset_blue": "Blue",
    "fans.title": "Fans",
    "fans.curve": "Fan curve",
    "fans.curve_hint": "Auto fans follow this curve: temperature → speed",
    "fans.auto": "Follows the curve",
    "fans.manual": "Fixed speed",
    "fans.speed": "Speed",
    "fans.temp": "Temperature",
    "fans.per_fan_hint": "Every fan can follow the curve or keep a speed of its own.",
    "fans.help.title": "How it works",
    "fans.help.curve": "Drag the points with the mouse, double-click to add one, right-click to remove.",
    "fans.help.profile": "“Follows the curve” tracks the temperature, “Fixed speed” holds a speed of its own.",
    "fans.help.keep": "The settings are saved between launches.",
    "fans.help.windows": "While the app is closed, the laptop firmware runs the fans.",
    "fans.no_data": "no data",
    "fans.auto_mode": "Auto",
    "fans.firmware_on": "Firmware control",
    "fans.app_on": "App control",
    "fans.our_curve": "Our curve",
    "fans.firmware": "Firmware",
    "hw.preview_only": "the settings stay in the preview for now",
    "lang.menu": "Language",
    "lang.system": "Same as the system",
    "lang.ru": "Русский",
    "lang.en": "English",
    "lang.changed": "Language switched",
    "app.about": "About",
    "app.quit": "Quit",
    "app.footer": "Keyboard lighting and fans for Clevo/TUXEDO",
    "hw.title": "Hardware",
    "hw.ready": "The ACPI bridge is there and answers",
    "hw.no_bridge": "The AcpiBridge driver was not found",
    "hw.no_bridge_hint": "Windows should have the Insyde driver for ACPI\\CLV0001 (an oem*.inf). It normally comes with the laptop; if it is missing, install the Clevo/TUXEDO driver package.",
    "hw.no_protocol": "The bridge is there, but the protocol did not confirm",
    "hw.no_protocol_hint": "Run the diagnostics: the app writes the bridge answer to JSON, and the protocol is finished from it.",
    "hw.diagnostics": "Diagnostics",
    "hw.saved": "Saved:",
    "hw.copy": "Copy",
    "hw.copied": "Copied",
    "hw.needs_admin": "Administrator rights may be needed. Start the app as administrator and try again.",
    "hw.not_windows": "This is the Windows build; the hardware is not reachable here.",
}

TABLE = {"ru": RU, "en": EN}
NAMES = {"ru": "Русский", "en": "English"}


def language(preference=""):
    preference = (preference or "").strip()
    if preference in ("ru", "en"):
        return preference
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if value:
            return "ru" if value.lower().startswith("ru") else "en"
    try:                                    # Windows itself
        import ctypes
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "ru" if (langid & 0xFF) == 0x19 else "en"
    except Exception:
        return "en"


def tr(key, lang="en"):
    return TABLE.get(lang, EN).get(key) or EN.get(key) or key
