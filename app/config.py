from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration chargée depuis le fichier .env (ou variables d'environnement)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Sécurité / JWT
    secret_key: str = "change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 120

    # Source vidéo : "0" pour la webcam, ou une URL RTSP/HTTP
    video_source: str = "0"
    yolo_model: str = "yolov8n.pt"
    conf_threshold: float = 0.4
    frame_skip: int = 2

    # Règles métier
    congestion_vehicles: int = 6
    crowd_persons: int = 5
    alert_cooldown_seconds: int = 15

    # Stockage
    storage_dir: str = "storage"
    database_url: str = "sqlite:///./smartcity.db"


settings = Settings()
