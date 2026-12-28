import unittest

from tests.support import PlayerTestCase, wait, wait_until


class VolumeTest(PlayerTestCase):
    """Usa a saída de áudio real, com vídeos em silêncio."""

    vlc_options = ()

    def assert_volume(self, expected):
        player = self.window.player
        wait_until(lambda: player.audio_get_volume() == expected, 3)
        wait(300)
        self.assertEqual(player.audio_get_volume(), expected)

    def finish_preview(self):
        self.assertTrue(
            wait_until(self.window.preview_end_timer.isActive),
            "a prévia não começou",
        )
        wait(500)
        self.window.preview_end_timer.start(0)
        self.assertTrue(wait_until(
            lambda: self.window.preview_status.text().endswith(
                "FAIXA SELECIONADA"
            )
        ), "a prévia não terminou")

    def test_musica_completa_tem_som_depois_que_a_previa_termina(self):
        self.select("longa")
        self.finish_preview()
        self.window.play_button.click()
        self.assert_volume(70)

    def test_proxima_previa_tem_som_depois_que_a_previa_termina(self):
        self.select("longa")
        self.finish_preview()
        self.select("outra")
        self.assert_volume(70)

    def test_volume_ajustado_com_o_player_parado_vale_ao_tocar(self):
        self.window.stop_video()
        self.window.volume_slider.setValue(35)
        self.window.play_button.click()
        self.assert_volume(35)


if __name__ == "__main__":
    unittest.main()
