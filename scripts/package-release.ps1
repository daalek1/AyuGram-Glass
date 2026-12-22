#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ReleaseExe,
    [Parameter(Mandatory)][string]$RepositoryRoot,
    [Parameter(Mandatory)][string]$CMakeCache,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$IsccPath = ''
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$base = 'd4b7546e77f93ac4c9bb53a3fcf7e9ffbbecf1b5'
$mainName = 'AyuGram-7.2.9-ChatProfileGlass.patch'
$mainSha = '49ba3bb767a6a9dc8835cb5c6f4369bbb6569e7e7bdaf4b4bb97290a809be580'
$isolationSha = '66de42b4ae103312b31797f3401366236e53fbb10cce4cf8d578cdd212f60a18'
$hostToolsName = 'windows-msys2-ucrt64.patch'
$hostToolsSha = '3db6fe05902320a5a27973d1e722dc124446cc00c489ee486edd8a8fae49487c'
$outName = 'AyuGram-ChatProfileGlass-7.2.9-x64-Setup.exe'
$kit = Split-Path -Parent $PSScriptRoot
function Leaf([string]$p) {
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { throw "Required file not found: $p" }
    return (Get-Item -LiteralPath $p).FullName
}
function Hash([string]$p) { return (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() }
function WriteJson([string]$p, [object]$obj) {
    [IO.File]::WriteAllText($p, (($obj | ConvertTo-Json -Depth 8) + [Environment]::NewLine), [Text.UTF8Encoding]::new($false))
}
function Inspect([string]$file, [switch]$Setup) {
    $cmdArgs = @($inspector, $file)
    if ($Setup) { $cmdArgs += '--setup-header' }
    $line = & $python @cmdArgs
    if ($LASTEXITCODE -ne 0) { throw 'Input failed PE/machine/patch-marker verification.' }
    return ($line | ConvertFrom-Json)
}
# EOF/stock/corrupt/wrong-architecture inputs are rejected before invoking ISCC.
$exe = Leaf $ReleaseExe
$cache = Leaf $CMakeCache
$repo = (Get-Item -LiteralPath $RepositoryRoot).FullName
$patchMain = Leaf (Join-Path $kit "patches/$mainName")
$patchIso = Leaf (Join-Path $kit 'patches/windows-isolation.patch')
$patchHost = Leaf (Join-Path $kit "patches/$hostToolsName")
$inspector = Leaf (Join-Path $PSScriptRoot 'verify-payload.py')
$python = (Get-Command python -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
$payload = Inspect $exe
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { throw 'Installer compilation requires Windows and Inno Setup 6.' }
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Requires a 64-bit Windows build host.' }
if ([IO.Path]::GetFileName($exe) -notin @('AyuGram.exe','Telegram.exe') -or (Split-Path (Split-Path $exe -Parent) -Leaf) -ne 'Release') {
    throw 'Expected the native application in the CMake Release folder.'
}
if ([IO.Path]::GetFullPath((Join-Path (Split-Path (Split-Path $exe -Parent) -Parent) 'CMakeCache.txt')) -ne $cache) { throw 'Cache must belong to this Release build tree.' }
$updateDisabled = $false
foreach ($line in [IO.File]::ReadLines($cache)) {
    if ($line -match '^DESKTOP_APP_DISABLE_AUTOUPDATE:[^=]+=(ON|TRUE|1|YES)$') { $updateDisabled = $true }
}
Remove-Variable line -ErrorAction SilentlyContinue
if (-not $updateDisabled) { throw 'Refusing a build with the stock auto-updater enabled.' }
if ((Hash $patchMain) -ne $mainSha -or (Hash $patchIso) -ne $isolationSha -or (Hash $patchHost) -ne $hostToolsSha) { throw 'Unexpected patch bytes. Re-download the matching source/build kit.' }
$commit = & git -C $repo rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $commit -ne $base) { throw 'Source is not at pinned AyuGram tag v7.2.9.' }
foreach ($patch in @($patchMain, $patchIso, $patchHost)) {
    & git -C $repo apply --reverse --check $patch
    if ($LASTEXITCODE -ne 0) { throw 'Compiled checkout does not show all three pinned patches applied.' }
}
$icon = Leaf (Join-Path $repo 'Telegram/Resources/art/ayu/default/app_icon.ico')
if ((Hash $icon) -ne '19fc2fcfe1dd2af95c726b2d7195635b1d857ee2b77e3393210c8b2e2328b8f7') { throw 'Unexpected installer icon.' }
$license = Leaf (Join-Path $repo 'LICENSE')
$legal = Leaf (Join-Path $repo 'LEGAL')
if (-not $IsccPath) {
    $pf = [Environment]::GetFolderPath('ProgramFilesX86')
    $candidate = Join-Path $pf 'Inno Setup 6/ISCC.exe'
    if (Test-Path -LiteralPath $candidate) { $IsccPath = $candidate }
    else { $IsccPath = (Get-Command ISCC.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source }
}
$iscc = Leaf $IsccPath
$compiler = [Diagnostics.FileVersionInfo]::GetVersionInfo($iscc)
if ($compiler.FileMajorPart -ne 6 -or $compiler.FileMinorPart -lt 3) { throw 'Install Inno Setup 6.3 or later (6.x), including Russian language files.' }
$out = [IO.Path]::GetFullPath($OutputDirectory)
if ((Test-Path -LiteralPath (Join-Path $out $outName)) -or (Test-Path -LiteralPath (Join-Path $out 'release-manifest.json'))) {
    throw 'Refusing to overwrite previous artifacts. Select an empty output folder.'
}
$stage = Join-Path ([IO.Path]::GetTempPath()) ('ChatProfileGlass-stage-' + [Guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($stage)
try {
    $app = Join-Path $stage 'ChatProfileGlass.exe'
    [IO.File]::Copy($exe, $app)
    if ((Hash $app) -ne $payload.sha256) { throw 'Input changed during staging.' }
    [IO.File]::Copy($patchMain, (Join-Path $stage $mainName))
    [IO.File]::Copy($patchIso, (Join-Path $stage 'windows-isolation.patch'))
    [IO.File]::Copy($patchHost, (Join-Path $stage $hostToolsName))
    [IO.File]::Copy($icon, (Join-Path $stage 'app.ico'))
    [IO.File]::Copy($license, (Join-Path $stage 'LICENSE'))
    [IO.File]::Copy($legal, (Join-Path $stage 'LEGAL'))
    [IO.File]::Copy((Leaf (Join-Path $PSScriptRoot 'ChatProfileGlass.iss')), (Join-Path $stage 'setup.iss'))
    [IO.File]::WriteAllText((Join-Path $stage 'product-id.txt'),'773B276C-B875-4BE7-A248-AA229AFC517A',[Text.Encoding]::ASCII)
    $manifest = [ordered]@{
        product = 'AyuGram ChatProfileGlass'; version = '7.2.9'; architecture = 'x64'
        identifier = '773B276C-B875-4BE7-A248-AA229AFC517A'; source = 'https://github.com/AyuGram/AyuGramDesktop'
        tag = 'v7.2.9'; commit = $base
        patches = [ordered]@{visual = $mainSha; windowsIsolation = $isolationSha; windowsBuildTools = $hostToolsSha}
        application = [ordered]@{name = 'ChatProfileGlass.exe'; bytes = $payload.bytes; sha256 = $payload.sha256}
        updaterEnabled = $false; selfContainedInstaller = $true; signing = 'not signed by this packaging script'
    }
    WriteJson (Join-Path $stage 'payload-manifest.json') $manifest
    & $iscc '/Qp' (Join-Path $stage 'setup.iss')
    if ($LASTEXITCODE -ne 0) { throw 'ISCC failed; no artifact was published.' }
    $packed = Leaf (Join-Path (Join-Path $stage 'out') $outName)
    $setupInfo = Inspect $packed -Setup
    $manifest['installer'] = [ordered]@{name = $outName; bytes = $setupInfo.bytes; sha256 = $setupInfo.sha256}
    $manifest['compiler'] = 'Inno Setup ' + $compiler.FileVersion
    WriteJson (Join-Path $stage 'release-manifest.json') $manifest
    [void][IO.Directory]::CreateDirectory($out)
    [IO.File]::Copy($packed, (Join-Path $out $outName), $false)
    if ((Hash (Join-Path $out $outName)) -ne $setupInfo.sha256) { throw 'The output copy did not match the compiled setup.' }
    [IO.File]::Copy((Join-Path $stage 'release-manifest.json'), (Join-Path $out 'release-manifest.json'), $false)
    Write-Output ("Installer: {0}; SHA256: {1}" -f (Join-Path $out $outName), $setupInfo.sha256)
} finally {
    # Only the GUID-named staging directory created above; never a supplied path.
    [IO.Directory]::Delete($stage, $true)
}
