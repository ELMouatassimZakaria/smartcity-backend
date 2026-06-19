import asyncio
import os
import time
from datetime import datetime

import cv2
from sqlmodel import Session, select
from ultralytics import YOLO

from . import events
from .config import settings
from .database import engine
from .models import Alert, Camera


class Detector:
    """
    Lit le flux vidéo, exécute YOLO, applique les règles métier,
    enregistre les alertes et les diffuse en temps réel via `broadcast`.
    """

    def __init__(self, broadcast):
        self.broadcast = broadcast  # coroutine async(message: dict)
        self.model = None
        self.cap = None
        self.running = False

    # ----- ouverture de la source vidéo -----
    def _open_source(self):
        src = settings.video_source
        source = int(src) if src.isdigit() else src
        if self.cap is not None:
            self.cap.release()
        self.cap = cv2.VideoCapture(source)

    def _get_camera(self):
        with Session(engine) as session:
            return session.exec(select(Camera)).first()

    # ----- boucle principale -----
    async def start(self):
        loop = asyncio.get_event_loop()
        os.makedirs(settings.storage_dir, exist_ok=True)

        # Chargement du modèle (bloquant -> dans un thread)
        self.model = await loop.run_in_executor(None, YOLO, settings.yolo_model)
        await loop.run_in_executor(None, self._open_source)

        camera = self._get_camera()
        if camera is None:
            return  # aucune caméra en base, on s'arrête

        self.running = True
        frame_id = 0

        while self.running:
            ok, frame = await loop.run_in_executor(None, self.cap.read)
            if not ok:
                # flux interrompu : on tente de rouvrir (utile en RTSP)
                await asyncio.sleep(0.5)
                await loop.run_in_executor(None, self._open_source)
                continue

            frame_id += 1
            if frame_id % settings.frame_skip != 0:
                continue

            results = await loop.run_in_executor(
                None, lambda f=frame: self.model(f, conf=settings.conf_threshold, verbose=False)
            )
            detections = self._parse(results)

            for event in events.evaluate(detections, camera):
                await self._handle_event(event, results, camera)

            await asyncio.sleep(0)  # rend la main à l'event loop

    # ----- conversion des résultats YOLO -----
    def _parse(self, results):
        result = results[0]
        names = result.names
        parsed = []
        for box in result.boxes:
            cls = int(box.cls[0])
            parsed.append({
                "label": names[cls],
                "conf": float(box.conf[0]),
                "box": [float(v) for v in box.xyxy[0]],
            })
        return parsed

    # ----- création + diffusion d'une alerte -----
    async def _handle_event(self, event, results, camera):
        loop = asyncio.get_event_loop()
        timestamp = datetime.utcnow()

        # Image annotée (boîtes dessinées par YOLO)
        annotated = results[0].plot()
        filename = f"{camera.id}_{event['type']}_{int(time.time() * 1000)}.jpg"
        path = os.path.join(settings.storage_dir, filename)
        await loop.run_in_executor(None, cv2.imwrite, path, annotated)

        alert = Alert(
            camera_id=camera.id,
            type=event["type"],
            severity=event["severity"],
            count=event["count"],
            timestamp=timestamp,
            image_path=path,
            details=event["details"],
        )
        with Session(engine) as session:
            session.add(alert)
            session.commit()
            session.refresh(alert)
            payload = {
                "id": alert.id,
                "camera_id": alert.camera_id,
                "camera": camera.name,
                "type": alert.type,
                "severity": alert.severity,
                "count": alert.count,
                "timestamp": alert.timestamp.isoformat(),
                "details": alert.details,
                "image_url": f"/alerts/{alert.id}/image",
            }
        await self.broadcast(payload)

    def stop(self):
        self.running = False
        if self.cap is not None:
            self.cap.release()
