# Disposable standard github-hosted VM only; never change a personal/self-hosted installation.
$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Refusing to modify a non-hosted installation.' }
$install = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer'
$where = Join-Path $install 'vswhere.exe'
$vs = & $where -latest -products '*' -version '[18.0,19.0)' -property installationPath
if (-not $vs) { throw 'Windows image has no Visual Studio 2026.' }
$components = @('Microsoft.VisualStudio.Component.VC.14.44.17.14.x86.x64','Microsoft.VisualStudio.Component.VC.14.44.17.14.ATL','Microsoft.VisualStudio.Component.VC.14.44.17.14.MFC','Microsoft.VisualStudio.Component.Windows11SDK.26100')
$missing = @($components | Where-Object { -not (& $where -latest -products '*' -version '[18.0,19.0)' -requires $_ -property installationPath) })
if ($missing.Count) {
    $args2 = @('modify','--installPath',('"{0}"' -f $vs),'--quiet','--norestart','--nocache')
    foreach ($comp in $missing) { $args2 += @('--add',$comp) }
    $proc = Start-Process (Join-Path $install 'setup.exe') -PassThru -Wait -ArgumentList $args2
    if ($proc.ExitCode -notin @(0,3010)) { throw "Visual Studio component setup failed: $($proc.ExitCode)" }
}
$inno = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6/ISCC.exe'
if (-not (Test-Path -LiteralPath $inno -PathType Leaf)) { throw 'This image needs Inno Setup 6.3+; use a prepared Windows runner.' }
