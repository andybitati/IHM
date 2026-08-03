from __future__ import annotations

from dataclasses import dataclass
from math import atan2, degrees
from pathlib import Path

import cv2
import numpy as np

from gesture_hci.qt_bootstrap import ensure_pyqt6_available

ensure_pyqt6_available()

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap, QPolygonF

from gesture_hci.epnp import PoseEstimate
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
    epnp_enabled: bool = True
    epnp_active: bool = False


class SceneController:
    def __init__(self, image_dir: Path) -> None:
        self.state = SceneState()
        self.images = self._load_images(image_dir)
        self.labels = [path.name for path in self._image_paths(image_dir)]
        self._last_frame: GestureFrame | None = None
        self._previous_hand: tuple[float, float] | None = None
        self._previous_pinch: float | None = None
        self._previous_rotation: float | None = None
        self._last_open_reset = 0.0
        self._epnp_reference: tuple[np.ndarray, float] | None = None

    def update(self, frame: GestureFrame, poses: list[PoseEstimate] | None = None) -> None:
        self._last_frame = frame
        if frame.gesture == Gesture.SWIPE_RIGHT:
            self.next_image()
        elif frame.gesture == Gesture.SWIPE_LEFT:
            self.previous_image()
        elif frame.gesture == Gesture.OPEN_HAND and frame.timestamp - self._last_open_reset > 1.5:
            self.reset_view()
            self._last_open_reset = frame.timestamp
        elif frame.gesture == Gesture.TWO_HANDS:
            self.state.mode_3d = True
        elif frame.gesture == Gesture.POINT:
            self.state.selected = True

        if self.state.epnp_enabled and poses:
            self._apply_epnp_pose(poses[0])
        else:
            self.state.epnp_active = False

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
            self.state.zoom = min(5.0, max(0.2, self.state.zoom + delta * 9.0))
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
        self.state.epnp_active = False
        self._epnp_reference = None

    def set_epnp_enabled(self, enabled: bool) -> None:
        self.state.epnp_enabled = enabled
        if not enabled:
            self.state.epnp_active = False
            self._epnp_reference = None

    def load_documents(self, paths: list[Path]) -> None:
        pixmaps: list[QPixmap] = []
        labels: list[str] = []

        for path in paths:
            suffix = path.suffix.lower()
            if suffix in {".png", ".jpg", ".jpeg", ".bmp"}:
                pixmap = QPixmap(str(path))
                if not pixmap.isNull():
                    pixmaps.append(pixmap)
                    labels.append(path.name)
            elif suffix == ".pdf":
                pages = self._load_pdf_pages(path)
                pixmaps.extend(pages)
                labels.extend([f"{path.name} - page {index + 1}" for index in range(len(pages))])

        if pixmaps:
            self.images = pixmaps
            self.labels = labels
            self.state.image_index = 0
            self.reset_view()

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
        self._draw_interaction_points(painter, pixmap.width(), pixmap.height())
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
        epnp = "EPnP actif" if self.state.epnp_active else "EPnP en attente"
        if not self.state.epnp_enabled:
            epnp = "EPnP off"
        label = self.labels[self.state.image_index] if self.labels else "Scene interactive"
        text = (
            f"Vue {self.state.image_index + 1}/{max(len(self.images), 1)} | "
            f"{label} | mode {mode} | {epnp} | "
            f"zoom {self.state.zoom:.2f} | rotation {self.state.rotation_deg:.0f} deg"
        )
        painter.drawText(18, height - 22, text)

    def _draw_interaction_points(self, painter: QPainter, width: int, height: int) -> None:
        if self._last_frame is None or not self._last_frame.hands:
            painter.setPen(QColor("#9fb0bd"))
            painter.setFont(QFont("Segoe UI", 12))
            painter.drawText(18, 32, "Main non detectee")
            return

        hand = self._last_frame.hands[0]
        thumb = QPointF(hand.thumb_tip[0] * width, hand.thumb_tip[1] * height)
        index = QPointF(hand.index_tip[0] * width, hand.index_tip[1] * height)
        center = QPointF(hand.center[0] * width, hand.center[1] * height)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#f8d66d"), 4))
        painter.drawLine(thumb, index)

        painter.setPen(QPen(QColor("#101418"), 3))
        painter.setBrush(QColor("#ff5c7a"))
        painter.drawEllipse(thumb, 11, 11)
        painter.setBrush(QColor("#5ad7ff"))
        painter.drawEllipse(index, 11, 11)
        painter.setBrush(QColor("#42d392"))
        painter.drawEllipse(center, 7, 7)

        painter.setPen(QColor("#f2f7fb"))
        painter.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        painter.drawText(18, 32, f"Ecart pouce-index: {hand.pinch_distance:.3f}")
        painter.drawText(18, 56, "Rapprocher = dezoom | Ecarter = zoom")
        painter.restore()

    def _load_images(self, image_dir: Path) -> list[QPixmap]:
        pixmaps: list[QPixmap] = []
        for path in self._image_paths(image_dir):
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                pixmaps.append(pixmap)
        return pixmaps

    def _image_paths(self, image_dir: Path) -> list[Path]:
        if not image_dir.exists():
            return []
        return [
            path
            for path in sorted(image_dir.glob("*"))
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}
        ]

    def _load_pdf_pages(self, path: Path) -> list[QPixmap]:
        try:
            import fitz
        except ImportError as exc:
            raise RuntimeError("PyMuPDF est requis pour ouvrir les PDF.") from exc

        pages: list[QPixmap] = []
        document = fitz.open(path)
        try:
            for page in document:
                pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=False)
                image = QImage(
                    pix.samples,
                    pix.width,
                    pix.height,
                    pix.stride,
                    QImage.Format.Format_RGB888,
                ).copy()
                pages.append(QPixmap.fromImage(image))
        finally:
            document.close()
        return pages

    def _apply_epnp_pose(self, pose: PoseEstimate) -> None:
        tvec = pose.tvec.reshape(3).astype(float)
        yaw = self._yaw_from_rvec(pose.rvec)

        if self._epnp_reference is None:
            self._epnp_reference = (tvec.copy(), yaw)
            self.state.epnp_active = True
            return

        reference_tvec, reference_yaw = self._epnp_reference
        delta = tvec - reference_tvec
        reference_z = max(abs(reference_tvec[2]), 0.01)
        current_z = max(abs(tvec[2]), 0.01)

        self.state.offset_x = float(np.clip(delta[0] * 1800.0, -900.0, 900.0))
        self.state.offset_y = float(np.clip(delta[1] * 1800.0, -650.0, 650.0))
        self.state.zoom = float(np.clip(reference_z / current_z, 0.25, 4.0))
        self.state.rotation_deg = float((yaw - reference_yaw + 180.0) % 360.0 - 180.0)
        self.state.epnp_active = True

    def _yaw_from_rvec(self, rvec: np.ndarray) -> float:
        rotation_matrix, _ = cv2.Rodrigues(rvec)
        return degrees(atan2(rotation_matrix[1, 0], rotation_matrix[0, 0]))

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
