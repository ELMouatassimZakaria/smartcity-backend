from datetime import datetime
from typing import Optional

from sqlmodel import SQLModel, Field


# ---------- Tables ----------

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    hashed_password: str
    role: str = "agent"  # agent | admin


class Camera(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    location: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    restricted: bool = False  # True => toute présence humaine déclenche une "intrusion"


class Alert(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    camera_id: int = Field(foreign_key="camera.id")
    type: str            # congestion | intrusion | attroupement
    severity: str        # low | medium | high
    count: int = 0
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    image_path: Optional[str] = None
    details: str = ""


# ---------- Schémas (non persistés) ----------

class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(SQLModel):
    username: str
    password: str
