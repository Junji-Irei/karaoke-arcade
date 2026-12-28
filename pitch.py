"""Ajuste de tom pelo filtro scaletempo_pitch do VLC 3.

A API pública da libvlc não expõe esse filtro e ignora a opção
--audio-filter, então ele é ligado direto na saída de áudio com funções da
libvlccore. Uma troca para o VLC 4 pode exigir mudanças neste arquivo.
"""
import ctypes
import struct
from ctypes import POINTER, c_char_p, c_int, c_int64, c_void_p

_VLC_VAR_STRING = 0x40
_VLC_VAR_FLOAT = 0x50
_FILTER = b"scaletempo_pitch"


class _VlcList(ctypes.Structure):
    _fields_ = [
        ("type", c_int),
        ("count", c_int),
        ("values", POINTER(c_void_p)),
    ]


def _load_core():
    # O módulo vlc já carregou esta DLL; aqui só obtemos acesso a ela.
    core = ctypes.CDLL("libvlccore.dll")
    core.vlc_list_children.argtypes = [c_void_p]
    core.vlc_list_children.restype = POINTER(_VlcList)
    core.vlc_list_release.argtypes = [POINTER(_VlcList)]
    core.vlc_list_release.restype = None
    core.var_Type.argtypes = [c_void_p, c_char_p]
    core.var_Type.restype = c_int
    # O valor é uma união de 8 bytes, passada como um inteiro.
    core.var_SetChecked.argtypes = [c_void_p, c_char_p, c_int, c_int64]
    core.var_SetChecked.restype = c_int
    return core


class PitchShifter:
    def __init__(self, player):
        self._player = player
        try:
            self._core = _load_core()
        except (OSError, AttributeError):
            self._core = None

    @property
    def available(self):
        return self._core is not None

    def apply(self, semitones):
        """Aplica o tom à música que está tocando.

        Devolve False enquanto o VLC ainda prepara o áudio; tente de novo.
        """
        if not self.available:
            return False

        # A saída de áudio pode mudar entre as músicas: procure-a sempre.
        # A lista mantém os objetos vivos até ser liberada.
        children = self._core.vlc_list_children(self._player)
        if not children:
            return False
        try:
            for index in range(children.contents.count):
                child = children.contents.values[index]
                if self._is_audio_output(child):
                    return self._apply_to(child, semitones)
            return False
        finally:
            self._core.vlc_list_release(children)

    def _is_audio_output(self, child):
        return bool(
            self._core.var_Type(child, b"audio-filter")
            and self._core.var_Type(child, b"mute")
        )

    def _apply_to(self, output, semitones):
        if not self._core.var_Type(output, b"pitch-shift"):
            # O filtro entra no próximo trecho de áudio e cria a variável.
            name = ctypes.create_string_buffer(_FILTER)
            self._core.var_SetChecked(
                output, b"audio-filter", _VLC_VAR_STRING,
                ctypes.addressof(name),
            )
            return False

        value, = struct.unpack("<q", struct.pack("<f4x", semitones))
        return self._core.var_SetChecked(
            output, b"pitch-shift", _VLC_VAR_FLOAT, value
        ) == 0
