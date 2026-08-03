from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class CameraCalibration:
    camera_matrix: np.ndarray
    dist_coeffs: np.ndarray


@dataclass(frozen=True)
class AppConfig:
    camera_index: int = 0
    target_fps: int = 20
    hand_detection_stride: int = 2
    marker_length_m: float = 0.05
    hand_model_path: Path = Path("models/hand_landmarker.task")
    sample_image_dir: Path = Path("assets/images")
    calibration_file: Path = Path("calibration/camera_calibration.npz")


def default_calibration(width: int, height: int) -> CameraCalibration:
    focal = float(max(width, height))
    matrix = np.array(
        [
            [focal, 0.0, width / 2.0],
            [0.0, focal, height / 2.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )
    return CameraCalibration(camera_matrix=matrix, dist_coeffs=np.zeros((5, 1), dtype=np.float32))


def load_calibration(path: Path, width: int, height: int) -> CameraCalibration:
    if not path.exists():
        return default_calibration(width, height)

    data = np.load(path)
    return CameraCalibration(
        camera_matrix=data["camera_matrix"].astype(np.float32),
        dist_coeffs=data["dist_coeffs"].astype(np.float32),
    )
