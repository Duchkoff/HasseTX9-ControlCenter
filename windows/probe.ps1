# HasseTX9 ControlCenter — Windows probe
#
# Run this once in Windows (PowerShell, no administrator is needed for the
# read-only parts). It writes a JSON file to the Desktop and prints its path.
# Nothing is changed on the machine: it only asks Windows what hardware and
# which ACPI/WMI interfaces the laptop exposes.
#
#   powershell -ExecutionPolicy Bypass -File .\probe.ps1
#
# If Windows says "access denied" while reading root\wmi, open PowerShell as
# administrator and run it again.

$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"

function Try-Get([scriptblock]$block) {
    try { & $block } catch { $null }
}

$result = [ordered]@{
    generated  = (Get-Date).ToString("s")
    computer   = $env:COMPUTERNAME
    user       = $env:USERNAME
    powershell = $PSVersionTable.PSVersion.ToString()
    os         = [ordered]@{}
    secure     = [ordered]@{}
    acpi       = @()
    wmi        = @()
    thermal    = @()
    drivers    = @()
    errors     = @()
}

# ---------- the Windows build ----------
$cv = Try-Get { Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion" }
if ($cv) {
    $result.os = [ordered]@{
        product = $cv.ProductName
        display = $cv.DisplayVersion
        build   = $cv.CurrentBuildNumber
        ubr     = $cv.UBR
        edition = $cv.EditionID
    }
}

$sb = Try-Get { Confirm-SecureBootUEFI }
if ($null -ne $sb) { $result.secure.secure_boot = [bool]$sb }
$bl = Try-Get { (Get-BitLockerVolume -MountPoint $env:SystemDrive -ErrorAction Stop).ProtectionStatus }
if ($bl) { $result.secure.bitlocker = [string]$bl }

# ---------- ACPI devices, including the WMI mapper PNP0C14 ----------
$devices = Try-Get { Get-PnpDevice -PresentOnly -ErrorAction Stop }
if ($devices) {
    foreach ($d in $devices) {
        if ($d.InstanceId -notlike "ACPI\*") { continue }
        $ids = Try-Get {
            (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName "DEVPKEY_Device_HardwareIds" -ErrorAction Stop).Data
        }
        $result.acpi += [ordered]@{
            name    = $d.FriendlyName
            instance = $d.InstanceId
            status  = [string]$d.Status
            class   = $d.Class
            ids     = @($ids)
        }
    }
} else {
    # Windows 8.1/10 without the PnpDevice module
    foreach ($d in (Try-Get { Get-CimInstance Win32_PnPEntity -ErrorAction Stop })) {
        if ($d.DeviceID -notlike "ACPI\*") { continue }
        $result.acpi += [ordered]@{
            name     = $d.Name
            instance = $d.DeviceID
            status   = $d.Status
            class    = $d.PNPClass
            ids      = @($d.HardwareID)
        }
    }
}

# ---------- root\wmi: the classes ACPI puts there ----------
$classes = Try-Get {
    Get-CimClass -Namespace "root/wmi" -ErrorAction Stop |
        Where-Object { $_.CimClassName -match "CLEVO|TUXEDO|WMI|ACPI|EC|KEYBOARD" }
}
foreach ($c in $classes) {
    $methods = @()
    foreach ($m in $c.CimClassMethods) {
        $methods += [ordered]@{
            name = $m.Name
            in   = @($m.Parameters | ForEach-Object { $_.Name })
            out  = @($m.Qualifiers |
                     Where-Object { $_.Name -eq "out" } |
                     ForEach-Object { $_.Value })
        }
    }
    $result.wmi += [ordered]@{ name = $c.CimClassName; methods = $methods }
}

# ---------- temperatures Windows itself can read ----------
$tz = Try-Get {
    Get-CimInstance -Namespace "root/wmi" -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction Stop
}
foreach ($z in $tz) {
    $result.thermal += [ordered]@{
        zone = $z.InstanceName
        c    = [math]::Round(($z.CurrentTemperature / 10.0) - 273.15, 1)
    }
}

# ---------- Clevo / TUXEDO drivers and services, if any ----------
$drv = Try-Get {
    Get-CimInstance Win32_PnPSignedDriver -ErrorAction Stop |
        Where-Object { $_.DeviceName -match "CLEVO|TUXEDO|WMI|ACPI" -or $_.DriverProviderName -match "CLEVO|TUXEDO" }
}
foreach ($d in $drv) {
    $result.drivers += [ordered]@{
        name     = $d.DeviceName
        provider = $d.DriverProviderName
        version  = $d.DriverVersion
        date     = [string]$d.DriverDate
        inf      = $d.InfName
    }
}

# ---------- write it next to the script and on the Desktop ----------
$json = $result | ConvertTo-Json -Depth 8
$desktop = [Environment]::GetFolderPath("Desktop")
$paths = @()
foreach ($dir in @($desktop, (Get-Location).Path)) {
    if (-not $dir) { continue }
    $path = Join-Path $dir "hassetx9-probe.json"
    try {
        [System.IO.File]::WriteAllText($path, $json, (New-Object System.Text.UTF8Encoding($false)))
        $paths += $path
    } catch {
        $result.errors += "could not write $path"
    }
}

Write-Host ""
Write-Host "Windows:  $($result.os.product) $($result.os.display) (build $($result.os.build).$($result.os.ubr))"
Write-Host "ACPI:     $($result.acpi.Count) devices, $($result.wmi.Count) root\wmi classes"
Write-Host "Thermal:  $($result.thermal.Count) zones"
Write-Host "Drivers:  $($result.drivers.Count) Clevo/TUXEDO/ACPI entries"
Write-Host ""
foreach ($p in $paths) { Write-Host "Saved: $p" }
if ($paths.Count -eq 0) { Write-Host "Nothing could be written; copy the JSON printed above." }
