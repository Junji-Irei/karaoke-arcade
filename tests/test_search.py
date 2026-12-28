import unittest

import vlc
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.support import PlayerTestCase, wait, wait_until


class SearchTest(PlayerTestCase):
    """Em ordem alfabética, a biblioteca de teste é: curta, longa, outra."""

    def type_search(self, text):
        QTest.keyClicks(self.window.search, text)
        wait(400)

    def click_song(self, row):
        songs = self.window.video_list
        QTest.mouseClick(
            songs.viewport(), Qt.MouseButton.LeftButton,
            pos=songs.visualItemRect(songs.item(row)).center(),
        )

    def assert_silent(self):
        wait(400)
        self.assertFalse(self.window.preview_active)
        self.assertNotEqual(self.state(), vlc.State.Playing)

    def assert_preview_of(self, name):
        self.assertTrue(wait_until(
            lambda: self.state() == vlc.State.Playing
        ), "a prévia não começou")
        self.assertTrue(self.window.preview_active)
        self.assertEqual(self.window.now_playing.text(), name)

    def leave_song_playing_in_menu(self, name):
        self.play_full(name)
        self.window.exit_cinema_button.click()

    def assert_still_playing(self, name):
        before = self.window.player.get_time()
        self.assertTrue(self.window.full_playback)
        self.assertEqual(self.window.now_playing.text(), name)
        self.assertTrue(wait_until(
            lambda: self.window.player.get_time() > before
        ), "a música parou")

    def test_abrir_o_app_nao_toca_previa(self):
        self.assert_silent()

    def test_digitar_nao_toca_previa(self):
        self.window.stop_video()
        self.type_search("outra")
        self.assert_silent()

    def test_escolher_categoria_nao_toca_previa(self):
        self.window.stop_video()
        self.window.category_list.setCurrentRow(1)
        self.assert_silent()

    def test_enter_na_busca_toca_o_primeiro_resultado(self):
        self.type_search("outra")
        QTest.keyClick(self.window.search, Qt.Key.Key_Return)
        self.assertTrue(self.window.full_playback)
        self.assertEqual(self.window.now_playing.text(), "outra")

    def test_clicar_no_resultado_ja_destacado_toca_a_previa(self):
        self.window.stop_video()
        self.type_search("outra")
        self.click_song(0)
        self.assert_preview_of("outra")

    def test_seta_para_baixo_toca_a_previa(self):
        QTest.keyClick(self.window.video_list, Qt.Key.Key_Down)
        self.assert_preview_of("longa")

    def test_busca_mantem_a_previa_da_musica_que_continua_na_lista(self):
        self.select("longa")
        self.assert_preview_of("longa")
        self.type_search("a")
        self.assert_preview_of("longa")

    def test_busca_nao_interrompe_a_musica_do_menu(self):
        self.leave_song_playing_in_menu("longa")
        self.type_search("outra")
        self.assert_still_playing("longa")

    def test_busca_sem_resultado_nao_interrompe_a_musica_do_menu(self):
        self.leave_song_playing_in_menu("longa")
        self.type_search("xyz")
        self.assert_still_playing("longa")

    def test_foco_na_lista_nao_interrompe_a_musica_do_menu(self):
        self.leave_song_playing_in_menu("longa")
        self.type_search("outra")
        self.window.activateWindow()
        self.window.video_list.setFocus(Qt.FocusReason.TabFocusReason)
        wait(200)
        self.assert_still_playing("longa")

    def test_clicar_na_musica_que_esta_tocando_nao_a_interrompe(self):
        self.leave_song_playing_in_menu("longa")
        self.type_search("outra")
        self.window.search.clear()
        self.click_song(1)
        self.assert_still_playing("longa")


if __name__ == "__main__":
    unittest.main()
