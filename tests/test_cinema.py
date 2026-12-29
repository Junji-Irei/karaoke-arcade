import unittest
from types import SimpleNamespace
from unittest import mock

import vlc
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

import main
from tests.support import PlayerTestCase, wait, wait_until


class CinemaTestCase(PlayerTestCase):
    def setUp(self):
        # Um mouse de mentira, para não mexer no de verdade.
        self.pointer = QPoint(200, 200)
        for patch in (
            mock.patch.object(
                main, "QCursor", SimpleNamespace(pos=lambda: self.pointer)
            ),
            mock.patch.object(main, "CONTROLS_TIMEOUT", 0.4),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        super().setUp()


class FullScreenTest(CinemaTestCase):
    def test_musica_ocupa_a_tela_inteira(self):
        self.play_full("longa")
        self.assertTrue(self.window.isFullScreen())
        self.assertEqual(self.window.video_frame.size(), self.window.size())

    def test_menu_sai_da_tela_cheia(self):
        size = self.window.size()
        self.play_full("longa")
        self.window.exit_cinema_button.click()
        self.assertFalse(self.window.isFullScreen())
        wait(200)
        self.assertEqual(self.window.size(), size)

    def test_esc_volta_ao_menu_sem_parar_a_musica(self):
        self.play_full("longa")
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.assertTrue(self.window.library_panel.isVisible())
        self.assertFalse(self.window.isFullScreen())
        self.assertEqual(self.state(), vlc.State.Playing)

    def test_esc_no_menu_nao_faz_nada(self):
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.assertTrue(self.window.library_panel.isVisible())
        self.assertFalse(self.window.isFullScreen())

    def test_janela_maximizada_continua_maximizada(self):
        self.window.setWindowState(Qt.WindowState.WindowMaximized)
        self.play_full("longa")
        self.window.exit_cinema_button.click()
        self.assertTrue(self.window.isMaximized())


class HiddenControlsTest(CinemaTestCase):
    def controls_visible(self):
        return self.window.controls_overlay.isVisible()

    def play_until_controls_hide(self):
        self.play_full("longa")
        self.assertTrue(
            wait_until(lambda: not self.controls_visible(), 3),
            "os controles não sumiram",
        )

    def test_controles_aparecem_no_inicio(self):
        self.play_full("longa")
        self.pointer = QPoint(210, 210)
        wait(150)
        self.assertTrue(self.controls_visible())

    def test_controles_somem_com_o_mouse_parado(self):
        self.play_until_controls_hide()
        self.assertEqual(
            self.window.cursor().shape(), Qt.CursorShape.BlankCursor
        )

    def test_controles_voltam_quando_o_mouse_se_mexe(self):
        self.play_until_controls_hide()
        self.pointer = QPoint(260, 200)
        self.assertTrue(wait_until(self.controls_visible, 1))
        self.assertNotEqual(
            self.window.cursor().shape(), Qt.CursorShape.BlankCursor
        )

    def test_mouse_em_outro_monitor_nao_mostra_os_controles(self):
        self.play_until_controls_hide()
        self.pointer = QPoint(-5000, 200)
        wait(400)
        self.assertFalse(self.controls_visible())

    def test_controles_ficam_com_o_mouse_em_cima_deles(self):
        self.play_full("longa")
        controls = self.window.controls_overlay
        self.pointer = controls.mapToGlobal(controls.rect().center())
        wait(1000)
        self.assertTrue(self.controls_visible())

    def test_controles_ficam_com_a_musica_parada(self):
        self.play_until_controls_hide()
        self.window.stop_video()
        wait(1000)
        self.assertTrue(self.controls_visible())

    def test_controles_voltam_ao_painel_no_menu(self):
        self.play_until_controls_hide()
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        wait(200)
        self.assertTrue(self.window.pause_button.isVisible())
        self.assertNotEqual(
            self.window.cursor().shape(), Qt.CursorShape.BlankCursor
        )


class ProgressTest(CinemaTestCase):
    def test_barra_acompanha_a_musica(self):
        self.play_full("curta")
        bar = self.window.progress_bar
        self.assertTrue(bar.isVisible())
        self.assertLessEqual(bar.height(), 5)
        self.assertTrue(wait_until(lambda: bar.fraction > 0.4, 3))
        player = self.window.player
        self.assertAlmostEqual(
            bar.fraction, player.get_time() / player.get_length(), delta=0.2
        )

    def test_barra_fica_na_base_da_tela(self):
        self.play_full("longa")
        bar = self.window.progress_bar
        bottom = bar.mapTo(self.window, QPoint(0, bar.height())).y()
        self.assertEqual(bottom, self.window.height())
        self.assertEqual(bar.width(), self.window.width())

    def test_barra_continua_no_menu_e_zera_ao_parar(self):
        self.play_full("curta")
        self.window.exit_cinema_button.click()
        bar = self.window.progress_bar
        self.assertTrue(wait_until(lambda: bar.fraction > 0.1, 3))
        self.window.stop_button.click()
        self.assertEqual(bar.fraction, 0)


if __name__ == "__main__":
    unittest.main()
