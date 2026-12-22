#!/usr/bin/env python3
"""Build the reviewed patch. No publishing or Telegram account operations."""
import argparse
import getpass
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
COMMIT = 'd4b7546e77f93ac4c9bb53a3fcf7e9ffbbecf1b5'
ORIGIN = 'https://github.com/AyuGram/AyuGramDesktop.git'
TAG = 'v7.2.9'
MAIN_SHA = '49ba3bb767a6a9dc8835cb5c6f4369bbb6569e7e7bdaf4b4bb97290a809be580'
PATCH = 'AyuGram-7.2.9-ChatProfileGlass.patch'
ISO = 'windows-isolation.patch'
HOST = 'windows-msys2-ucrt64.patch'
SDK = '10.0.26100.0'
QT = '6.11.2'
OWNER = 'AyuGlass-Windows-build-v1'
CREDS = ('TELEGRAM_API_ID','TELEGRAM_API_HASH')


def require(ok, msg):
    if not ok: raise RuntimeError(msg)


def run(cmd, cwd=None, env=None, capture=False, **kw):
    cmd=[str(x) for x in cmd]
    if env is not None and not os.path.dirname(cmd[0]):
        resolved=shutil.which(cmd[0],path=env.get('PATH',env.get('Path')))
        require(resolved is not None,'Missing executable in prepared environment: '+cmd[0]);cmd[0]=resolved
    result=sp.run(cmd, cwd=cwd, env=env, check=True, stdout=sp.PIPE if capture else None, **kw)
    return result.stdout.decode('utf-8','replace').strip() if capture else ''


def digest(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()


def patches():
    doc=json.loads((KIT/'build-lock.json').read_text('utf-8'))
    require(doc['tag']==TAG and doc['commit']==COMMIT and doc['qt']==QT,'Unexpected lockfile version.')
    require(doc['patches'][PATCH]==MAIN_SHA and set(doc['patches'])=={PATCH,ISO,HOST},'Unexpected patch chain.')
    result=[]
    for name in (PATCH,ISO,HOST):
        p=KIT/'patches'/name
        require(digest(p)==doc['patches'][name], 'Patch hash mismatch: '+name)
        result.append(p)
    return result


def g(src,*args,env=None):
    return run(['git','-c','core.autocrlf=false','-c','core.longpaths=true','-C',src,*args],capture=True,env=env)


def ensure_source(base, local=None):
    src=base/'tdesktop'
    if not src.exists():
        run(['git','-c','core.autocrlf=false','-c','core.longpaths=true','clone','--no-checkout','--depth','1','--branch',TAG,str(local or ORIGIN),src])
        g(src,'checkout','--detach',COMMIT)
    require(g(src,'rev-parse','HEAD')==COMMIT, 'Source HEAD is not the pinned commit. Use a new build folder.')
    if not local: require(g(src,'config','--get','remote.origin.url')==ORIGIN,'Unexpected upstream remote.')
    inputs=patches()
    with tempfile.TemporaryDirectory() as td:
        env=dict(os.environ,GIT_INDEX_FILE=str(Path(td)/'index'))
        g(src,'read-tree',COMMIT,env=env)
        for p in inputs: g(src,'apply','--cached','--whitespace=error-all',str(p),env=env)
        expected=g(src,'write-tree',env=env)
    original=g(src,'rev-parse','HEAD^{tree}')
    current=g(src,'write-tree')
    require(current==original or current==expected,'Unexpected staged source changes. Use a fresh build directory; nothing was overwritten.')
    require(not g(src,'diff','--name-only','--ignore-submodules=all'),'Source contains unstaged changes; refusing to overwrite them.')
    if current==original:
        for p in inputs: g(src,'apply','--index','--whitespace=error-all',str(p))
    require(g(src,'write-tree')==expected,'Applied source does not match expected index tree.')
    g(src,'diff','--check','--cached')
    changed=g(src,'diff','--name-only','--cached',COMMIT).splitlines()
    require(all(v in changed for v in ('Telegram/SourceFiles/mainwidget.cpp','Telegram/SourceFiles/info/saved/info_saved_music_common.cpp','Telegram/Tests/VisualProfile/qt_message_material_test.cpp')), 'Wrong patch baseline.')
    print(f'Pinned commit {COMMIT}, {len(changed)} reviewed files, Git tree {expected}.', flush=True)
    return src,expected


def check_creds(values):
    aid,ahash=values
    require(re.fullmatch(r'[1-9][0-9]{0,9}',aid) and int(aid)<2147483648, 'Supply your Telegram app API ID; not your phone number or a bot token.')
    require(re.fullmatch(r'[0-9A-Fa-f]{32}',ahash),'Supply your own 32-digit hexadecimal Telegram app API hash in TELEGRAM_API_HASH.')
    require(aid not in ('2040','17349'),'Use your own Telegram credentials, not the public official/test pair.')


def vsenv(clean):
    vswhere=Path(clean.get('PROGRAMFILES(X86)',r'C:\Program Files (x86)'))/'Microsoft Visual Studio/Installer/vswhere.exe'
    require(vswhere.is_file(),'Install Visual Studio 2026 or Build Tools, C++ 14.44 x64, matching ATL/MFC and SDK 26100.')
    vs=run([vswhere,'-utf8','-latest','-products','*','-version','[18.0,19.0)','-requires','Microsoft.VisualStudio.Component.VC.14.44.17.14.x86.x64','-property','installationPath'],env=clean,capture=True)
    require(vs,'No VS 2026 with the 14.44 compatibility toolset.')
    batch=Path(vs)/'VC/Auxiliary/Build/vcvars64.bat';require(batch.is_file(),'vcvars64.bat missing.')
    command=f'call "{batch}" {SDK} -vcvars_ver=14.44 >nul && set'
    # Use cmd's raw /c string verbatim (list2cmdline escaping is not cmd quoting).
    result=sp.run('cmd.exe /d /u /c '+command,env=clean,stdout=sp.PIPE,check=True)
    env=dict(clean)
    for line in result.stdout.decode('utf-16le').splitlines():
        if line.startswith('=') or '=' not in line: continue
        k,v=line.split('=',1);env[k.upper()]=v
    env={k.upper():v for k,v in env.items()};require(env.get('VCTOOLSVERSION','').startswith('14.44.') and env.get('VSCMD_ARG_TGT_ARCH','').lower()=='x64', 'Wrong selected MSVC/architecture.')
    require(env.get('WINDOWSSDKVERSION','').strip('\\/')==SDK,'Windows 11 SDK '+SDK+' is required.')
    inc=Path(env['VCTOOLSINSTALLDIR'])/'atlmfc/include';require((inc/'atlbase.h').is_file() and (inc/'afx.h').is_file(),'Install matching 14.44 ATL and MFC components.')
    for c in ('git','cmake','cl','ninja','python'):
        require(shutil.which(c,path=env.get('PATH')),'Missing tool: '+c)
    cm=run(['cmake','--version'],env=env,capture=True);m=re.search(r'cmake version (\d+)\.(\d+)',cm)
    require(m and tuple(map(int,m.groups()))>=(4,2),'CMake 4.2+ is required for Visual Studio 18 2026.')
    env.pop('CMAKE_GENERATOR_INSTANCE',None);env['AYUGLASS_VS_INSTANCE']=vs
    env['PLATFORM']='x64';env['GIT_TERMINAL_PROMPT']='0'
    # prepare.py calls `python` and does its own local git cherry-picks.
    env['PATH']=str(Path(sys.executable).parent)+os.pathsep+env['PATH'];env.update(GIT_AUTHOR_NAME='AyuGlass Build',GIT_AUTHOR_EMAIL='build@localhost',GIT_COMMITTER_NAME='AyuGlass Build',GIT_COMMITTER_EMAIL='build@localhost')
    env.update(GIT_CONFIG_COUNT='2',GIT_CONFIG_KEY_0='core.longpaths',GIT_CONFIG_VALUE_0='true',GIT_CONFIG_KEY_1='core.autocrlf',GIT_CONFIG_VALUE_1='false')
    print(f"MSVC {env['VCTOOLSVERSION']}; SDK {SDK}; {cm.splitlines()[0]}")
    return env


def init_root(p):
    p=p.resolve(); require(re.fullmatch(r'[A-Za-z]:\\[\w.\\-]+',str(p),flags=re.ASCII) and len(str(p))<85,'Use a short dedicated path without spaces, e.g. D:\\AyuGlassBuild.')
    p.mkdir(parents=True,exist_ok=True);marker=p/'.ayuglass-build-owner'
    if not marker.exists():
        require(not any(p.iterdir()),'Build directory must be EMPTY the first time. No existing files were changed.');marker.write_text(OWNER,encoding='utf-8')
    require(marker.read_text('utf-8')==OWNER,'Not our build directory.')
    return p


def main():
    parser=__import__('argparse').ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['verify','init','prepare','release','all']);parser.add_argument('--root',default=os.getenv('AYUGLASS_BUILD_ROOT',''));parser.add_argument('--local-source',type=Path);parser.add_argument('--output',type=Path,default=KIT/'dist');parser.add_argument('--jobs',type=int,default=4)
    args=parser.parse_args();require(1<=args.jobs<=32,'Use 1..32 jobs.');patches()
    if args.phase=='verify':
        # Never change the supplied checkout. This independent clone has its own index and head.
        with tempfile.TemporaryDirectory(prefix='ayuglass-verify-') as name: ensure_source(Path(name),args.local_source)
        return
    require(os.name=='nt' and platform.machine().lower() in ('amd64','x86_64'),'Windows x64 is required; this is a build kit, not an installer.')
    require(sys.version_info[:2]==(3,10) and sys.maxsize>2**32,'Use 64-bit Python 3.10.x (upstream toolchain).')
    require(not args.local_source,'Local source overrides are only accepted for read-only verification.')
    require(args.root,'Set AYUGLASS_BUILD_ROOT or --root to a dedicated empty local folder.')
    secrets=tuple(os.environ.pop(k,'') for k in CREDS)
    if args.phase in ('release','all'):
        if not all(secrets) and args.phase=='all' and sys.stdin.isatty():
            secrets=(input('Your Telegram app ID: ').strip(),getpass.getpass('Your Telegram app hash (hidden): ').strip())
        check_creds(secrets)
    base=init_root(Path(args.root))
    if args.phase=='init': return
    env=vsenv(dict(os.environ));env['CMAKE_BUILD_PARALLEL_LEVEL']=str(args.jobs);qt=base/'Libraries'/'win64'/('Qt-'+QT)
    ready=base/'.deps-qt6-ready';cold=not (ready.exists() and qt.exists());need=int(os.getenv('AYUGLASS_MIN_FREE_GIB') or (75 if cold else 18));require(need>=12,'Safety minimum: 12 GiB; cold dependencies usually require much more.')
    free=shutil.disk_usage(base).free//(1024**3);print(f'Actual free space: {free} GiB; preparation guard: {need} GiB.')
    require(free>=need,'Insufficient free space on the actual build volume. Use a larger dedicated disk/runner. No source download started.')
    src,tree=ensure_source(base);require(not (src/'Telegram/build/target').exists(),'Official/private target overrides are not allowed in this dedicated checkout.');env['LIBRARIESPATH']=str(base/'Libraries'/'win64')
    if args.phase in ('prepare','all'):
        # Never pass a VS instance to the Ninja generators used by native libraries.
        env.pop('CMAKE_GENERATOR_INSTANCE',None)
        g(src,'submodule','update','--init','--depth','1','--jobs','4',env=env)
        for line in g(src,'submodule','status',env=env).splitlines(): require(not line.startswith(('-','+','U')), 'Missing or changed dependency checkout.')
        run([sys.executable,src/'Telegram/build/prepare/prepare.py','qt6','silent'],src,env)
        require((qt/'lib/cmake/Qt6/Qt6Config.cmake').exists(),'Static Qt '+QT+' was not built by prepare.py.')
        ready.write_text(COMMIT+'\n'+QT+'\n',encoding='utf-8')
    if args.phase=='prepare':return
    require(ready.exists() and ready.read_text('utf-8').splitlines()==[COMMIT,QT] and (qt/'lib/cmake/Qt6/Qt6Config.cmake').exists(),'Run prepare successfully on this Windows machine first.')
    for line in g(src,'submodule','status',env=env).splitlines():require(not line.startswith(('-','+','U')), 'Missing/changed pinned dependency checkout.')
    # No private values in command line, generated scripts, routine logs or artifacts.
    # CMake and the final executable necessarily contain the app credentials locally.
    cfg=src/'Telegram/configure.py';flags=['x64','qt6','-C',str(KIT/'scripts'/'credentials.cmake'),'-DCMAKE_CONFIGURATION_TYPES=Release','-DDESKTOP_APP_DISABLE_AUTOUPDATE=ON','-DDESKTOP_APP_DISABLE_CRASH_REPORTS=ON','-DTDESKTOP_API_TEST=OFF','-DDESKTOP_APP_ENABLE_LTO=OFF']
    conf=dict(env);conf.update(CMAKE_GENERATOR='Visual Studio 18 2026',CMAKE_GENERATOR_INSTANCE=env['AYUGLASS_VS_INSTANCE']);conf.update(dict(zip(CREDS,secrets)));run([sys.executable,cfg,*flags],src/'Telegram',conf);del conf,secrets
    run(['cmake','--build',src/'out','--config','Release','--target','Telegram','--parallel',str(args.jobs)],src,env)
    exe=src/'out/Release/AyuGram.exe';require(exe.is_file(), 'Compilation did not produce the expected Release/AyuGram.exe.')
    tool=shutil.which('pwsh',path=env.get('PATH')) or shutil.which('powershell',path=env.get('PATH'));require(tool,'PowerShell is required for Inno packaging.')
    out=args.output.resolve();cmd=[tool,'-NoProfile','-NonInteractive','-File',KIT/'scripts/package-release.ps1','-ReleaseExe',exe,'-RepositoryRoot',src,'-CMakeCache',src/'out/CMakeCache.txt','-OutputDirectory',out]
    if env.get('ISCC_PATH'): cmd+=['-IsccPath',env['ISCC_PATH']]
    run(cmd,KIT,env)
    print('Finished native build and packaging:',out,flush=True)

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,RuntimeError,sp.CalledProcessError) as err:
        print('ERROR:',err,file=sys.stderr);sys.exit(1)
