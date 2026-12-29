"""Apoio aos testes: vídeos sintéticos mudos e o player real fora da tela."""
import atexit
import math
import shutil
import struct
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import celebration
import main
import vlc
from PySide6.QtCore import QEventLoop, Qt, QTimer

app = main.QApplication.instance() or main.QApplication([])


def _chunk(name, data):
    padding = b"\0" * (len(data) % 2)
    return name + struct.pack("<I", len(data)) + data + padding


def write_avi(path, seconds, width=64, height=48, fps=10, rate=8000,
              tone=0):
    """Grava um AVI sem compressão, em silêncio ou com um tom puro (Hz)."""
    frames = seconds * fps
    frame_size = width * height * 3
    audio_size = rate // fps * 2

    def chunk_list(kind, data):
        return _chunk(b"LIST", kind + data)

    def stream(kind, handler, scale, stream_rate, length, buffer, sample):
        return _chunk(b"strh", struct.pack(
            "<4s4sIHHIIIIIIII4H", kind, handler, 0, 0, 0, 0, scale,
            stream_rate, 0, length, buffer, 0xFFFFFFFF, sample, 0, 0, 0, 0
        ))

    header = chunk_list(b"hdrl", _chunk(b"avih", struct.pack(
        "<14I", 1_000_000 // fps, frame_size * fps, 0, 0x10, frames, 0, 2,
        frame_size, width, height, 0, 0, 0, 0
    )) + chunk_list(b"strl", stream(
        b"vids", b"DIB ", 1, fps, frames, frame_size, 0
    ) + _chunk(b"strf", struct.pack(
        "<IiiHHIIiiII", 40, width, height, 1, 24, 0, frame_size, 0, 0, 0, 0
    ))) + chunk_list(b"strl", stream(
        b"auds", b"\0" * 4, 2, rate * 2, frames * audio_size // 2,
        audio_size, 2
    ) + _chunk(b"strf", struct.pack(
        "<HHIIHH", 1, 1, rate, rate * 2, 2, 16
    ))))

    samples = audio_size // 2

    def sound(number):
        return struct.pack(f"<{samples}h", *(
            int(8000 * math.sin(2 * math.pi * tone * position / rate))
            for position in range(number * samples, (number + 1) * samples)
        ))

    body, index, offset = [], [], 4
    for number in range(frames):
        picture = bytes([number % 256, 80, 160]) * (width * height)
        for name, data in ((b"00db", picture), (b"01wb", sound(number))):
            index.append(struct.pack("<4sIII", name, 0x10, offset, len(data)))
            body.append(_chunk(name, data))
            offset += len(body[-1])

    data = (
        b"AVI " + header + chunk_list(b"movi", b"".join(body))
        + _chunk(b"idx1", b"".join(index))
    )
    path.write_bytes(_chunk(b"RIFF", data))


VIDEO_FOLDER = Path(tempfile.mkdtemp(prefix="karaoke_testes_"))
atexit.register(shutil.rmtree, VIDEO_FOLDER, ignore_errors=True)
write_avi(VIDEO_FOLDER / "longa.avi", 60)
write_avi(VIDEO_FOLDER / "outra.avi", 60)
write_avi(VIDEO_FOLDER / "curta.avi", 2)


def wait(milliseconds):
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


def wait_until(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        wait(50)
    return bool(condition())


class PlayerTestCase(unittest.TestCase):
    vlc_options = ("--no-audio",)
    celebration_seconds = 0.3

    def setUp(self):
        patches = [
            mock.patch.object(
                main, "get_video_folder", lambda: VIDEO_FOLDER
            ),
            mock.patch.object(
                celebration, "DURATION", self.celebration_seconds
            ),
            mock.patch.object(main, "print", lambda *_: None, create=True),
            mock.patch.object(main, "vlc", SimpleNamespace(
                State=vlc.State,
                Instance=lambda *args: vlc.Instance(
                    *args, *self.vlc_options
                ),
            )),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

        self.window = main.KaraokePlayer()
        self.window.setAttribute(
            Qt.WidgetAttribute.WA_DontShowOnScreen, True
        )
        self.window.show()
        self.addCleanup(self.window.close)

    def select(self, name):
        songs = self.window.video_list
        for row in range(songs.count()):
            if songs.item(row).text().endswith(name):
                songs.setCurrentRow(row)
                return
        self.fail(f"{name} não está na lista")

    def state(self):
        return self.window.player.get_state()

    def play_full(self, name):
        self.select(name)
        self.window.play_button.click()
        self.assertTrue(wait_until(
            lambda: self.state() == vlc.State.Playing
            and self.window.player.get_time() > 0
        ), "a música não começou")
