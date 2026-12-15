# Only run this on a disposable Windows machine with administrator access.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $env:RUNNER_TEMP) { throw 'RUNNER_TEMP must point to a disposable build directory' }
$scratch = Join-Path $env:RUNNER_TEMP ("pc-win-" + [Guid]::NewGuid().ToString('N').Substring(0, 8))
$rules = @()
try {
    New-Item -ItemType Directory -Path $scratch | Out-Null
    $install = Join-Path $scratch 'Offline install'
    Expand-Archive -LiteralPath (Join-Path $root 'dist/PracticeCode-windows-x86_64.zip') -DestinationPath $install
    $package = Join-Path $install 'PracticeCode-windows-x86_64'
    $python = Join-Path $package 'resources/bundle/runtimes/x86_64/python/python.exe'
    $launcher = Join-Path $package 'PracticeCode.exe'
    # Use the stock Electron launcher to load the harness, which requires the
    # unchanged staged app's real main.cjs. This avoids modifying the ZIP.
    $manifest = Get-Content -Raw (Join-Path $root 'packaging/windows-runtimes-lock.json') | ConvertFrom-Json
    $electron = $manifest.packages | Where-Object { $_.name -eq 'electron' }
    $stockArchive = Join-Path $root (Join-Path '.cache/runtime-downloads' $electron.filename)
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $stockArchive).Hash -ne $electron.sha256) { throw 'Electron checksum mismatch' }
    $driverDir = Join-Path $scratch 'Driver'
    Expand-Archive -LiteralPath $stockArchive -DestinationPath $driverDir
    $driver = Join-Path $driverDir 'electron.exe'

    $activeProfiles = @(Get-NetConnectionProfile | ForEach-Object { if ($_.NetworkCategory -eq 'DomainAuthenticated') { 'Domain' } else { [string]$_.NetworkCategory } } | Select-Object -Unique)
    foreach ($profile in $activeProfiles) {
        if ((Get-NetFirewallProfile -PolicyStore ActiveStore -Name $profile).Enabled -ne 'True') { throw "Windows Firewall is off for active profile $profile" }
    }
    foreach ($program in @($driver, $launcher, $python)) {
        if (-not (Test-Path -LiteralPath $program -PathType Leaf)) { throw "Missing $program" }
        $name = 'PracticeCodeSmoke-' + [Guid]::NewGuid().ToString('N')
        $rules += $name
        New-NetFirewallRule -Name $name -DisplayName $name -Direction Outbound -Action Block -Program $program -Profile Any | Out-Null
        $rule = Get-NetFirewallRule -Name $name -PolicyStore ActiveStore
        if ($rule.Enabled -ne 'True' -or $rule.Action -ne 'Block') { throw "Offline rule is not active for $program" }
    }
    $env:OFFLINE_PRACTICE_WORK_DIR = Join-Path $scratch 'Fresh profile'
    $env:FREECODE_TEST_APP = Join-Path $package 'resources/app/main.cjs'
    $env:FREECODE_TEST_OUTPUT = $scratch
    Remove-Item Env:FREECODE_BUNDLE_ROOT -ErrorAction SilentlyContinue
    $harness = Join-Path $root 'tests/windows_guided_smoke.cjs'
    foreach ($phase in @('fresh', 'resume', 'reopen')) {
        $env:FREECODE_GUIDE_PHASE = $phase
        $log = Join-Path $scratch "$phase.stdout.log"
        $err = Join-Path $scratch "$phase.stderr.log"
        $process = Start-Process -FilePath $driver -ArgumentList ('"' + $harness + '"') -Wait -PassThru -RedirectStandardOutput $log -RedirectStandardError $err
        Get-Content -LiteralPath $log
        if ($process.ExitCode -ne 0) {
            Get-Content -LiteralPath $err
            throw "Windows guided smoke phase $phase failed ($($process.ExitCode))"
        }
        if (-not (Select-String -LiteralPath $log -SimpleMatch "PASS win32/x64 $phase" -Quiet)) { throw "Missing native Windows PASS line for $phase" }
    }
} finally {
    foreach ($name in $rules) { Remove-NetFirewallRule -Name $name -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $scratch) { Remove-Item -LiteralPath $scratch -Recurse -Force -ErrorAction SilentlyContinue }
}
