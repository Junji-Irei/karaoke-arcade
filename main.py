
import sys
import os
import ctypes
import sysconfig
import tempfile
from pathlib import Path

_QT_DLL_DIRECTORY_HANDLES = []
_QT_PRELOADED_ICU_DLLS = []
if os.name == "nt":
    _windows_system_dir = Path(
        os.environ.get("WINDIR", r"C:\Windows")
    ) / "System32"
    _site_packages = (
        Path(sys._MEIPASS)
        if getattr(sys, "frozen", False)
        else Path(sysconfig.get_path("purelib"))
    )
    for _dll_directory in (
        _windows_system_dir,
        _site_packages / "PySide6",
        _site_packages / "shiboken6",
    ):
        if _dll_directory.is_dir():
            _QT_DLL_DIRECTORY_HANDLES.append(
                os.add_dll_directory(str(_dll_directory))
            )
    for _icu_name in ("icuuc.dll", "icuin.dll"):
        _icu_path = _windows_system_dir / _icu_name
        if _icu_path.is_file():
            _QT_PRELOADED_ICU_DLLS.append(
                ctypes.WinDLL(str(_icu_path))
            )

_VLC_DLL_DIRECTORY = None
if getattr(sys, "frozen", False):
    _vlc_runtime_dir = Path(sys._MEIPASS)
    os.environ["VLC_PLUGIN_PATH"] = str(_vlc_runtime_dir / "plugins")
    if os.name == "nt":
        _VLC_DLL_DIRECTORY = os.add_dll_directory(str(_vlc_runtime_dir))

import vlc
from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QSizePolicy,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QSlider,
    QFileDialog,
    QFrame,
    QMessageBox,
)

from pitch import PitchShifter

VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv",
    ".webm", ".mpeg", ".mpg", ".m4v"
}

MAX_PITCH = 6


def get_video_folder():
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent

    folder = base / "videos"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


class KaraokePlayer(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Karaoke Arcade")
        self.resize(1280, 800)
        self.setMinimumSize(950, 630)

        self.video_folder = get_video_folder()
        self.video_files = []
        self.current_video = None
        self.current_category = "Todas"
        self.preview_active = False
        self.preview_attempts = 0
        self.is_paused = False
        self.full_playback = False
        self.volume_pending = False
        self.pitch = 0
        self.pitch_pending = False
        self.preview_thumbnail = QPixmap()

        self.vlc_instance = vlc.Instance("--avcodec-hw=none")
        self.player = self.vlc_instance.media_player_new()
        self.pitch_shifter = PitchShifter(self.player)

        self.preview_poll_timer = QTimer(self)
        self.preview_poll_timer.setInterval(200)
        self.preview_poll_timer.timeout.connect(
            self.start_preview_at_midpoint
        )

        self.preview_end_timer = QTimer(self)
        self.preview_end_timer.setSingleShot(True)
        self.preview_end_timer.timeout.connect(self.stop_preview)

        self.preview_finish_timer = QTimer(self)
        self.preview_finish_timer.setSingleShot(True)
        self.preview_finish_timer.timeout.connect(self.finish_preview)
        self.preview_capture_path = None

        # Consulta o VLC pela thread do Qt: os eventos dele chegam em outra.
        self.playback_timer = QTimer(self)
        self.playback_timer.setInterval(100)
        self.playback_timer.timeout.connect(self.monitor_playback)

        self.build_interface()
        self.apply_style()
        self.scan_videos()


    
    def toggle_full_video(self):
        self.cinema_mode = not getattr(self, "cinema_mode", False)
    
        if self.cinema_mode:
            if self.current_video is not None:
                self.now_title.setText(self.current_video.stem)

            # Esconde os elementos da interface normal
            self.header_widget.hide()
            self.sidebar.hide()
            self.library_panel.hide()
            self.footer_widget.hide()
    
            self.now_playing.hide()
            self.preview_status.hide()
            self.play_button.hide()
    
            # Ajusta o espaço ocupado pelo painel do player
            self.player_panel.setMinimumSize(0, 0)
            self.player_layout.setContentsMargins(4, 4, 4, 4)
            self.player_layout.setSpacing(0)
    
            # Mostra os controles sobre o vídeo
            self.controls_overlay.show()
            self.exit_cinema_button.show()
            self.move_controls(
                self.controls_overlay_layout, self.controls_overlay_layout
            )
            self.position_controls_overlay()
    
        else:
            self.now_title.setText("NOW PLAYING")

            # Restaura a interface normal
            self.header_widget.show()
            self.sidebar.show()
            self.library_panel.show()
            self.footer_widget.show()
    
            self.now_playing.show()
            self.preview_status.show()
            self.play_button.show()
    
            # Esconde os controles exclusivos do modo cinema
            self.controls_overlay.hide()
            self.exit_cinema_button.hide()
            self.move_controls(
                self.panel_controls_layout, self.panel_pitch_layout
            )
    
            # Restaura o espaçamento original
            self.player_layout.setContentsMargins(16, 16, 16, 16)
            self.player_layout.setSpacing(12)

    def move_controls(self, layout, pitch_layout):
        """Leva os controles para o vídeo (cinema) ou para o painel (menu)."""
        layout.addWidget(self.pause_button)
        layout.addWidget(self.stop_button)
        layout.addWidget(self.volume_control, 1)
        pitch_layout.addWidget(self.pitch_control)
        # Trocar de layout esconde o widget até o próximo ciclo do Qt.
        self.volume_control.show()
        self.pitch_control.setVisible(self.pitch_shifter.available)
        self.update_controls()

    def update_controls(self):
        # Pausar e parar só fazem sentido com uma música completa tocando.
        self.pause_button.setVisible(self.full_playback)
        self.stop_button.setVisible(self.full_playback)

    def build_interface(self):
        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(16)

        # Cabeçalho
        self.header_widget = QWidget()
        header = QHBoxLayout(self.header_widget)

        brand_layout = QVBoxLayout()
        brand_layout.setSpacing(0)

        brand = QLabel("KARAOKE ARCADE")
        brand.setObjectName("brand")

        subtitle = QLabel("YOUR MUSIC. YOUR STAGE.")
        subtitle.setObjectName("muted")

        brand_layout.addWidget(brand)
        brand_layout.addWidget(subtitle)

        header.addLayout(brand_layout)
        header.addStretch()

        self.library_count = QLabel("0 FAIXAS")
        self.library_count.setObjectName("counter")
        header.addWidget(self.library_count)

        root.addWidget(self.header_widget)

        # Área principal
        main = QHBoxLayout()
        main.setSpacing(18)

        # Painel de categorias
        self.sidebar = QFrame()
        self.sidebar.setObjectName("panel")
        self.sidebar.setMinimumWidth(210)
        self.sidebar.setMaximumWidth(260)

        side_layout = QVBoxLayout(self.sidebar)
        side_layout.setContentsMargins(14, 16, 14, 16)
        side_layout.setSpacing(12)

        categories_title = QLabel("CATEGORIAS")
        categories_title.setObjectName("sectionTitle")
        side_layout.addWidget(categories_title)

        self.category_list = QListWidget()
        self.category_list.setObjectName("categoryList")
        self.category_list.currentItemChanged.connect(
            self.on_category_changed
        )
        side_layout.addWidget(self.category_list, 1)

        folder_button = QPushButton("＋  Escolher pasta")
        folder_button.setObjectName("secondaryButton")
        folder_button.clicked.connect(self.choose_folder)
        side_layout.addWidget(folder_button)

        main.addWidget(self.sidebar)

        # Biblioteca musical
        self.library_panel = QFrame()
        self.library_panel.setObjectName("panel")

        library_layout = QVBoxLayout(self.library_panel)
        library_layout.setContentsMargins(16, 16, 16, 16)
        library_layout.setSpacing(12)

        library_heading = QLabel("SELEÇÃO DE MÚSICAS")
        library_heading.setObjectName("sectionTitle")
        library_layout.addWidget(library_heading)

        self.search = QLineEdit()
        self.search.setPlaceholderText(
            "⌕  Pesquisar música ou arquivo..."
        )
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh_video_list)
        library_layout.addWidget(self.search)

        self.video_list = QListWidget()
        self.video_list.setObjectName("videoList")
        # Seleção, e não item atual: receber o foco muda o item atual sozinho.
        self.video_list.itemSelectionChanged.connect(
            self.on_video_selected
        )
        self.video_list.itemClicked.connect(self.choose_video)
        self.video_list.itemDoubleClicked.connect(
            self.play_selected_full
        )
        library_layout.addWidget(self.video_list, 1)

        self.results_label = QLabel("Selecione uma música para ouvir a prévia")
        self.results_label.setObjectName("muted")
        library_layout.addWidget(self.results_label)

        main.addWidget(self.library_panel, 1)

        # Painel de reprodução
        self.player_panel = QFrame()
        self.player_panel.setObjectName("panel")

        player_layout = QVBoxLayout(self.player_panel)
        player_layout.setContentsMargins(16, 16, 16, 16)
        player_layout.setSpacing(12)
        self.player_layout = player_layout

        self.now_title = QLabel("NOW PLAYING")
        self.now_title.setObjectName("sectionTitle")
        player_layout.addWidget(self.now_title)

        self.now_playing = QLabel("Escolha uma música")
        self.now_playing.setObjectName("songTitle")
        self.now_playing.setWordWrap(True)
        player_layout.addWidget(self.now_playing)

        self.video_frame = QFrame()
        self.video_frame.setObjectName("videoFrame")
        self.video_frame.setMinimumSize(280, 180)
        self.video_frame.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Ignored
        )

        video_layout = QVBoxLayout(self.video_frame)
        video_layout.setContentsMargins(0, 0, 0, 0)
        video_layout.setSpacing(0)

        # Renderiza o VLC em uma superfície separada do contêiner dos controles.
        self.video_surface = QWidget(self.video_frame)
        self.video_surface.setAttribute(
            Qt.WidgetAttribute.WA_NativeWindow, True
        )
        video_layout.addWidget(self.video_surface)

        self.video_message = QLabel(self.video_frame)
        self.video_message.setText(
            "♪\n\nPRÉVIA DA MÚSICA\n\n"
            "Selecione uma faixa na biblioteca"
        )
        self.video_message.setObjectName("videoMessage")
        self.video_message.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.video_message.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        self.video_message.setGeometry(self.video_frame.rect())

        player_layout.addWidget(self.video_frame, 1)
        self.video_frame.installEventFilter(self)
        # Camada de controles sobre o vídeo
        self.controls_overlay = QFrame(self.video_frame)
        self.controls_overlay.setObjectName("controlsOverlay")
        self.controls_overlay.setAttribute(
            Qt.WidgetAttribute.WA_NativeWindow, True
        )
        self.controls_overlay.setStyleSheet("""
            QFrame#controlsOverlay {
                background-color: rgba(18, 18, 24, 220);
                border: 1px solid rgba(255, 255, 255, 35);
                border-radius: 12px;
            }
        """)

        self.controls_overlay_layout = QHBoxLayout(self.controls_overlay)
        self.controls_overlay_layout.setContentsMargins(12, 8, 12, 8)
        self.controls_overlay_layout.setSpacing(10)
        
        self.preview_status = QLabel("●  AGUARDANDO SELEÇÃO")
        self.preview_status.setObjectName("previewStatus")
        player_layout.addWidget(self.preview_status)

        self.play_button = QPushButton("▶  REPRODUZIR COMPLETA")
        self.play_button.setObjectName("playButton")
        self.play_button.clicked.connect(self.play_selected_full)
        player_layout.addWidget(self.play_button)
        self.exit_cinema_button = QPushButton("↩  MENU")
        self.exit_cinema_button.setObjectName("secondaryButton")
        self.exit_cinema_button.clicked.connect(self.toggle_full_video)
        self.controls_overlay_layout.addWidget(self.exit_cinema_button)
        self.pause_button = QPushButton("⏸  PAUSAR")
        self.pause_button.setObjectName("secondaryButton")
        self.pause_button.clicked.connect(self.toggle_pause)
        self.exit_cinema_button.hide()

        self.stop_button = QPushButton("■  PARAR")
        self.stop_button.setObjectName("secondaryButton")
        self.stop_button.clicked.connect(self.stop_video)

        self.volume_control = QWidget()
        volume_row = QHBoxLayout(self.volume_control)
        volume_row.setContentsMargins(0, 0, 0, 0)

        volume_label = QLabel("VOLUME")
        volume_label.setObjectName("muted")
        volume_row.addWidget(volume_label)

        self.volume_slider = QSlider(
            Qt.Orientation.Horizontal
        )
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(70)
        self.volume_slider.setMinimumWidth(60)
        self.volume_slider.valueChanged.connect(
            self.change_volume
        )
        volume_row.addWidget(self.volume_slider, 1)
        self.controls_overlay.hide()
        self.volume_value = QLabel("70%")
        self.volume_value.setObjectName("muted")
        volume_row.addWidget(self.volume_value)

        self.build_pitch_control()

        self.panel_controls_layout = QHBoxLayout()
        self.panel_controls_layout.setSpacing(10)
        player_layout.addLayout(self.panel_controls_layout)
        self.panel_pitch_layout = QHBoxLayout()
        player_layout.addLayout(self.panel_pitch_layout)
        self.move_controls(
            self.panel_controls_layout, self.panel_pitch_layout
        )

        main.addWidget(self.player_panel, 1)

        root.addLayout(main, 1)

        self.footer_widget = QLabel(
            "↑ ↓ NAVEGAR     ENTER REPRODUZIR     "
            "DUPLO CLIQUE PARA TOCAR A FAIXA COMPLETA"
        )
        self.footer_widget.setObjectName("footer")
        self.footer_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.footer_widget)

    def build_pitch_control(self):
        self.pitch_control = QWidget()
        row = QHBoxLayout(self.pitch_control)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        label = QLabel("TOM")
        label.setObjectName("muted")

        self.pitch_down_button = QPushButton("−")
        self.pitch_down_button.setToolTip("Descer meio tom")
        self.pitch_down_button.clicked.connect(self.lower_pitch)
        self.pitch_value = QLabel()
        self.pitch_value.setObjectName("pitchValue")
        self.pitch_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pitch_value.setMinimumWidth(26)
        self.pitch_up_button = QPushButton("+")
        self.pitch_up_button.setToolTip("Subir meio tom")
        self.pitch_up_button.clicked.connect(self.raise_pitch)
        self.pitch_reset_button = QPushButton("ORIGINAL")
        self.pitch_reset_button.setToolTip("Voltar ao tom original")
        self.pitch_reset_button.clicked.connect(self.reset_pitch)

        for widget in (
            label, self.pitch_down_button, self.pitch_value,
            self.pitch_up_button, self.pitch_reset_button,
        ):
            if isinstance(widget, QPushButton):
                widget.setObjectName("pitchButton")
            row.addWidget(widget)
        row.addStretch()

        self.set_pitch(0)

    def apply_style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #101119;
                color: #F4F4FA;
                font-family: Segoe UI;
                font-size: 13px;
            }

            QFrame#panel {
                background-color: #191B27;
                border: 1px solid #2C3042;
                border-radius: 12px;
            }

            QLabel#brand {
                color: #FFFFFF;
                font-size: 29px;
                font-weight: 900;
                letter-spacing: 2px;
            }

            QLabel#muted {
                color: #9298B1;
                font-size: 11px;
            }

            QLabel#counter {
                color: #43E8FF;
                font-weight: bold;
                padding: 10px;
                border: 1px solid #304A60;
                border-radius: 7px;
            }

            QLabel#sectionTitle {
                color: #A5AAC2;
                font-size: 11px;
                font-weight: bold;
                letter-spacing: 1px;
            }

            QLabel#songTitle {
                color: #FFFFFF;
                font-size: 20px;
                font-weight: bold;
            }

            QLineEdit {
                background-color: #10121B;
                border: 1px solid #34384D;
                border-radius: 7px;
                padding: 12px;
                color: #FFFFFF;
                selection-background-color: #7C3AED;
            }

            QLineEdit:focus {
                border: 1px solid #B34DFF;
            }

            QListWidget {
                background-color: transparent;
                border: none;
                outline: none;
            }

            QListWidget::item {
                background-color: #202331;
                border: 1px solid transparent;
                border-radius: 7px;
                padding: 12px 10px;
                margin: 3px 0;
            }

            QListWidget::item:hover {
                background-color: #2B2E41;
                border: 1px solid #41465E;
            }

            QListWidget#videoList::item:selected {
                background-color: #34244C;
                border: 1px solid #BD55FF;
                color: #FFFFFF;
            }

            QListWidget#categoryList::item {
                background-color: transparent;
                padding: 10px;
            }

            QListWidget#categoryList::item:selected {
                background-color: #302044;
                border: 1px solid #8F49C9;
                color: #E7C6FF;
            }

            QFrame#videoFrame {
                background-color: #08090E;
                border: 1px solid #36394A;
                border-radius: 8px;
            }

            QLabel#videoMessage {
                color: #A3A8C0;
                font-size: 15px;
                background-color: #08090E;
            }

            QLabel#previewStatus {
                color: #43E8FF;
                font-size: 11px;
                font-weight: bold;
            }

            QLabel#footer {
                color: #777D96;
                font-size: 10px;
                padding: 5px;
            }

            QPushButton {
                border: none;
                border-radius: 7px;
                padding: 12px;
                font-weight: bold;
            }

            QPushButton#playButton {
                background-color: #A83CFA;
                color: #FFFFFF;
                padding: 15px;
            }

            QPushButton#playButton:hover {
                background-color: #BD61FF;
            }

            QPushButton#secondaryButton {
                background-color: #282C3D;
                color: #D5D8E8;
            }

            QPushButton#secondaryButton:hover {
                background-color: #383D54;
            }

            QLabel#pitchValue {
                color: #43E8FF;
                font-weight: bold;
            }

            QPushButton#pitchButton {
                background-color: #282C3D;
                color: #D5D8E8;
                padding: 5px 11px;
            }

            QPushButton#pitchButton:hover {
                background-color: #383D54;
            }

            QPushButton#pitchButton:disabled {
                background-color: #1F2230;
                color: #5C617A;
            }

            QSlider::groove:horizontal {
                background: #36394B;
                height: 5px;
                border-radius: 2px;
            }

            QSlider::handle:horizontal {
                background: #43E8FF;
                width: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }
        """)

    def category_for(self, path):
        relative_parent = path.parent.relative_to(
            self.video_folder
        )

        if str(relative_parent) == ".":
            return "Sem categoria"

        return str(relative_parent).replace("\\", " / ")

    def scan_videos(self):
        self.video_files = sorted(
            [
                path
                for path in self.video_folder.rglob("*")
                if path.is_file()
                and path.suffix.lower() in VIDEO_EXTENSIONS
            ],
            key=lambda path: path.name.casefold(),
        )

        self.category_list.blockSignals(True)
        self.category_list.clear()

        all_item = QListWidgetItem("♫   Todas as músicas")
        all_item.setData(
            Qt.ItemDataRole.UserRole, "Todas"
        )
        self.category_list.addItem(all_item)

        categories = sorted(
            {self.category_for(path) for path in self.video_files},
            key=str.casefold,
        )

        for category in categories:
            item = QListWidgetItem("▸   " + category)
            item.setData(
                Qt.ItemDataRole.UserRole, category
            )
            self.category_list.addItem(item)

        self.category_list.setCurrentRow(0)
        self.category_list.blockSignals(False)

        self.current_category = "Todas"
        self.refresh_video_list()

    def refresh_video_list(self, *_):
        term = self.search.text().casefold().strip()

        self.video_list.blockSignals(True)
        self.video_list.clear()

        matches = []

        for path in self.video_files:
            category = self.category_for(path)

            if (
                self.current_category != "Todas"
                and category != self.current_category
            ):
                continue

            searchable = (
                path.stem + " " + category
            ).casefold()

            if term and term not in searchable:
                continue

            matches.append(path)

        for path in matches:
            category = self.category_for(path)
            item = QListWidgetItem(
                "♫   " + path.stem
            )
            item.setToolTip(
                f"{path.name}\nCategoria: {category}"
            )
            item.setData(
                Qt.ItemDataRole.UserRole, str(path)
            )
            self.video_list.addItem(item)

        # Destaca sem tocar: a prévia só começa quando a pessoa escolhe.
        if self.current_video in matches:
            self.video_list.setCurrentRow(
                matches.index(self.current_video)
            )
        elif not self.full_playback:
            self.video_list.setCurrentRow(0 if matches else -1)
            self.show_selected(matches[0] if matches else None)

        self.video_list.blockSignals(False)

        self.library_count.setText(
            f"{len(self.video_files)} FAIXAS"
        )
        self.results_label.setText(
            f"{len(matches)} músicas encontradas"
        )

    def show_selected(self, path):
        """Mostra a música no painel, sem tocar nada."""
        self.set_pitch(0)
        self.current_video = path
        self.stop_video()
        if path is None:
            self.now_playing.setText("Nenhuma música encontrada")
            self.preview_status.setText("●  SEM RESULTADOS")
        else:
            self.now_playing.setText(path.stem)

    def on_category_changed(self, current, previous):
        if current is None:
            return

        self.current_category = current.data(
            Qt.ItemDataRole.UserRole
        )
        self.refresh_video_list()

    def on_video_selected(self):
        for item in self.video_list.selectedItems():
            self.choose_video(item)

    def choose_video(self, item):
        path = Path(
            item.data(Qt.ItemDataRole.UserRole)
        )

        # Um clique também muda a seleção; não recomeça o que já toca.
        if path == self.current_video and (
            self.preview_active or self.full_playback
        ):
            return

        self.start_preview(path)

    def cancel_preview_timers(self):
        self.preview_poll_timer.stop()
        self.preview_end_timer.stop()
        self.preview_finish_timer.stop()
        self.playback_timer.stop()
        self.volume_pending = False
        self.pitch_pending = False
        if self.preview_capture_path is not None:
            try:
                self.preview_capture_path.unlink(missing_ok=True)
            except OSError:
                pass
            self.preview_capture_path = None

    def apply_sound(self):
        # O VLC ignora volume e tom enquanto não abre a saída de áudio;
        # monitor_playback insiste até eles serem aceitos.
        self.volume_pending = True
        self.pitch_pending = True
        self.playback_timer.start()
        self.player.audio_set_volume(self.volume_slider.value())

    def set_pitch(self, semitones):
        self.pitch = max(-MAX_PITCH, min(MAX_PITCH, semitones))
        self.pitch_value.setText(f"{self.pitch:+d}" if self.pitch else "0")
        self.pitch_down_button.setEnabled(self.pitch > -MAX_PITCH)
        self.pitch_up_button.setEnabled(self.pitch < MAX_PITCH)
        self.pitch_reset_button.setEnabled(self.pitch != 0)
        self.pitch_pending = True

    # Métodos, e não lambdas: um lambda com self prende a janela na memória,
    # e destruí-la depois do Qt derrubava os testes ao encerrar.
    def lower_pitch(self):
        self.set_pitch(self.pitch - 1)

    def raise_pitch(self):
        self.set_pitch(self.pitch + 1)

    def reset_pitch(self):
        self.set_pitch(0)

    def monitor_playback(self):
        if self.pitch_pending and self.pitch_shifter.apply(self.pitch):
            self.pitch_pending = False

        if self.volume_pending:
            volume = self.player.audio_get_volume()
            if volume == self.volume_slider.value():
                self.volume_pending = False
            elif volume >= 0:
                self.player.audio_set_volume(self.volume_slider.value())

        if self.full_playback and self.player.get_state() in (
            vlc.State.Ended, vlc.State.Error
        ):
            self.stop_video()
            if getattr(self, "cinema_mode", False):
                self.toggle_full_video()

    def start_preview(self, path):
        self.cancel_preview_timers()
        self.preview_active = False
        self.full_playback = False
        self.update_controls()
        self.player.stop()

        # Cada música começa no tom original, para o próximo cantor.
        if path != self.current_video:
            self.set_pitch(0)
        self.current_video = path
        self.now_playing.setText(path.stem)
        self.preview_status.setText("●  PREPARANDO PRÉVIA...")
        self.video_message.hide()

        media = self.vlc_instance.media_new(
            str(path.resolve())
        )
        self.player.set_media(media)
        print("Janela:", self.size())
        print("Painel:", self.video_frame.parentWidget().size())
        print("Área do vídeo:", self.video_frame.size())
        print("Tamanho mínimo do vídeo:", self.video_frame.minimumSize())
        self.player.set_hwnd(
            int(self.video_surface.winId())
        )

        # Mantém o áudio em silêncio até posicionar o vídeo.
        self.player.audio_set_volume(0)
        self.preview_attempts = 0
        self.preview_active = True
        self.player.play()
        self.preview_poll_timer.start()

    def start_preview_at_midpoint(self):
        if not self.preview_active:
            self.preview_poll_timer.stop()
            return

        self.preview_attempts += 1
        duration = self.player.get_length()

        if duration > 0:
            self.preview_poll_timer.stop()

            # Trecho de até 25 segundos centrado no meio.
            preview_start = max(0, duration // 2 - 12_500)
            self.player.set_time(preview_start)
            self.apply_sound()

            self.preview_status.setText(
                "●  PRÉVIA AUTOMÁTICA — 25 SEGUNDOS"
            )
            self.preview_end_timer.start(25_000)
            return

        # Alguns vídeos demoram para informar a duração.
        if self.preview_attempts >= 25:
            self.preview_poll_timer.stop()
            self.apply_sound()
            self.preview_status.setText(
                "●  PRÉVIA — DURAÇÃO INDISPONÍVEL"
            )
            self.preview_end_timer.start(25_000)

    def stop_preview(self):
        self.cancel_preview_timers()
        self.preview_active = False
        self.preview_capture_path = (
            Path(tempfile.gettempdir())
            / f"karaoke_preview_{id(self)}.png"
        )

        try:
            self.preview_capture_path.unlink(missing_ok=True)
            result = self.player.video_take_snapshot(
                0, str(self.preview_capture_path), 0, 0
            )
            if result != 0:
                self.preview_capture_path = None
        except (AttributeError, OSError, RuntimeError):
            self.preview_capture_path = None

        # A captura do VLC é assíncrona; silencia e aguarda antes de parar.
        self.player.audio_set_volume(0)
        self.preview_finish_timer.start(300)

    def finish_preview(self):
        snapshot_path = self.preview_capture_path
        self.preview_capture_path = None
        self.preview_thumbnail = self.load_video_thumbnail()
        if snapshot_path is not None and snapshot_path.exists():
            if self.preview_thumbnail.isNull():
                self.preview_thumbnail = QPixmap(str(snapshot_path))
            try:
                snapshot_path.unlink(missing_ok=True)
            except OSError:
                pass

        self.player.stop()
        self.player.audio_set_volume(self.volume_slider.value())
        self.video_message.show()
        if self.preview_thumbnail.isNull():
            self.video_message.setPixmap(QPixmap())
            self.video_message.setText(
                "♫\n\nPRÉVIA FINALIZADA\n\n"
                "Selecione novamente ou reproduza a faixa completa"
            )
        else:
            self.video_message.setText("")
            self.update_preview_thumbnail()
        self.preview_status.setText(
            "●  FAIXA SELECIONADA"
        )

    def load_video_thumbnail(self):
        if self.current_video is not None:
            for extension in (".jpg", ".jpeg", ".png", ".webp"):
                image_path = self.current_video.with_suffix(extension)
                if image_path.is_file():
                    thumbnail = QPixmap(str(image_path))
                    if not thumbnail.isNull():
                        return thumbnail

        return QPixmap()

    def update_preview_thumbnail(self):
        if self.preview_thumbnail.isNull():
            return

        self.video_message.setPixmap(
            self.preview_thumbnail.scaled(
                self.video_message.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def play_selected_full(self, item=None):
        if item is not None and isinstance(item, QListWidgetItem):
            self.video_list.setCurrentItem(item)

        # A música já está tocando: volta ao vídeo sem recomeçar.
        if self.full_playback:
            if not getattr(self, "cinema_mode", False):
                self.toggle_full_video()
            return

        if self.current_video is None:
            item = self.video_list.currentItem()
            if item is None:
                return

            self.current_video = Path(
                item.data(Qt.ItemDataRole.UserRole)
            )

        self.cancel_preview_timers()
        self.preview_active = False
        self.player.stop()

        media = self.vlc_instance.media_new(
            str(self.current_video.resolve())
        )
        self.player.set_media(media)
        self.player.set_hwnd(
            int(self.video_surface.winId())
        )
        self.video_frame.updateGeometry()
        self.video_frame.repaint()
        self.full_playback = True
        self.update_controls()

        self.video_message.hide()
        self.now_playing.setText(
            self.current_video.stem
        )
        self.preview_status.setText(
            "●  REPRODUÇÃO COMPLETA"
        )
        if not getattr(self, "cinema_mode", False):
            self.toggle_full_video()
        self.player.play()
        self.apply_sound()
        self.is_paused = False
        self.pause_button.setText("⏸  PAUSAR")
        # O VLC cria a janela de vídeo de forma assíncrona; eleve o overlay
        # depois para mantê-lo acima dessa janela nativa.
        QTimer.singleShot(300, self.position_controls_overlay)

        
    
    def toggle_pause(self):
        state = self.player.get_state()

        if state == vlc.State.Playing:
            self.player.pause()
            self.is_paused = True
            self.pause_button.setText("▶  CONTINUAR")
        elif state == vlc.State.Paused:
            self.player.play()
            self.is_paused = False
            self.pause_button.setText("⏸  PAUSAR")

    def eventFilter(self, watched, event):
        if (
            watched is self.video_frame
            and event.type() == QEvent.Type.Resize
            and hasattr(self, "controls_overlay")
        ):
            self.position_controls_overlay()

        return super().eventFilter(watched, event)

    def position_controls_overlay(self):
        if not hasattr(self, "controls_overlay"):
            return

        self.video_message.setGeometry(self.video_frame.rect())
        if self.video_message.isVisible():
            self.update_preview_thumbnail()
        margin = 12
        self.controls_overlay.adjustSize()
        x = max(
            margin,
            self.video_frame.width()
            - self.controls_overlay.width()
            - margin,
        )
        y = max(
            margin,
            self.video_frame.height()
            - self.controls_overlay.height()
            - margin,
        )
        self.controls_overlay.move(x, y)
        self.controls_overlay.raise_()



    def stop_video(self):
        self.cancel_preview_timers()
        self.preview_active = False
        self.full_playback = False
        self.update_controls()
        self.player.stop()
        self.is_paused = False
        self.pause_button.setText("⏸  PAUSAR")
        self.preview_thumbnail = QPixmap()
        self.player.audio_set_volume(
            self.volume_slider.value()
        )

        self.video_message.show()
        self.video_message.setPixmap(QPixmap())
        self.video_message.setText(
            "♫\n\nKARAOKE ARCADE\n\n"
            "Selecione uma música para ouvir a prévia"
        )

        self.position_controls_overlay()

        if self.current_video is not None:
            self.preview_status.setText(
                "●  FAIXA SELECIONADA"
            )
        else:
            self.preview_status.setText(
                "●  AGUARDANDO SELEÇÃO"
            )

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "Selecionar biblioteca de músicas",
            str(self.video_folder),
        )

        if folder:
            self.stop_video()
            self.video_folder = Path(folder)
            self.scan_videos()

    def change_volume(self, value):
        self.volume_value.setText(f"{value}%")
        self.player.audio_set_volume(value)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Return or (
            event.key() == Qt.Key.Key_Enter
        ):
            self.play_selected_full()
            return

        super().keyPressEvent(event)

    def closeEvent(self, event):
        self.cancel_preview_timers()
        self.player.stop()
        self.player.release()
        self.vlc_instance.release()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = KaraokePlayer()
    window.show()

    try:
        sys.exit(app.exec())
    except KeyboardInterrupt:
        window.close()
