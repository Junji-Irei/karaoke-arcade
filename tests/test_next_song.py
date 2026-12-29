import tempfile
import unittest
from pathlib import Path
from unittest import mock

import vlc
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests import support
from tests.support import PlayerTestCase, wait, wait_until


class NextSongTest(PlayerTestCase):
    """Entre uma música e outra, a próxima pessoa só digita e aperta Enter."""

    def test_app_abre_com_o_cursor_na_busca(self):
        self.assertIs(self.window.focusWidget(), self.window.search)

    def test_fim_da_musica_deixa_a_busca_limpa_e_pronta(self):
        self.window.category_list.setCurrentRow(1)
        self.window.search.setText("curta")
        self.play_full("curta")
        self.assertTrue(wait_until(self.window.library_panel.isVisible))
        self.assertEqual(self.window.search.text(), "")
        self.assertEqual(self.window.category_list.currentRow(), 0)
        self.assertIs(self.window.focusWidget(), self.window.search)

        QTest.keyClicks(self.window.search, "o")
        QTest.keyClick(self.window.search, Qt.Key.Key_Return)
        self.assertTrue(self.window.full_playback)
        self.assertEqual(self.window.now_playing.text(), "longa")

    def test_parar_e_voltar_ao_menu_tambem_prepara_a_busca(self):
        self.window.search.setText("longa")
        self.play_full("longa")
        self.window.stop_button.click()
        self.window.exit_cinema_button.click()
        self.assertEqual(self.window.search.text(), "")

    def test_menu_com_musica_tocando_nao_limpa_a_busca(self):
        self.window.search.setText("longa")
        self.play_full("longa")
        self.window.exit_cinema_button.click()
        self.assertEqual(self.window.search.text(), "longa")

    def test_musica_que_acaba_no_menu_nao_apaga_o_que_se_digita(self):
        self.play_full("curta")
        self.window.exit_cinema_button.click()
        self.window.search.setText("lon")
        self.assertTrue(wait_until(lambda: not self.window.full_playback))
        wait(200)
        self.assertEqual(self.window.search.text(), "lon")

    def test_setas_na_busca_tocam_a_previa_sem_perder_o_cursor(self):
        QTest.keyClick(self.window.search, Qt.Key.Key_Down)
        self.assertEqual(self.window.now_playing.text(), "longa")
        self.assertTrue(self.window.preview_active)
        self.assertIs(self.window.focusWidget(), self.window.search)
        QTest.keyClick(self.window.search, Qt.Key.Key_Up)
        self.assertEqual(self.window.now_playing.text(), "curta")


class TextTest(PlayerTestCase):
    def test_botao_diz_o_que_vai_acontecer(self):
        button = self.window.play_button
        self.assertEqual(button.text().strip(), "CANTAR")
        self.play_full("longa")
        self.window.exit_cinema_button.click()
        self.assertEqual(button.text().strip(), "VOLTAR AO VÍDEO")
        self.window.stop_button.click()
        self.assertEqual(button.text().strip(), "CANTAR")

    def test_situacao_so_diz_tocando_quando_esta_tocando(self):
        status = self.window.preview_status
        self.assertIn("MÚSICA ESCOLHIDA", status.text())
        self.select("longa")
        self.assertTrue(wait_until(
            lambda: "OUVINDO A PRÉVIA" in status.text()
        ))
        self.window.play_button.click()
        self.assertIn("TOCANDO AGORA", status.text())
        self.assertEqual(self.state() == vlc.State.Stopped, False)

    def test_sem_resultado_nao_diz_que_esta_pronto_para_cantar(self):
        message = self.window.video_message
        self.assertIn("PRONTO PARA CANTAR", message.text())
        self.window.search.setText("zzz")
        self.assertNotIn("PRONTO PARA CANTAR", message.text())
        self.assertIn("Confira o nome", message.text())
        self.window.search.setText("longa")
        self.assertIn("PRONTO PARA CANTAR", message.text())

    def test_pasta_vazia_orienta_a_escolher_outra(self):
        with tempfile.TemporaryDirectory() as folder:
            self.window.video_folder = Path(folder)
            self.window.scan_videos()
        self.assertIn("Escolha outra pasta", self.window.video_message.text())

    def test_contagem_respeita_o_singular(self):
        self.assertEqual(self.window.library_count.text(), "3 MÚSICAS")
        self.window.search.setText("longa")
        self.assertEqual(
            self.window.results_label.text(), "1 música encontrada"
        )


class SearchNamesTest(PlayerTestCase):
    """Só os nomes importam aqui: os arquivos ficam vazios."""

    LONG = "Banda Fictícia - Fita Cassete (Ao Vivo) - " + "coral " * 20

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        folder = Path(folder.name)
        for name in ("Última Ficha", "Coracao Neon", self.LONG.strip()):
            (folder / f"{name}.mp4").touch()
        patch = mock.patch.object(support, "VIDEO_FOLDER", folder)
        patch.start()
        self.addCleanup(patch.stop)
        super().setUp()

    def found(self, term):
        self.window.search.setText(term)
        songs = self.window.video_list
        return [songs.item(row).text() for row in range(songs.count())]

    def test_busca_sem_acento_encontra_nome_com_acento(self):
        self.assertEqual(self.found("ultima"), ["Última Ficha"])

    def test_busca_com_acento_encontra_nome_sem_acento(self):
        self.assertEqual(self.found("coração"), ["Coracao Neon"])

    def test_busca_nao_procura_no_rotulo_sem_categoria(self):
        self.assertEqual(self.found("categoria"), [])

    def test_nome_comprido_aparece_inteiro_em_varias_linhas(self):
        wait(100)
        songs = self.window.video_list
        heights = {
            songs.item(row).text(): songs.visualItemRect(
                songs.item(row)
            ).height() for row in range(songs.count())
        }
        self.assertGreater(
            heights[self.LONG.strip()], heights["Coracao Neon"] * 1.8
        )

    def test_nome_comprido_nao_cria_rolagem_horizontal(self):
        wait(100)
        songs = self.window.video_list
        self.assertFalse(songs.horizontalScrollBar().isVisible())
        for row in range(songs.count()):
            self.assertLessEqual(
                songs.visualItemRect(songs.item(row)).right(),
                songs.viewport().width(),
            )


if __name__ == "__main__":
    unittest.main()
