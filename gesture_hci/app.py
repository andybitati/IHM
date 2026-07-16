from __future__ import annotations

import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import QApplication, QLabel, QMainWindow, QMessageBox, QSplitter

from gesture_hci.camera import CameraWorker
from gesture_hci.config import AppConfig
from gesture_hci.gestures import GestureFrame
from gesture_hci.scene import SceneController


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self.setWindowTitle("Interface Gestuelle Webcam - EPnP")
        self.resize(1280, 760)

        self.scene = SceneController(config.sample_image_dir)
        self.camera = CameraWorker(config)

        self.video_label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumWidth(420)
        self.video_label.setStyleSheet("background:#07090b; color:#dce7ef;")

        self.scene_label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.scene_label.setStyleSheet("background:#101418;")

        splitter = QSplitter()
        splitter.addWidget(self.video_label)
        splitter.addWidget(self.scene_label)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)

        self.setCentralWidget(splitter)

        self.camera.frame_ready.connect(self.on_frame)
        self.camera.error.connect(self.on_error)
        self.camera.start()

        self.render_timer = QTimer(self)
        self.render_timer.timeout.connect(self.render_scene)
        self.render_timer.start(33)

    def closeEvent(self, event) -> None:
        self.camera.stop()
        super().closeEvent(event)

    def on_frame(self, image: QImage, gesture: GestureFrame, poses: object) -> None:
        pixmap = QPixmap.fromImage(image)
        scaled = pixmap.scaled(
            self.video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.video_label.setPixmap(scaled)
        self.scene.update(gesture)

    def render_scene(self) -> None:
        if self.scene_label.width() < 10 or self.scene_label.height() < 10:
            return
        self.scene_label.setPixmap(self.scene.render(self.scene_label.size()))

    def on_error(self, message: str) -> None:
        QMessageBox.warning(self, "Erreur camera", message)


def main() -> None:
    app = QApplication(sys.argv)
    window = MainWindow(AppConfig())
    window.show()
    sys.exit(app.exec())
