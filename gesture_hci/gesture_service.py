from __future__ import annotations

import sys
import time
from math import hypot

from gesture_hci.qt_bootstrap import ensure_pyqt6_available

ensure_pyqt6_available()

from PyQt6.QtCore import QObject, Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import QApplication, QLabel, QMainWindow, QStatusBar

from gesture_hci.camera import CameraWorker
from gesture_hci.config import AppConfig
from gesture_hci.gestures import Gesture, GestureFrame
from gesture_hci.system_input import SystemInputController


class GestureCommandMapper(QObject):
    def __init__(self, input_controller: SystemInputController) -> None:
        super().__init__()
        self.input = input_controller
        self._previous_two_hand_distance: float | None = None
        self._previous_hand_y: float | None = None
        self._last_zoom_at = 0.0
        self._last_scroll_at = 0.0
        self._last_page_at = 0.0
        self._last_debug_at = 0.0
        self._zoom_threshold = 0.045
        self._zoom_cooldown = 0.35
        self._scroll_threshold = 0.018
        self._scroll_cooldown = 0.07

    def handle_frame(self, _image, frame: GestureFrame, _poses) -> None:
        now = time.monotonic()
        self._debug_frame(now, frame)

        if len(frame.hands) >= 2:
            self._handle_two_hand_zoom(now, frame)
            self._previous_hand_y = None
            return

        self._previous_two_hand_distance = None

        if frame.gesture == Gesture.SWIPE_RIGHT and now - self._last_page_at > 0.8:
            self.input.next_page()
            self._last_page_at = now
            print("page suivante", flush=True)
            return

        if frame.gesture == Gesture.SWIPE_LEFT and now - self._last_page_at > 0.8:
            self.input.previous_page()
            self._last_page_at = now
            print("page precedente", flush=True)
            return

        if not frame.hands:
            self._previous_hand_y = None
            return

        self._handle_one_hand_scroll(now, frame)

    def _handle_two_hand_zoom(self, now: float, frame: GestureFrame) -> None:
        first, second = frame.hands[:2]
        distance = hypot(first.center[0] - second.center[0], first.center[1] - second.center[1])

        if self._previous_two_hand_distance is None:
            self._previous_two_hand_distance = distance
            return

        delta = distance - self._previous_two_hand_distance
        self._previous_two_hand_distance = distance

        if now - self._last_zoom_at < self._zoom_cooldown:
            return

        if delta > self._zoom_threshold:
            self.input.zoom_in()
            self._last_zoom_at = now
            print(f"zoom + | ecart mains {distance:.3f}", flush=True)
        elif delta < -self._zoom_threshold:
            self.input.zoom_out()
            self._last_zoom_at = now
            print(f"zoom - | ecart mains {distance:.3f}", flush=True)

    def _handle_one_hand_scroll(self, now: float, frame: GestureFrame) -> None:
        y = frame.hands[0].center[1]
        if self._previous_hand_y is None:
            self._previous_hand_y = y
            return

        delta = y - self._previous_hand_y
        self._previous_hand_y = y

        if now - self._last_scroll_at < self._scroll_cooldown:
            return

        steps = min(4, max(1, int(abs(delta) / self._scroll_threshold)))

        if delta < -self._scroll_threshold:
            self.input.scroll_up(steps)
            self._last_scroll_at = now
            print(f"scroll haut x{steps}", flush=True)
        elif delta > self._scroll_threshold:
            self.input.scroll_down(steps)
            self._last_scroll_at = now
            print(f"scroll bas x{steps}", flush=True)

    def _debug_frame(self, now: float, frame: GestureFrame) -> None:
        if now - self._last_debug_at < 0.8:
            return

        self._last_debug_at = now
        if not frame.hands:
            print("camera OK | main non detectee", flush=True)
            return

        if len(frame.hands) >= 2:
            first, second = frame.hands[:2]
            distance = hypot(first.center[0] - second.center[0], first.center[1] - second.center[1])
            print(
                f"camera OK | mains=2 | ecart mains={distance:.3f} | zoom actif",
                flush=True,
            )
            return

        y = frame.hands[0].center[1]
        print(f"camera OK | mains=1 | geste={frame.gesture.value} | y={y:.3f} | scroll actif", flush=True)


class CompanionWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Detection main - Controle PDF/slides")
        self.resize(520, 420)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)

        self.video_label = QLabel("Demarrage camera...", alignment=Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(480, 320)
        self.video_label.setStyleSheet("background:#07090b; color:#dce7ef;")
        self.setCentralWidget(self.video_label)
        self.setStatusBar(QStatusBar())

    def show_frame(self, image: QImage, frame: GestureFrame, _poses) -> None:
        pixmap = QPixmap.fromImage(image)
        scaled = pixmap.scaled(
            self.video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.video_label.setPixmap(scaled)
        self._show_gesture_status(frame)

    def show_message(self, message: str) -> None:
        self.video_label.setText(message)
        self.statusBar().showMessage(message)

    def _show_gesture_status(self, frame: GestureFrame) -> None:
        if len(frame.hands) >= 2:
            first, second = frame.hands[:2]
            distance = hypot(first.center[0] - second.center[0], first.center[1] - second.center[1])
            self.statusBar().showMessage(
                f"2 mains | ecart {distance:.3f} | rapprocher=dezoom | ecarter=zoom"
            )
        elif frame.hands:
            self.statusBar().showMessage("1 main | monter=scroll haut | descendre=scroll bas")
        else:
            self.statusBar().showMessage("Main non detectee")


def run_service(config: AppConfig | None = None) -> None:
    app = QApplication(sys.argv)
    window = CompanionWindow()
    camera = CameraWorker(config or AppConfig())
    mapper = GestureCommandMapper(SystemInputController())

    camera.frame_ready.connect(mapper.handle_frame)
    camera.frame_ready.connect(window.show_frame)
    camera.error.connect(window.show_message)
    camera.status.connect(window.statusBar().showMessage)
    camera.status.connect(lambda message: print(message, flush=True))
    app.aboutToQuit.connect(camera.stop)

    print("Mode compagnon visuel actif. Place la fenetre a cote du PDF/PowerPoint.", flush=True)
    print("2 mains: rapprocher = dezoom | ecarter = zoom.", flush=True)
    print("1 main: monter = scroll haut | descendre = scroll bas.", flush=True)
    window.show()
    camera.start()
    sys.exit(app.exec())
