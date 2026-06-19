import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import Depends, FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from . import auth
from .database import engine, get_session, init_db
from .detection import Detector
from .models import Alert, Camera, LoginRequest, Token, User


# ---------- WebSocket : gestion des clients connectés ----------

class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()
detector = Detector(manager.broadcast)


# ---------- Données initiales ----------

def seed():
    with Session(engine) as session:
        if not session.exec(select(User)).first():
            session.add(User(
                username="admin",
                hashed_password=auth.hash_password("admin123"),
                role="admin",
            ))
        if not session.exec(select(Camera)).first():
            session.add(Camera(name="Caméra Centre-ville", location="Place principale",
                               latitude=36.8065, longitude=10.1815, restricted=False))
            session.add(Camera(name="Caméra Entrepôt", location="Zone industrielle",
                               latitude=36.8100, longitude=10.1900, restricted=True))
        session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed()
    task = asyncio.create_task(detector.start())
    yield
    detector.stop()
    task.cancel()


app = FastAPI(title="Smart City Surveillance API", lifespan=lifespan)

# CORS large pour le développement (à restreindre en production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Routes ----------

@app.post("/auth/login", response_model=Token)
def login(data: LoginRequest, session: Session = Depends(get_session)):
    user = auth.authenticate(session, data.username, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Identifiants invalides")
    token = auth.create_access_token({"sub": user.username, "role": user.role})
    return Token(access_token=token)


@app.get("/alerts")
def list_alerts(
    event_type: str | None = Query(None, alias="type"),
    severity: str | None = None,
    limit: int = 100,
    session: Session = Depends(get_session),
    user: User = Depends(auth.get_current_user),
):
    query = select(Alert).order_by(Alert.timestamp.desc())
    if event_type:
        query = query.where(Alert.type == event_type)
    if severity:
        query = query.where(Alert.severity == severity)
    alerts = session.exec(query.limit(limit)).all()
    cameras = {c.id: c.name for c in session.exec(select(Camera)).all()}
    return [{
        "id": a.id,
        "camera_id": a.camera_id,
        "camera": cameras.get(a.camera_id, ""),
        "type": a.type,
        "severity": a.severity,
        "count": a.count,
        "timestamp": a.timestamp.isoformat(),
        "details": a.details,
        "image_url": f"/alerts/{a.id}/image",
    } for a in alerts]


@app.get("/alerts/{alert_id}/image")
def alert_image(alert_id: int, session: Session = Depends(get_session)):
    alert = session.get(Alert, alert_id)
    if not alert or not alert.image_path:
        raise HTTPException(status_code=404, detail="Image introuvable")
    return FileResponse(alert.image_path)


@app.get("/stats")
def stats(session: Session = Depends(get_session), user: User = Depends(auth.get_current_user)):
    since = datetime.utcnow() - timedelta(hours=24)
    alerts = session.exec(select(Alert).where(Alert.timestamp >= since)).all()
    by_type: dict = {}
    by_severity: dict = {}
    for a in alerts:
        by_type[a.type] = by_type.get(a.type, 0) + 1
        by_severity[a.severity] = by_severity.get(a.severity, 0) + 1
    return {
        "total_24h": len(alerts),
        "by_type": by_type,
        "by_severity": by_severity,
    }


@app.get("/cameras")
def cameras(session: Session = Depends(get_session), user: User = Depends(auth.get_current_user)):
    return session.exec(select(Camera)).all()


@app.websocket("/ws/alerts")
async def ws_alerts(ws: WebSocket):
    # Pour un vrai déploiement : valider un token passé en query (?token=...).
    await manager.connect(ws)
    try:
        while True:
            await ws.receive_text()  # garde la connexion ouverte
    except WebSocketDisconnect:
        manager.disconnect(ws)
