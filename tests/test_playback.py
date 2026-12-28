import unittest

import vlc
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.support import PlayerTestCase, wait, wait_until


class PlaybackTest(PlayerTestCase):
    def test_fim_da_musica_volta_para_o_menu(self):
        self.play_full("curta")
        self.assertFalse(self.window.library_panel.isVisible())
        wait_until(self.window.library_panel.isVisible)
        self.assertTrue(self.window.library_panel.isVisible())
        self.assertFalse(self.window.pause_button.isVisible())

    def test_menu_mantem_a_musica_e_os_controles(self):
        self.play_full("longa")
        self.window.exit_cinema_button.click()
        self.assertEqual(self.state(), vlc.State.Playing)
        self.assertTrue(self.window.pause_button.isVisible())
        self.assertTrue(self.window.stop_button.isVisible())
        self.assertTrue(self.window.volume_slider.isVisible())

    def test_volume_fica_disponivel_na_previa(self):
        self.select("longa")
        self.assertTrue(self.window.volume_slider.isVisible())

    def test_enter_nao_reinicia_a_musica(self):
        self.play_full("longa")
        wait_until(lambda: self.window.player.get_time() > 1500)
        QTest.keyClick(self.window.pause_button, Qt.Key.Key_Return)
        wait(600)
        self.assertGreater(self.window.player.get_time(), 1500)

    def test_play_no_menu_volta_ao_cinema_sem_reiniciar(self):
        self.play_full("longa")
        wait_until(lambda: self.window.player.get_time() > 1500)
        self.window.exit_cinema_button.click()
        self.window.play_button.click()
        wait(600)
        self.assertFalse(self.window.library_panel.isVisible())
        self.assertGreater(self.window.player.get_time(), 1500)

    def test_parar_esconde_o_botao_pausar(self):
        self.play_full("longa")
        self.window.stop_button.click()
        self.assertFalse(self.window.pause_button.isVisible())

    def test_enter_toca_de_novo_depois_de_parar(self):
        self.play_full("longa")
        self.window.stop_button.click()
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        self.assertTrue(wait_until(
            lambda: self.state() == vlc.State.Playing
        ))


if __name__ == "__main__":
    unittest.main()
