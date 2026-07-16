from __future__ import annotations

import argparse
from pathlib import Path

import cv2


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Genere un marqueur ArUco 4x4 pour EPnP.")
    parser.add_argument("--id", type=int, default=0)
    parser.add_argument("--size", type=int, default=800)
    parser.add_argument("--output", type=Path, default=Path("calibration/aruco_4x4_id0.png"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    marker = cv2.aruco.generateImageMarker(dictionary, args.id, args.size)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(args.output), marker)
    print(f"Marqueur sauvegarde: {args.output}")


if __name__ == "__main__":
    main()
