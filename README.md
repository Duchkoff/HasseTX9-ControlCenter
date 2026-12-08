# HasseTX9 ControlCenter

Подсветка клавиатуры и вентиляторы ноутбуков Clevo / TUXEDO под Linux — отдельное приложение
на GTK4 / libadwaita. Обычное окно, свой значок в меню приложений, никакой оболочки не нужно:
работает в Hyprland, niri, GNOME, KDE, Xfce и выглядит нормально в любом разрешении.

**Keyboard backlight, effects and fan control for Clevo/TUXEDO laptops on Linux.**

![Клавиатура](screenshots/keyboard.png)

![Вентиляторы](screenshots/fans.png)

## Что умеет

- Колесо цвета, яркость, включение и выключение подсветки.
- Эффекты **Статичный**, **Радуга**, **Дыхание**. У клавиатуры с одной зоной прошивка эффектов
  не умеет, поэтому радугу и дыхание рисует фоновый процесс приложения.
- Живой предпросмотр: клавиатура в окне светится выбранным цветом и эффектом.
- Кривая вентиляторов с редактированием мышью: тянуть точки, двойной клик — добавить,
  правый клик — убрать.
- Каждый вентилятор отдельно: «По кривой» или «Вручную» со своей скоростью.
- Всё сохраняется в `~/.config/hassetx9-cc/state.json` и переживает выключение ноутбука:
  маленький пользовательский сервис `hassetx9-controlcenter.service` держит эффект и кривую.
- Права на железо выдаются один раз: кнопка «Разрешить доступ» запускает `pkexec`,
  который кладёт правило udev и одноразовый сервис. Пароль больше не спрашивается.

## Установка

Нужны Python 3, GTK 4 и libadwaita 1.2+ (на деле — GTK 4.10, libadwaita 1.4+).

| Система | Как поставить |
| --- | --- |
| Arch, Manjaro, EndeavourOS | готовый `*.pkg.tar.zst` из релиза или `makepkg -si` в этой папке |
| Debian, Ubuntu, Mint | `sudo apt install ./hassetx9-controlcenter_*_amd64.deb` из релиза |
| Fedora | `sudo dnf install ./hassetx9-controlcenter-*.rpm` из релиза |
| openSUSE | `sudo zypper install ./hassetx9-controlcenter-*.rpm` из релиза |
| Alpine | `sudo apk add --allow-untrusted ./hassetx9-controlcenter-*.apk` из релиза |
| Любая система | `./install.sh` — ставит в `~/.local`, без root |

`./install.sh` ставит приложение в домашнюю папку и сразу добавляет его в меню приложений.
Если пакетный менеджер уже поставил программу, `./install.sh` не нужен.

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
2. Нажмите **«Разрешить доступ»** (один раз, спросит пароль).
3. Готово. Подсветка и вентиляторы теперь ваши, без sudo.

Права выдаёт udev-правило `/etc/udev/rules.d/99-hassetx9-cc.rules` и одноразовый
`hassetx9-cc-perms.service` (udev не может менять права в `/sys`, поэтому права
выставляет сервис при загрузке).

## Командная строка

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
```

Например, горячая клавиша в Hyprland:

```ini
bind = $mainMod, F10, exec, hassetx9-controlcenter --toggle
```

## Как это работает

- Клавиатура Clevo — это `clevo_keyboard` из пакета `tuxedo-drivers`; светодиоды видны как
  `/sys/class/leds/*kbd_backlight*` с `multi_intensity` (R G B).
- Вентиляторы — `/dev/tuxedo_io` из `tuxedo_io`, те же ioctl, что в `tuxedo_io_ioctl.h`.
  Если драйвера нет, приложение пробует обычный `hwmon` с `pwm*`.
- Фоновый процесс раз в секунду читает `state.json` и применяет кривую, а для радуги и дыхания
  перекрашивает `multi_intensity` ~11 раз в секунду.
- При первом запуске настройки подхватываются из старых конфигов, если они есть
  (`~/.config/darkshadow-hw/state.json` или `~/.config/rice/{rgb,fans}.json`).

## Ограничения

- Нужны модули `tuxedo-drivers` под текущее ядро. На ядрах с `CONFIG_MODULE_SIG_FORCE=y`
  (например, `linux-cachyos-eac`) сторонние модули не загрузятся — подсветка и вентиляторы
  работать не будут, это ограничение ядра, а не приложения.
- Не запускайте одновременно с другим демоном подсветки/вентиляторов: два процесса будут
  перетягивать железо на себя. Для HasseTX9 ControlCenter держите
  `hassetx9-controlcenter --daemon`, для старой оболочки — её собственные `rice-rgb` / `rice-fans`.
- Flatpak не поддерживается: песочница не даёт доступ к `/dev/tuxedo_io` и `/sys`.

## English

A standalone GTK4/libadwaita app for the keyboard backlight and the fans of Clevo/TUXEDO
laptops. Colour wheel, brightness, static/rainbow/breathe effects, a draggable fan curve and
per-fan auto/fixed speed. State lives in `~/.config/hassetx9-cc/state.json` and is kept
applied by a small systemd user service. One-time permission setup is a button in the window
(it runs `pkexec` and installs a udev rule plus a oneshot service).

Install with the package for your distribution (`packaging/build.sh`), with `makepkg -si` on
Arch, or with `./install.sh` into `~/.local` on anything else. CLI: `--off`, `--on`,
`--toggle`, `--color`, `--brightness`, `--mode`, `--fans`, `--daemon`, `--grant`.

MIT.
