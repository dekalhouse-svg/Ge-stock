import os
import re
import hmac
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt
import psycopg
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pwdlib import PasswordHash

DATABASE_URL = os.getenv("DATABASE_URL", "")
JWT_SECRET = os.getenv("JWT_SECRET", "")
REGISTRATION_KEY = os.getenv("REGISTRATION_KEY", "")
CORS_ORIGINS = [x.strip() for x in os.getenv("CORS_ORIGINS", "https://kipato.onrender.com").split(",") if x.strip()]
password_hasher = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)

app = FastAPI(title="Kipato private sync API", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

def require_config():
    if not DATABASE_URL or not JWT_SECRET or not REGISTRATION_KEY:
        raise HTTPException(status_code=503, detail="Configuration du serveur incomplète. Réessayez plus tard.")

def connect():
    require_config()
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10)

def issue_token(account_id: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": account_id, "iat": now, "exp": now + timedelta(days=30)}, JWT_SECRET, algorithm="HS256")

def account_payload(row):
    return {"id": str(row["id"]), "email": row["email"]}

class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=200)

class RegisterInput(Credentials):
    password: str = Field(min_length=6, max_length=6, pattern=r"^\\d{6}$")
    setup_key: str = Field(min_length=16, max_length=256)

class SyncChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=8, max_length=100)
    store: Literal["daily", "cash", "debts", "payments", "notes"]
    record_id: str = Field(min_length=1, max_length=160)
    action: Literal["put", "delete"]
    payload: dict | None = None
    updated_at: int = Field(ge=0)

class SyncInput(BaseModel):
    changes: list[SyncChange] = Field(default_factory=list, max_length=400)

def current_account(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not credentials:
        raise HTTPException(status_code=401, detail="Connectez-vous pour synchroniser.")
    try:
        claims = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"], options={"require": ["sub", "exp"]})
        account_id = claims["sub"]
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Session expirée. Reconnectez-vous.")
    with connect() as conn:
        row = conn.execute("SELECT id, email FROM kipato_account WHERE id = %s", (account_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Compte introuvable.")
    return row

@app.get("/healthz")
def health():
    configured = bool(DATABASE_URL and JWT_SECRET and REGISTRATION_KEY)
    if configured:
        with connect() as conn:
            conn.execute("SELECT 1")
    return {"ok": True, "configured": configured, "service": "kipato-sync"}

@app.post("/auth/register")
def register(data: RegisterInput):
    require_config()
    if not hmac.compare_digest(data.setup_key, REGISTRATION_KEY):
        raise HTTPException(status_code=403, detail="Code d’activation incorrect.")
    email = data.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(status_code=422, detail="Adresse e-mail invalide.")
    hashed = password_hasher.hash(data.password)
    try:
        with connect() as conn:
            with conn.transaction():
                existing = conn.execute("SELECT id FROM kipato_account LIMIT 1").fetchone()
                if existing:
                    raise HTTPException(status_code=409, detail="Le compte personnel existe déjà. Connectez-vous.")
                row = conn.execute(
                    "INSERT INTO kipato_account (email, password_hash) VALUES (%s, %s) RETURNING id, email",
                    (email, hashed),
                ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Ce compte existe déjà.")
    return {"access_token": issue_token(str(row["id"])), "token_type": "bearer", "account": account_payload(row)}

@app.post("/auth/login")
def login(data: Credentials):
    require_config()
    email = data.email.strip().lower()
    with connect() as conn:
        row = conn.execute("SELECT id, email, password_hash FROM kipato_account WHERE email = %s", (email,)).fetchone()
    if not row or not password_hasher.verify(data.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Adresse e-mail ou mot de passe incorrect.")
    return {"access_token": issue_token(str(row["id"])), "token_type": "bearer", "account": account_payload(row)}

@app.post("/sync")
def sync(data: SyncInput, account=Depends(current_account)):
    acknowledged = []
    with connect() as conn:
        with conn.transaction():
            for change in data.changes:
                if change.action == "put":
                    if not change.payload or str(change.payload.get("id", "")) != change.record_id:
                        raise HTTPException(status_code=422, detail="Enregistrement de synchronisation invalide.")
                receipt = conn.execute(
                    "INSERT INTO kipato_sync_receipts (change_id) VALUES (%s) ON CONFLICT DO NOTHING RETURNING change_id",
                    (change.id,),
                ).fetchone()
                if receipt:
                    conn.execute(
                        """INSERT INTO kipato_sync_records (store, record_id, payload, deleted, updated_at)
                           VALUES (%s, %s, %s, %s, %s)
                           ON CONFLICT (store, record_id) DO UPDATE SET
                             payload = EXCLUDED.payload,
                             deleted = EXCLUDED.deleted,
                             updated_at = EXCLUDED.updated_at
                           WHERE kipato_sync_records.updated_at <= EXCLUDED.updated_at""",
                        (change.store, change.record_id, Jsonb(change.payload) if change.payload is not None else None,
                         change.action == "delete", change.updated_at),
                    )
                acknowledged.append(change.id)
            records = conn.execute(
                "SELECT store, record_id, payload, deleted, updated_at FROM kipato_sync_records ORDER BY updated_at"
            ).fetchall()
    return {"acknowledged_ids": acknowledged, "records": records, "server_time": int(datetime.now(timezone.utc).timestamp() * 1000)}
