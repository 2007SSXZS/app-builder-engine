#!/usr/bin/env python3

import argparse
import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


PLAN_LIMITS = {
    "free": {"projects": -1, "builds": -1, "messages": -1, "hosting": True},
}


class EngineStore:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.path), check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self._create_schema()

    def _create_schema(self) -> None:
        with self.lock, self.connection:
            self.connection.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL UNIQUE,
                    password_salt TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    plan TEXT NOT NULL DEFAULT 'free',
                    created_at INTEGER NOT NULL DEFAULT (unixepoch())
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    created_at INTEGER NOT NULL DEFAULT (unixepoch()),
                    FOREIGN KEY(user_id) REFERENCES users(id)
                );
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    package_name TEXT NOT NULL,
                    template TEXT NOT NULL,
                    spec TEXT NOT NULL,
                    created_at INTEGER NOT NULL DEFAULT (unixepoch()),
                    FOREIGN KEY(user_id) REFERENCES users(id)
                );
                CREATE TABLE IF NOT EXISTS usage (
                    user_id INTEGER PRIMARY KEY,
                    builds INTEGER NOT NULL DEFAULT 0,
                    messages INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                );
            """)

    @staticmethod
    def password(email: str, password: str) -> tuple[str, str]:
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", f"{email}:{password}".encode("utf-8"),
            salt.encode("ascii"), 210_000,
        ).hex()
        return salt, digest

    @staticmethod
    def verify(email: str, password: str, salt: str, expected: str) -> bool:
        digest = hashlib.pbkdf2_hmac(
            "sha256", f"{email}:{password}".encode("utf-8"),
            salt.encode("ascii"), 210_000,
        ).hex()
        return hmac.compare_digest(digest, expected)

    def register(self, email: str, password: str) -> dict:
        email = email.strip().lower()
        if "@" not in email or len(password) < 10:
            raise ValueError("Enter a valid email and a password of at least 10 characters")
        salt, digest = self.password(email, password)
        with self.lock, self.connection:
            try:
                cursor = self.connection.execute(
                    "INSERT INTO users(email,password_salt,password_hash) VALUES(?,?,?)",
                    (email, salt, digest),
                )
                user_id = cursor.lastrowid
                self.connection.execute("INSERT INTO usage(user_id) VALUES(?)", (user_id,))
            except sqlite3.IntegrityError as error:
                raise ValueError("Email is already registered") from error
        return self.issue_session(user_id)

    def login(self, email: str, password: str) -> dict:
        email = email.strip().lower()
        with self.lock:
            user = self.connection.execute(
                "SELECT * FROM users WHERE email=?", (email,)
            ).fetchone()
        if not user or not self.verify(email, password, user["password_salt"], user["password_hash"]):
            raise ValueError("Invalid email or password")
        return self.issue_session(user["id"])

    def issue_session(self, user_id: int) -> dict:
        token = secrets.token_urlsafe(32)
        with self.lock, self.connection:
            self.connection.execute(
                "INSERT INTO sessions(token,user_id) VALUES(?,?)",
                (token, user_id),
            )
            user = self.connection.execute(
                "SELECT id,email,plan FROM users WHERE id=?", (user_id,)
            ).fetchone()
        return {"token": token, "user": dict(user)}

    def authenticate(self, authorization: str) -> sqlite3.Row | None:
        if not authorization.startswith("Bearer "):
            return None
        token = authorization[7:].strip()
        with self.lock:
            return self.connection.execute(
                "SELECT u.id,u.email,u.plan FROM sessions s "
                "JOIN users u ON u.id=s.user_id WHERE s.token=?",
                (token,),
            ).fetchone()

    def create_project(self, user_id: int, spec: dict) -> dict:
        name = str(spec.get("name", "")).strip()[:50]
        package_name = spec.get("package_name", "")
        template = str(spec.get("template", "welcome"))[:40]
        if not name or not package_name:
            raise ValueError("Project name and package name are required")
        import re
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+", package_name):
            raise ValueError("Invalid Android package name")
        with self.lock:
            count = self.connection.execute(
                "SELECT COUNT(*) FROM projects WHERE user_id=?", (user_id,)
            ).fetchone()[0]
            user = self.connection.execute(
                "SELECT plan FROM users WHERE id=?", (user_id,)
            ).fetchone()
        limit = PLAN_LIMITS.get(user["plan"], PLAN_LIMITS["free"])["projects"]
        if limit >= 0 and count >= limit:
            raise ValueError("Project limit reached for this plan")
        project_id = secrets.token_urlsafe(16)
        with self.lock, self.connection:
            self.connection.execute(
                "INSERT INTO projects(id,user_id,name,package_name,template,spec) "
                "VALUES(?,?,?,?,?,?)",
                (project_id, user_id, name, package_name, template, json.dumps(spec, ensure_ascii=False)),
            )
        return self.project(project_id, user_id)

    def project(self, project_id: str, user_id: int) -> dict | None:
        with self.lock:
            row = self.connection.execute(
                "SELECT id,name,package_name,template,spec,created_at "
                "FROM projects WHERE id=? AND user_id=?",
                (project_id, user_id),
            ).fetchone()
        if not row:
            return None
        result = dict(row)
        result["spec"] = json.loads(result["spec"])
        return result

    def consume(self, user_id: int, kind: str) -> dict:
        if kind not in {"builds", "messages"}:
            raise ValueError("Unknown usage type")
        with self.lock:
            user = self.connection.execute(
                "SELECT plan FROM users WHERE id=?", (user_id,)
            ).fetchone()
            usage = self.connection.execute(
                "SELECT builds,messages FROM usage WHERE user_id=?", (user_id,)
            ).fetchone()
        limit = PLAN_LIMITS.get(user["plan"], PLAN_LIMITS["free"])[kind]
        if limit >= 0 and usage[kind] >= limit:
            raise ValueError("Usage limit reached for this plan")
        with self.lock, self.connection:
            self.connection.execute(
                f"UPDATE usage SET {kind}={kind}+1 WHERE user_id=?",
                (user_id,),
            )
        with self.lock:
            updated = self.connection.execute(
                "SELECT builds,messages FROM usage WHERE user_id=?", (user_id,)
            ).fetchone()
        return dict(updated)


class EngineHandler(BaseHTTPRequestHandler):
    server_version = "AppBuilderEngine/1.0"

    @property
    def store(self) -> EngineStore:
        return self.server.store

    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 100_000:
            raise ValueError("Request body is too large")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def authenticated_user(self) -> sqlite3.Row | None:
        return self.store.authenticate(self.headers.get("Authorization", ""))

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/health":
            self.send_json(200, {"status": "ok", "service": "app-builder-engine"})
            return
        user = self.authenticated_user()
        if path.startswith("/api/v1/projects/") and user:
            project_id = path.rsplit("/", 1)[1]
            project = self.store.project(project_id, user["id"])
            self.send_json(200, project) if project else self.send_json(404, {"error": "Project not found"})
            return
        self.send_json(401, {"error": "Authentication required"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            body = self.read_json()
            if path == "/api/v1/auth/register":
                self.send_json(201, self.store.register(body["email"], body["password"]))
                return
            if path == "/api/v1/auth/login":
                self.send_json(200, self.store.login(body["email"], body["password"]))
                return

            user = self.authenticated_user()
            if not user:
                self.send_json(401, {"error": "Authentication required"})
                return
            if path == "/api/v1/projects":
                project = self.store.create_project(user["id"], body)
                self.send_json(201, project)
                return
            if path == "/api/v1/usage/build":
                self.send_json(200, self.store.consume(user["id"], "builds"))
                return
            if path == "/api/v1/usage/message":
                self.send_json(200, self.store.consume(user["id"], "messages"))
                return
            self.send_json(404, {"error": "Route not found"})
        except (json.JSONDecodeError, KeyError, ValueError) as error:
            self.send_json(400, {"error": str(error)})

    def log_message(self, format: str, *args) -> None:
        return


def run(host: str, port: int, database: str) -> None:
    server = ThreadingHTTPServer((host, port), EngineHandler)
    server.store = EngineStore(database)
    print(f"App Builder Engine API listening on http://{host}:{port}")
    server.serve_forever()


def parse_args() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="App Builder Engine API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--database", default="engine.db")
    return parser


if __name__ == "__main__":
    arguments = parse_args().parse_args()
    run(arguments.host, arguments.port, arguments.database)
