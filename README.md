# Interface Homme-Ordinateur Gestuelle Webcam avec EPnP

Ce projet est un prototype d'interface gestuelle sans contact. Il utilise une webcam pour suivre les mains avec MediaPipe, interprete des gestes naturels, pilote une scene interactive PyQt6 et conserve une estimation de pose EPnP a partir de marqueurs ArUco.

## Fonctionnalites

- Detection temps reel des mains avec MediaPipe Hands.
- Reconnaissance de gestes: pointer, pincer, main ouverte, balayage gauche/droite, deux mains.
- Ouverture d'images et de PDF depuis l'interface.
- Manipulation d'une scene: deplacement, zoom, rotation, selection, navigation entre vues.
- Mode 3D demonstratif avec objet manipulable.
- Detection ArUco et estimation de pose avec `cv2.solvePnP(..., SOLVEPNP_EPNP)`.
- Controle EPnP: un marqueur ArUco visible par la webcam pilote le document ouvert.
- Interface PyQt6 en deux panneaux: retour camera et scene interactive.

## Architecture

```text
Webcam
  -> OpenCV
  -> MediaPipe Hands
  -> GestureRecognizer
  -> SceneController
  -> Interface PyQt6
  -> Images / Scene 3D

Webcam
  -> OpenCV ArUco
  -> EPnP
  -> Axes de pose et donnees de pose
```

## Installation

```powershell
uv sync
```

ou, sans `uv`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

## Lancement

Telecharger le modele de detection de main une fois:

```powershell
.\.venv\Scripts\python.exe tools\download_models.py
```

Sous PowerShell Windows:

```powershell
.\run.ps1
```

Sous Bash / Git Bash:

```bash
bash run.sh
```

Fermer la fenetre PyQt6 pour arreter proprement la webcam.

## Ouvrir et manipuler un document

Dans l'application:

1. Menu `Fichier` -> `Ouvrir images/PDF...`
2. Choisir une ou plusieurs images, ou un PDF.
3. Montrer un marqueur ArUco a la webcam pour activer le controle EPnP.

Le premier instant ou le marqueur est detecte sert de reference. Ensuite:

| Mouvement du marqueur | Effet sur le document |
| --- | --- |
| Deplacer gauche/droite | Deplacement horizontal |
| Deplacer haut/bas | Deplacement vertical |
| Avancer vers la camera | Zoom avant |
| Reculer de la camera | Zoom arriere |
| Tourner le marqueur | Rotation du document |

Utiliser `Fichier` -> `Recentrer` ou une main ouverte pour redefinir la reference EPnP.
La bascule `Controle` -> `Controle EPnP par marqueur ArUco` permet d'activer/desactiver ce mode.

## Gestes

| Geste | Action |
| --- | --- |
| Pointer avec l'index | Selection |
| Pincer pouce-index | Attraper et deplacer |
| Eloigner / rapprocher les doigts | Zoom avant / arriere |
| Balayer vers la gauche | Vue precedente |
| Balayer vers la droite | Vue suivante |
| Rotation de la main pincee | Rotation de la scene |
| Main ouverte | Reset / retour |
| Deux mains | Activation du mode 3D |

## EPnP et calibration

Le projet charge `calibration/camera_calibration.npz` si le fichier existe. Il doit contenir:

- `camera_matrix`
- `dist_coeffs`

Sans calibration, l'application utilise une matrice approximative basee sur la resolution webcam. C'est suffisant pour une demonstration visuelle, mais pas pour des mesures fiables. Pour un rendu rigoureux, il faut ajouter une calibration par damier et enregistrer ces deux matrices.

Generer un marqueur ArUco:

```powershell
.\.venv\Scripts\python.exe tools\generate_aruco_marker.py --id 0
```

Imprimer ou afficher `calibration/aruco_4x4_id0.png`, puis le placer face a la webcam.

Calibrer la camera avec un damier 9x6:

```powershell
.\.venv\Scripts\python.exe tools\calibrate_camera.py --cols 9 --rows 6 --square-size 0.025
```

## Limites connues

- La reconnaissance de gestes est heuristique, pas encore apprise par modele.
- Le zoom depend encore de la distance apparente entre les doigts.
- L'objet 3D est une representation Qt 2D isometrique, pas encore un moteur OpenGL complet.
- La pose EPnP est conservee, mais l'application doit encore exploiter `rvec/tvec` pour piloter directement la scene 3D.
