import array
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import vlc

from tests import support
from tests.support import PlayerTestCase, wait, wait_until, write_avi


class PitchControlsTest(PlayerTestCase):
    def click(self, button, times=1):
        for _ in range(times):
            button.click()

    def test_comeca_no_tom_original(self):
        self.assertTrue(self.window.pitch_control.isVisible())
        self.assertEqual(self.window.pitch_value.text(), "0")

    def test_botoes_sobem_descem_e_voltam_ao_original(self):
        self.click(self.window.pitch_up_button, 3)
        self.assertEqual(self.window.pitch_value.text(), "+3")
        self.click(self.window.pitch_down_button, 5)
        self.assertEqual(self.window.pitch_value.text(), "-2")
        self.click(self.window.pitch_reset_button)
        self.assertEqual(self.window.pitch_value.text(), "0")

    def test_tom_para_em_seis_semitons(self):
        self.click(self.window.pitch_up_button, 9)
        self.assertEqual(self.window.pitch_value.text(), "+6")
        self.click(self.window.pitch_down_button, 20)
        self.assertEqual(self.window.pitch_value.text(), "-6")

    def test_tom_da_previa_continua_na_musica_completa(self):
        self.select("longa")
        self.click(self.window.pitch_up_button, 2)
        self.window.play_button.click()
        self.assertEqual(self.window.pitch_value.text(), "+2")
        self.assertTrue(self.window.pitch_control.isVisible())

    def test_trocar_de_musica_volta_ao_tom_original(self):
        self.select("longa")
        self.click(self.window.pitch_up_button, 2)
        self.select("outra")
        self.assertEqual(self.window.pitch_value.text(), "0")

    def test_busca_que_troca_a_musica_volta_ao_tom_original(self):
        self.click(self.window.pitch_up_button, 2)
        self.window.search.setText("outra")
        self.assertEqual(self.window.pitch_value.text(), "0")


class PitchSoundTest(PlayerTestCase):
    """Grava a saída do VLC em arquivo e mede a nota que sairia no som."""

    TONE = 440

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        folder = Path(folder.name)
        for name in ("a", "b"):
            write_avi(folder / f"{name}.avi", 30, rate=44100, tone=self.TONE)
        self.recording = folder / "saida.wav"
        self.vlc_options = (
            "--aout=afile", f"--audiofile-file={self.recording}"
        )
        patch = mock.patch.object(support, "VIDEO_FOLDER", folder)
        patch.start()
        self.addCleanup(patch.stop)
        super().setUp()

    def assert_semitones(self, expected):
        """Confere a nota do último segundo gravado."""
        wait(2200)
        data = self.recording.read_bytes()[44:]
        samples = array.array("h", data[:len(data) // 2 * 2])[-44100:]
        self.assertGreater(max(samples), 500, "gravação sem som")
        crossings = sum(
            before < 0 <= after
            for before, after in zip(samples, samples[1:])
        )
        frequency = crossings * 44100 / len(samples)
        self.assertAlmostEqual(
            frequency / (self.TONE * 2 ** (expected / 12)), 1, delta=0.015
        )

    def test_tom_muda_com_a_musica_tocando(self):
        self.play_full("a")
        self.assert_semitones(0)
        self.window.pitch_up_button.click()
        self.window.pitch_up_button.click()
        self.assert_semitones(2)
        for _ in range(5):
            self.window.pitch_down_button.click()
        self.assert_semitones(-3)

    def test_tom_escolhido_antes_vale_ao_tocar_e_na_musica_seguinte(self):
        for name, clicks in (("a", 4), ("b", 1)):
            self.select(name)
            for _ in range(clicks):
                self.window.pitch_up_button.click()
            self.play_full(name)
            self.assert_semitones(clicks)
            self.window.stop_button.click()
            self.window.exit_cinema_button.click()

    def test_tom_vale_na_previa(self):
        self.select("b")
        self.window.pitch_up_button.click()
        self.assertTrue(wait_until(self.window.preview_end_timer.isActive))
        self.assertEqual(self.state(), vlc.State.Playing)
        self.assert_semitones(1)


if __name__ == "__main__":
    unittest.main()
