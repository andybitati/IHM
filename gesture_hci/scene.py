from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap, QPolygonF

from gesture_hci.gestures import Gesture, GestureFrame


@dataclass
class SceneState:
    image_index: int = 0
    offset_x: float = 0.0
    offset_y: float = 0.0
    zoom: float = 1.0
    rotation_deg: float = 0.0
    mode_3d: bool = False
    selected: bool = False


class SceneController:
    def __init__(self, image_dir: Path) -> None:
        self.state = SceneState()
        self.images = self._load_images(image_dir)
        self._previous_hand: tuple[float, float] | None = None
        self._previous_pinch: float | None = None
        self._previous_rotation: float | None = None

    def update(self, frame: GestureFrame) -> None:
        if frame.gesture == Gesture.SWIPE_RIGHT:
            self.next_image()
        elif frame.gesture == Gesture.SWIPE_LEFT:
            self.previous_image()
        elif frame.gesture == Gesture.OPEN_HAND:
            self.reset_view()
        elif frame.gesture == Gesture.TWO_HANDS:
            self.state.mode_3d = True
        elif frame.gesture == Gesture.POINT:
            self.state.selected = True

        if not frame.hands:
            self._previous_hand = None
            self._previous_pinch = None
            self._previous_rotation = None
            return

        hand = frame.hands[0]
        if frame.gesture == Gesture.PINCH:
            if self._previous_hand is not None:
                self.state.offset_x += (hand.center[0] - self._previous_hand[0]) * 900.0
                self.state.offset_y += (hand.center[1] - self._previous_hand[1]) * 650.0
            self._previous_hand = hand.center
        else:
            self._previous_hand = hand.center

        if self._previous_pinch is not None:
            delta = hand.pinch_distance - self._previous_pinch
            self.state.zoom = min(4.0, max(0.25, self.state.zoom + delta * 6.0))
        self._previous_pinch = hand.pinch_distance

        if self._previous_rotation is not None and frame.gesture in {Gesture.PINCH, Gesture.TWO_HANDS}:
            self.state.rotation_deg += (hand.rotation_deg - self._previous_rotation) * 0.35
        self._previous_rotation = hand.rotation_deg

    def next_image(self) -> None:
        if self.images:
            self.state.image_index = (self.state.image_index + 1) % len(self.images)

    def previous_image(self) -> None:
        if self.images:
            self.state.image_index = (self.state.image_index - 1) % len(self.images)

    def reset_view(self) -> None:
        self.state.offset_x = 0.0
        self.state.offset_y = 0.0
        self.state.zoom = 1.0
        self.state.rotation_deg = 0.0
        self.state.mode_3d = False
        self.state.selected = False

    def render(self, size) -> QPixmap:
        pixmap = QPixmap(size)
        pixmap.fill(QColor("#101418"))

        painter = QPainter(pixmap)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )

        self._draw_background(painter, pixmap.width(), pixmap.height())
        self._draw_image(painter, pixmap.width(), pixmap.height())
        if self.state.mode_3d:
            self._draw_cube(painter, pixmap.width(), pixmap.height())
        self._draw_status(painter, pixmap.width(), pixmap.height())
        painter.end()

        return pixmap

    def _draw_background(self, painter: QPainter, width: int, height: int) -> None:
        painter.fillRect(0, 0, width, height, QColor("#101418"))
        painter.setPen(QPen(QColor("#22313d"), 1))
        step = 48
        for x in range(0, width, step):
            painter.drawLine(x, 0, x, height)
        for y in range(0, height, step):
            painter.drawLine(0, y, width, y)

    def _draw_image(self, painter: QPainter, width: int, height: int) -> None:
        image = self.images[self.state.image_index] if self.images else self._fallback_image()
        target_w = image.width() * self.state.zoom
        target_h = image.height() * self.state.zoom

        painter.save()
        painter.translate(width / 2 + self.state.offset_x, height / 2 + self.state.offset_y)
        painter.rotate(self.state.rotation_deg)
        rect = QRectF(-target_w / 2, -target_h / 2, target_w, target_h)
        painter.drawPixmap(rect, image, QRectF(image.rect()))

        if self.state.selected:
            painter.setPen(QPen(QColor("#42d392"), 3))
            painter.drawRect(rect)
        painter.restore()

    def _draw_cube(self, painter: QPainter, width: int, height: int) -> None:
        center = QPointF(width * 0.78, height * 0.36)
        scale = min(width, height) * 0.11 * self.state.zoom
        angle = self.state.rotation_deg
        dx = scale * 0.45
        dy = scale * 0.35

        front = [
            QPointF(center.x() - scale, center.y() - scale),
            QPointF(center.x() + scale, center.y() - scale),
            QPointF(center.x() + scale, center.y() + scale),
            QPointF(center.x() - scale, center.y() + scale),
        ]
        back = [QPointF(p.x() + dx, p.y() - dy) for p in front]

        painter.save()
        painter.translate(center)
        painter.rotate(angle)
        painter.translate(-center)
        painter.setPen(QPen(QColor("#f8d66d"), 2))
        painter.setBrush(QColor(248, 214, 109, 38))
        painter.drawPolygon(QPolygonF(front))
        painter.drawPolygon(QPolygonF(back))
        for a, b in zip(front, back, strict=False):
            painter.drawLine(a, b)
        painter.restore()

    def _draw_status(self, painter: QPainter, width: int, height: int) -> None:
        painter.setPen(QColor("#dce7ef"))
        painter.setFont(QFont("Segoe UI", 10))
        mode = "3D" if self.state.mode_3d else "Image"
        text = (
            f"Vue {self.state.image_index + 1}/{max(len(self.images), 1)} | "
            f"mode {mode} | zoom {self.state.zoom:.2f} | rotation {self.state.rotation_deg:.0f} deg"
        )
        painter.drawText(18, height - 22, text)

    def _load_images(self, image_dir: Path) -> list[QPixmap]:
        if not image_dir.exists():
            return []

        pixmaps: list[QPixmap] = []
        for path in sorted(image_dir.glob("*")):
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}:
                pixmap = QPixmap(str(path))
                if not pixmap.isNull():
                    pixmaps.append(pixmap)
        return pixmaps

    def _fallback_image(self) -> QPixmap:
        image = QImage(900, 560, QImage.Format.Format_RGB32)
        image.fill(QColor("#1d2730"))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#5ad7ff"), 4))
        painter.drawRect(80, 70, 740, 420)
        painter.setPen(QColor("#f2f7fb"))
        painter.setFont(QFont("Segoe UI", 24, QFont.Weight.Bold))
        painter.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, "Scene interactive")
        painter.end()
        return QPixmap.fromImage(image)
