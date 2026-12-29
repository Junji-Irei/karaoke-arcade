"""Identidade visual do Karaoke Arcade: paleta, ícones, fundo e estilos."""
import math
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QLabel, QStyledItemDelegate, QWidget

DEEP_PURPLE = "#0B0418"
MAGENTA = "#FF007F"
CYAN = "#00F0FF"
INDIGO = "#4D00FF"
WHITE = "#FFFFFF"
MUTED = "#A9A1C9"

ASSETS = Path(
    getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
) / "assets"


def app_icon():
    return QIcon(str(ASSETS / "icon.ico"))


def logo_pixmap(height, ratio=1.0):
    """Logo na altura pedida; nulo se o arquivo não estiver disponível."""
    logo = QPixmap(str(ASSETS / "logo.png"))
    if logo.isNull():
        return logo
    logo = logo.scaledToHeight(
        round(height * ratio), Qt.TransformationMode.SmoothTransformation
    )
    logo.setDevicePixelRatio(ratio)
    return logo


def icon(name, color=WHITE):
    """Ícones simples desenhados numa grade de 64 x 64."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)

    def points(*pairs):
        return QPolygonF([QPointF(x, y) for x, y in pairs])

    if name in ("play", "pause", "stop"):
        painter.setBrush(QColor(color))
    if name == "play":
        painter.drawPolygon(points((20, 13), (20, 51), (50, 32)))
    elif name == "pause":
        painter.drawRect(QRectF(16, 14, 8, 36))
        painter.drawRect(QRectF(40, 14, 8, 36))
    elif name == "stop":
        painter.drawRect(QRectF(16, 16, 32, 32))
    elif name == "back":
        painter.drawLine(12, 32, 52, 32)
        painter.drawPolyline(points((28, 15), (12, 32), (28, 49)))
    elif name in ("minus", "plus"):
        painter.drawLine(14, 32, 50, 32)
        if name == "plus":
            painter.drawLine(32, 14, 32, 50)
    elif name == "search":
        painter.drawEllipse(QPointF(27, 27), 16, 16)
        painter.drawLine(39, 39, 53, 53)
    elif name == "folder":
        painter.drawPolygon(points(
            (9, 15), (26, 15), (32, 23), (55, 23), (55, 50), (9, 50)
        ))
    elif name == "note":
        painter.drawPolyline(points((24, 46), (24, 14), (50, 9), (50, 41)))
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(17, 47), 7, 6)
        painter.drawEllipse(QPointF(43, 42), 7, 6)
    painter.end()
    return QIcon(pixmap)


def _paint_backdrop(painter, rect, horizon):
    """Roxo profundo com brilho neon e a grade de fliperama no chão."""
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillRect(rect, QColor(DEEP_PURPLE))
    width, height = rect.width(), rect.height()

    for x, y, color, strength in (
        (0.12, 0.0, MAGENTA, 46), (0.9, 0.25, INDIGO, 60)
    ):
        glow = QRadialGradient(width * x, height * y, width * 0.5)
        inner = QColor(color)
        inner.setAlpha(strength)
        outer = QColor(color)
        outer.setAlpha(0)
        glow.setColorAt(0, inner)
        glow.setColorAt(1, outer)
        painter.fillRect(rect, glow)

    top = height * horizon
    depth = height - top
    fade = QLinearGradient(0, top, 0, height)
    start, end = QColor(MAGENTA), QColor("#8A3DFF")
    start.setAlpha(10)
    end.setAlpha(110)
    fade.setColorAt(0, start)
    fade.setColorAt(1, end)
    painter.setPen(QPen(fade, 1))
    for step in range(1, 9):
        y = top + depth * (step / 8) ** 2
        painter.drawLine(QPointF(0, y), QPointF(width, y))
    for step in range(-14, 15):
        painter.drawLine(
            QPointF(width / 2 + step * width / 22, top),
            QPointF(width / 2 + step * width / 7, height),
        )


def _paint_wave(painter, center, width, height):
    """Onda sonora em barras, do magenta ao ciano."""
    gradient = QLinearGradient(
        center.x() - width / 2, 0, center.x() + width / 2, 0
    )
    gradient.setColorAt(0, QColor(MAGENTA))
    gradient.setColorAt(0.5, QColor("#8A3DFF"))
    gradient.setColorAt(1, QColor(CYAN))
    pen = QPen(gradient, 2.5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    bars = 41
    for bar in range(bars):
        position = bar / (bars - 1)
        level = abs(math.sin(bar * 1.7) * math.cos(bar * 0.45))
        level = (0.12 + 0.88 * level) * math.sin(math.pi * position) ** 0.7
        x = center.x() + (position - 0.5) * width
        half = max(0.5, level * height / 2)
        painter.drawLine(
            QPointF(x, center.y() - half), QPointF(x, center.y() + half)
        )


def backdrop_pixmap(size, ratio, horizon):
    pixmap = QPixmap(size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    painter = QPainter(pixmap)
    _paint_backdrop(
        painter, QRectF(0, 0, size.width(), size.height()), horizon
    )
    painter.end()
    return pixmap


class Backdrop(QWidget):
    """Fundo da janela, redesenhado só quando o tamanho muda."""

    def __init__(self):
        super().__init__()
        self._cache = QPixmap()

    def paintEvent(self, event):
        ratio = self.devicePixelRatioF()
        if self._cache.size() != self.size() * ratio:
            self._cache = backdrop_pixmap(self.size(), ratio, 0.72)
        QPainter(self).drawPixmap(0, 0, self._cache)


class ProgressBar(QWidget):
    """Linha fina que mostra quanto da música já passou."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(4)
        self.fraction = 0.0

    def set_fraction(self, fraction):
        fraction = max(0.0, min(1.0, fraction))
        if fraction != self.fraction:
            self.fraction = fraction
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#2A1D4D"))
        gradient = QLinearGradient(0, 0, self.width(), 0)
        gradient.setColorAt(0, QColor(MAGENTA))
        gradient.setColorAt(1, QColor(CYAN))
        painter.fillRect(
            QRectF(0, 0, self.width() * self.fraction, self.height()),
            gradient,
        )


class SongDelegate(QStyledItemDelegate):
    """Dá a cada música a altura exata para o nome inteiro caber.

    Com estilos aplicados, o Qt ignora o espaçamento interno nessa conta e
    corta nomes que deveriam passar para a linha de baixo.
    """

    # Ícone, espaçamento interno, bordas e margens de QListWidget::item.
    SIDE_SPACE = 64
    VERTICAL_SPACE = 28

    def sizeHint(self, option, index):
        songs = self.parent()
        width = max(60, songs.viewport().width() - self.SIDE_SPACE)
        text = songs.fontMetrics().boundingRect(
            QRect(0, 0, width, 10_000), Qt.TextFlag.TextWordWrap,
            index.data(),
        )
        # Largura mínima: a lista estica cada linha até a borda.
        return QSize(60, text.height() + self.VERTICAL_SPACE)


class IdleScreen(QLabel):
    """Tela de espera sobre o vídeo.

    A primeira linha do texto é o título e o restante, a explicação. Com um
    pixmap definido, mostra só a imagem, como um QLabel comum.
    """

    def paintEvent(self, event):
        if not self.pixmap().isNull():
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor("#05020C"))
            painter.end()
            super().paintEvent(event)
            return

        painter = QPainter(self)
        width, height = self.width(), self.height()
        _paint_backdrop(painter, QRectF(self.rect()), 0.66)

        logo_height = min(height * 0.42, width * 0.72 * 203 / 544, 190)
        logo = logo_pixmap(logo_height, self.devicePixelRatioF())
        wave_height = min(34, height * 0.13)
        block = logo_height + wave_height + 62
        y = max(4, (height - block) / 2)
        if not logo.isNull():
            painter.drawPixmap(QPointF(
                (width - logo.deviceIndependentSize().width()) / 2, y
            ), logo)
        y += logo_height + 8
        _paint_wave(
            painter, QPointF(width / 2, y + wave_height / 2),
            min(width * 0.6, 340), wave_height,
        )
        y += wave_height + 8

        title, _, detail = self.text().partition("\n")
        font = QFont("Bahnschrift", 11, QFont.Weight.Bold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.5)
        for text, color, text_font in (
            (title, WHITE, font), (detail, MUTED, QFont("Segoe UI", 10))
        ):
            painter.setFont(text_font)
            painter.setPen(QColor(color))
            area = QRectF(12, y, width - 24, height - y)
            flags = (
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
                | Qt.TextFlag.TextWordWrap
            )
            painter.drawText(area, flags, text)
            y += painter.boundingRect(area, flags, text).height() + 4


STYLE = """
    QWidget {
        color: #F6F3FF;
        font-family: "Segoe UI";
        font-size: 13px;
    }

    QMainWindow { background-color: #0B0418; }

    QToolTip {
        background-color: #1B1230;
        color: #F6F3FF;
        border: 1px solid #4B3A80;
        padding: 5px;
    }

    QFrame#divider {
        border: none;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #FF007F, stop:1 #4D00FF);
    }

    QFrame#panel {
        background-color: rgba(27, 18, 48, 225);
        border: 1px solid #3D2F66;
        border-radius: 12px;
    }

    QLabel#brand {
        font-family: "Bahnschrift";
        font-size: 29px;
        font-weight: 800;
    }

    QLabel#muted, QLabel#footer {
        color: #BDB5DB;
        font-size: 13px;
    }

    QLabel#counter {
        color: #00F0FF;
        background-color: rgba(0, 240, 255, 18);
        font-family: "Bahnschrift";
        font-size: 14px;
        font-weight: bold;
        padding: 8px 14px;
        border: 1px solid #00A9C4;
        border-radius: 8px;
    }

    QLabel#sectionTitle {
        color: #C9C1E8;
        font-family: "Bahnschrift";
        font-size: 13px;
        font-weight: bold;
        letter-spacing: 1px;
        qproperty-indent: 0;
        padding-top: 4px;  /* espaço para os acentos das maiúsculas */
    }

    QLabel#songTitle {
        color: #FFFFFF;
        font-family: "Bahnschrift";
        font-size: 24px;
        font-weight: bold;
        qproperty-indent: 0;
        padding-top: 4px;
    }

    QLabel#previewStatus {
        color: #00F0FF;
        font-family: "Bahnschrift";
        font-size: 14px;
        font-weight: bold;
        qproperty-indent: 0;
        padding-top: 4px;
    }

    QLineEdit {
        background-color: #0E0720;
        border: 1px solid #3D2F66;
        border-radius: 8px;
        padding: 11px 8px;
        color: #FFFFFF;
        font-size: 18px;
        selection-background-color: #4D00FF;
    }

    QLineEdit:focus { border: 1px solid #00F0FF; }

    QListWidget {
        background-color: transparent;
        border: none;
        outline: none;
    }

    QListWidget::item {
        color: #F6F3FF;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 8px 10px;
        margin: 2px 0;
    }

    QListWidget#videoList { font-size: 18px; }

    QListWidget#categoryList { font-size: 15px; }

    QListWidget#videoList::item { background-color: rgba(58, 42, 102, 90); }

    QListWidget::item:hover {
        background-color: rgba(84, 60, 150, 120);
        border: 1px solid #5B469B;
    }

    QListWidget#videoList::item:selected {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 rgba(255, 0, 127, 110), stop:1 rgba(77, 0, 255, 110));
        border: 1px solid #FF2E95;
        color: #FFFFFF;
    }

    QListWidget#categoryList::item:selected {
        background-color: rgba(0, 240, 255, 26);
        border: 1px solid #00A9C4;
        color: #FFFFFF;
    }

    QScrollBar:vertical {
        background: transparent;
        width: 10px;
        margin: 0;
    }

    QScrollBar::handle:vertical {
        background: #4B3A80;
        border-radius: 4px;
        min-height: 30px;
        margin: 0 1px;
    }

    QScrollBar::handle:vertical:hover { background: #7A5BD6; }

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
        background: none;
        height: 0;
    }

    QFrame#videoFrame {
        background-color: #05020C;
        border: 1px solid #4B3A80;
    }

    /* Na tela cheia, nada além do vídeo. */
    QFrame#panel[cinema="true"], QFrame#videoFrame[cinema="true"] {
        background-color: #000000;
        border: none;
        border-radius: 0;
    }

    QFrame#controlsOverlay {
        background-color: #1B1230;
        border: 1px solid #5B469B;
        border-radius: 12px;
    }

    QPushButton {
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 10px 12px;
        font-family: "Bahnschrift";
        font-size: 13px;
        font-weight: bold;
    }

    QPushButton#playButton {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #E00073, stop:1 #4D00FF);
        color: #FFFFFF;
        font-size: 19px;
        padding: 12px;
    }

    QPushButton#playButton:hover {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #FF007F, stop:1 #6A2BFF);
        border: 1px solid #FF7ABD;
    }

    QPushButton#secondaryButton, QPushButton#pitchButton {
        background-color: #2A1D4D;
        border: 1px solid #4B3A80;
        color: #F6F3FF;
    }

    QPushButton#pitchButton {
        min-height: 18px;
        padding: 4px 9px;
    }

    QPushButton#secondaryButton:hover, QPushButton#pitchButton:hover {
        background-color: #382867;
        border: 1px solid #00F0FF;
    }

    QPushButton#playButton:focus, QPushButton#secondaryButton:focus,
    QPushButton#pitchButton:focus { border: 1px solid #00F0FF; }

    QPushButton#playButton:pressed, QPushButton#secondaryButton:pressed,
    QPushButton#pitchButton:pressed { background: #4D00FF; }

    QPushButton#pitchButton:disabled {
        background-color: #1A1230;
        border: 1px solid #2C2149;
        color: #766C98;
    }

    QLabel#pitchValue {
        color: #00F0FF;
        font-family: "Bahnschrift";
        font-size: 15px;
        font-weight: bold;
    }

    QSlider::groove:horizontal {
        background: #3D2F66;
        height: 5px;
        border-radius: 2px;
    }

    QSlider::sub-page:horizontal {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #FF007F, stop:1 #00F0FF);
        border-radius: 2px;
    }

    QSlider::handle:horizontal {
        background: #00F0FF;
        width: 14px;
        margin: -5px 0;
        border-radius: 7px;
    }

    QSlider::handle:horizontal:focus { background: #FFFFFF; }
"""
