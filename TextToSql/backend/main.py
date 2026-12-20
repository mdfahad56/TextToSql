from collections import defaultdict, deque
from contextlib import asynccontextmanager, closing
from hashlib import sha256
import logging
import os
from pathlib import Path
import re
import secrets
import sqlite3
from threading import Lock, BoundedSemaphore
import time

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from passlib.hash import pbkdf2_sha256
from pydantic import BaseModel, Field

import queries

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DB = Path(os.getenv("DATABASE_PATH", ROOT / "text_to_sql.db")).resolve()
SECURE = os.getenv("APP_ENV", "production") != "development"
COOKIE = "__Host-text2sql" if SECURE else "text2sql_dev"
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
NONCE_COOKIE = COOKIE + "_google"
HASH = pbkdf2_sha256.using(rounds=600000)
DUMMY = HASH.hash(secrets.token_hex())
log = logging.getLogger("uvicorn.error")
slots = BoundedSemaphore(4)
limits = defaultdict(deque)
lock = Lock()


def connect():
    return sqlite3.connect(DB.as_uri() + "?mode=rw", uri=True, timeout=4)


@asynccontextmanager
async def lifespan(app):
    with closing(connect()) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL, password TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            digest TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
            expires INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS google_accounts (
            subject TEXT PRIMARY KEY,
            user_id INTEGER UNIQUE NOT NULL REFERENCES users(id)
        );
        """)
    yield


app = FastAPI(title="Text-to-SQL API", lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 5 or int(size) > 16384:
            return JSONResponse({"detail": "Request too large."}, 413)
        if request.headers.get("x-text2sql") != "1" or request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Request rejected."}, 403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin" if SECURE else "no-referrer-when-downgrade"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; "
        "script-src 'self' https://accounts.google.com/gsi/client; "
        "frame-src https://accounts.google.com/gsi/; connect-src 'self' https://accounts.google.com/gsi/; "
        "style-src 'self' https://fonts.googleapis.com https://accounts.google.com/gsi/style; "
        "font-src 'self' https://fonts.gstatic.com")
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Check the fields and try again."}, 422)


@app.exception_handler(sqlite3.Error)
async def unavailable(request, exc):
    log.error("Database unavailable: %s", type(exc).__name__)
    return JSONResponse({"detail": "Database temporarily unavailable."}, 503)


def throttle(request, group, maximum):
    now = time.monotonic()
    with lock:
        if len(limits) >= 4096:
            for key in list(limits):
                if limits[key][-1] <= now - 60:
                    del limits[key]
            if len(limits) >= 4096:
                raise HTTPException(429, "Server busy. Try again shortly.")
        queue = limits[group, request.client.host if request.client else "unknown"]
        while queue and queue[0] <= now - 60:
            queue.popleft()
        if len(queue) >= maximum:
            raise HTTPException(429, "Too many requests. Try again in a minute.")
        queue.append(now)


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=256)


class Signup(Credentials):
    name: str = Field(max_length=80)


class Question(BaseModel):
    question: str = Field(max_length=1000)


def digest(token):
    return sha256(token.encode()).hexdigest()


def session(request):
    with closing(connect()) as db:
        row = db.execute("""
            SELECT id, name, email FROM users JOIN sessions ON users.id = sessions.user_id
            WHERE digest = ? AND expires > unixepoch()
        """, (digest(request.cookies.get(COOKIE, "")),)).fetchone()
    return dict(zip(("id", "name", "email"), row)) if row else None


@app.get("/api/session")
def current(request: Request):
    return {"user": session(request), "googleClientId": GOOGLE_CLIENT_ID or None,
            "development": not SECURE}


def issue(db, request, response, user_id, name, email):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires <= unixepoch() OR digest = ?",
               (digest(request.cookies.get(COOKIE, "")),))
    db.execute("INSERT INTO sessions VALUES (?, ?, unixepoch()+3600)", (digest(token), user_id))
    db.commit()
    response.set_cookie(COOKIE, token, httponly=True, secure=SECURE, samesite="strict", max_age=3600)
    return {"user": {"id": user_id, "name": name, "email": email}}


class GoogleLogin(BaseModel):
    credential: str = Field(min_length=1, max_length=8192)


@app.post("/api/google/challenge")
def challenge(response: Response):
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(503, "Google sign-in is not configured.")
    nonce = secrets.token_urlsafe(32)
    response.set_cookie(NONCE_COOKIE, nonce, httponly=True, secure=SECURE,
                        samesite="strict", max_age=600)
    return {"nonce": nonce}


@app.post("/api/google")
def google_login(data: GoogleLogin, request: Request, response: Response):
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(503, "Google sign-in is not configured.")
    throttle(request, "google", 10)
    nonce = request.cookies.get(NONCE_COOKIE)
    if not nonce:
        raise HTTPException(401, "Reopen the sign-in window and try again.")
    try:
        claims = id_token.verify_oauth2_token(data.credential, GoogleRequest(), GOOGLE_CLIENT_ID)
    except (ValueError, GoogleAuthError):
        raise HTTPException(401, "Unable to verify your Google sign-in. Please try again.") from None
    subject = claims.get("sub")
    email = (claims.get("email") or "").strip().lower()
    if (not subject or not email or claims.get("email_verified") is not True
            or claims.get("nonce") != nonce):
        raise HTTPException(401, "Google sign-in expired or email unverified. Reopen the window.")

    with closing(connect()) as db:
        db.execute("BEGIN IMMEDIATE")
        user = db.execute("""
            SELECT users.id, users.name, users.email FROM google_accounts
            JOIN users ON users.id = google_accounts.user_id WHERE subject = ?
        """, (subject,)).fetchone()
        if not user:
            if db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                raise HTTPException(409, "Email already registered. Use your original sign-in method.")
            name = (claims.get("name") or email.split("@")[0])[:80]
            # Keep the legacy NOT NULL password column. No usable password is issued.
            row = db.execute("INSERT INTO users(name,email,password) VALUES (?,?,?)",
                             (name, email, DUMMY))
            db.execute("INSERT INTO google_accounts VALUES (?,?)", (subject, row.lastrowid))
            user = (row.lastrowid, name, email)
        response.delete_cookie(NONCE_COOKIE, secure=SECURE, httponly=True, samesite="strict")
        return issue(db, request, response, *user)


@app.post("/api/signup", status_code=201)
def signup(data: Signup, request: Request, response: Response):
    throttle(request, "auth", 10)
    name, email = data.name.strip(), data.email.strip().lower()
    if not name or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "Enter your name and a valid email address.")
    if len(data.password.strip()) < 12:
        raise HTTPException(422, "Use at least 12 characters for your password.")
    with closing(connect()) as db:
        try:
            result = db.execute("INSERT INTO users(name,email,password) VALUES (?,?,?)",
                                (name, email, HASH.hash(data.password)))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "This email is already registered. Sign in instead.")
        return issue(db, request, response, result.lastrowid, name, email)


@app.post("/api/login")
def login(data: Credentials, request: Request, response: Response):
    throttle(request, "auth", 10)
    with closing(connect()) as db:
        user = db.execute("""SELECT id,name,email,password FROM users WHERE email=?
                          AND NOT EXISTS (SELECT 1 FROM google_accounts WHERE user_id=users.id)""",
                          (data.email.strip().lower(),)).fetchone()
        if not HASH.verify(data.password, user[3] if user else DUMMY) or not user:
            raise HTTPException(401, "Incorrect email or password.")
        return issue(db, request, response, *user[:3])


@app.post("/api/logout")
def logout(request: Request, response: Response):
    with closing(connect()) as db:
        db.execute("DELETE FROM sessions WHERE digest=?", (digest(request.cookies.get(COOKIE, "")),))
        db.commit()
    response.delete_cookie(COOKIE, secure=SECURE, httponly=True, samesite="strict")
    return {"user": None}


@app.post("/api/query")
def query(data: Question, request: Request):
    if not session(request):
        raise HTTPException(401, "Sign in again to run your question.")
    throttle(request, "query", 12)
    question = data.question.strip()
    if not question:
        raise HTTPException(422, "Enter a question.")
    key = os.getenv("GEMINI_API_KEY")
    if not key or not slots.acquire(blocking=False):
        raise HTTPException(503, "Query service unavailable. Please try again later.")
    try:
        try:
            sql = queries.generate(question, key, os.getenv("GEMINI_MODEL", "gemini-3.5-flash"))
        except Exception as exc:
            log.warning("Generation failed: %s", type(exc).__name__)
            raise HTTPException(502, "Could not generate SQL. Please try again.") from None
        try:
            return queries.execute(DB, sql)
        except (sqlite3.Error, ValueError, OverflowError):
            raise HTTPException(422, "Try a simpler read-only question about the available data.") from None
    finally:
        slots.release()


@app.get("/api/health")
def health():
    with closing(connect()) as db:
        for table, fields in queries.TABLES.items():
            db.execute(f"SELECT {', '.join(fields.split())} FROM {table} LIMIT 0")
    return {"status": "ok"}


dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
