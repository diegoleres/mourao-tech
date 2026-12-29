"""Script PowerShell (embutido) que coleta hardware via CIM/WMI e grava JSON em UTF-8.

Compatível com Windows PowerShell 5.1 (presente em qualquer Windows 10/11).
O marcador __OUT__ é substituído pelo caminho do arquivo temporário de saída.
"""

PS_DIAG = r"""
$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'
$outPath = '__OUT__'
$out = [ordered]@{}

try {
  $cpu = @(Get-CimInstance Win32_Processor)[0]
  if ($cpu) {
    $out['cpu'] = [ordered]@{
      name = ([string]$cpu.Name).Trim()
      manufacturer = ([string]$cpu.Manufacturer).Trim()
      cores = [int]$cpu.NumberOfCores
      threads = [int]$cpu.NumberOfLogicalProcessors
      maxClockMHz = [int]$cpu.MaxClockSpeed
      socket = [string]$cpu.SocketDesignation
    }
  }
} catch {}

try {
  $cs = Get-CimInstance Win32_ComputerSystem
  if ($cs) {
    $out['system'] = [ordered]@{
      manufacturer = ([string]$cs.Manufacturer).Trim()
      model = ([string]$cs.Model).Trim()
      totalRamBytes = [int64]$cs.TotalPhysicalMemory
      isLaptop = [bool]($cs.PCSystemType -eq 2)
    }
  }
} catch {}

try {
  $os = Get-CimInstance Win32_OperatingSystem
  if ($os) {
    $out['os'] = [ordered]@{
      caption = ([string]$os.Caption).Trim()
      version = [string]$os.Version
      build = [string]$os.BuildNumber
      arch = [string]$os.OSArchitecture
    }
  }
} catch {}

try {
  $bb = Get-CimInstance Win32_BaseBoard
  $bios = Get-CimInstance Win32_BIOS
  $bbM = ''; $bbP = ''; $biosV = ''; $biosD = ''
  if ($bb) { $bbM = ([string]$bb.Manufacturer).Trim(); $bbP = ([string]$bb.Product).Trim() }
  if ($bios) {
    $biosV = ([string]$bios.SMBIOSBIOSVersion).Trim()
    if ($bios.ReleaseDate) { $biosD = $bios.ReleaseDate.ToString('yyyy-MM-dd') }
  }
  $out['board'] = [ordered]@{ manufacturer = $bbM; product = $bbP; biosVersion = $biosV; biosDate = $biosD }
} catch {}

try {
  $ram = @()
  foreach ($m in @(Get-CimInstance Win32_PhysicalMemory)) {
    $ram += [ordered]@{
      locator = ([string]$m.DeviceLocator).Trim()
      bank = ([string]$m.BankLabel).Trim()
      capacityBytes = [int64]$m.Capacity
      configuredMHz = [int]$m.ConfiguredClockSpeed
      ratedMHz = [int]$m.Speed
      manufacturer = ([string]$m.Manufacturer).Trim()
      partNumber = ([string]$m.PartNumber).Trim()
    }
  }
  $out['ram'] = $ram
} catch {}

try {
  $vram = @{}
  $classKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
  foreach ($sub in @(Get-ChildItem $classKey -ErrorAction SilentlyContinue)) {
    if ($sub.PSChildName -match '^\d{4}$') {
      $p = Get-ItemProperty -Path $sub.PSPath -ErrorAction SilentlyContinue
      if ($p -and $p.DriverDesc) {
        $size = 0
        $q = $p.PSObject.Properties['HardwareInformation.qwMemorySize']
        if ($q -and $q.Value) { $size = [int64]$q.Value }
        $vram[([string]$p.DriverDesc).Trim()] = $size
      }
    }
  }
  $gpus = @()
  foreach ($v in @(Get-CimInstance Win32_VideoController)) {
    $name = ([string]$v.Name).Trim()
    $drvDate = ''
    if ($v.DriverDate) { $drvDate = $v.DriverDate.ToString('yyyy-MM-dd') }
    $mem = 0
    if ($vram.ContainsKey($name)) { $mem = [int64]$vram[$name] }
    $gpus += [ordered]@{
      name = $name
      driver = [string]$v.DriverVersion
      driverDate = $drvDate
      pnpId = [string]$v.PNPDeviceID
      status = [string]$v.Status
      adapterRam = [int64]$v.AdapterRAM
      vramBytes = $mem
      refresh = [int]$v.CurrentRefreshRate
      width = [int]$v.CurrentHorizontalResolution
      height = [int]$v.CurrentVerticalResolution
    }
  }
  $out['gpus'] = $gpus
} catch {}

try {
  $mediaMap = @{}
  foreach ($pd in @(Get-PhysicalDisk -ErrorAction SilentlyContinue)) {
    if ($null -ne $pd.DeviceId) { $mediaMap[([string]$pd.DeviceId)] = [string]$pd.MediaType }
  }
  $disks = @()
  foreach ($d in @(Get-Disk)) {
    $letters = @()
    foreach ($part in @(Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue)) {
      $dl = ([string]$part.DriveLetter).Trim()
      if ($dl -match '^[A-Za-z]$') { $letters += $dl.ToUpper() }
    }
    $mediaVal = ''
    if ($mediaMap.ContainsKey([string]$d.Number)) { $mediaVal = [string]$mediaMap[([string]$d.Number)] }
    if (-not $mediaVal) { $mediaVal = [string]$d.MediaType }
    if (-not $mediaVal -and [string]$d.BusType -eq 'NVMe') { $mediaVal = 'SSD' }
    $disks += [ordered]@{
      number = [int]$d.Number
      model = ([string]$d.FriendlyName).Trim()
      media = $mediaVal
      bus = [string]$d.BusType
      sizeBytes = [int64]$d.Size
      letters = $letters
    }
  }
  $out['disks'] = $disks
} catch {}

try {
  $vols = @()
  foreach ($drv in @(Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue)) {
    if ($drv.Root -match '^[A-Za-z]:\\$') {
      $vols += [ordered]@{
        letter = ([string]$drv.Name).ToUpper()
        usedBytes = [int64]$drv.Used
        freeBytes = [int64]$drv.Free
      }
    }
  }
  $out['volumes'] = $vols
} catch {}

$json = $out | ConvertTo-Json -Depth 6 -Compress
[System.IO.File]::WriteAllText($outPath, $json, (New-Object System.Text.UTF8Encoding($false)))
"""
