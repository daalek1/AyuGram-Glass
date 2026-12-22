# A disposable runner checks the actual ISCC output, not a stand-in executable.
$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Refusing to install on a persistent/personal computer.' }
$dir = Join-Path $env:LOCALAPPDATA 'Programs/AyuGram ChatProfileGlass'
if (Test-Path -LiteralPath $dir) { throw 'Refusing to use a pre-existing installation.' }
$manifest = Get-Content -Raw -LiteralPath 'dist/release-manifest.json' | ConvertFrom-Json
$setup = (Get-Item -LiteralPath "dist/$($manifest.installer.name)").FullName
if ((Get-FileHash $setup).Hash -ne $manifest.installer.sha256) { throw 'Installer SHA mismatch.' }
$result = Start-Process -FilePath $setup -Wait -PassThru -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-'
if ($result.ExitCode -ne 0) { throw "Setup failed: $($result.ExitCode)" }
& (Join-Path $PSScriptRoot 'check-installed.ps1') -ReleaseManifest 'dist/release-manifest.json'
$app = Join-Path $dir 'ChatProfileGlass.exe'
if ((Get-FileHash $app).Hash -ne $manifest.application.sha256) { throw 'Installed app does not match the compiled binary.' }
$p = Join-Path $dir 'TelegramForcePortable/tdata'
[void][IO.Directory]::CreateDirectory($p)
$sentinel = Join-Path $p 'installer-test-owned.txt'
[IO.File]::WriteAllText($sentinel,'profile survives uninstall')
$un = Get-Item -LiteralPath (Join-Path $dir 'unins000.exe')
$result = Start-Process -FilePath $un.FullName -Wait -PassThru -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART'
if ($result.ExitCode -ne 0 -or (Test-Path -LiteralPath $app) -or [IO.File]::ReadAllText($sentinel) -ne 'profile survives uninstall') { throw 'Uninstall failed or did not preserve the separate profile.' }
Write-Host 'Installed bytes match; unattended uninstall preserved isolated tdata. No login or client launch.'
