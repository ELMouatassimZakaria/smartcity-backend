# Backend — Surveillance urbaine intelligente

API du système Smart City : capture vidéo → détection YOLO → alertes temps réel.

## Stack
FastAPI · YOLOv8 (ultralytics) · OpenCV · SQLite (SQLModel) · WebSocket · JWT

---

## 1. Prérequis
- **Python 3.10 ou plus**
- Une webcam (ou une caméra IP / un téléphone avec l'appli « IP Webcam »)

## 2. Installation

```bash
# Créer un environnement virtuel
python -m venv venv

# L'activer
# Windows :
venv\Scripts\activate
# macOS / Linux :
source venv/bin/activate

# Installer les dépendances
pip install -r requirements.txt
```

> Au premier lancement, YOLO télécharge automatiquement le modèle `yolov8n.pt` (~6 Mo).

## 3. Configuration

```bash
# Copier le modèle de configuration
cp .env.example .env      # (Windows : copy .env.example .env)
```

Puis ouvrir `.env` et, au minimum :
- choisir une `SECRET_KEY`,
- régler `VIDEO_SOURCE` (`0` = webcam, ou l'URL RTSP/HTTP de la caméra).

## 4. Lancement

```bash
uvicorn app.main:app --reload
```

- API : http://localhost:8000
- **Documentation interactive (à montrer au jury !)** : http://localhost:8000/docs

La détection démarre automatiquement avec le serveur.

---

## Compte de test
| Utilisateur | Mot de passe |
|-------------|--------------|
| `admin`     | `admin123`   |

## Principales routes
| Méthode | Route | Description |
|---------|-------|-------------|
| POST | `/auth/login` | Connexion → renvoie un token JWT |
| GET  | `/alerts` | Liste des alertes (filtres `?type=` `?severity=`) |
| GET  | `/alerts/{id}/image` | Image annotée de l'alerte |
| GET  | `/stats` | Compteurs des dernières 24 h |
| GET  | `/cameras` | Liste des caméras (pour la carte) |
| WS   | `/ws/alerts` | Flux temps réel des nouvelles alertes |

## Événements détectés
- **congestion** — nombre de véhicules ≥ seuil
- **attroupement** — nombre de personnes ≥ seuil
- **intrusion** — présence humaine sur une caméra marquée « zone interdite »

Les seuils se règlent dans `.env`.

---

## Tester rapidement (sans Flutter)
1. Lancer le serveur, ouvrir `/docs`.
2. `POST /auth/login` avec `admin` / `admin123`, copier le token.
3. Cliquer sur « Authorize » en haut, coller le token.
4. Se placer devant la webcam à plusieurs (ou filmer une rue) → les alertes apparaissent dans `GET /alerts`.

## Notes
- La base SQLite (`smartcity.db`) et le dossier `storage/` se créent tout seuls.
- N'ajoutez pas `.env`, `venv/`, `smartcity.db` ni `storage/` à Git.
