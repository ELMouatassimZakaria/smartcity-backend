import time

from .config import settings

# Classes COCO considérées comme des véhicules
VEHICLES = {"car", "truck", "bus", "motorcycle", "bicycle"}

# Mémoire anti-spam : (camera_id, type) -> dernier instant d'émission
_last_emit: dict = {}


def _cooldown_ok(camera_id: int, event_type: str) -> bool:
    """Évite de générer la même alerte à chaque image."""
    key = (camera_id, event_type)
    now = time.time()
    if now - _last_emit.get(key, 0) >= settings.alert_cooldown_seconds:
        _last_emit[key] = now
        return True
    return False


def evaluate(detections: list, camera) -> list:
    """
    Transforme une liste de détections YOLO en événements métier.

    detections : liste de dicts {'label': str, 'conf': float, 'box': [x1,y1,x2,y2]}
    Retourne   : liste de dicts {'type','severity','count','details'}
    """
    persons = [d for d in detections if d["label"] == "person"]
    vehicles = [d for d in detections if d["label"] in VEHICLES]
    events = []

    # 1) Congestion : trop de véhicules
    if len(vehicles) >= settings.congestion_vehicles and _cooldown_ok(camera.id, "congestion"):
        events.append({
            "type": "congestion",
            "severity": "medium",
            "count": len(vehicles),
            "details": f"{len(vehicles)} véhicules détectés",
        })

    # 2) Attroupement : trop de personnes
    if len(persons) >= settings.crowd_persons and _cooldown_ok(camera.id, "attroupement"):
        severity = "high" if len(persons) >= settings.crowd_persons * 2 else "medium"
        events.append({
            "type": "attroupement",
            "severity": severity,
            "count": len(persons),
            "details": f"{len(persons)} personnes regroupées",
        })

    # 3) Intrusion : présence humaine dans une caméra marquée "zone interdite"
    if camera.restricted and len(persons) >= 1 and _cooldown_ok(camera.id, "intrusion"):
        events.append({
            "type": "intrusion",
            "severity": "high",
            "count": len(persons),
            "details": "Présence détectée en zone interdite",
        })

    return events
