# -*- mode: python ; coding: utf-8 -*-
"""Gera a pasta portátil do Karaoke Arcade, com Python e VLC dentro.

    pyinstaller --distpath dist_portatil KaraokeArcade.spec

É uma pasta, e não um arquivo único, porque um arquivo único se descompacta
a cada abertura e leva uns 15 segundos para abrir.

Precisa do VLC 3 de 64 bits instalado no computador que gera o executável;
o computador que vai usá-lo não precisa de nada.
"""
from pathlib import Path

VLC = Path("C:/Program Files/VideoLAN/VLC")

# Só o necessário para tocar arquivos do computador: ficam de fora as janelas
# do próprio VLC, a transmissão pela rede e a gravação.
VLC_PLUGINS = (
    "audio_filter", "audio_mixer", "audio_output", "codec", "d3d11", "d3d9",
    "demux", "keystore", "logger", "meta_engine", "misc", "packetizer", "spu",
    "stream_extractor", "stream_filter", "text_renderer", "video_chroma",
    "video_filter", "video_output",
)

a = Analysis(
    ["main.py"],
    binaries=[
        (str(VLC / "libvlc.dll"), "."),
        (str(VLC / "libvlccore.dll"), "."),
    ],
    datas=[
        ("assets", "assets"),
        (str(VLC / "plugins/access/libfilesystem_plugin.dll"),
         "plugins/access"),
        *((str(VLC / "plugins" / name), f"plugins/{name}")
          for name in VLC_PLUGINS),
    ],
    excludes=["tkinter"],
)

# Renderização 3D por software: 20 MB que este app nunca usa.
a.binaries = [
    item for item in a.binaries if "opengl32sw" not in item[0].lower()
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name="KaraokeArcade",
    icon="assets/icon.ico",
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="KaraokeArcade", upx=False)
