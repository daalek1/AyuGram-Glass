#Requires -Version 5.1
# Read-only post-install check. Run on Windows 11 AFTER installing the package.
# Pass the release-manifest.json beside the setup, not the embedded manifest.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$ReleaseManifest)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { throw 'Installed verification requires Windows.' }
function Sha([string]$path) { return (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
$dir = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Programs/AyuGram ChatProfileGlass'
$manifest = Get-Content -Raw -LiteralPath $ReleaseManifest | ConvertFrom-Json
if ($manifest.identifier -ne '773B276C-B875-4BE7-A248-AA229AFC517A' -or $manifest.installer.name -ne 'AyuGram-ChatProfileGlass-7.2.9-x64-Setup.exe' -or $manifest.application.name -ne 'ChatProfileGlass.exe') { throw 'Unexpected release manifest.' }
$setup = Join-Path (Split-Path (Resolve-Path -LiteralPath $ReleaseManifest) -Parent) $manifest.installer.name
$app = Join-Path $dir $manifest.application.name
if ((Sha $setup) -ne $manifest.installer.sha256 -or (Sha $app) -ne $manifest.application.sha256) { throw 'Setup/app hashes do not match the release receipt.' }
$profile = Join-Path $dir 'TelegramForcePortable'
if (-not (Test-Path -LiteralPath $profile -PathType Container)) { throw 'The separate profile directory is missing.' }
$lnk = Join-Path ([Environment]::GetFolderPath('Programs')) 'AyuGram ChatProfileGlass/AyuGram ChatProfileGlass.lnk'
if (-not (Test-Path -LiteralPath $lnk -PathType Leaf)) { throw 'Missing start-menu shortcut.' }
$target = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
if ($target.TargetPath -ne $app -or $target.Arguments -ne ('-noupdate -workdir "' + $profile + '"') -or $target.WorkingDirectory -ne $profile) { throw 'Shortcut is not confined to the separate app/profile.' }
Write-Output 'Installed payload is byte-identical to the built Release client, and the Start shortcut uses its own profile. No app or user account was opened.'
