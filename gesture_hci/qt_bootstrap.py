from __future__ import annotations

import importlib.util
import site
import sys
from pathlib import Path


def ensure_pyqt6_available() -> None:
    if importlib.util.find_spec("PyQt6") is not None:
        return

    user_site = Path(site.getusersitepackages())
    if user_site.exists():
        sys.path.append(str(user_site))

    if importlib.util.find_spec("PyQt6") is None:
        raise ModuleNotFoundError(
            "PyQt6 est introuvable. Installe-le dans .venv ou dans le site-packages utilisateur."
        )
