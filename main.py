
import sys
import os
import ctypes
import sysconfig
import tempfile
import threading
import time
import unicodedata
from ctypes import wintypes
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
from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QCursor, QPixmap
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

import theme
from celebration import Celebration
from pitch import PitchShifter

VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv",
    ".webm", ".mpeg", ".mpg", ".m4v"
}

MAX_PITCH = 6

# Segundos com o mouse parado até os controles sumirem na tela cheia.
CONTROLS_TIMEOUT = 2.5

NO_CATEGORY = "Sem categoria"

MENU_MARGINS = (22, 14, 22, 12)

# PeekMessage: só entrega mensagens enviadas por outras janelas, sem retirar
# nada da fila (PM_NOREMOVE | PM_QS_SENDMESSAGE).
SENT_MESSAGES_ONLY = 0x0040 << 16


def searchable(text):
    """Texto para comparação: sem acentos nem diferença de maiúsculas."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(
        letter for letter in decomposed if not unicodedata.combining(letter)
    ).casefold()


def count_songs(count):
    return f"{count} música" if count == 1 else f"{count} músicas"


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
        self.setWindowIcon(theme.app_icon())
        self.resize(1280, 800)
        self.setMinimumSize(950, 650)

        self.video_folder = get_video_folder()
        self.video_files = []
        self.current_video = None
        self.current_category = "Todas"
        self.preview_active = False
        self.preview_attempts = 0
        self.is_paused = False
        self.cinema_mode = False
        self.full_playback = False
        self.volume_pending = False
        self.pitch = 0
        self.pitch_pending = False
        self.song_started = False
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

        # O VLC fica com os eventos do mouse sobre o vídeo; por isso a posição
        # é consultada, em vez de esperar um mouseMoveEvent.
        self.pointer_position = QCursor.pos()
        self.pointer_moved_at = 0.0
        self.pointer_timer = QTimer(self)
        self.pointer_timer.setInterval(100)
        self.pointer_timer.timeout.connect(self.watch_pointer)

        self.build_interface()
        self.apply_style()
        self.scan_videos()
        self.search.setFocus()

    def toggle_full_video(self):
        self.cinema_mode = not self.cinema_mode
    
        if self.cinema_mode:
            # Esconde os elementos da interface normal
            self.header_widget.hide()
            self.divider.hide()
            self.sidebar.hide()
            self.library_panel.hide()
            self.footer_widget.hide()
    
            self.now_playing.hide()
            self.preview_status.hide()
            self.play_button.hide()
    
            # Ajusta o espaço ocupado pelo painel do player
            self.player_panel.setMinimumSize(0, 0)
            self.root_layout.setContentsMargins(0, 0, 0, 0)
            self.player_layout.setContentsMargins(0, 0, 0, 0)
            self.player_layout.setSpacing(0)
    
            # Mostra os controles sobre o vídeo
            self.controls_overlay.show()
            self.exit_cinema_button.show()
            self.move_controls(
                self.controls_overlay_layout, self.controls_overlay_layout
            )
            self.position_controls_overlay()
    
        else:
            # Restaura a interface normal
            self.header_widget.show()
            self.divider.show()
            self.sidebar.show()
            self.library_panel.show()
            self.footer_widget.show()
    
            self.now_playing.show()
            self.preview_status.show()
            self.play_button.show()
    
            # Esconde os controles exclusivos do modo cinema
            self.celebration.stop()
            self.controls_overlay.hide()
            self.exit_cinema_button.hide()
            self.move_controls(
                self.panel_controls_layout, self.panel_pitch_layout
            )
    
            # Restaura o espaçamento original
            self.root_layout.setContentsMargins(*MENU_MARGINS)
            self.player_layout.setContentsMargins(16, 16, 16, 16)
            self.player_layout.setSpacing(12)

        self.apply_cinema_style()
        # Só muda o estado de tela cheia: uma janela maximizada volta assim.
        full_screen = Qt.WindowState.WindowFullScreen
        if self.cinema_mode:
            self.setWindowState(self.windowState() | full_screen)
            self.pointer_moved_at = time.monotonic()
            self.pointer_timer.start()
        else:
            self.pointer_timer.stop()
            self.unsetCursor()
            self.setWindowState(self.windowState() & ~full_screen)
            if not self.full_playback:
                self.prepare_next_song()

    def celebrate(self):
        """Festeja quem cantou até o fim, antes de voltar ao menu."""
        self.pointer_timer.stop()
        self.show_controls(False)
        self.celebration.setGeometry(self.video_frame.rect())
        self.celebration.start()
        self.celebration.show()
        self.celebration.raise_()
        self.celebration.setFocus()

    def finish_celebration(self):
        if self.celebration.active and self.cinema_mode:
            self.toggle_full_video()

    def prepare_next_song(self):
        """Deixa o menu pronto: é só digitar o nome e apertar Enter."""
        self.current_video = None
        for widget in (self.search, self.category_list):
            widget.blockSignals(True)
        self.search.clear()
        self.category_list.setCurrentRow(0)
        for widget in (self.search, self.category_list):
            widget.blockSignals(False)
        self.current_category = "Todas"
        self.refresh_video_list()
        self.video_list.scrollToTop()
        self.search.setFocus()

    def apply_cinema_style(self):
        for widget in (self.player_panel, self.video_frame):
            widget.setProperty("cinema", self.cinema_mode)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            # Sem este aviso, o layout ainda reservaria o espaço da borda.
            QApplication.sendEvent(widget, QEvent(QEvent.Type.StyleChange))

    def watch_pointer(self):
        """Esconde os controles da tela cheia enquanto o mouse está parado."""
        position = QCursor.pos()
        moved = (position - self.pointer_position).manhattanLength() > 2
        if moved:
            self.pointer_position = position

        over_video = self.video_frame.rect().contains(
            self.video_frame.mapFromGlobal(position)
        )
        over_controls = (
            self.controls_overlay.isVisible()
            and self.controls_overlay.rect().contains(
                self.controls_overlay.mapFromGlobal(position)
            )
        )
        now = time.monotonic()
        if moved and over_video or over_controls or not self.full_playback:
            self.pointer_moved_at = now
            self.show_controls(True)
        elif now - self.pointer_moved_at >= CONTROLS_TIMEOUT:
            self.show_controls(False)

    def show_controls(self, visible):
        if self.controls_overlay.isVisible() == visible:
            return

        self.controls_overlay.setVisible(visible)
        if visible:
            self.unsetCursor()
            self.position_controls_overlay()
        else:
            self.setCursor(Qt.CursorShape.BlankCursor)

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
        self.play_button.setText(
            " VOLTAR AO VÍDEO" if self.full_playback else " CANTAR"
        )

    def build_interface(self):
        central = theme.Backdrop()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(*MENU_MARGINS)
        self.root_layout = root
        root.setSpacing(12)

        # Cabeçalho
        self.header_widget = QWidget()
        header = QHBoxLayout(self.header_widget)

        header.setContentsMargins(0, 0, 0, 0)

        brand = QLabel("KARAOKE ARCADE")
        brand.setObjectName("brand")
        logo = theme.logo_pixmap(78, self.devicePixelRatioF())
        if not logo.isNull():
            brand.setPixmap(logo)
            brand.setAccessibleName("Karaoke Arcade")

        header.addWidget(brand)
        header.addStretch()

        self.library_count = QLabel()
        self.library_count.setObjectName("counter")
        header.addWidget(
            self.library_count, 0, Qt.AlignmentFlag.AlignVCenter
        )

        root.addWidget(self.header_widget)

        self.divider = QFrame()
        self.divider.setObjectName("divider")
        self.divider.setFixedHeight(2)
        root.addWidget(self.divider)

        # Área principal
        main = QHBoxLayout()
        main.setSpacing(18)

        # Painel de categorias
        self.sidebar = QFrame()
        self.sidebar.setObjectName("panel")
        self.sidebar.setMinimumWidth(190)
        self.sidebar.setMaximumWidth(230)

        side_layout = QVBoxLayout(self.sidebar)
        side_layout.setContentsMargins(14, 16, 14, 16)
        side_layout.setSpacing(12)

        categories_title = QLabel("CATEGORIAS")
        categories_title.setObjectName("sectionTitle")
        side_layout.addWidget(categories_title)

        self.category_list = QListWidget()
        self.category_list.setObjectName("categoryList")
        self.category_list.setIconSize(QSize(18, 18))
        self.category_list.currentItemChanged.connect(
            self.on_category_changed
        )
        side_layout.addWidget(self.category_list, 1)

        folder_button = QPushButton(" ESCOLHER PASTA")
        folder_button.setIcon(theme.icon("folder", theme.CYAN))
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

        library_heading = QLabel("ESCOLHA A MÚSICA")
        library_heading.setObjectName("sectionTitle")
        library_layout.addWidget(library_heading)

        self.search = QLineEdit()
        self.search.setPlaceholderText(
            "Digite o nome da música..."
        )
        self.search.addAction(
            theme.icon("search", theme.MUTED),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh_video_list)
        library_layout.addWidget(self.search)

        self.video_list = QListWidget()
        self.video_list.setObjectName("videoList")
        self.video_list.setIconSize(QSize(22, 22))
        # Nomes compridos quebram em outra linha, sem rolagem para o lado.
        self.video_list.setWordWrap(True)
        self.video_list.setItemDelegate(theme.SongDelegate(self.video_list))
        self.video_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.video_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        # Seleção, e não item atual: receber o foco muda o item atual sozinho.
        self.video_list.itemSelectionChanged.connect(
            self.on_video_selected
        )
        self.video_list.itemClicked.connect(self.choose_video)
        self.video_list.itemDoubleClicked.connect(
            self.play_selected_full
        )
        library_layout.addWidget(self.video_list, 1)

        self.results_label = QLabel()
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

        self.preview_status = QLabel("●  ESCOLHA UMA MÚSICA")
        self.preview_status.setObjectName("previewStatus")
        player_layout.addWidget(self.preview_status)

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
        video_layout.addWidget(self.video_surface, 1)

        # Abaixo do vídeo, e não sobre ele, para nunca cobrir a letra.
        self.progress_bar = theme.ProgressBar(self.video_frame)
        video_layout.addWidget(self.progress_bar)

        self.video_message = theme.IdleScreen(self.video_frame)
        self.video_message.setText(
            "PRONTO PARA CANTAR\n"
            "Enter para cantar  •  ↑ ↓ para ouvir a prévia"
        )
        self.video_message.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.video_message.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        self.video_message.setGeometry(self.video_frame.rect())

        self.celebration = Celebration(self.video_frame)
        self.celebration.finished.connect(self.finish_celebration)

        player_layout.addWidget(self.video_frame, 1)
        self.video_frame.installEventFilter(self)
        # Camada de controles sobre o vídeo
        self.controls_overlay = QFrame(self.video_frame)
        self.controls_overlay.setObjectName("controlsOverlay")
        self.controls_overlay.setAttribute(
            Qt.WidgetAttribute.WA_NativeWindow, True
        )

        self.controls_overlay_layout = QHBoxLayout(self.controls_overlay)
        self.controls_overlay_layout.setContentsMargins(12, 8, 12, 8)
        self.controls_overlay_layout.setSpacing(10)
        

        self.play_button = QPushButton(" CANTAR")
        self.play_button.setIcon(theme.icon("play"))
        self.play_button.setObjectName("playButton")
        self.play_button.clicked.connect(self.play_selected_full)
        player_layout.addWidget(self.play_button)
        self.exit_cinema_button = QPushButton(" MENU")
        self.exit_cinema_button.setIcon(theme.icon("back", theme.CYAN))
        self.exit_cinema_button.setObjectName("secondaryButton")
        self.exit_cinema_button.clicked.connect(self.toggle_full_video)
        self.controls_overlay_layout.addWidget(self.exit_cinema_button)
        self.pause_button = QPushButton()
        self.show_paused(False)
        self.pause_button.setObjectName("secondaryButton")
        self.pause_button.clicked.connect(self.toggle_pause)
        self.exit_cinema_button.hide()

        self.stop_button = QPushButton(" PARAR")
        self.stop_button.setIcon(theme.icon("stop", theme.MAGENTA))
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
            "↑ ↓  OUVIR A PRÉVIA     •     ENTER  CANTAR     •     "
            "ESC  SAIR DA TELA CHEIA"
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

        self.pitch_down_button = QPushButton()
        self.pitch_down_button.setIcon(theme.icon("minus"))
        self.pitch_down_button.setAccessibleName("Descer meio tom")
        self.pitch_down_button.setToolTip("Descer meio tom")
        self.pitch_down_button.clicked.connect(self.lower_pitch)
        self.pitch_value = QLabel()
        self.pitch_value.setObjectName("pitchValue")
        self.pitch_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pitch_value.setMinimumWidth(26)
        self.pitch_up_button = QPushButton()
        self.pitch_up_button.setIcon(theme.icon("plus"))
        self.pitch_up_button.setAccessibleName("Subir meio tom")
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
        self.setStyleSheet(theme.STYLE)

    def category_for(self, path):
        relative_parent = path.parent.relative_to(
            self.video_folder
        )

        if str(relative_parent) == ".":
            return NO_CATEGORY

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

        all_item = QListWidgetItem(
            theme.icon("note", theme.CYAN), "Todas as músicas"
        )
        all_item.setData(
            Qt.ItemDataRole.UserRole, "Todas"
        )
        self.category_list.addItem(all_item)

        categories = sorted(
            {self.category_for(path) for path in self.video_files},
            key=str.casefold,
        )

        folder_icon = theme.icon("folder", theme.MUTED)
        for category in categories:
            item = QListWidgetItem(folder_icon, category)
            item.setData(
                Qt.ItemDataRole.UserRole, category
            )
            self.category_list.addItem(item)

        self.category_list.setCurrentRow(0)
        self.category_list.blockSignals(False)

        self.current_category = "Todas"
        self.refresh_video_list()

    def refresh_video_list(self, *_):
        term = searchable(self.search.text()).strip()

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

            # "Sem categoria" é só um rótulo, e não algo que se procure.
            folder = "" if category == NO_CATEGORY else category
            if term and term not in searchable(f"{path.stem} {folder}"):
                continue

            matches.append(path)

        note_icon = theme.icon("note", theme.MAGENTA)
        for path in matches:
            category = self.category_for(path)
            item = QListWidgetItem(note_icon, path.stem)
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
            count_songs(len(self.video_files)).upper()
        )
        self.results_label.setText(
            count_songs(len(matches))
            + (" encontrada" if len(matches) == 1 else " encontradas")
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

        state = self.player.get_state()
        if state == vlc.State.Playing and self.player.get_time() > 0:
            self.song_started = True

        duration = self.player.get_length()
        if duration > 0:
            self.progress_bar.set_fraction(
                self.player.get_time() / duration
            )

        if self.full_playback and state in (
            vlc.State.Ended, vlc.State.Error
        ):
            # Um vídeo corrompido também "acaba", mas ninguém cantou.
            sung = self.song_started and state == vlc.State.Ended
            self.stop_video()
            if self.cinema_mode and sung:
                self.celebrate()
            elif self.cinema_mode:
                self.toggle_full_video()

    def start_preview(self, path):
        self.cancel_preview_timers()
        self.preview_active = False
        self.full_playback = False
        self.update_controls()
        self.stop_player()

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
                "●  OUVINDO A PRÉVIA"
            )
            self.preview_end_timer.start(25_000)
            return

        # Alguns vídeos demoram para informar a duração.
        if self.preview_attempts >= 25:
            self.preview_poll_timer.stop()
            self.apply_sound()
            self.preview_status.setText(
                "●  OUVINDO A PRÉVIA"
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

        self.stop_player()
        self.player.audio_set_volume(self.volume_slider.value())
        self.video_message.show()
        if self.preview_thumbnail.isNull():
            self.video_message.setPixmap(QPixmap())
            self.video_message.setText(
                "PRÉVIA FINALIZADA\n"
                "Enter para cantar  •  clique de novo para repetir"
            )
        else:
            self.video_message.setText("")
            self.update_preview_thumbnail()
        self.preview_status.setText(
            "●  MÚSICA ESCOLHIDA"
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
            if not self.cinema_mode:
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
        self.stop_player()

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
        self.song_started = False
        self.update_controls()

        self.video_message.hide()
        self.now_playing.setText(
            self.current_video.stem
        )
        self.preview_status.setText(
            "●  TOCANDO AGORA"
        )
        if not self.cinema_mode:
            self.toggle_full_video()
        self.player.play()
        self.apply_sound()
        self.is_paused = False
        self.show_paused(False)
        # O VLC cria a janela de vídeo de forma assíncrona; eleve o overlay
        # depois para mantê-lo acima dessa janela nativa.
        QTimer.singleShot(300, self.position_controls_overlay)

        
    
    def show_paused(self, paused):
        self.pause_button.setText(" CONTINUAR" if paused else " PAUSAR")
        self.pause_button.setIcon(
            theme.icon("play" if paused else "pause", theme.CYAN)
        )

    def toggle_pause(self):
        state = self.player.get_state()

        if state == vlc.State.Playing:
            self.player.pause()
            self.is_paused = True
            self.show_paused(True)
        elif state == vlc.State.Paused:
            self.player.play()
            self.is_paused = False
            self.show_paused(False)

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
        self.celebration.setGeometry(self.video_frame.rect())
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



    def stop_player(self):
        """Para o VLC sem congelar o app.

        Ao fechar o vídeo, o VLC pode precisar entregar um aviso do mouse a
        esta janela. Se a thread do Qt só esperasse, um travaria o outro; por
        isso ela recebe esses avisos enquanto o VLC para em outra thread.
        """
        stopping = threading.Thread(target=self.player.stop)
        stopping.start()
        message = wintypes.MSG()
        while stopping.is_alive():
            ctypes.windll.user32.PeekMessageW(
                ctypes.byref(message), None, 0, 0, SENT_MESSAGES_ONLY
            )
            stopping.join(0.005)
        self.progress_bar.set_fraction(0)

    def stop_video(self):
        self.cancel_preview_timers()
        self.preview_active = False
        self.full_playback = False
        self.update_controls()
        self.stop_player()
        self.is_paused = False
        self.show_paused(False)
        self.preview_thumbnail = QPixmap()
        self.player.audio_set_volume(
            self.volume_slider.value()
        )

        self.video_message.show()
        self.video_message.setPixmap(QPixmap())
        if self.current_video is not None:
            message = (
                "PRONTO PARA CANTAR\n"
                "Enter para cantar  •  ↑ ↓ para ouvir a prévia"
            )
        elif self.video_files:
            message = "NADA POR AQUI\nConfira o nome ou tente outra palavra"
        else:
            message = "NENHUMA MÚSICA NESTA PASTA\nEscolha outra pasta"
        self.video_message.setText(message)

        self.position_controls_overlay()

        if self.current_video is not None:
            self.preview_status.setText(
                "●  MÚSICA ESCOLHIDA"
            )
        else:
            self.preview_status.setText(
                "●  ESCOLHA UMA MÚSICA"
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
        if self.celebration.active:
            # Uma tecla já presa quando a música acabou não pula a festa.
            if not event.isAutoRepeat():
                self.finish_celebration()
                # Quem já saiu digitando não perde a primeira letra.
                if event.text().isalnum():
                    self.search.insert(event.text())
            return

        if event.key() == Qt.Key.Key_Return or (
            event.key() == Qt.Key.Key_Enter
        ):
            self.play_selected_full()
            return

        if event.key() == Qt.Key.Key_Escape and self.cinema_mode:
            self.toggle_full_video()
            return

        # As setas também funcionam na busca, sem tirar o cursor dela.
        step = {Qt.Key.Key_Up: -1, Qt.Key.Key_Down: 1}.get(event.key())
        if step is not None and not self.cinema_mode:
            row = self.video_list.currentRow() + step
            if 0 <= row < self.video_list.count():
                self.video_list.setCurrentRow(row)
            return

        super().keyPressEvent(event)

    def closeEvent(self, event):
        self.cancel_preview_timers()
        self.pointer_timer.stop()
        self.celebration.stop()
        self.stop_player()
        self.player.release()
        self.vlc_instance.release()
        event.accept()


if __name__ == "__main__":
    if os.name == "nt":
        # Sem isto, a barra de tarefas mostraria o ícone do Python.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "KaraokeArcade"
        )
    app = QApplication(sys.argv)
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    window = KaraokePlayer()
    window.show()

    try:
        sys.exit(app.exec())
    except KeyboardInterrupt:
        window.close()
