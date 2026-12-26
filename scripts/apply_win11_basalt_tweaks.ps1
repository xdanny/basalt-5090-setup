<#
.SYNOPSIS
    Applies stock-safe Windows 11 scheduling, memory, TDR, and Defender tweaks
    for always-on Basalt local LLM serving on a single RTX 5090 + Ryzen 9850X3D.

.DESCRIPTION
    Run from an elevated (Administrator) PowerShell prompt.
    Zero overclocking, zero undervolting, zero display/iGPU changes.
    Supports -Revert to undo registry, power, Defender, and task-priority tweaks.

    Applies:
      1. SeLockMemoryPrivilege ("Lock pages in memory") for 2 MB large pages
         (prevents VirtualAlloc error 1314 on pinned MoE/KV host pools; reboot required).
      2. IFEO PerfOptions on basalt.exe: UseEcoQoS=0 (blocks Windows 11 Efficiency Mode
         throttling) and CpuPriorityClass=6 (AboveNormal).
      3. BasaltServer Scheduled Task XML Priority: 7 (BelowNormal, throttled I/O+mem) -> 4 (Normal).
      4. Active AC Power Scheme: CPMINCORES=100 (disables core parking on AC),
         keeping AC sleep, hibernate, hybrid sleep, and PCIe ASPM disabled.
      5. WDDM TDR timeouts: TdrDelay=15, TdrDdiDelay=10 (prevents 2 s driver resets
         on long 64K-1M prefills with desktop display attached; reboot required).
      6. Windows Defender exclusions for BasaltDir and basalt.exe / basalt-bench.exe.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\apply_win11_basalt_tweaks.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\apply_win11_basalt_tweaks.ps1 -Revert
#>
[CmdletBinding()]
param(
    [string]$BasaltDir = "E:\Basalt",
    [string]$TaskName  = "BasaltServer",
    [string]$UserName  = "",
    [int]$TdrDelay     = 15,
    [int]$TdrDdiDelay  = 10,
    [switch]$Revert
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# --- Require Administrator ---
$identity  = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Error "Please run this script from an elevated (Administrator) PowerShell prompt."
    exit 1
}

function Write-Step([string]$msg) {
    Write-Host "`n==> $msg" -ForegroundColor Cyan
}

# Resolve target account (prefer the Scheduled Task's UserId if it exists)
if ([string]::IsNullOrWhiteSpace($UserName)) {
    try {
        $existingTask = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if ($existingTask -and -not [string]::IsNullOrWhiteSpace($existingTask.Principal.UserId)) {
            $UserName = $existingTask.Principal.UserId
        }
    } catch {}
    if ([string]::IsNullOrWhiteSpace($UserName)) {
        $UserName = $env:USERNAME
    }
}

$ifeoBase   = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\basalt.exe"
$ifeoPerf   = Join-Path $ifeoBase "PerfOptions"
$gfxDrivers = "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers"

if ($Revert) {
    Write-Host "Reverting Windows 11 Basalt tweaks..." -ForegroundColor Yellow

    Write-Step "1. Removing basalt.exe IFEO PerfOptions (UseEcoQoS / CpuPriorityClass)"
    if (Test-Path $ifeoPerf) {
        Remove-Item -Path $ifeoPerf -Recurse -Force
        Write-Host "   Removed $ifeoPerf"
    }

    Write-Step "2. Restoring $TaskName Scheduled Task priority to default (7 = BelowNormal)"
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($task) {
        $task.Settings.Priority = 7
        Set-ScheduledTask -TaskName $TaskName -Settings $task.Settings | Out-Null
        Write-Host "   Restored $TaskName Priority = 7"
    }

    Write-Step "3. Restoring AC CPMINCORES to 5% (default Balanced parking)"
    powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR CPMINCORES 5
    powercfg /setactive SCHEME_CURRENT

    Write-Step "4. Removing TdrDelay / TdrDdiDelay overrides"
    Remove-ItemProperty -Path $gfxDrivers -Name "TdrDelay"    -ErrorAction SilentlyContinue
    Remove-ItemProperty -Path $gfxDrivers -Name "TdrDdiDelay" -ErrorAction SilentlyContinue
    Write-Host "   Removed TDR overrides (reboot required)"

    Write-Step "5. Removing Windows Defender exclusions for $BasaltDir / basalt*.exe"
    try {
        Remove-MpPreference -ExclusionPath $BasaltDir -ErrorAction SilentlyContinue
        Remove-MpPreference -ExclusionProcess "basalt.exe", "basalt-bench.exe" -ErrorAction SilentlyContinue
        Write-Host "   Removed Defender exclusions"
    } catch {
        Write-Warning "   Could not update Defender preferences: $_"
    }

    Write-Host "`nDone. Note: SeLockMemoryPrivilege is not automatically revoked by -Revert (use secpol.msc if desired)." -ForegroundColor Green
    Write-Host "Reboot Windows for TDR removal to take full effect." -ForegroundColor Yellow
    exit 0
}

Write-Host "Applying stock-safe Windows 11 tweaks for Basalt" -ForegroundColor Green
Write-Host "  Target account : $UserName"
Write-Host "  Basalt dir     : $BasaltDir"
Write-Host "  Scheduled task : $TaskName"

# 1. Grant SeLockMemoryPrivilege ("Lock pages in memory") for 2 MB large pages
Write-Step "1. Granting SeLockMemoryPrivilege (2 MB large pages) to $UserName"
if ($UserName -match '^S-1-\d+(-\d+)+$') {
    $sid = $UserName
} else {
    $sid = (New-Object System.Security.Principal.NTAccount($UserName)).Translate(
        [System.Security.Principal.SecurityIdentifier]
    ).Value
}
$sidEntry = "*$sid"
$tmpRoot  = Join-Path $env:TEMP ("basalt-secpol-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $tmpRoot -Force | Out-Null
$tmpInf   = Join-Path $tmpRoot "secpol.inf"
$tmpDb    = Join-Path $tmpRoot "secpol.sdb"
$tmpLog   = Join-Path $tmpRoot "secpol.log"
try {
    & secedit /export /cfg $tmpInf /areas USER_RIGHTS | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "secedit /export failed with exit code $LASTEXITCODE" }

    $lines = Get-Content -Path $tmpInf -Encoding Unicode
    $foundKey = $false
    $alreadyGranted = $false
    $outLines = New-Object System.Collections.Generic.List[string]

    foreach ($line in $lines) {
        if ($line -match '^\s*SeLockMemoryPrivilege\s*=\s*(.*)$') {
            $foundKey = $true
            $existing = $Matches[1].Trim()
            $tokens = @($existing -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne '' })
            if ($tokens -contains $sidEntry -or $tokens -contains $UserName) {
                $alreadyGranted = $true
                $outLines.Add($line)
            } else {
                $joined = ($tokens + $sidEntry) -join ','
                $outLines.Add("SeLockMemoryPrivilege = $joined")
            }
        } else {
            $outLines.Add($line)
        }
    }

    if (-not $foundKey) {
        $patched = New-Object System.Collections.Generic.List[string]
        $inserted = $false
        foreach ($line in $outLines) {
            $patched.Add($line)
            if (-not $inserted -and $line -match '^\s*\[Privilege Rights\]\s*$') {
                $patched.Add("SeLockMemoryPrivilege = $sidEntry")
                $inserted = $true
            }
        }
        if (-not $inserted) {
            $patched.Add("[Privilege Rights]")
            $patched.Add("SeLockMemoryPrivilege = $sidEntry")
        }
        $outLines = $patched
    }

    if ($alreadyGranted) {
        Write-Host "   Already granted to $UserName ($sidEntry)"
    } else {
        Set-Content -Path $tmpInf -Value $outLines -Encoding Unicode
        & secedit /configure /db $tmpDb /cfg $tmpInf /areas USER_RIGHTS /log $tmpLog | Out-Null
        if ($LASTEXITCODE -ne 0) {
            $logTail = if (Test-Path $tmpLog) { (Get-Content $tmpLog -Tail 15) -join "`n" } else { "" }
            throw "secedit /configure failed (exit $LASTEXITCODE):`n$logTail"
        }
        Write-Host "   Granted SeLockMemoryPrivilege to $UserName ($sidEntry) [reboot/sign-out required]"
    }
} finally {
    Remove-Item -Path $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}

# 2. Disable EcoQoS + set AboveNormal priority on basalt.exe via IFEO PerfOptions
Write-Step "2. Configuring basalt.exe IFEO PerfOptions (UseEcoQoS=0, CpuPriorityClass=6 AboveNormal)"
New-Item -Path $ifeoPerf -Force | Out-Null
New-ItemProperty -Path $ifeoPerf -Name "UseEcoQoS"        -PropertyType DWord -Value 0 -Force | Out-Null
New-ItemProperty -Path $ifeoPerf -Name "CpuPriorityClass" -PropertyType DWord -Value 6 -Force | Out-Null
Write-Host "   Set $ifeoPerf -> UseEcoQoS=0, CpuPriorityClass=6"

# 3. Raise BasaltServer Scheduled Task priority from 7 (BelowNormal) -> 4 (Normal)
Write-Step "3. Raising $TaskName Scheduled Task priority (7 BelowNormal -> 4 Normal)"
$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($task) {
    $oldPrio = $task.Settings.Priority
    $task.Settings.Priority = 4
    Set-ScheduledTask -TaskName $TaskName -Settings $task.Settings | Out-Null
    Write-Host "   Updated $TaskName Priority: $oldPrio -> 4 (Normal CPU/IO/memory class)"
} else {
    Write-Warning "   Scheduled task '$TaskName' not found; skipped."
}

# 4. Disable AC CPU core parking + keep AC sleep/hibernate/ASPM disabled
Write-Step "4. Disabling AC CPU core parking (CPMINCORES=100) and enforcing always-on AC power"
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
powercfg /setacvalueindex SCHEME_CURRENT SUB_SLEEP HYBRIDSLEEP 0
powercfg /setacvalueindex SCHEME_CURRENT SUB_PCIEXPRESS ASPM 0
powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR CPMINCORES 100
powercfg /setactive SCHEME_CURRENT
Write-Host "   AC CPMINCORES=100, ASPM=0, sleep/hibernate=0 active immediately."

# 5. Raise WDDM TDR timeouts for single display GPU
Write-Step "5. Setting WDDM TDR timeouts (TdrDelay=$TdrDelay s, TdrDdiDelay=$TdrDdiDelay s)"
New-ItemProperty -Path $gfxDrivers -Name "TdrDelay"    -PropertyType DWord -Value $TdrDelay    -Force | Out-Null
New-ItemProperty -Path $gfxDrivers -Name "TdrDdiDelay" -PropertyType DWord -Value $TdrDdiDelay -Force | Out-Null
Write-Host "   Set TdrDelay=$TdrDelay, TdrDdiDelay=$TdrDdiDelay [reboot required]"

# 6. Windows Defender exclusions for Basalt directory and binaries
Write-Step "6. Adding Windows Defender exclusions ($BasaltDir, basalt.exe, basalt-bench.exe)"
try {
    Add-MpPreference -ExclusionPath $BasaltDir
    Add-MpPreference -ExclusionProcess "basalt.exe", "basalt-bench.exe"
    Write-Host "   Added Defender exclusions."
} catch {
    Write-Warning "   Could not update Defender preferences (may be disabled or third-party AV active): $_"
}

Write-Host "`n================================================================" -ForegroundColor Green
Write-Host "Applied cleanly! Reboot Windows once so SeLockMemoryPrivilege and" -ForegroundColor Green
Write-Host "TdrDelay take effect (IFEO, task priority, CPMINCORES, and Defender" -ForegroundColor Green
Write-Host "exclusions take effect immediately / on next BasaltServer restart)." -ForegroundColor Green
Write-Host "================================================================" -ForegroundColor Green
Write-Host "`nOptional manual GUI checks (NVIDIA Control Panel -> Manage 3D Settings -> Program Settings -> $BasaltDir\bin\basalt.exe):" -ForegroundColor Yellow
Write-Host "  1. CUDA - Sysmem Fallback Policy : Prefer No Sysmem Fallback"
Write-Host "  2. Power management mode         : Prefer maximum performance"
Write-Host "  3. Optional VRAM reclaim         : Disable iCUE hardware renderer (~276 MiB VRAM = +3 NemoChonk GPU experts)"
