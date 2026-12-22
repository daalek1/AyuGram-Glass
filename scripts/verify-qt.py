#!/usr/bin/env python3
"""Exercise the actual Qt tests in the patched tree, never log in or build a fake executable."""
import argparse, os, subprocess as sp, tempfile
from pathlib import Path
from build import ensure_source, require
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--local-source',type=Path)
p.add_argument('--local-qt-headers',type=Path,help='Optional Debian multiarch Qt include folder, for hosts with runtime-only Qt and a separately extracted matching -dev package')
args=p.parse_args()
with tempfile.TemporaryDirectory(prefix='ayuglass-qt-') as name:
    base=Path(name);src,_=ensure_source(base,args.local_source);env=dict(os.environ,QT_QPA_PLATFORM='offscreen')
    for test,targets in (('VisualProfile',('qt_media_tabs_test','qt_profile_controls_test','qt_profile_cards_test','qt_archive_control_test','qt_creation_test','qt_message_material_test')),('VisualWeather',('qt_weather_test','qt_scene_test'))):
        path=src/'Telegram/Tests'/test;out=base/test
        if args.local_qt_headers:
            out.mkdir();headers=args.local_qt_headers.resolve()
            for exe in targets:
                dest=out/exe
                sp.run(['g++','-std=c++20','-fPIC','-O1','-pthread','-I'+str(src/'Telegram/SourceFiles'),'-I'+str(headers),*['-I'+str(headers/part) for part in ('QtCore','QtGui','QtWidgets','QtNetwork')],path/(exe+'.cpp'),'-l:libQt6Widgets.so.6','-l:libQt6Gui.so.6','-l:libQt6Network.so.6','-l:libQt6Core.so.6','-o',dest],check=True)
                sp.run([dest],env=env,check=True)
        else:
            sp.run(['cmake','-S',path,'-B',out,'-G','Ninja','-DCMAKE_BUILD_TYPE=Release'],check=True)
            sp.run(['cmake','--build',out,'--parallel','2'],check=True)
            sp.run(['ctest','--test-dir',out,'--output-on-failure'],env=env,check=True)
    print('All eight Qt material/weather test programs passed. No Windows application was built here.')
