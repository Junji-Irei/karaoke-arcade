import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest

import celebration
from tests.support import PlayerTestCase, app, wait, wait_until


class CelebrationTestCase(PlayerTestCase):
    def finish_song(self):
        self.play_full("curta")
        self.assertTrue(
            wait_until(lambda: self.window.celebration.active),
            "a comemoração não apareceu",
        )

    def assert_menu_ready(self):
        self.assertFalse(self.window.celebration.isVisible())
        self.assertFalse(self.window.cinema_mode)
        self.assertFalse(self.window.full_playback)
        self.assertTrue(self.window.library_panel.isVisible())
        self.assertIs(self.window.focusWidget(), self.window.search)


class CelebrationTest(CelebrationTestCase):
    celebration_seconds = 60

    def test_quem_canta_ate_o_fim_ve_a_comemoracao_em_tela_cheia(self):
        self.finish_song()
        party = self.window.celebration
        self.assertTrue(party.isVisible())
        self.assertIn(party.phrase, celebration.PHRASES)
        self.assertEqual(party.size(), self.window.size())
        self.assertTrue(self.window.cinema_mode)
        wait(300)
        self.assertFalse(self.window.controls_overlay.isVisible())

    def test_enter_pula_sem_comecar_outra_musica(self):
        self.finish_song()
        QTest.keyClick(self.window.celebration, Qt.Key.Key_Return)
        self.assert_menu_ready()

    def test_letra_pula_e_ja_entra_na_busca(self):
        self.finish_song()
        QTest.keyClick(self.window.celebration, "l")
        self.assert_menu_ready()
        self.assertEqual(self.window.search.text(), "l")

    def test_tecla_que_ja_estava_presa_nao_pula(self):
        self.finish_song()
        app.sendEvent(self.window.celebration, QKeyEvent(
            QKeyEvent.Type.KeyPress, Qt.Key.Key_A,
            Qt.KeyboardModifier.NoModifier, "a", True,
        ))
        self.assertTrue(self.window.celebration.active)

    def test_clique_pula(self):
        self.finish_song()
        QTest.mouseClick(self.window.celebration, Qt.MouseButton.LeftButton)
        self.assert_menu_ready()

    def test_parar_nao_comemora(self):
        self.play_full("longa")
        self.window.stop_button.click()
        wait(300)
        self.assertFalse(self.window.celebration.active)

    def test_musica_que_acaba_com_o_menu_aberto_nao_comemora(self):
        self.play_full("curta")
        self.window.exit_cinema_button.click()
        self.assertTrue(wait_until(lambda: not self.window.full_playback))
        wait(200)
        self.assertFalse(self.window.celebration.active)

    def test_video_que_nao_abre_nao_comemora(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            broken = Path(folder) / "quebrado.mp4"
            broken.write_bytes(b"isto nao e um video" * 500)
            self.window.current_video = broken
            self.window.play_button.click()
            self.assertTrue(wait_until(
                lambda: not self.window.full_playback
            ))
            self.assertFalse(self.window.celebration.active)
            self.assertTrue(self.window.library_panel.isVisible())

    def test_fechar_o_app_durante_a_comemoracao(self):
        self.finish_song()
        self.window.close()
        self.assertFalse(self.window.celebration.active)


class TimeoutTest(CelebrationTestCase):
    celebration_seconds = 0.5

    def test_menu_volta_sozinho(self):
        self.finish_song()
        self.assertTrue(wait_until(self.window.library_panel.isVisible))
        self.assert_menu_ready()


class ConfettiTest(unittest.TestCase):
    def setUp(self):
        self.party = celebration.Celebration()
        self.party.resize(1280, 720)
        self.addCleanup(self.party.stop)

    def test_frase_e_confete_variam_sem_repetir_os_anteriores(self):
        phrases, effects = [], []
        for _ in range(200):
            self.party.start()
            phrases.append(self.party.phrase)
            effects.append(self.party.effect)
        for drawn, options in (
            (phrases, celebration.PHRASES), (effects, celebration.EFFECTS)
        ):
            self.assertEqual(set(drawn), set(options))
            self.assertTrue(all(a != b for a, b in zip(drawn, drawn[1:])))

    def test_todo_confete_cai_na_tela_e_quica_no_chao(self):
        for effect in celebration.EFFECTS:
            with self.subTest(effect):
                self.party.start(effect=effect)
                seen, bounced = 0, False
                for _ in range(int(celebration.DURATION * 60)):
                    self.party.advance(1 / 60)
                    pieces = self.party.falling()
                    seen = max(seen, len(pieces))
                    self.assertTrue(all(p.y <= 1 for p in pieces))
                    bounced |= any(p.y > 0.95 and p.vy < 0 for p in pieces)
                self.assertGreater(seen, 100)
                self.assertTrue(bounced)

    def test_frases_cabem_em_qualquer_janela(self):
        for width, height in ((950, 650), (1280, 720), (1920, 1080)):
            self.party.resize(width, height)
            for phrase in celebration.PHRASES:
                with self.subTest(phrase, width=width):
                    path = self.party.phrase_path(phrase)
                    self.assertLess(path.boundingRect().width(), width * 0.9)


if __name__ == "__main__":
    unittest.main()
