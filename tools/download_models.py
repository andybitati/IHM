from __future__ import annotations

from pathlib import Path
from urllib.request import urlretrieve


HAND_LANDMARKER_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)


def main() -> None:
    output = Path("models/hand_landmarker.task")
    output.parent.mkdir(parents=True, exist_ok=True)

    if output.exists() and output.stat().st_size > 0:
        print(f"Modele deja present: {output}")
        return

    print(f"Telechargement: {HAND_LANDMARKER_URL}")
    urlretrieve(HAND_LANDMARKER_URL, output)
    print(f"Modele sauvegarde: {output}")


if __name__ == "__main__":
    main()
