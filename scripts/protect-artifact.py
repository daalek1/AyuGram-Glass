#!/usr/bin/env python3
"""Use the installed 7-Zip, not a custom encryption scheme. Do not print secret-bearing commands."""
import json, os, secrets, shutil, subprocess as sp, sys, tempfile
from pathlib import Path
NAME='AyuGram-ChatProfileGlass-7.2.9-x64-Setup.exe'
ARCHIVE='AyuGram-ChatProfileGlass-7.2.9-windows-x64.7z'
def main():
    key=os.environ.pop('ARTIFACT_PASSWORD','')
    if not 20<=len(key)<=128 or not key.isascii() or not all(c.isprintable() for c in key):
        raise ValueError('Set ARTIFACT_PASSWORD to a strong random 20-128 printable ASCII character password in Actions secrets.')
    root=Path(sys.argv[1] if len(sys.argv)>1 else 'dist').resolve()
    if not (root/NAME).is_file() or not (root/'release-manifest.json').is_file(): raise ValueError('Actual setup and release manifest are required.')
    path=root/ARCHIVE
    if path.exists(): raise ValueError('Refusing to overwrite an existing encrypted output.')
    tool=shutil.which('7z') or shutil.which('7zz')
    if not tool and os.name=='nt':
        binary=Path(os.environ['ProgramFiles'])/'7-Zip/7z.exe'
        if binary.is_file(): tool=str(binary)
    if not tool: raise ValueError('Install 7-Zip before packaging an Actions artifact.')
    def invoke(args):
        # Never pass the key into exception text, process output, GH variables, script files or any artifact.
        return sp.run([tool,*args],cwd=root,stdout=sp.DEVNULL,stderr=sp.DEVNULL,stdin=sp.DEVNULL).returncode
    with tempfile.TemporaryDirectory(prefix='verified-publication-',dir=root) as tmp:
        tmpPath=Path(tmp)/ARCHIVE
        if invoke(['a','-t7z','-mhe=on','-mx=0','-p'+key,str(tmpPath),NAME,'release-manifest.json']) or invoke(['t','-p'+key,str(tmpPath)]) or not invoke(['l','-p'+secrets.token_urlsafe(24),str(tmpPath)]):
            raise ValueError('7-Zip archive creation, integrity, or encrypted-header check failed.')
        os.replace(tmpPath,path)
    print('Verified encrypted installer archive only. Its password is not part of the artifact.')
if __name__=='__main__':
    try: main()
    except (ValueError,OSError) as exc: print('ERROR:',exc,file=sys.stderr);sys.exit(1)
