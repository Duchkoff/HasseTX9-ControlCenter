# HasseTX9 ControlCenter для Windows 10/11

Версия для Linux живёт в корне репозитория. Это — версия для Windows: то же окно
(клавиатура, цвет, яркость, эффекты, кривая, вентиляторы), тот же файл настроек,
русский и английский.

## Как здесь устроено железо

На Linux подсветка — это `/sys/class/leds/*kbd_backlight*`, вентиляторы — `/dev/tuxedo_io`;
и то и другое создают модули `tuxedo-drivers`, которые едут внутри пакета. В Windows таких
файлов нет.

Прошивка ноутбука отдаёт свои функции через ACPI `_DSM` (UUID
`93f224e4-fbdc-4bbf-add6-db71bdc0afad` на устройстве `ACPI\CLV0001`). Прямо из
пользовательского процесса вызвать `_DSM` нельзя, поэтому нужен подписанный драйвер.
На этой машине Windows уже установила драйвер Insyde **AcpiBridge** (`oem1.inf`,
`ACPI\CLV0001`) — он открывает интерфейс устройства
`{86994c74-ad43-4812-b7e7-0c420b5c5fd7}` и приватный IOCTL `0x322400`, внутри которого
делает тот же самый `_DSM`-вызов, что и `clevo_acpi` в Linux.

`cc/hw.py` работает через этот драйвер, без вендорского Control Center и без DLL.

Запрос к мосту — 1056 байт (`0x420`, меньше драйвер не принимает):

```text
0x00  16 байт UUID _DSM (93f224e4-…), в порядке памяти Windows
0x10  revision (Clevo его не использует, 0)
0x14  "_DSM"
0x18  команда
0x1C  длина пакета ниже (260)
0x1E  один аргумент: заголовок 0x01000002 (буфер, 256 байт) и данные
0x22  256 байт буфера — сюда ложатся аргументы команды
```

Ответ — `ACPI_EVAL_OUTPUT_BUFFER`: магия `0x426F6541` («AeoB»), длина, число
аргументов, затем 256-байтовый буфер с данными прошивки. Телеметрия вентиляторов
(команда `0x0C`): обороты `data[2..3]` и `data[4..5]` (старший байт первый),
скважность `data[16]` и `data[19]`, температуры `data[18]` и `data[21]`.

## Если включена панель производителя

Панель Clevo/TUXEDO в Game Bar (и обычный Control Center) пишет в тот же ACPI-мост.
Приложение больше не трогает железо само: при запуске ничего не отправляется, фоновая
анимация подсветки не гонит команды каждые 300 мс. Команда уходит только тогда, когда
вы сами меняете цвет, яркость, эффект или скорость вентилятора. Две программы не могут
управлять одним и тем же железом без конфликта — включённой должна быть только одна
панель, иначе они будут перебивать друг друга.

## Скачать

Готовый `HasseTX9ControlCenter.exe` (Windows 10/11, x64) — в релизе
[windows-preview](https://github.com/Duchkoff/HasseTX9-ControlCenter/releases/tag/windows-preview).
Ставить ничего не нужно. Сборка без подписи: SmartScreen → «Подробнее» → «Выполнить
в любом случае», запуск от имени администратора — для доступа к драйверу ACPI.

## Как это выглядит

| Клавиатура | Вентиляторы |
| --- | --- |
| ![Клавиатура](screenshots/ru-keyboard.png) | ![Вентиляторы](screenshots/ru-fans.png) |

| Keyboard | Fans |
| --- | --- |
| ![Keyboard](screenshots/en-keyboard.png) | ![Fans](screenshots/en-fans.png) |

## Что уже есть

- Окно на PySide6 в том же виде, что на Linux: крупный заголовок страницы,
  карточка-герой с клавиатурой, быстрые оттенки, колесо цвета и список эффектов
  рядом, кривая вентиляторов и карточки CPU/GPU с температурой и оборотами.
- Акцент окна берётся из выбранного цвета подсветки.
- Изменения уходят в железо только по действию пользователя; при запуске и в фоне
  приложение молчит, чтобы не спорить с панелью производителя.
- Русский и английский, переключение в меню **⋮ → Язык** без перезапуска.
- Настройки — `%APPDATA%\HasseTX9CC\state.json`, формат тот же, что на Linux.
- `--probe` печатает JSON с ответами моста и сохраняет его на рабочий стол.
- Сборка `.exe` — GitHub Actions (`.github/workflows/windows.yml`), артефакт
  `HasseTX9ControlCenter.exe`; готовый файл кладётся в релиз **windows-preview**.
- Один `.exe` (~26 МБ), ставить ничего не нужно, рядом лежит только иконка в ресурсах.

## Что нужно проверить на реальной Windows

Протокол моста известен из статического разбора `InsydeDCHU.dll` и
`AcpiBridge.sys` (IOCTL, магия ответа `0x426f6541`, структура запроса), но на живой
машине ещё не запускался. Первый запуск:

```powershell
.\HasseTX9ControlCenter.exe --probe
```

или старый добрый `probe.ps1` (он теперь тоже пробует мост, только геттеры):

```powershell
powershell -ExecutionPolicy Bypass -File .\probe.ps1
```

На рабочем столе появится `hassetx9-probe.json` / `hassetx9-bridge.json`. По нему
видно, какой из двух вариантов запроса подтвердился и как разложен ответ. После этого
`hw.py` доводится до конца — и приложение начинает реально управлять подсветкой
и вентиляторами.

Пока протокол не подтверждён, окно работает, настройки сохраняются, а на железо
ничего не пишется.

## Запуск из исходников

```powershell
pip install PySide6-Essentials
$env:PYTHONPATH = "windows"
python -m cc
```

## Статус

- [x] Разбор протокола Clevo (`driver/clevo_wmi.c`, `driver/clevo_acpi.c`).
- [x] Драйвер AcpiBridge найден в Windows на этой машине, IOCTL разобран.
- [x] Окно, язык, настройки, предпросмотр.
- [x] Сборка `.exe` в GitHub Actions.
- [x] Формат запроса снят с самого `AcpiBridge.sys` и сверен с разбором `InsydeDCHU.dll`.
- [ ] Ответ драйвера на живой Windows (первый заход вернул 122 — буфер был мал).
- [ ] Запись подсветки и вентиляторов, проверка на железе.

## English

This is the Windows 10/11 build of the same app: the same window (keyboard colour,
brightness, effects, fan curve, per-fan speeds), the same state file, Russian and
English. Linux reaches the hardware through sysfs and `/dev/tuxedo_io`; Windows uses
Clevo's ACPI `_DSM` (UUID `93f224e4-…`) through the signed Insyde **AcpiBridge**
driver that Windows already installs for `ACPI\CLV0001`: device interface
`{86994c74-…}`, IOCTL `0x322400`.

The bridge protocol was taken from `AcpiBridge.sys` itself (its `_DSM` handler)
and matches the notes on `InsydeDCHU.dll`: a 1056-byte request with the `_DSM`
UUID, revision, `"_DSM"`, the command and one package holding a 256-byte buffer.
A successful answer starts with `0x426F6541`; fan telemetry (command `0x0C`) is in
that buffer. The first run on the real machine returned 122 because the old
20-byte request was too short; the window will now show whether the fixed request
gets an answer.

The app no longer writes to the hardware on its own: nothing is sent at launch and no
background animation keeps pushing colours. A command leaves only when you move a
slider or pick a colour, effect or fan speed. The vendor panel (Game Bar / Control
Center) writes to the same ACPI bridge, so only one of the two can be in charge at a
time — otherwise they keep overriding each other.
