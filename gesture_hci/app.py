from __future__ import annotations

import sys
from pathlib import Path

from gesture_hci.qt_bootstrap import ensure_pyqt6_available

ensure_pyqt6_available()

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QImage, QPixmap
from PyQt6.QtWidgets import QApplication, QFileDialog, QLabel, QMainWindow, QMessageBox, QSplitter

from gesture_hci.camera import CameraWorker
from gesture_hci.config import AppConfig
from gesture_hci.gestures import GestureFrame
from gesture_hci.scene import SceneController


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self.setWindowTitle("Interface Gestuelle Webcam - EPnP")
        self.resize(1500, 860)

        self.scene = SceneController(config.sample_image_dir)
        self.camera = CameraWorker(config)

        self.video_label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumWidth(280)
        self.video_label.setMaximumWidth(520)
        self.video_label.setStyleSheet("background:#07090b; color:#dce7ef;")
        self.video_label.setText("Initialisation de l'interface...")

        self.scene_label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.scene_label.setMinimumWidth(760)
        self.scene_label.setStyleSheet("background:#101418;")

        splitter = QSplitter()
        splitter.addWidget(self.video_label)
        splitter.addWidget(self.scene_label)
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([420, 1080])

        self.setCentralWidget(splitter)
        self._create_menus()

        self.camera.frame_ready.connect(self.on_frame)
        self.camera.error.connect(self.on_error)
        self.camera.status.connect(self.on_status)
        QTimer.singleShot(500, self.start_camera)

        self.render_timer = QTimer(self)
        self.render_timer.timeout.connect(self.render_scene)
        self.render_timer.start(33)

    def closeEvent(self, event) -> None:
        self.camera.stop()
        super().closeEvent(event)

    def start_camera(self) -> None:
        if self.camera.isRunning():
            return
        self.video_label.setText("Demarrage de la camera...")
        self.camera.start()

    def on_frame(self, image: QImage, gesture: GestureFrame, poses: object) -> None:
        pixmap = QPixmap.fromImage(image)
        scaled = pixmap.scaled(
            self.video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.video_label.setPixmap(scaled)
        self.scene.update(gesture, poses)

    def render_scene(self) -> None:
        if self.scene_label.width() < 10 or self.scene_label.height() < 10:
            return
        self.scene_label.setPixmap(self.scene.render(self.scene_label.size()))

    def on_error(self, message: str) -> None:
        self.video_label.setText(message)
        self.statusBar().showMessage(message, 7000)

    def on_status(self, message: str) -> None:
        self.statusBar().showMessage(message)

    def _create_menus(self) -> None:
        file_menu = self.menuBar().addMenu("Fichier")

        open_action = QAction("Ouvrir images/PDF...", self)
        open_action.triggered.connect(self.open_documents)
        file_menu.addAction(open_action)

        reset_action = QAction("Recentrer", self)
        reset_action.triggered.connect(self.scene.reset_view)
        file_menu.addAction(reset_action)

        file_menu.addSeparator()
        quit_action = QAction("Quitter", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = self.menuBar().addMenu("Controle")
        self.epnp_action = QAction("Controle EPnP par marqueur ArUco", self)
        self.epnp_action.setCheckable(True)
        self.epnp_action.setChecked(True)
        self.epnp_action.toggled.connect(self.scene.set_epnp_enabled)
        view_menu.addAction(self.epnp_action)

    def open_documents(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Ouvrir images ou PDF",
            str(Path.cwd()),
            "Documents (*.png *.jpg *.jpeg *.bmp *.pdf)",
        )
        if not files:
            return

        try:
            self.scene.load_documents([Path(file) for file in files])
        except RuntimeError as exc:
            QMessageBox.warning(self, "Ouverture impossible", str(exc))


def main() -> None:
    if any(arg in {"--service", "--background", "--companion"} for arg in sys.argv[1:]):
        from gesture_hci.gesture_service import run_service

        config = AppConfig()
        if "--camera" in sys.argv:
            camera_arg_index = sys.argv.index("--camera") + 1
            if camera_arg_index < len(sys.argv):
                config = AppConfig(camera_index=int(sys.argv[camera_arg_index]))
        run_service(config)
        return

    config = AppConfig()
    if "--camera" in sys.argv:
        camera_arg_index = sys.argv.index("--camera") + 1
        if camera_arg_index < len(sys.argv):
            config = AppConfig(camera_index=int(sys.argv[camera_arg_index]))

    app = QApplication(sys.argv)
    window = MainWindow(config)
    window.show()
    sys.exit(app.exec())
