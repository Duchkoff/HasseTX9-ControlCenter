# HasseTX9 ControlCenter

Подсветка клавиатуры и вентиляторы Clevo / TUXEDO — одна программа для Linux и Windows.
Одно окно, одни настройки, один релиз на обе системы.

- **Linux** — GTK4 / libadwaita: обычное окно, значок в меню приложений, никакой оболочки
  не нужно. Работает в Hyprland, niri, GNOME, KDE, Xfce и нормально выглядит в любом
  разрешении. Фоновая служба держит эффект и кривую после закрытия окна.
- **Windows 10/11** — PySide6 с тем же видом. Железо — ACPI `_DSM` через подписанный
  драйвер Insyde **AcpiBridge**, который Windows ставит на `ACPI\CLV0001`. Есть трей и
  автозапуск; «Радугу» и «Дыхание» рисует само приложение, в том числе когда окно
  свёрнуто в трей.

Интерфейс на русском и английском — язык переключается в меню **⋮ → Язык**, а акцент окна
подстраивается под выбранный цвет подсветки.

**Keyboard backlight, effects and fan control for Clevo/TUXEDO laptops — Linux and Windows.**

## Скачать

Все файлы — в одном релизе: [Releases](https://github.com/Duchkoff/HasseTX9-ControlCenter/releases/latest).

| Система | Что скачать |
| --- | --- |
| Windows 10/11 | `HasseTX9ControlCenter.exe` |
| Arch, Manjaro, EndeavourOS | `*.pkg.tar.zst` |
| Debian, Ubuntu, Mint | `*_amd64.deb` |
| Fedora, openSUSE | `*.x86_64.rpm` |
| Alpine | `*.apk` |
| Любая Linux | `git clone` и `sudo ./install.sh` |

Что менялось — в [CHANGELOG.md](CHANGELOG.md).

## Как выглядит

| Linux | Windows |
| --- | --- |
| ![Linux: клавиатура](screenshots/keyboard.png) | ![Windows: клавиатура](windows/screenshots/ru-keyboard.png) |
| ![Linux: вентиляторы](screenshots/fans.png) | ![Windows: вентиляторы](windows/screenshots/ru-fans.png) |

## Что умеет

- Колесо цвета, восемь быстрых оттенков, яркость, включение и выключение подсветки.
- Акцент интерфейса (переключатели, ползунки, выбранные строки) окрашивается в выбранный цвет.
- Эффекты **Статичный**, **Радуга**, **Дыхание**. У клавиатуры с одной зоной прошивка эффектов
  не умеет: на Linux радугу и дыхание рисует фоновая служба, на Windows — само окно.
  Свернули в трей — анимация продолжается.
- Живой предпросмотр: клавиатура в окне светится выбранным цветом и эффектом.
- Кривая вентиляторов с редактированием мышью: тянуть точки, двойной клик — добавить,
  правый клик — убрать.
- Каждый вентилятор отдельно: «По кривой» или «Вручную» со своей скоростью.
- Всё сохраняется: на Linux — в `~/.config/hassetx9-cc/state.json`, на Windows — в
  `%APPDATA%\HasseTX9CC\state.json`. Формат общий, настройки можно переносить.
- Трей на обеих системах: крестик скрывает окно, в меню значка — «Показать окно»,
  «Запускать с системой» и «Выход». Анимация и кривая вентиляторов продолжают работать
  в трее. На Windows автозапуск стартует в трее и ничего не пишет в железо до первого
  действия; на Linux настройки, как и раньше, держит фоновая служба.
- Права на железо на Linux выдаются один раз: кнопка «Разрешить доступ» запускает `pkexec`,
  который кладёт правило udev и одноразовый сервис. Пароль больше не спрашивается.
- Два языка: русский и английский. Выбор запоминается в `state.json` и переживает
  перезапуск; по умолчанию язык берётся из локали системы.

## Linux: установка

Всё, что нужно, лежит внутри: зависимости ставит установщик, а модули ядра для клавиатуры
и вентиляторов (`tuxedo-drivers`, GPL-2.0) едут в пакете исходниками и собираются через DKMS
под ваше ядро — отдельно ставить `tuxedo-drivers` не надо.

**Одна команда на любом дистрибутиве:**

```sh
git clone https://github.com/Duchkoff/HasseTX9-ControlCenter
cd HasseTX9-ControlCenter
sudo ./install.sh
```

`install.sh` сам поставит GTK4/libadwaita, DKMS и заголовки ядра, соберёт модули, положит
приложение в `/usr`, выдаст доступ к железу и включит фоновый сервис. На CachyOS (ядро
собрано clang) он подставит `LLVM=1`, на остальных — обычный `make`.

Без root, только себе в `~/.local` (зависимости и модули должны уже быть):

```sh
./install.sh --user
```

| Система | Как поставить |
| --- | --- |
| Arch, Manjaro, EndeavourOS | готовый `*.pkg.tar.zst` из релиза или `makepkg -si` в этой папке |
| Debian, Ubuntu, Mint | `sudo apt install ./hassetx9-controlcenter_*_amd64.deb` из релиза |
| Fedora | `sudo dnf install ./hassetx9-controlcenter-*.rpm` из релиза |
| openSUSE | `sudo zypper install ./hassetx9-controlcenter-*.rpm` из релиза |
| Alpine | `sudo apk add --allow-untrusted ./hassetx9-controlcenter-*.apk` из релиза |
| Любая система | `sudo ./install.sh` — ставит всё, включая модули |

Пакеты уже содержат исходники модулей: после установки они один раз собираются через DKMS
(postinstall), и дальше DKMS пересобирает их сам при каждом обновлении ядра.

### Сборка пакетов

```sh
packaging/build.sh            # deb + rpm + apk + archlinux в dist/
packaging/build.sh deb rpm    # только нужные
```

`nfpm` скачивается сам в `packaging/.bin`, если его нет в PATH. Пакеты ставят файлы в `/usr`,
включая юнит `hassetx9-controlcenter.service` для автозапуска в фоне. Готовые пакеты лежат
в разделе **Releases** на GitHub.

### После установки

1. Откройте **HasseTX9 ControlCenter** из меню приложений.
2. Нажмите **«Разрешить доступ»** (один раз, спросит пароль). Если модулей не было,
   эта же кнопка их соберёт — около минуты, окно покажет, что происходит.
3. Готово. Подсветка и вентиляторы теперь ваши, без sudo.

`sudo ./install.sh` делает шаг 2 сам, так что после него кнопка уже не нужна.

Права выдаёт udev-правило `/etc/udev/rules.d/99-hassetx9-cc.rules` и одноразовый
`hassetx9-cc-perms.service` (udev не может менять права в `/sys`, поэтому права
выставляет сервис при загрузке).

## Linux: командная строка

Приложение можно дергать из скриптов и горячих клавиш:

```sh
hassetx9-controlcenter                 # окно
hassetx9-controlcenter --fans          # окно сразу на вентиляторах
hassetx9-controlcenter --off           # выключить подсветку
hassetx9-controlcenter --on            # включить
hassetx9-controlcenter --toggle        # переключить
hassetx9-controlcenter --color '#7C4DFF'
hassetx9-controlcenter --brightness 60
hassetx9-controlcenter --mode rainbow  # static | rainbow | breathe
hassetx9-controlcenter --daemon        # фоновый процесс (его запускает сервис)
hassetx9-controlcenter --grant         # то же, что кнопка «Разрешить доступ», нужен root
hassetx9-controlcenter --install-driver  # собрать модули из исходников в пакете (root, DKMS)
hassetx9-controlcenter --driver-status   # есть ли уже клавиатура и /dev/tuxedo_io
```

Например, горячая клавиша в Hyprland:

```ini
bind = $mainMod, F10, exec, hassetx9-controlcenter --toggle
```

## Linux: как это работает

- Клавиатура Clevo — это модули `tuxedo_keyboard` / `clevo_acpi` / `clevo_wmi`
  (подмножество `tuxedo-drivers`, лежит в `driver/`); светодиоды видны как
  `/sys/class/leds/*kbd_backlight*` с `multi_intensity` (R G B).
- Вентиляторы — `/dev/tuxedo_io` из `tuxedo_io`, те же ioctl, что в `tuxedo_io_ioctl.h`.
  Если драйвера нет, приложение пробует обычный `hwmon` с `pwm*`.
- Фоновый процесс раз в секунду читает `state.json` и применяет кривую, а для радуги и дыхания
  перекрашивает `multi_intensity` ~11 раз в секунду.
- При первом запуске настройки подхватываются из старых конфигов, если они есть
  (`~/.config/darkshadow-hw/state.json` или `~/.config/rice/{rgb,fans}.json`).

## Linux: ограничения

- Модули собираются из исходников, поэтому нужны заголовки ядра и компилятор (установщик их
  ставит). При Secure Boot ключ DKMS надо один раз подтвердить: `mokutil --import /var/lib/dkms/mok.pub`.
- На ядрах с `CONFIG_MODULE_SIG_FORCE=y` (например, `linux-cachyos-eac`) сторонние модули
  не загрузятся вообще — подсветка и вентиляторы работать не будут, это ограничение ядра,
  а не приложения. Обычное `linux-cachyos` работает.
- Не запускайте одновременно с другим демоном подсветки/вентиляторов: два процесса будут
  перетягивать железо на себя. Для HasseTX9 ControlCenter держите
  `hassetx9-controlcenter --daemon`, для старой оболочки — её собственные `rice-rgb` / `rice-fans`.
- Flatpak не поддерживается: песочница не даёт доступ к `/dev/tuxedo_io` и `/sys`.

## Windows 10/11

Сборка на PySide6: то же окно и тот же `state.json`, отличается только слой доступа к
железу. Вместо sysfs и `/dev/tuxedo_io` — ACPI `_DSM` через подписанный драйвер Insyde
**AcpiBridge** (`ACPI\CLV0001`).

1. Скачайте `HasseTX9ControlCenter.exe` из [последнего релиза](https://github.com/Duchkoff/HasseTX9-ControlCenter/releases/latest).
2. Запустите от имени администратора: мосту AcpiBridge нужны права.
3. SmartScreen → «Подробнее» → «Выполнить в любом случае».

Крестик скрывает окно в трей; показать окно, включить автозапуск и полностью выйти можно
из меню значка. В трее «Радуга» и «Дыхание» продолжают светиться, а кривая вентиляторов —
работать. При автозапуске приложение стартует в трее и ничего не пишет в железо до первого
действия. Подсветка, яркость, эффекты и вентиляторы проверены на живой машине; подробности
и протокол — в [`windows/README.md`](windows/README.md).

## English

One app for Linux and Windows: the same window, the same `state.json`, and one release with
builds for both systems.

| Linux | Windows |
| --- | --- |
| ![Linux: keyboard](screenshots/en-keyboard.png) | ![Windows: keyboard](windows/screenshots/en-keyboard.png) |
| ![Linux: fans](screenshots/en-fans.png) | ![Windows: fans](windows/screenshots/en-fans.png) |

On Linux it is a standalone GTK4/libadwaita app for the keyboard backlight and the fans of
Clevo/TUXEDO laptops. Colour wheel, eight quick colours, brightness, static/rainbow/breathe
effects, a draggable fan curve and per-fan auto/fixed speed. The accent of the window follows
the colour you pick. The interface speaks Russian and English — switch it in **⋮ → Language**;
the choice is saved. State lives in `~/.config/hassetx9-cc/state.json` and is kept applied by
a small systemd user service. One-time permission setup is a button in the window (it runs
`pkexec` and installs a udev rule plus a oneshot service).

The Windows 10/11 build uses PySide6 and looks the same. The hardware goes through Clevo's
ACPI `_DSM` and the signed Insyde **AcpiBridge** driver instead of sysfs and `/dev/tuxedo_io`.
Download `HasseTX9ControlCenter.exe` from the [latest release](https://github.com/Duchkoff/HasseTX9-ControlCenter/releases/latest)
and run it as administrator; SmartScreen → More info → Run anyway. The close button hides the
window into the tray, where Show, Start with Windows, and Quit live. Rainbow and breathe keep
glowing in the tray, and the fan curve keeps working; an autostarted instance still touches
nothing until you act.

Install Linux with one command: `sudo ./install.sh` (it installs GTK4/libadwaita, DKMS, the kernel
headers, builds the bundled tuxedo modules, installs the app and the access rule), or with the
package for your distribution — the modules are inside it and DKMS builds them on install.
`./install.sh --user` keeps everything in `~/.local`. CLI: `--off`, `--on`, `--toggle`,
`--color`, `--brightness`, `--mode`, `--fans`, `--minimized`, `--daemon`, `--grant`,
`--install-driver`. The close button hides the window into the tray (a StatusNotifierItem
icon, so Waybar, Quickshell, KDE and the GNOME extension all show it); the tray menu has
Show, Start with the system, and Quit.

MIT.
