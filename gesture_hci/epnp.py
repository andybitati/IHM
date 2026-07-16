from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from gesture_hci.config import CameraCalibration


@dataclass(frozen=True)
class PoseEstimate:
    marker_id: int
    rvec: np.ndarray
    tvec: np.ndarray


class ArucoEpnpEstimator:
    def __init__(self, marker_length_m: float) -> None:
        self.marker_length_m = marker_length_m
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        params = cv2.aruco.DetectorParameters()
        self._detector = cv2.aruco.ArucoDetector(dictionary, params)

    def estimate(self, frame_bgr: np.ndarray, calibration: CameraCalibration) -> list[PoseEstimate]:
        corners, ids, _ = self._detector.detectMarkers(frame_bgr)
        if ids is None:
            return []

        obj_points = self._object_points()
        estimates: list[PoseEstimate] = []

        for marker_corners, marker_id in zip(corners, ids.flatten(), strict=False):
            ok, rvec, tvec = cv2.solvePnP(
                obj_points,
                marker_corners.reshape(4, 2).astype(np.float32),
                calibration.camera_matrix,
                calibration.dist_coeffs,
                flags=cv2.SOLVEPNP_EPNP,
            )
            if ok:
                estimates.append(PoseEstimate(int(marker_id), rvec, tvec))

        return estimates

    def draw(self, frame_bgr: np.ndarray, calibration: CameraCalibration, poses: list[PoseEstimate]) -> None:
        for pose in poses:
            cv2.drawFrameAxes(
                frame_bgr,
                calibration.camera_matrix,
                calibration.dist_coeffs,
                pose.rvec,
                pose.tvec,
                self.marker_length_m * 0.75,
            )

    def _object_points(self) -> np.ndarray:
        half = self.marker_length_m / 2.0
        return np.array(
            [
                [-half, half, 0.0],
                [half, half, 0.0],
                [half, -half, 0.0],
                [-half, -half, 0.0],
            ],
            dtype=np.float32,
        )
