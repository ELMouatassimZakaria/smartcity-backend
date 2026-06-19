from sqlmodel import SQLModel, Session, create_engine

from .config import settings

engine = create_engine(
    settings.database_url,
    echo=False,
    connect_args={"check_same_thread": False},  # nécessaire pour SQLite + threads
)


def init_db() -> None:
    """Crée les tables si elles n'existent pas encore."""
    SQLModel.metadata.create_all(engine)


def get_session():
    """Dépendance FastAPI : fournit une session de base de données."""
    with Session(engine) as session:
        yield session
