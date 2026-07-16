from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Calibre une webcam avec un damier OpenCV.")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--cols", type=int, default=9, help="Nombre de coins internes par ligne.")
    parser.add_argument("--rows", type=int, default=6, help="Nombre de coins internes par colonne.")
    parser.add_argument("--square-size", type=float, default=0.025, help="Taille d'une case en metres.")
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--output", type=Path, default=Path("calibration/camera_calibration.npz"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    pattern_size = (args.cols, args.rows)

    object_template = np.zeros((args.rows * args.cols, 3), np.float32)
    object_template[:, :2] = np.mgrid[0 : args.cols, 0 : args.rows].T.reshape(-1, 2)
    object_template *= args.square_size

    object_points: list[np.ndarray] = []
    image_points: list[np.ndarray] = []

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError("Impossible d'ouvrir la webcam.")

    print("Espace: capturer une image valide | Echap: quitter")
    image_size: tuple[int, int] | None = None

    try:
        while len(object_points) < args.samples:
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError("Flux webcam interrompu.")

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            found, corners = cv2.findChessboardCorners(gray, pattern_size)
            display = frame.copy()

            if found:
                corners = cv2.cornerSubPix(
                    gray,
                    corners,
                    (11, 11),
                    (-1, -1),
                    (
                        cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER,
                        30,
                        0.001,
                    ),
                )
                cv2.drawChessboardCorners(display, pattern_size, corners, found)

            cv2.putText(
                display,
                f"Echantillons: {len(object_points)}/{args.samples}",
                (16, 32),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (80, 220, 140),
                2,
            )
            cv2.imshow("Calibration camera", display)

            key = cv2.waitKey(1) & 0xFF
            if key == 27:
                break
            if key == 32 and found:
                object_points.append(object_template.copy())
                image_points.append(corners)
                image_size = gray.shape[::-1]
                print(f"Capture {len(object_points)}/{args.samples}")
    finally:
        cap.release()
        cv2.destroyAllWindows()

    if len(object_points) < 5 or image_size is None:
        raise RuntimeError("Pas assez d'echantillons pour calibrer.")

    rms, camera_matrix, dist_coeffs, _, _ = cv2.calibrateCamera(
        object_points,
        image_points,
        image_size,
        None,
        None,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez(args.output, camera_matrix=camera_matrix, dist_coeffs=dist_coeffs, rms=rms)
    print(f"Calibration sauvegardee: {args.output}")
    print(f"Erreur RMS: {rms:.4f}")


if __name__ == "__main__":
    main()
