"""
Initialisation de la base de données SQLite via SQLAlchemy.
Fournit l'engine, la session factory et la fonction d'init.
"""

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base
from src.utils.paths import get_app_data_dir

# Base SQLite dans %APPDATA%/EPP_Tester_Platform/ — persiste entre les sessions
DB_PATH = get_app_data_dir() / "epp_tester.db"
_engine: Engine | None = None
_SessionLocal: sessionmaker | None = None


def init_db(db_path: Path = DB_PATH) -> Engine:
    """Initialise l'engine SQLite et crée toutes les tables si nécessaire.

    Applique aussi les migrations incrémentales (ALTER TABLE) pour les
    colonnes ajoutées après la création initiale de la base.

    Args:
        db_path: chemin vers le fichier SQLite (défaut : epp_tester.db)

    Returns:
        L'engine SQLAlchemy configuré.
    """
    global _engine, _SessionLocal

    url = f"sqlite:///{db_path}"
    _engine = create_engine(url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(_engine)
    _run_migrations(_engine)
    _SessionLocal = sessionmaker(bind=_engine, autocommit=False, autoflush=False)
    return _engine


def _run_migrations(engine: Engine) -> None:
    """Applique les migrations SQLite incrémentales (ADD COLUMN idempotent).

    SQLite ne supporte pas DROP COLUMN ni MODIFY COLUMN, mais ADD COLUMN
    est idempotent via la détection préalable des colonnes existantes.
    """
    migrations = [
        # RFC 3915 — rôle EPP sur le profil (registrar / registry)
        ("epp_profiles", "role", "VARCHAR(20) NOT NULL DEFAULT 'registrar'"),
        # RFC 3915 — statut RGP actif lors de la commande
        ("session_logs", "rgp_status", "VARCHAR(200)"),
        # Timeout socket configurable par profil (secondes)
        ("epp_profiles", "timeout", "INTEGER NOT NULL DEFAULT 30"),
        # Intervalle keepalive configurable par profil (secondes, 0 = désactivé)
        ("epp_profiles", "keepalive_interval", "INTEGER NOT NULL DEFAULT 60"),
    ]
    with engine.connect() as conn:
        for table, column, col_def in migrations:
            existing = {
                row[1]
                for row in conn.execute(
                    __import__("sqlalchemy").text(f"PRAGMA table_info({table})")
                )
            }
            if column not in existing:
                conn.execute(
                    __import__("sqlalchemy").text(
                        f"ALTER TABLE {table} ADD COLUMN {column} {col_def}"
                    )
                )
        conn.commit()


def get_engine() -> Engine:
    """Retourne l'engine courant (init_db doit avoir été appelé)."""
    if _engine is None:
        raise RuntimeError("Base de données non initialisée — appelez init_db() d'abord.")
    return _engine


def get_session() -> Session:
    """Retourne une nouvelle session SQLAlchemy."""
    if _SessionLocal is None:
        raise RuntimeError("Base de données non initialisée — appelez init_db() d'abord.")
    return _SessionLocal()


def session_scope() -> Generator[Session, None, None]:
    """Context manager pour une session avec commit/rollback automatique.

    Usage::
        with session_scope() as session:
            session.add(profile)
    """
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
