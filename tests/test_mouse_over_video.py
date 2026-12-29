"""Parar o VLC com o mouse sobre o vídeo não pode congelar o app.

A janela de vídeo do VLC repassa os avisos do mouse para a janela do Qt. Se a
thread do Qt estiver presa em player.stop(), uma espera a outra para sempre.
"""
import ctypes
import faulthandler
import threading
import unittest
from ctypes import wintypes

import vlc

from tests.support import PlayerTestCase, wait, wait_until

WM_SETCURSOR = 0x0020
HTCLIENT = 1
WM_MOUSEMOVE = 0x0200

user32 = ctypes.WinDLL("user32")
user32.FindWindowExW.argtypes = [
    wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR
]
user32.FindWindowExW.restype = wintypes.HWND
user32.SendMessageTimeoutW.argtypes = [
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
    wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
]


class MouseOverVideoTest(PlayerTestCase):
    def setUp(self):
        # Um impasse prenderia a suíte inteira: melhor abortar mostrando onde.
        faulthandler.dump_traceback_later(20, exit=True)
        self.addCleanup(faulthandler.cancel_dump_traceback_later)
        super().setUp()

    def hover_video(self):
        """Repete, em outra thread, os avisos de um mouse sobre o vídeo."""
        surface = int(self.window.video_surface.winId())

        def video_window():
            return user32.FindWindowExW(surface, None, None, None)

        self.assertTrue(wait_until(video_window), "o VLC não abriu o vídeo")
        target = video_window()
        finished = threading.Event()

        def send():
            while not finished.is_set():
                user32.SendMessageTimeoutW(
                    target, WM_SETCURSOR, target,
                    HTCLIENT | WM_MOUSEMOVE << 16, 0, 200, None
                )

        thread = threading.Thread(target=send, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(finished.set)
        wait(200)

    def test_fim_da_musica(self):
        self.play_full("curta")
        self.hover_video()
        self.assertTrue(wait_until(self.window.library_panel.isVisible))

    def test_botao_parar(self):
        self.play_full("longa")
        self.hover_video()
        self.window.stop_button.click()
        self.assertEqual(self.state(), vlc.State.Stopped)

    def test_trocar_de_musica(self):
        self.play_full("longa")
        self.window.exit_cinema_button.click()
        self.hover_video()
        self.select("outra")
        self.assertTrue(wait_until(
            lambda: self.state() == vlc.State.Playing
        ))
        self.assertEqual(self.window.now_playing.text(), "outra")

    def test_fechar_o_app(self):
        self.play_full("longa")
        self.hover_video()
        self.window.close()
        self.assertFalse(self.window.isVisible())


if __name__ == "__main__":
    unittest.main()
