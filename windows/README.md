# HasseTX9 ControlCenter для Windows

Версия для Linux живёт в корне репозитория. Это — начало версии для Windows 10/11.

## Почему сначала проба, а не готовое приложение

На Linux подсветка управляется через `/sys/class/leds/*kbd_backlight*`, а вентиляторы —
через `/dev/tuxedo_io`; оба устройства создают модули `tuxedo-drivers`, которые едут внутри
пакета. В Windows таких файлов нет: Clevo общается с прошивкой через ACPI-WMI
(GUID `ABBC0F6D-8EA1-11D1-00A0-C90629100000`, команды `0xF0..0xF4` в `driver/clevo_wmi.c`),
и доступность этого интерфейса зависит от прошивки и от того, установлен ли вендорский
драйвер. Поэтому нельзя заранее сказать, каким именно способом эта конкретная машина отдаёт
подсветку и вентиляторы.

`probe.ps1` один раз спрашивает Windows, какие ACPI-устройства и WMI-классы есть. Он ничего
не меняет: только читает.

## Как запустить

1. Загрузитесь в Windows.
2. Скачайте `probe.ps1` (или возьмите из этого репозитория).
3. Откройте PowerShell в папке со скриптом и выполните:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\probe.ps1
   ```

   Если появится «access denied» при чтении `root\wmi` — запустите PowerShell от имени
   администратора и повторите.

4. На рабочем столе появится `hassetx9-probe.json`. Пришлите его — по нему будет видно:
   - какие ACPI-устройства Clevo/TUXEDO есть и какие у них hardware ID;
   - какие классы и методы лежат в `root\wmi` (в том числе методы WMI-маппера `PNP0C14`);
   - какие температуры и драйверы видит сама Windows.

После этого появится `windows/hw.py` с реальными командами этой машины (подсветка, яркость,
эффекты, вентиляторы), а окно будет тем же, что в Linux-версии: колесо цвета, яркость,
эффекты, кривая и вентиляторы. Если прошивка не отдаёт WMI без вендорского драйвера, в
приложении останется диагностический режим, который честно скажет, чего не хватает.

## Статус

- [x] Разбор протокола Clevo в `driver/clevo_wmi.c` и `driver/clevo_interfaces.h`.
- [x] Проба железа (`probe.ps1`).
- [ ] `hw.py` по результатам пробы.
- [ ] Окно Windows (PySide6) и сборка `.exe` в GitHub Actions.
- [ ] Проверка на реальной машине.

## English

This is the start of the Windows 10/11 port. Hardware access is different from Linux: no sysfs
and no `/dev/tuxedo_io`, but Clevo's ACPI-WMI interface (GUID
`ABBC0F6D-8EA1-11D1-00A0-C90629100000`). Whether it is usable depends on the firmware and the
vendor driver, so the first step is the read-only `probe.ps1`: run it once in Windows, send back
`hassetx9-probe.json`, and the hardware layer will be written against what the machine actually
exposes. The window will be the same as the Linux one.
