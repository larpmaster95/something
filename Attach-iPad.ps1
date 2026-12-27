# Run in PowerShell as Administrator after installing usbipd-win.
# Only shares an explicitly selected USB device with WSL; does not install firmware.
param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^\d+-\d+(\.\d+)*$')]
    [string]$BusId
)
$ErrorActionPreference = "Stop"
Get-Command usbipd -ErrorAction Stop | Out-Null
usbipd list
if ($LASTEXITCODE -ne 0) { throw "usbipd list failed." }
$answer = Read-Host "Confirm $BusId is the iPad (Apple USB/DFU device). Type ATTACH"
if ($answer -cne "ATTACH") { exit 1 }
usbipd bind --busid $BusId
if ($LASTEXITCODE -ne 0) { throw "USB sharing failed. If already shared, run usbipd attach --wsl --busid $BusId directly." }
usbipd attach --wsl --busid $BusId
if ($LASTEXITCODE -ne 0) { throw "WSL USB attachment failed." }
Write-Host "Verify with lsusb in WSL. USB may need to be attached again when the iPad switches modes."
