from __future__ import annotations

import time

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from gesture_hci.qt_bootstrap import ensure_pyqt6_available

ensure_pyqt6_available()

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QImage

from gesture_hci.config import AppConfig, load_calibration
from gesture_hci.epnp import ArucoEpnpEstimator, PoseEstimate
from gesture_hci.gestures import Gesture, GestureFrame, GestureRecognizer

HAND_CONNECTIONS = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (0, 17),
    (17, 18),
    (18, 19),
    (19, 20),
)


class CameraWorker(QThread):
    frame_ready = pyqtSignal(QImage, object, object)
    error = pyqtSignal(str)
    status = pyqtSignal(str)

    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self.config = config
        self._running = True
        self._recognizer = GestureRecognizer()
        self._epnp = ArucoEpnpEstimator(config.marker_length_m)

    def stop(self) -> None:
        self._running = False
        self.wait(1500)

    def run(self) -> None:
        self._running = True
        cap = self._open_camera()
        if not cap.isOpened():
            self.error.emit("Impossible d'ouvrir la webcam.")
            return

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 480
        self.status.emit(
            f"Webcam ouverte: index {self.config.camera_index} | {width}x{height}"
        )
        calibration = load_calibration(self.config.calibration_file, width, height)
        detector = self._create_detector()
        if detector is None:
            self.status.emit("Camera OK | MediaPipe desactive | EPnP actif")
        else:
            self.status.emit("Camera OK | MediaPipe OK | EPnP actif")

        frame_delay = 1.0 / max(self.config.target_fps, 1)
        gesture = GestureFrame(Gesture.NONE, [], time.monotonic())
        frame_index = 0
        try:
            start_ms = int(time.monotonic() * 1000)
            while self._running:
                start = time.monotonic()
                ok, frame_bgr = cap.read()
                if not ok:
                    self.error.emit("Flux webcam interrompu.")
                    break

                frame_bgr = cv2.flip(frame_bgr, 1)
                frame_index += 1

                if detector is not None and frame_index % max(self.config.hand_detection_stride, 1) == 0:
                    try:
                        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
                        timestamp_ms = int(time.monotonic() * 1000) - start_ms
                        result = detector.detect_for_video(mp_image, timestamp_ms)
                        gesture = self._recognizer.recognize(result.hand_landmarks)

                        for hand_landmarks in result.hand_landmarks:
                            self._draw_hand_landmarks(frame_bgr, hand_landmarks)
                    except Exception as exc:
                        self.status.emit(f"MediaPipe desactive apres erreur: {exc}")
                        detector.close()
                        detector = None
                        gesture = GestureFrame(Gesture.NONE, [], time.monotonic())

                poses = self._estimate_poses(frame_bgr, calibration)
                self._draw_overlay(frame_bgr, gesture, poses)

                image = self._to_qimage(frame_bgr)
                self.frame_ready.emit(image, gesture, poses)

                elapsed = time.monotonic() - start
                if elapsed < frame_delay:
                    time.sleep(frame_delay - elapsed)
        finally:
            if detector is not None:
                detector.close()
            cap.release()

    def _open_camera(self):
        cap = cv2.VideoCapture(self.config.camera_index, cv2.CAP_DSHOW)
        if cap.isOpened():
            return cap
        cap.release()
        return cv2.VideoCapture(self.config.camera_index)

    def _create_detector(self):
        if not self.config.hand_model_path.exists():
            self.status.emit(
                "Modele MediaPipe introuvable: "
                f"{self.config.hand_model_path}. Gestes desactives."
            )
            return None

        try:
            base_options = python.BaseOptions(model_asset_path=str(self.config.hand_model_path))
            options = vision.HandLandmarkerOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.VIDEO,
                num_hands=2,
                min_hand_detection_confidence=0.35,
                min_hand_presence_confidence=0.35,
                min_tracking_confidence=0.35,
            )
            return vision.HandLandmarker.create_from_options(options)
        except Exception as exc:
            self.status.emit(f"MediaPipe indisponible: {exc}. Gestes desactives.")
            return None

    def _estimate_poses(self, frame_bgr: np.ndarray, calibration) -> list[PoseEstimate]:
        try:
            poses = self._epnp.estimate(frame_bgr, calibration)
            self._epnp.draw(frame_bgr, calibration, poses)
            return poses
        except Exception as exc:
            self.status.emit(f"EPnP ignore apres erreur: {exc}")
            return []

    def _draw_hand_landmarks(self, frame_bgr: np.ndarray, landmarks) -> None:
        landmarks = getattr(landmarks, "landmark", landmarks)
        height, width = frame_bgr.shape[:2]
        points = [
            (int(point.x * width), int(point.y * height))
            for point in landmarks
        ]

        for start, end in HAND_CONNECTIONS:
            cv2.line(frame_bgr, points[start], points[end], (90, 215, 255), 2)

        for point in points:
            cv2.circle(frame_bgr, point, 4, (80, 220, 140), -1)

        thumb = points[4]
        index = points[8]
        cv2.line(frame_bgr, thumb, index, (109, 214, 248), 4)
        cv2.circle(frame_bgr, thumb, 10, (122, 92, 255), -1)
        cv2.circle(frame_bgr, index, 10, (255, 215, 90), -1)

    def _draw_overlay(
        self, frame_bgr: np.ndarray, gesture: GestureFrame, poses: list[PoseEstimate]
    ) -> None:
        cv2.putText(
            frame_bgr,
            f"Geste: {gesture.gesture.value}",
            (16, 32),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (90, 215, 255),
            2,
        )
        cv2.putText(
            frame_bgr,
            f"EPnP marqueurs: {len(poses)}",
            (16, 64),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (80, 220, 140),
            2,
        )

    def _to_qimage(self, frame_bgr: np.ndarray) -> QImage:
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        height, width, channels = rgb.shape
        bytes_per_line = channels * width
        return QImage(rgb.data, width, height, bytes_per_line, QImage.Format.Format_RGB888).copy()
