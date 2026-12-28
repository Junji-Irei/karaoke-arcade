# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['../main.py'],
    pathex=[],
    binaries=[('C:/Program Files/VideoLAN/VLC/libvlc.dll', '.'), ('C:/Program Files/VideoLAN/VLC/libvlccore.dll', '.'), ('C:/Program Files/VideoLAN/VLC/axvlc.dll', '.')],
    datas=[('C:/Program Files/VideoLAN/VLC/plugins', 'plugins'), ('C:/Projetos/KaraokePortatil/.venv_python313/Lib/site-packages/PySide6/plugins/platforms/qwindows.dll', 'PySide6/plugins/platforms'), ('C:/Projetos/KaraokePortatil/.venv_python313/Lib/site-packages/PySide6/plugins/imageformats/qjpeg.dll', 'PySide6/plugins/imageformats'), ('C:/Projetos/KaraokePortatil/.venv_python313/Lib/site-packages/PySide6/plugins/imageformats/qwebp.dll', 'PySide6/plugins/imageformats')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='KaraokeArcade',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='KaraokeArcade',
)
