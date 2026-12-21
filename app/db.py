import hashlib
import json
import os
import secrets
import threading
import time
from collections import defaultdict

from cryptography.fernet import Fernet
from sqlalchemy import (
    JSON,
    Column,
    Float,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.orm.attributes import flag_modified


def digest(*parts):
    return hashlib.sha256(
        json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


url = (
    os.getenv("DATABASE_URL", "sqlite:///pilot.db")
    .replace("postgres://", "postgresql://")
    .replace("postgresql://", "postgresql+psycopg://")
)
if os.getenv("RENDER") == "true" and not url.startswith("postgresql+psycopg://"):
    raise RuntimeError("Render requires a private PostgreSQL DATABASE_URL")
# Transaction poolers can switch physical connections between statements.
connect_args = (
    {"prepare_threshold": None} if url.startswith("postgresql+psycopg://") else {}
)
engine = create_engine(
    url, hide_parameters=True, pool_pre_ping=True, connect_args=connect_args
)
Session = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()
locks = defaultdict(threading.RLock)


def cipher():
    return Fernet(os.environ["APP_KEY"])


class Case(Base):
    __tablename__ = "cases"
    id = Column(String, primary_key=True, default=lambda: secrets.token_urlsafe(32))
    tenant = Column(String)
    ndr = Column(String)
    awb = Column(String)
    contact = Column(String, index=True)
    secret = Column(String)
    created = Column(Float, default=time.time)
    data = Column(JSON)
    __table_args__ = (UniqueConstraint("tenant", "ndr"),)

    def event(self, kind, value=""):
        self.data["events"].append(dict(at=time.time(), kind=kind, value=value))
        flag_modified(self, "data")


class Intent(Base):
    __tablename__ = "write_intent"
    key = Column(String, primary_key=True)
    case = Column(String)
    shipment = Column(String)
    action = Column(String)
    revision = Column(Integer)
    payload = Column(JSON)
    status = Column(String, default="pending")
    attempts = Column(Integer, default=0)
    due = Column(Float, default=time.time)


class Block(Base):
    __tablename__ = "blocks"
    contact = Column(String, primary_key=True)
