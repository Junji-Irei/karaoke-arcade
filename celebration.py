"""Festa no fim da música: uma frase em neon e confetes pulando na tela."""
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import QWidget

import theme

# Segundos até o menu voltar sozinho.
DURATION = 6.0

PHRASES = (
    "VOCÊ É SHOW!",
    "ARRASOU!",
    "QUE VOZ!",
    "A PLATEIA PIROU!",
    "NASCEU PRO PALCO!",
    "MANDOU MUITO!",
    "BIS! BIS! BIS!",
    "NOVO RECORDE DE ANIMAÇÃO!",
)

EFFECTS = ("explosão", "canhões", "chuva")

COLORS = (theme.MAGENTA, theme.CYAN, "#8A3DFF", theme.WHITE)

# Medidas em alturas de tela, para a festa ser igual em qualquer monitor.
GRAVITY = 1.5
DRAG = 1.1
BOUNCE = 0.55


class Piece:
    """Um confete. A posição (0, 0) é o canto de cima, e y = 1 é o chão."""

    def __init__(self, x, y, vx, vy, birth):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.birth = birth
        self.color = QColor(random.choice(COLORS))
        self.size = random.uniform(0.012, 0.026)
        self.is_diamond = random.random() < 0.4
        self.angle = random.uniform(0, 360)
        self.spin = random.uniform(-300, 300)
        self.flip = random.uniform(0, math.tau)
        self.flip_speed = random.uniform(4, 11)

    def move(self, seconds):
        slowdown = math.exp(-DRAG * seconds)
        self.vx *= slowdown
        self.vy = self.vy * slowdown + GRAVITY * seconds
        self.x += self.vx * seconds
        self.y += self.vy * seconds
        self.angle += self.spin * seconds
        self.flip += self.flip_speed * seconds
        if self.y > 1:
            self.y = 1
            self.vy *= -BOUNCE
            self.spin *= BOUNCE


def _throw(x, y, direction, spread, speed, birth):
    """Lança um confete; a direção é em graus, com 90 apontando para cima."""
    angle = math.radians(random.gauss(direction, spread))
    speed *= random.uniform(0.45, 1)
    return Piece(
        x, y, math.cos(angle) * speed, -math.sin(angle) * speed, birth
    )


def make_pieces(effect, aspect):
    """Confetes do efeito para uma tela de largura `aspect` e altura 1."""
    pieces = []
    if effect == "explosão":
        for birth in (0, 1.5, 3):
            pieces += [
                _throw(aspect / 2, 0.45, random.uniform(0, 360), 0, 2, birth)
                for _ in range(120)
            ]
    elif effect == "canhões":
        for birth in (0, 1.1, 2.2, 3.3):
            for x, direction in ((0, 62), (aspect, 118)):
                pieces += [
                    _throw(x, 1, direction, 11, 2.9,
                           birth + random.uniform(0, 0.25))
                    for _ in range(45)
                ]
    else:
        pieces = [
            Piece(random.uniform(0, aspect), -0.04,
                  random.uniform(-0.15, 0.15), random.uniform(0.1, 0.5),
                  random.uniform(0, DURATION * 0.75))
            for _ in range(330)
        ]
    return pieces


class Celebration(QWidget):
    """Cobre o vídeo depois da música e avisa quando a festa acaba."""

    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.active = False
        self.phrase = None
        self.effect = None
        self.elapsed = 0.0
        self.pieces = []
        self._backdrop = QPixmap()
        self._banner = QPixmap()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self.tick)
        self.hide()

    def start(self, phrase=None, effect=None):
        self.phrase = phrase or random.choice(
            [option for option in PHRASES if option != self.phrase]
        )
        self.effect = effect or random.choice(
            [option for option in EFFECTS if option != self.effect]
        )
        self.elapsed = 0.0
        self.pieces = make_pieces(
            self.effect, self.width() / max(1, self.height())
        )
        self._banner = QPixmap()
        self.active = True
        self._last_tick = self._started = time.monotonic()
        self._timer.start()

    def stop(self):
        self.active = False
        self._timer.stop()
        self.hide()

    def tick(self):
        now = time.monotonic()
        # Se o computador engasgar, os confetes esperam em vez de saltar.
        self.advance(min(0.05, now - self._last_tick))
        self._last_tick = now
        if now - self._started >= DURATION:
            self.finished.emit()
        else:
            self.update()

    def advance(self, seconds):
        self.elapsed += seconds
        for piece in self.falling():
            piece.move(seconds)

    def falling(self):
        return [p for p in self.pieces if p.birth <= self.elapsed]

    def mousePressEvent(self, event):
        self.finished.emit()

    def resizeEvent(self, event):
        self._banner = QPixmap()

    def phrase_path(self, phrase):
        """Contorno da frase, centrado em (0, 0), do tamanho que couber."""
        font = QFont("Bahnschrift")
        font.setPixelSize(200)
        font.setWeight(QFont.Weight.Black)
        font.setItalic(True)
        path = QPainterPath()
        path.addText(0, 0, font, phrase)
        box = path.boundingRect()
        scale = min(
            self.width() * 0.84 / box.width(),
            self.height() * 0.2 / box.height(),
        )
        center = box.center()
        return QTransform().scale(scale, scale).translate(
            -center.x(), -center.y()
        ).map(path)

    def _paint_banner(self):
        """A frase com brilho neon é cara de desenhar: guarda pronta."""
        ratio = self.devicePixelRatioF()
        path = self.phrase_path(self.phrase)
        box = path.boundingRect()
        glow = max(12.0, box.height() * 0.34)
        area = box.adjusted(-glow, -glow, glow, glow)
        self._banner = QPixmap((area.size() * ratio).toSize())
        self._banner.setDevicePixelRatio(ratio)
        self._banner.fill(Qt.GlobalColor.transparent)
        painter = QPainter(self._banner)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(-area.topLeft())

        color = QColor(theme.MAGENTA)
        layers = 24
        for step in range(layers):
            color.setAlpha(3 + step // 2)
            pen = QPen(color, glow * 1.9 * (1 - step / layers))
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.strokePath(path, pen)
        edge = QPen(QColor("#2A0A5E"), box.height() * 0.11)
        edge.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.strokePath(path, edge)

        fill = QLinearGradient(0, box.top(), 0, box.bottom())
        fill.setColorAt(0, QColor(theme.CYAN))
        fill.setColorAt(0.48, QColor(theme.WHITE))
        fill.setColorAt(0.52, QColor("#FF9AD0"))
        fill.setColorAt(1, QColor(theme.MAGENTA))
        painter.fillPath(path, fill)
        painter.end()

    def _paint_pieces(self, painter, pieces):
        height = self.height()
        painter.setPen(Qt.PenStyle.NoPen)
        for piece in pieces:
            size = piece.size * height
            painter.save()
            # O chão fica na borda: o confete apoia nela, sem atravessar.
            painter.translate(piece.x * height, piece.y * height - size / 2)
            painter.rotate(piece.angle)
            # Achatar no ritmo da pirueta dá a impressão de papel girando.
            painter.scale(1, 0.25 + 0.75 * abs(math.cos(piece.flip)))
            if piece.is_diamond:
                painter.rotate(45)
                painter.scale(0.8, 0.8)
                box = QRectF(-size / 2, -size / 2, size, size)
            else:
                box = QRectF(-size / 2, -size / 3.4, size, size / 1.7)
            painter.fillRect(box, piece.color)
            painter.restore()

    def paintEvent(self, event):
        ratio = self.devicePixelRatioF()
        if self._backdrop.size() != self.size() * ratio:
            self._backdrop = theme.backdrop_pixmap(self.size(), ratio, 0.66)
        if self._banner.isNull():
            self._paint_banner()

        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._backdrop)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        # A maioria passa por trás da frase, para ela nunca ficar ilegível.
        falling = self.falling()
        self._paint_pieces(painter, [p for p in falling if p.size < 0.022])

        # A frase entra crescendo, passa um pouco do ponto e assenta.
        entrance = min(1.0, self.elapsed / 0.5)
        overshoot = 2.2
        back = entrance - 1
        scale = 1 + back * back * ((overshoot + 1) * back + overshoot)
        size = self._banner.deviceIndependentSize()
        painter.save()
        painter.translate(self.width() / 2, self.height() * 0.45)
        painter.scale(scale, scale)
        painter.setOpacity(min(1.0, entrance * 2))
        painter.drawPixmap(
            QPointF(-size.width() / 2, -size.height() / 2), self._banner
        )
        painter.restore()

        self._paint_pieces(painter, [p for p in falling if p.size >= 0.022])
