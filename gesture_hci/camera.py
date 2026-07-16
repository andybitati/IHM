from __future__ import annotations

import time

import cv2
import mediapipe as mp
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QImage

from gesture_hci.config import AppConfig, load_calibration
from gesture_hci.epnp import ArucoEpnpEstimator, PoseEstimate
from gesture_hci.gestures import GestureFrame, GestureRecognizer


class CameraWorker(QThread):
    frame_ready = pyqtSignal(QImage, object, object)
    error = pyqtSignal(str)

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
        cap = cv2.VideoCapture(self.config.camera_index)
        if not cap.isOpened():
            self.error.emit("Impossible d'ouvrir la webcam.")
            return

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 480
        calibration = load_calibration(self.config.calibration_file, width, height)

        hands = mp.solutions.hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            model_complexity=1,
            min_detection_confidence=0.65,
            min_tracking_confidence=0.55,
        )
        drawing = mp.solutions.drawing_utils
        styles = mp.solutions.drawing_styles

        frame_delay = 1.0 / max(self.config.target_fps, 1)
        try:
            while self._running:
                start = time.monotonic()
                ok, frame_bgr = cap.read()
                if not ok:
                    self.error.emit("Flux webcam interrompu.")
                    break

                frame_bgr = cv2.flip(frame_bgr, 1)
                frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                result = hands.process(frame_rgb)
                gesture = self._recognizer.recognize(result.multi_hand_landmarks)

                if result.multi_hand_landmarks:
                    for hand_landmarks in result.multi_hand_landmarks:
                        drawing.draw_landmarks(
                            frame_bgr,
                            hand_landmarks,
                            mp.solutions.hands.HAND_CONNECTIONS,
                            styles.get_default_hand_landmarks_style(),
                            styles.get_default_hand_connections_style(),
                        )

                poses = self._epnp.estimate(frame_bgr, calibration)
                self._epnp.draw(frame_bgr, calibration, poses)
                self._draw_overlay(frame_bgr, gesture, poses)

                image = self._to_qimage(frame_bgr)
                self.frame_ready.emit(image, gesture, poses)

                elapsed = time.monotonic() - start
                if elapsed < frame_delay:
                    time.sleep(frame_delay - elapsed)
        finally:
            hands.close()
            cap.release()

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
