# HasseTX9 ControlCenter для Windows 10/11

Это Windows-часть одного проекта HasseTX9 ControlCenter: окно, настройки и формат
`state.json` общие с Linux, отличается только слой доступа к железу.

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
Приложение больше не трогает железо само: при запуске ничего не отправляется. Команда
уходит только тогда, когда вы сами меняете цвет, яркость, эффект или скорость
вентилятора. Исключение — «Радуга» и «Дыхание»: у этой клавиатуры одна зона, поэтому
эти эффекты рисует само приложение, посылая по одному цвету примерно 11 раз в секунду.
Свернули окно в трей — анимация продолжается, пока приложение работает.

Две программы не могут управлять одним и тем же железом без конфликта — включённой
должна быть только одна панель, иначе они будут перебивать друг друга.

Приложение живёт в трее: крестик скрывает окно, а не закрывает программу. Полностью
выйти можно через меню значка. Там же включается автозапуск: при входе в Windows
приложение стартует свёрнутым в трей и ничего не пишет в железо до первого действия.

## Скачать

Готовый `HasseTX9ControlCenter.exe` (Windows 10/11, x64) лежит в общем релизе вместе
с пакетами Linux — [Releases](https://github.com/Duchkoff/HasseTX9-ControlCenter/releases/latest).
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
  «По кривой» считает скорость из температуры по вашей кривой каждые две секунды,
  в том числе когда окно свёрнуто в трей; «Прошивка» отдаёт вентиляторы прошивке.
- Акцент окна берётся из выбранного цвета подсветки.
- Изменения уходят в железо только по действию пользователя; при запуске приложение
  молчит, чтобы не спорить с панелью производителя. «Радуга» и «Дыхание» рисует само
  приложение — и в окне, и в трее, пока программа работает.
- Работа в трее: крестик скрывает окно, меню значка показывает его снова или
  закрывает программу. Автозапуск с системой — там же, в меню значка. Скрытое окно
  продолжает крутить эффект и обновлять температуры вентиляторов.
- Русский и английский, переключение в меню **⋮ → Язык** без перезапуска.
- Настройки — `%APPDATA%\HasseTX9CC\state.json`, формат тот же, что на Linux.
- `--probe` (скрытый режим) печатает JSON с ответами моста и сохраняет его на рабочий стол.
- Сборка `.exe` — GitHub Actions (`.github/workflows/release.yml`), артефакт
  `HasseTX9ControlCenter.exe`; на теге `v*` он прикладывается к общему релизу вместе
  с пакетами Linux.
- Один `.exe` (~41 МБ), ставить ничего не нужно, рядом лежит только иконка в ресурсах.

## Проверка на живой Windows

Подсветка, яркость и вентиляторы уже проверены на реальной машине. Если что-то
не отвечает, начните с запуска от имени администратора: мосту AcpiBridge нужны
права. Для разбора протокола остался скрытый режим:

```powershell
.\HasseTX9ControlCenter.exe --probe
```

Он только читает (`0x0C`, `0x0D`, `0x3D`) и кладёт `hassetx9-bridge.json` на
рабочий стол. В обычном окне никакой диагностики нет.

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
- [x] Ответ драйвера на живой Windows; подсветка, яркость и вентиляторы подтверждены.
- [x] «Радуга» и «Дыхание» рисуются приложением, как в Linux-демоне.
- [x] Колесо цвета не блокирует окно: цвет уходит в железо из таймера.
- [x] Трей и автозапуск с системой.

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

The app no longer writes to the hardware on its own: nothing is sent at launch. A command
leaves only when you move a slider or pick a colour, effect or fan speed. The one
exception is rainbow and breathe: this keyboard has a single lighting zone, so the app
paints those effects itself with about 11 colour writes per second. Hiding the window in
the tray keeps the animation going, which is the point of the tray. The vendor panel (Game Bar /
Control Center) writes to the same ACPI bridge, so only one of the two can be in charge
at a time — otherwise they keep overriding each other.

The close button hides the window into the tray; the tray menu brings it back, quits the
app, and turns on autostart with Windows. An autostarted instance stays in the tray and
touches nothing until you act; once an effect has been chosen, it keeps animating there.
