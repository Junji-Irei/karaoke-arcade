
import sys
import os
from pathlib import Path

import vlc
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QListWidget,
    QSlider,
    QFileDialog,
    QFrame,
    QMessageBox,
)

VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".mpeg", ".mpg"
}


def get_video_folder():
    """Usa a pasta videos ao lado do programa."""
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

        self.setWindowTitle("Karaokê Portátil")
        self.resize(1200, 750)
        self.video_folder = get_video_folder()
        self.current_video = None
        self.video_files = []
        self.is_fullscreen_video = False

        self.vlc_instance = vlc.Instance()
        self.player = self.vlc_instance.media_player_new()

        self.build_interface()
        self.apply_style()
        self.scan_videos()

    def build_interface(self):
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(18, 18, 18, 18)
        main_layout.setSpacing(18)

        # Painel da biblioteca
        library = QVBoxLayout()
        library.setSpacing(12)

        title = QLabel("KARAOKÊ")
        title.setObjectName("title")

        subtitle = QLabel("Sua biblioteca musical")
        subtitle.setObjectName("muted")

        self.search = QLineEdit()
        self.search.setPlaceholderText("Pesquisar música ou arquivo...")
        self.search.textChanged.connect(self.filter_videos)

        self.folder_label = QLabel(str(self.video_folder))
        self.folder_label.setObjectName("muted")
        self.folder_label.setWordWrap(True)

        self.video_list = QListWidget()
        self.video_list.itemDoubleClicked.connect(self.play_selected)

        self.count_label = QLabel("0 vídeos")
        self.count_label.setObjectName("muted")

        folder_button = QPushButton("Escolher pasta")
        folder_button.clicked.connect(self.choose_folder)

        library.addWidget(title)
        library.addWidget(subtitle)
        library.addWidget(self.search)
        library.addWidget(self.folder_label)
        library.addWidget(self.video_list, 1)
        library.addWidget(self.count_label)
        library.addWidget(folder_button)

        library_panel = QWidget()
        library_panel.setLayout(library)
        library_panel.setMinimumWidth(280)
        library_panel.setMaximumWidth(380)

        # Painel de reprodução
        player_layout = QVBoxLayout()
        player_layout.setSpacing(12)

        self.now_playing = QLabel("Escolha um vídeo para começar")
        self.now_playing.setObjectName("nowPlaying")
        self.now_playing.setWordWrap(True)

        self.video_frame = QFrame()
        self.video_frame.setObjectName("videoFrame")
        self.video_frame.setMinimumSize(400, 280)
        self.video_frame.setAttribute(
            Qt.WidgetAttribute.WA_NativeWindow, True
        )
        self.video_frame.setAttribute(
            Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True
        )

        self.video_message = QLabel(
            "Seu karaokê começa aqui\n\n"
            "Adicione vídeos à pasta videos\n"
            "ou escolha outra pasta."
        )
        self.video_message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_message.setObjectName("videoMessage")

        video_layout = QVBoxLayout(self.video_frame)
        video_layout.setContentsMargins(0, 0, 0, 0)
        video_layout.addWidget(self.video_message)

        self.video_frame.mouseDoubleClickEvent = self.toggle_fullscreen

        controls = QHBoxLayout()

        self.play_button = QPushButton("▶ Reproduzir")
        self.play_button.clicked.connect(self.play_pause)

        stop_button = QPushButton("■ Parar")
        stop_button.clicked.connect(self.stop_video)

        fullscreen_button = QPushButton("⛶ Tela cheia")
        fullscreen_button.clicked.connect(self.toggle_fullscreen)

        self.volume_label = QLabel("Volume 70%")
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(70)
        self.volume_slider.setMaximumWidth(160)
        self.volume_slider.valueChanged.connect(self.change_volume)

        controls.addWidget(self.play_button)
        controls.addWidget(stop_button)
        controls.addWidget(fullscreen_button)
        controls.addStretch()
        controls.addWidget(self.volume_label)
        controls.addWidget(self.volume_slider)

        hint = QLabel(
            "Dica: clique duas vezes em uma música para reproduzir."
        )
        hint.setObjectName("muted")

        player_layout.addWidget(self.now_playing)
        player_layout.addWidget(self.video_frame, 1)
        player_layout.addLayout(controls)
        player_layout.addWidget(hint)

        player_panel = QWidget()
        player_panel.setLayout(player_layout)

        main_layout.addWidget(library_panel)
        main_layout.addWidget(player_panel, 1)

    def apply_style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #17191F;
                color: #F1F3F5;
                font-family: Segoe UI;
                font-size: 14px;
            }

            QLabel#title {
                font-size: 28px;
                font-weight: bold;
                color: #FFFFFF;
            }

            QLabel#muted {
                color: #9CA3AF;
                font-size: 12px;
            }

            QLabel#nowPlaying {
                font-size: 17px;
                font-weight: bold;
            }

            QFrame#videoFrame {
                background-color: #050505;
                border: 1px solid #343740;
                border-radius: 8px;
            }

            QLabel#videoMessage {
                color: #9CA3AF;
                font-size: 16px;
                background-color: #050505;
            }

            QLineEdit, QListWidget {
                background-color: #22252D;
                border: 1px solid #383C46;
                border-radius: 6px;
                padding: 9px;
                selection-background-color: #5551D9;
            }

            QListWidget::item {
                padding: 9px;
                border-radius: 4px;
            }

            QListWidget::item:selected {
                background-color: #38356F;
            }

            QPushButton {
                background-color: #303440;
                border: none;
                border-radius: 6px;
                padding: 10px 13px;
            }

            QPushButton:hover {
                background-color: #444A5A;
            }

            QSlider::groove:horizontal {
                background: #383C46;
                height: 5px;
                border-radius: 2px;
            }

            QSlider::handle:horizontal {
                background: #817CF8;
                width: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }
        """)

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
        self.filter_videos()

    def filter_videos(self, text=""):
        term = text.casefold().strip()
        self.video_list.clear()

        for path in self.video_files:
            if term in path.name.casefold():
                self.video_list.addItem(path.name)

        self.count_label.setText(
            f"{self.video_list.count()} vídeos encontrados"
        )

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Selecionar pasta de vídeos",
            str(self.video_folder)
        )

        if folder:
            self.video_folder = Path(folder)
            self.folder_label.setText(str(self.video_folder))
            self.scan_videos()

    def play_selected(self, item=None):
        if item is None:
            item = self.video_list.currentItem()

        if item is None:
            return

        # Localiza o arquivo pelo nome apresentado na lista.
        matches = [
            path for path in self.video_files
            if path.name == item.text()
        ]

        if not matches:
            QMessageBox.warning(
                self, "Vídeo não encontrado",
                "O arquivo não foi localizado. Atualize a biblioteca."
            )
            return

        self.play_video(matches[0])

    def play_video(self, path):
        self.current_video = path

        if self.video_message is not None:
            self.video_message.hide()

        media = self.vlc_instance.media_new(str(path.resolve()))
        self.player.set_media(media)

        # Integra o VLC à janela nativa do Qt.
        self.player.set_hwnd(int(self.video_frame.winId()))
        self.player.audio_set_volume(self.volume_slider.value())
        self.player.play()

        self.now_playing.setText(path.name)
        self.play_button.setText("⏸ Pausar")

    def play_pause(self):
        if self.current_video is None:
            self.play_selected()
            return

        if self.player.is_playing():
            self.player.pause()
            self.play_button.setText("▶ Continuar")
        else:
            self.player.play()
            self.play_button.setText("⏸ Pausar")

    def stop_video(self):
        self.player.stop()
        self.play_button.setText("▶ Reproduzir")

    def change_volume(self, value):
        self.volume_label.setText(f"Volume {value}%")
        self.player.audio_set_volume(value)

    def toggle_fullscreen(self, event=None):
        if self.is_fullscreen_video:
            self.showNormal()
            self.is_fullscreen_video = False
        else:
            self.showFullScreen()
            self.is_fullscreen_video = True

    def closeEvent(self, event):
        self.player.stop()
        self.player.release()
        self.vlc_instance.release()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = KaraokePlayer()
    window.show()
    sys.exit(app.exec())
