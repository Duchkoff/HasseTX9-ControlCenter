# HasseTX9 ControlCenter — Windows probe
#
# Run this once in Windows (PowerShell, no administrator is needed for the
# read-only parts). It writes a JSON file to the Desktop and prints its path.
# Nothing is changed on the machine: it only asks Windows what hardware and
# which ACPI/WMI interfaces the laptop exposes.
#
#   powershell -ExecutionPolicy Bypass -File .\probe.ps1
#
# If Windows says "access denied" while reading root\wmi or opening the bridge,
# open PowerShell as administrator and run it again.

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
    bridge     = [ordered]@{}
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
        Where-Object { $_.DeviceName -match "CLEVO|TUXEDO|WMI|ACPI|ACPI Bridge" -or $_.DriverProviderName -match "CLEVO|TUXEDO|Insyde" }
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

# ---------- the Insyde AcpiBridge, read-only ----------
# The laptop's firmware talks to Clevo's ACPI _DSM (UUID 93f224e4-...).
# The signed AcpiBridge driver exposes it through a device interface and one
# private IOCTL.  The request is the driver's own layout: the _DSM UUID,
# revision, "_DSM", the command, and one package holding a 256-byte buffer.
# This part only asks getters; no setter is called.
$bridge = [ordered]@{
    guid       = "86994c74-ad43-4812-b7e7-0c420b5c5fd7"
    interfaces = @()
    opened     = $false
    error      = ""
    calls      = [ordered]@{}
}
$result.bridge = $bridge

try {
    Add-Type -Namespace CcNative -Name Bridge -MemberDefinition @"
        [DllImport("cfgmgr32.dll", CharSet = CharSet.Unicode)]
        public static extern uint CM_Get_Device_Interface_List_SizeW(out uint size, ref Guid guid, string devid, uint flags);
        [DllImport("cfgmgr32.dll", CharSet = CharSet.Unicode)]
        public static extern uint CM_Get_Device_Interface_ListW(ref Guid guid, string devid, [Out] char[] buffer, uint size, uint flags);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern IntPtr CreateFileW(string name, uint access, uint share, IntPtr sa, uint disposition, uint flags, IntPtr template);
        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool DeviceIoControl(IntPtr handle, uint code, byte[] input, uint inputSize, byte[] output, uint outputSize, out uint returned, IntPtr overlapped);
        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool CloseHandle(IntPtr handle);
"@

    # 0xC0000000 does not fit Int32, so keep it as a UInt32 from the start.
    $accessRW = [uint32]3221225472    # GENERIC_READ | GENERIC_WRITE
    $accessRO = [uint32]2147483648    # GENERIC_READ

    $guid = [Guid]"86994c74-ad43-4812-b7e7-0c420b5c5fd7"
    $size = [uint32]0
    $cr = [CcNative.Bridge]::CM_Get_Device_Interface_List_SizeW([ref]$size, [ref]$guid, $null, 0)
    if ($cr -eq 0 -and $size -gt 2) {
        $chars = New-Object char[] ([int]$size)
        $cr = [CcNative.Bridge]::CM_Get_Device_Interface_ListW([ref]$guid, $null, $chars, $size, 0)
        if ($cr -eq 0) {
            $bridge.interfaces = @((-join $chars).Split([char]0) | Where-Object { $_ })
        }
    }

    if ($bridge.interfaces.Count -gt 0) {
        $handle = [CcNative.Bridge]::CreateFileW($bridge.interfaces[0], $accessRW, 3,
            [IntPtr]::Zero, 3, 0x80, [IntPtr]::Zero)
        if ($handle -eq [IntPtr]::Zero -or $handle.ToInt64() -eq -1) {
            $handle = [CcNative.Bridge]::CreateFileW($bridge.interfaces[0], $accessRO, 3,
                [IntPtr]::Zero, 3, 0x80, [IntPtr]::Zero)
        }
        if ($handle -eq [IntPtr]::Zero -or $handle.ToInt64() -eq -1) {
            $bridge.error = "open failed: " + [Runtime.InteropServices.Marshal]::GetLastWin32Error()
        } else {
            $bridge.opened = $true
            $dsmBytes = [Guid]"93f224e4-fbdc-4bbf-add6-db71bdc0afad"
            # 0x0C fan telemetry, 0x0D fan table, 0x3D LED brightness.
            # Every one of them only reads.
            foreach ($cmd in 0x0C, 0x0D, 0x3D) {
                # 0x420 bytes, the size the driver insists on.  A 256-byte
                # buffer goes last; setters would put their arguments there.
                $request = New-Object byte[] 0x420
                $dsmBytes.ToByteArray().CopyTo($request, 0)          # _DSM UUID
                [BitConverter]::GetBytes([uint32]0).CopyTo($request, 0x10)      # revision
                [BitConverter]::GetBytes([uint32]0x4D53445F).CopyTo($request, 0x14) # "_DSM"
                [BitConverter]::GetBytes([uint32]$cmd).CopyTo($request, 0x18)   # command
                [BitConverter]::GetBytes([uint16]0x0104).CopyTo($request, 0x1C) # package size
                [BitConverter]::GetBytes([uint32]0x01000002).CopyTo($request, 0x1E) # buffer, 256
                $ok = $false
                $lastError = 0
                foreach ($sizeOut in 0x4000, 0x8000, 0x10000) {
                    $output = New-Object byte[] $sizeOut
                    $returned = [uint32]0
                    $ok = [CcNative.Bridge]::DeviceIoControl($handle, 0x322400, $request, 0x420,
                        $output, $sizeOut, [ref]$returned, [IntPtr]::Zero)
                    if ($ok) { break }
                    $lastError = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
                    if ($lastError -ne 122) { break }
                }
                $entry = [ordered]@{}
                if ($ok) {
                    $take = [math]::Min([int]$returned, 0x140)
                    if ($take -lt 1) { $take = 1 }
                    $entry = [ordered]@{
                        returned  = $returned
                        length    = [BitConverter]::ToUInt32($output, 4)
                        magic     = ("0x{0:x8}" -f [BitConverter]::ToUInt32($output, 0))
                        confirmed = ([BitConverter]::ToUInt32($output, 0) -eq 0x426F6541)
                        hex       = (($output[0..($take - 1)] | ForEach-Object { $_.ToString("x2") }) -join " ")
                    }
                } else {
                    $entry = [ordered]@{ error = $lastError }
                }
                $bridge.calls["0x{0:x2}" -f $cmd] = $entry
            }
            [CcNative.Bridge]::CloseHandle($handle) | Out-Null
        }
    }
} catch {
    $bridge.error = $_.Exception.Message
}

# ---------- write it next to the script and on the Desktop ----------
$json = $result | ConvertTo-Json -Depth 9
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
if ($bridge.opened) {
    $confirmed = 0
    foreach ($call in $bridge.calls.Values) {
        if ($call.confirmed) { $confirmed++ }
    }
    Write-Host "Bridge:   opened, $confirmed commands confirmed"
} else {
    Write-Host "Bridge:   not opened ($($bridge.error))"
}
Write-Host ""
foreach ($p in $paths) { Write-Host "Saved: $p" }
if ($paths.Count -eq 0) { Write-Host "Nothing could be written; copy the JSON printed above." }
