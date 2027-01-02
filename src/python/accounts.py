"""Dependency-free account, email-token, and CGI session services."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path
import secrets
import smtplib
import sqlite3
import ssl
from email.message import EmailMessage
from typing import Any
from urllib.parse import urlencode


SESSION_SECONDS = 60 * 60


def environment_setting(name: str, default: str = "") -> str:
    """Read an app setting through standard or suEXEC-safe CGI names."""
    for candidate in (name, f"SSL_{name}", f"REDIRECT_{name}", f"REDIRECT_SSL_{name}"):
        value = os.environ.get(candidate)
        if value is not None:
            return value
    return default
TOKEN_SECONDS = 15 * 60
OTP_ATTEMPT_LIMIT = 5
OTP_DIGITS = 9
SCRYPT_N = 2**15
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_MAXMEM = 64 * 1024 * 1024
DUMMY_PASSWORD_HASH = (
    f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${'00' * 16}$"
    "ebb7413c2a18894b9fa3a0621dcb53dc6bdfb8b810a9526912a65455b8e1ca70"
    "3ba50ce4701fc617c7fa5b553d197a1de1106b425ae23f230905885348e538f7"
)
DUMMY_OTP_HASH = "dd36b02ab33f53f938d1294212d9eac3915ddbe4825689b673e3941636055f83"
RECOVERY_LIMITS = {
    "cookie": (5, 60 * 60),
    "email": (5, 60 * 60),
    "ip": (20, 60 * 60),
}
OTP_LIMITS = {"cookie": (10, 60 * 60), "ip": (80, 60 * 60)}
LOGIN_LIMITS = {"cookie": (10, 60 * 60), "ip": (30, 60 * 60)}
LOGIN_BLOCK_SECONDS = 60 * 60
SECURITY_EVENT_RETENTION_SECONDS = 90 * 24 * 60 * 60


def now_ts() -> float:
    return datetime.now(timezone.utc).timestamp()


def iso_time(timestamp: float | None = None) -> str:
    value = datetime.fromtimestamp(timestamp or now_ts(), timezone.utc)
    return value.isoformat(timespec="seconds")


def normalize_email(email: str) -> str:
    return " ".join(email.strip().split()).casefold()


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Choose a password with at least 12 characters.")
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=64,
        maxmem=SCRYPT_MAXMEM,
    )
    return "scrypt${}${}${}${}${}".format(
        SCRYPT_N,
        SCRYPT_R,
        SCRYPT_P,
        salt.hex(),
        derived.hex(),
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_hex, digest_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
            maxmem=SCRYPT_MAXMEM,
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def connect(database: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database, timeout=10, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 10000")
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL);"
        "INSERT INTO schema_version(version) SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM schema_version);"
        "CREATE TABLE IF NOT EXISTS accounts ("
        "id INTEGER PRIMARY KEY, username TEXT NOT NULL, username_norm TEXT NOT NULL UNIQUE, "
        "email TEXT NOT NULL, email_norm TEXT NOT NULL UNIQUE, password_hash TEXT, "
        "workspace_id TEXT NOT NULL UNIQUE, verified_at TEXT, created_at TEXT NOT NULL, "
        "disabled_at TEXT, password_reset_count INTEGER NOT NULL DEFAULT 0);"
        "CREATE TABLE IF NOT EXISTS auth_sessions ("
        "token_hash TEXT PRIMARY KEY, principal TEXT NOT NULL, user_id INTEGER, "
        "workspace_id TEXT NOT NULL, credential_version TEXT, created_at REAL NOT NULL, "
        "last_activity REAL NOT NULL, expires_at REAL NOT NULL, revoked_at REAL, "
        "FOREIGN KEY(user_id) REFERENCES accounts(id));"
        "CREATE INDEX IF NOT EXISTS auth_sessions_user_idx ON auth_sessions(user_id);"
        "CREATE TABLE IF NOT EXISTS logons ("
        "id INTEGER PRIMARY KEY, principal TEXT NOT NULL, user_id INTEGER, "
        "session_hash TEXT NOT NULL UNIQUE, started_at REAL NOT NULL, "
        "last_activity REAL NOT NULL, expires_at REAL NOT NULL, ended_at REAL, ended_reason TEXT, "
        "FOREIGN KEY(user_id) REFERENCES accounts(id));"
        "CREATE INDEX IF NOT EXISTS logons_user_idx ON logons(user_id, started_at);"
        "CREATE TABLE IF NOT EXISTS email_tokens ("
        "token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, purpose TEXT NOT NULL, "
        "created_at REAL NOT NULL, expires_at REAL NOT NULL, used_at REAL, "
        "FOREIGN KEY(user_id) REFERENCES accounts(id) ON DELETE CASCADE);"
        "CREATE INDEX IF NOT EXISTS email_tokens_user_idx ON email_tokens(user_id, purpose);"
        "CREATE TABLE IF NOT EXISTS login_codes ("
        "user_id INTEGER PRIMARY KEY, code_salt TEXT NOT NULL, code_hash TEXT NOT NULL, "
        "created_at REAL NOT NULL, expires_at REAL NOT NULL, failed_count INTEGER NOT NULL DEFAULT 0, "
        "used_at REAL, FOREIGN KEY(user_id) REFERENCES accounts(id) ON DELETE CASCADE);"
        "CREATE TABLE IF NOT EXISTS rate_attempts ("
        "id INTEGER PRIMARY KEY, action TEXT NOT NULL, scope TEXT NOT NULL, "
        "key_hash TEXT NOT NULL, created_at REAL NOT NULL);"
        "CREATE INDEX IF NOT EXISTS rate_attempts_lookup_idx "
        "ON rate_attempts(action, scope, key_hash, created_at);"
        "CREATE TABLE IF NOT EXISTS rate_blocks ("
        "action TEXT NOT NULL, scope TEXT NOT NULL, key_hash TEXT NOT NULL, "
        "blocked_until REAL NOT NULL, PRIMARY KEY(action, scope, key_hash));"
        "CREATE TABLE IF NOT EXISTS security_events ("
        "id INTEGER PRIMARY KEY, action TEXT NOT NULL, result TEXT NOT NULL, "
        "email_hash TEXT, cookie_hash TEXT, ip_hash TEXT, occurred_at REAL NOT NULL, "
        "detail TEXT);"
        "CREATE INDEX IF NOT EXISTS security_events_time_idx ON security_events(occurred_at);"
        "CREATE TABLE IF NOT EXISTS puzzle_attempts ("
        "id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, started_at REAL NOT NULL, "
        "solved_at REAL, givens_signature TEXT NOT NULL);"
        "CREATE INDEX IF NOT EXISTS puzzle_attempts_workspace_idx "
        "ON puzzle_attempts(workspace_id, started_at);"
        "CREATE TABLE IF NOT EXISTS puzzle_events ("
        "id INTEGER PRIMARY KEY, workspace_id TEXT NOT NULL, event_type TEXT NOT NULL, "
        "event_key TEXT NOT NULL, created_at REAL NOT NULL, UNIQUE(workspace_id, event_type, event_key));"
        "CREATE TABLE IF NOT EXISTS active_attempts ("
        "workspace_id TEXT PRIMARY KEY, attempt_id TEXT NOT NULL);"
        "CREATE TABLE IF NOT EXISTS activity_totals ("
        "metric TEXT PRIMARY KEY, value INTEGER NOT NULL DEFAULT 0);"
        "CREATE TABLE IF NOT EXISTS puzzle_stores ("
        "workspace_id TEXT PRIMARY KEY, state_json TEXT NOT NULL, history_json TEXT NOT NULL, updated_at TEXT NOT NULL);"
        "CREATE TABLE IF NOT EXISTS browser_sessions ("
        "session_id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, edit_log_json TEXT NOT NULL, "
        "edit_cursor INTEGER NOT NULL, checkpoints_json TEXT NOT NULL, "
        "next_checkpoint_number INTEGER NOT NULL, updated_at TEXT NOT NULL);"
    )
    logon_columns = {row[1] for row in connection.execute("PRAGMA table_info(logons)")}
    if "ended_reason" not in logon_columns:
        try:
            connection.execute("ALTER TABLE logons ADD COLUMN ended_reason TEXT")
        except sqlite3.OperationalError:
            # A concurrent CGI request may have completed the same migration.
            logon_columns = {row[1] for row in connection.execute("PRAGMA table_info(logons)")}
            if "ended_reason" not in logon_columns:
                raise


def load_admin_credentials(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(data, dict)
            or
            data.get("version") != 1
            or data.get("username") != "admin"
            or not isinstance(data.get("email"), str)
            or not isinstance(data.get("password_hash"), str)
            or not data["password_hash"].startswith("scrypt$")
            or not isinstance(data.get("credential_version"), str)
            or not data["credential_version"]
        ):
            return None
        return data
    except (OSError, ValueError, TypeError, AttributeError):
        return None


class AccountService:
    """Use-case functions for registration, authentication, and reporting."""

    def __init__(self, database: Path, admin_file: Path, public_url: str):
        self.database = database
        self.admin_file = admin_file
        self.public_url = public_url.rstrip("?")

    def _connection(self) -> sqlite3.Connection:
        connection = connect(self.database)
        initialize_schema(connection)
        return connection

    def _issue_token(
        self, connection: sqlite3.Connection, user_id: int, purpose: str
    ) -> str:
        raw = secrets.token_urlsafe(32)
        stamp = now_ts()
        connection.execute(
            "UPDATE email_tokens SET used_at = ? WHERE user_id = ? AND purpose = ? AND used_at IS NULL",
            (stamp, user_id, purpose),
        )
        connection.execute(
            "INSERT INTO email_tokens(token_hash,user_id,purpose,created_at,expires_at) VALUES(?,?,?,?,?)",
            (token_hash(raw), user_id, purpose, stamp, stamp + TOKEN_SECONDS),
        )
        return raw

    def _email_link(self, flow: str, raw_token: str) -> str:
        if not self.public_url:
            raise RuntimeError("SUDOKU_PUBLIC_URL must be configured for account email.")
        # Keep the one-time token in the URL fragment so HTTP access logs never
        # receive it. The account page reads the fragment in the browser.
        return f"{self.public_url}?{urlencode({'route': '/account'})}#{urlencode({'flow': flow, 'token': raw_token})}"

    @staticmethod
    def _send_email(recipient: str, subject: str, body: str) -> None:
        host = environment_setting("SUDOKU_SMTP_HOST").strip()
        sender = environment_setting("SUDOKU_SMTP_FROM").strip()
        if not host or not sender:
            raise RuntimeError("SUDOKU_SMTP_HOST and SUDOKU_SMTP_FROM must be configured.")
        port = int(environment_setting("SUDOKU_SMTP_PORT", "587"))
        message = EmailMessage()
        message["From"] = sender
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)
        username = environment_setting("SUDOKU_SMTP_USERNAME")
        password = environment_setting("SUDOKU_SMTP_PASSWORD")
        with smtplib.SMTP(host, port, timeout=20) as client:
            client.ehlo()
            if environment_setting("SUDOKU_SMTP_STARTTLS", "1") != "0":
                client.starttls(context=ssl.create_default_context())
                client.ehlo()
            if username:
                client.login(username, password)
            client.send_message(message)

    def _audit(
        self,
        connection: sqlite3.Connection,
        action: str,
        result: str,
        email: str,
        cookie_key: str,
        source_ip: str,
        detail: str = "",
    ) -> None:
        stamp = now_ts()
        connection.execute(
            "DELETE FROM security_events WHERE occurred_at<?",
            (stamp - SECURITY_EVENT_RETENTION_SECONDS,),
        )
        connection.execute(
            "INSERT INTO security_events(action,result,email_hash,cookie_hash,ip_hash,occurred_at,detail) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                action,
                result,
                token_hash(normalize_email(email)) if email else None,
                token_hash(cookie_key) if cookie_key else None,
                token_hash(source_ip) if source_ip else None,
                stamp,
                detail[:500],
            ),
        )

    def _rate_check(
        self,
        connection: sqlite3.Connection,
        action: str,
        scopes: dict[str, tuple[str, int, int]],
        block_seconds: int = 24 * 60 * 60,
    ) -> list[tuple[str, float]]:
        """Record buckets and return every currently exceeded scope."""
        stamp = now_ts()
        connection.execute("DELETE FROM rate_attempts WHERE created_at < ?", (stamp - 48 * 3600,))
        connection.execute("DELETE FROM rate_blocks WHERE blocked_until < ?", (stamp - 48 * 3600,))
        exceeded = []
        for scope, (key, limit, window) in scopes.items():
            key_hash = token_hash(key)
            connection.execute(
                "INSERT INTO rate_attempts(action,scope,key_hash,created_at) VALUES(?,?,?,?)",
                (action, scope, key_hash, stamp),
            )
            block = connection.execute(
                "SELECT blocked_until FROM rate_blocks WHERE action=? AND scope=? AND key_hash=?",
                (action, scope, key_hash),
            ).fetchone()
            count = connection.execute(
                "SELECT COUNT(*) FROM rate_attempts WHERE action=? AND scope=? AND key_hash=? AND created_at>=?",
                (action, scope, key_hash, stamp - window),
            ).fetchone()[0]
            if block and block[0] > stamp:
                blocked_until = block[0]
                exceeded.append((scope, blocked_until))
            elif count > limit:
                blocked_until = stamp + block_seconds
                connection.execute(
                    "INSERT INTO rate_blocks(action,scope,key_hash,blocked_until) VALUES(?,?,?,?) "
                    "ON CONFLICT(action,scope,key_hash) DO UPDATE SET blocked_until=excluded.blocked_until",
                    (action, scope, key_hash, blocked_until),
                )
                exceeded.append((scope, blocked_until))
        return exceeded

    def _login_blocked(self, action: str, recovery_cookie: str, source_ip: str) -> bool:
        stamp = now_ts()
        connection = self._connection()
        try:
            for scope, key in (("cookie", recovery_cookie), ("ip", source_ip or "unknown")):
                row = connection.execute(
                    "SELECT blocked_until FROM rate_blocks WHERE action=? AND scope=? AND key_hash=?",
                    (action, scope, token_hash(key)),
                ).fetchone()
                if row and row["blocked_until"] > stamp:
                    return True
            return False
        finally:
            connection.close()

    def _record_login_attempt(
        self,
        action: str,
        success: bool,
        email: str,
        recovery_cookie: str,
        source_ip: str,
    ) -> bool:
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            exceeded = []
            if not success:
                exceeded = self._rate_check(
                    connection,
                    action,
                    {
                        "cookie": (recovery_cookie, *LOGIN_LIMITS["cookie"]),
                        "ip": (source_ip or "unknown", *LOGIN_LIMITS["ip"]),
                    },
                    block_seconds=LOGIN_BLOCK_SECONDS,
                )
            self._audit(
                connection, action, "success" if success else "failed",
                email, recovery_cookie, source_ip,
            )
            connection.commit()
            return bool(exceeded)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _send_rate_alerts(self, action: str, email: str, source_ip: str, scopes: list[tuple[str, float]]) -> None:
        admin = load_admin_credentials(self.admin_file)
        if not admin:
            logging.error("Could not alert admin: credential file is missing or invalid")
            return
        until = max((value for _, value in scopes), default=now_ts())
        scope_names = ", ".join(scope for scope, _ in scopes)
        body = (
            f"A {action} rate limit was exceeded.\n\n"
            f"Rate-limit buckets: {scope_names}\n"
            f"Requested email: {email or '(none)'}\n"
            f"Source address: {source_ip or '(unavailable)'}\n"
            f"Blocked until (UTC): {iso_time(until)}\n"
        )
        try:
            self._send_email(admin["email"], f"Sudoku Helper: {action} rate limit exceeded", body)
        except Exception:
            logging.exception("Could not send admin rate-limit notification")

    def register(self, username: str, email: str, workspace_id: str) -> str:
        username = username.strip()
        email = email.strip()
        email_norm = normalize_email(email)
        if not 2 <= len(username) <= 40 or any(ord(char) < 32 for char in username):
            raise ValueError("Choose a username between 2 and 40 characters.")
        if not email_norm or "@" not in email_norm or len(email_norm) > 254:
            raise ValueError("Enter a valid email address.")
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT id,username_norm,email_norm,verified_at FROM accounts "
                "WHERE email_norm=? OR username_norm=?",
                (email_norm, username.casefold()),
            ).fetchall()
            same_pending = next((
                row for row in existing
                if row["username_norm"] == username.casefold()
                and row["email_norm"] == email_norm
                and not row["verified_at"]
            ), None)
            if existing and not same_pending:
                raise ValueError("That username or email address is already registered.")
            if same_pending:
                user_id = same_pending["id"]
            else:
                connection.execute(
                    "INSERT INTO accounts(username,username_norm,email,email_norm,workspace_id,created_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (username, username.casefold(), email, email_norm, f"user-pending-{secrets.token_urlsafe(18)}", iso_time()),
                )
                user_id = connection.execute("SELECT last_insert_rowid()").fetchone()[0]
            raw_token = self._issue_token(connection, user_id, "verify")
            self._audit(connection, "registration_request", "token_issued", email_norm, "", "")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        link = self._email_link("verify", raw_token)
        try:
            self._send_email(
                email,
                "Verify your Sudoku Helper account",
                f"Open this link to verify your email and set your password (valid for 15 minutes):\n\n{link}\n",
            )
        except Exception:
            logging.exception("Could not send an account verification email")
            raise RuntimeError("The account was saved, but its verification email could not be sent. Please try registration again later.")
        return "If the registration details can be used, a verification link has been sent to that email address."

    def verify_registration(self, raw_token: str, password: str) -> None:
        stamp = now_ts()
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            token = connection.execute(
                "SELECT t.user_id,t.expires_at,t.used_at,a.verified_at,a.email "
                "FROM email_tokens t JOIN accounts a ON a.id=t.user_id "
                "WHERE t.token_hash=? AND t.purpose='verify'",
                (token_hash(raw_token),),
            ).fetchone()
            if not token or token["used_at"] or token["expires_at"] < stamp:
                self._audit(connection, "registration_verify", "invalid_or_expired", "", "", "")
                connection.commit()
                raise ValueError("This verification link is invalid or has expired.")
            password_hash = hash_password(password)
            connection.execute(
                "UPDATE accounts SET password_hash=?,verified_at=? WHERE id=?",
                (password_hash, iso_time(stamp), token["user_id"]),
            )
            connection.execute(
                "UPDATE email_tokens SET used_at=? WHERE token_hash=?",
                (stamp, token_hash(raw_token)),
            )
            self._audit(connection, "registration_verify", "success", token["email"], "", "")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _claim_workspace(connection: sqlite3.Connection, guest: str, account_workspace: str) -> bool:
        if guest == account_workspace:
            return False
        guest_row = connection.execute(
            "SELECT state_json,history_json FROM puzzle_stores WHERE workspace_id=?", (guest,)
        ).fetchone()
        account_row = connection.execute(
            "SELECT state_json,history_json FROM puzzle_stores WHERE workspace_id=?", (account_workspace,)
        ).fetchone()
        if not guest_row:
            return False
        if not account_row:
            connection.execute(
                "UPDATE puzzle_stores SET workspace_id=? WHERE workspace_id=?",
                (account_workspace, guest),
            )
            connection.execute("UPDATE puzzle_attempts SET workspace_id=? WHERE workspace_id=?", (account_workspace, guest))
            connection.execute("UPDATE puzzle_events SET workspace_id=? WHERE workspace_id=?", (account_workspace, guest))
            connection.execute("UPDATE browser_sessions SET workspace_id=? WHERE workspace_id=?", (account_workspace, guest))
            connection.execute("UPDATE auth_sessions SET workspace_id=? WHERE workspace_id=? AND principal='anonymous'", (account_workspace, guest))
            connection.execute("UPDATE active_attempts SET workspace_id=? WHERE workspace_id=?", (account_workspace, guest))
            return True
        raise ValueError("Your account already has a saved game. Keep it or clear it before claiming the anonymous game.")

    def claim_workspace(self, user_id: int, guest_workspace: str) -> bool:
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT workspace_id FROM accounts WHERE id=? AND disabled_at IS NULL", (user_id,)).fetchone()
            if not row:
                raise ValueError("Account is unavailable.")
            claimed = self._claim_workspace(connection, guest_workspace, row["workspace_id"])
            self._audit(connection, "guest_puzzle_claim", "success" if claimed else "empty", "", "", "")
            connection.commit()
            return claimed
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def can_claim_workspace(self, user_id: int, guest_workspace: str) -> bool:
        connection = self._connection()
        try:
            account = connection.execute(
                "SELECT workspace_id FROM accounts WHERE id=? AND disabled_at IS NULL", (user_id,)
            ).fetchone()
            if not account or account["workspace_id"] == guest_workspace:
                return False
            guest_exists = connection.execute(
                "SELECT 1 FROM puzzle_stores WHERE workspace_id=?", (guest_workspace,)
            ).fetchone()
            account_exists = connection.execute(
                "SELECT 1 FROM puzzle_stores WHERE workspace_id=?", (account["workspace_id"],)
            ).fetchone()
            return bool(guest_exists and not account_exists)
        finally:
            connection.close()

    def login_history(self, principal: str, user_id: int | None) -> list[dict[str, Any]]:
        connection = self._connection()
        try:
            if principal == "admin":
                rows = connection.execute(
                    "SELECT started_at,last_activity,expires_at,ended_at,ended_reason "
                    "FROM logons WHERE principal='admin' ORDER BY started_at DESC LIMIT 50"
                ).fetchall()
            elif principal == "user" and user_id is not None:
                rows = connection.execute(
                    "SELECT started_at,last_activity,expires_at,ended_at,ended_reason "
                    "FROM logons WHERE principal='user' AND user_id=? ORDER BY started_at DESC LIMIT 50",
                    (user_id,),
                ).fetchall()
            else:
                return []
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def login_password(
        self,
        email: str,
        password: str,
        workspace_id: str = "",
        source_ip: str = "",
        recovery_cookie: str = "",
    ) -> dict[str, Any]:
        identifier_norm = normalize_email(email)
        action = "password_login"
        if self._login_blocked(action, recovery_cookie, source_ip):
            self._record_login_attempt(action, False, identifier_norm, recovery_cookie, source_ip)
            raise ValueError("Too many failed sign-in attempts. Try again later, or continue anonymously.")
        connection = self._connection()
        try:
            if "@" in identifier_norm:
                row = connection.execute(
                    "SELECT id,username,email,workspace_id,password_hash,verified_at,disabled_at "
                    "FROM accounts WHERE email_norm=?",
                    (identifier_norm,),
                ).fetchone()
            else:
                row = connection.execute(
                    "SELECT id,username,email,workspace_id,password_hash,verified_at,disabled_at "
                    "FROM accounts WHERE username_norm=?",
                    (identifier_norm,),
                ).fetchone()
        finally:
            connection.close()
        eligible = bool(row and row["verified_at"] and not row["disabled_at"] and row["password_hash"])
        password_matches = verify_password(password, row["password_hash"] if eligible else DUMMY_PASSWORD_HASH)
        valid = eligible and password_matches
        blocked = self._record_login_attempt(action, valid, identifier_norm, recovery_cookie, source_ip)
        if not valid:
            if blocked:
                raise ValueError("Too many failed sign-in attempts. Try again later, or continue anonymously.")
            raise ValueError("Email or password is not correct.")
        return self._create_user_session(row)

    def _create_user_session(self, user: sqlite3.Row) -> dict[str, Any]:
        raw = secrets.token_urlsafe(32)
        stamp = now_ts()
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO auth_sessions(token_hash,principal,user_id,workspace_id,created_at,last_activity,expires_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (token_hash(raw), "user", user["id"], user["workspace_id"], stamp, stamp, stamp + SESSION_SECONDS),
            )
            connection.execute(
                "INSERT INTO logons(principal,user_id,session_hash,started_at,last_activity,expires_at) VALUES(?,?,?,?,?,?)",
                ("user", user["id"], token_hash(raw), stamp, stamp, stamp + SESSION_SECONDS),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return {"token": raw, "principal": "user", "user_id": user["id"], "username": user["username"], "email": user["email"], "workspace_id": user["workspace_id"]}

    def request_password_reset(self, email: str, recovery_cookie: str, source_ip: str) -> tuple[str, list[tuple[str, str]]]:
        email_norm = normalize_email(email)
        connection = self._connection()
        outbound: list[tuple[str, str]] = []
        alerts: list[tuple[str, float]] = []
        try:
            connection.execute("BEGIN IMMEDIATE")
            exceeded = self._rate_check(
                connection,
                "password_reset",
                {
                    "cookie": (recovery_cookie, *RECOVERY_LIMITS["cookie"]),
                    "email": (email_norm, *RECOVERY_LIMITS["email"]),
                    "ip": (source_ip or "unknown", *RECOVERY_LIMITS["ip"]),
                },
            )
            self._audit(connection, "password_reset_request", "blocked" if exceeded else "requested", email_norm, recovery_cookie, source_ip)
            if exceeded:
                alerts = exceeded
            else:
                user = connection.execute(
                    "SELECT id,email FROM accounts WHERE email_norm=? AND verified_at IS NOT NULL AND disabled_at IS NULL",
                    (email_norm,),
                ).fetchone()
                if user:
                    raw = self._issue_token(connection, user["id"], "password_reset")
                    self._audit(connection, "password_reset_token", "issued", email_norm, recovery_cookie, source_ip)
                    try:
                        url = self._email_link("reset", raw)
                        outbound.append((user["email"], f"Reset your Sudoku Helper password\n\nUse this one-time link within 15 minutes:\n\n{url}\n"))
                    except RuntimeError:
                        logging.exception("Could not build a password-reset link")
                        self._audit(connection, "password_reset_email", "configuration_error", email_norm, recovery_cookie, source_ip)
                else:
                    self._audit(connection, "password_reset_request", "unknown_email", email_norm, recovery_cookie, source_ip)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        for recipient, body in outbound:
            try:
                self._send_email(recipient, "Reset your Sudoku Helper password", body)
            except Exception:
                logging.exception("Could not send a password-reset email")
        if alerts:
            self._send_rate_alerts("password reset", email_norm, source_ip, alerts)
            return "Password reset requests are blocked by a rate limit for 24 hours. You can still play anonymously.", outbound
        return "If a verified account exists for that email address, a password-reset link has been sent.", outbound

    def reset_password(self, raw_token: str, password: str) -> None:
        stamp = now_ts()
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            token = connection.execute(
                "SELECT t.user_id,t.expires_at,t.used_at,a.email FROM email_tokens t "
                "JOIN accounts a ON a.id=t.user_id WHERE t.token_hash=? AND t.purpose='password_reset'",
                (token_hash(raw_token),),
            ).fetchone()
            if not token or token["used_at"] or token["expires_at"] < stamp:
                self._audit(connection, "password_reset_complete", "invalid_or_expired", "", "", "")
                connection.commit()
                raise ValueError("This password-reset link is invalid or has expired.")
            stored = hash_password(password)
            connection.execute(
                "UPDATE accounts SET password_hash=?,password_reset_count=password_reset_count+1 WHERE id=?",
                (stored, token["user_id"]),
            )
            connection.execute("UPDATE email_tokens SET used_at=? WHERE user_id=? AND purpose='password_reset' AND used_at IS NULL", (stamp, token["user_id"]))
            connection.execute("UPDATE auth_sessions SET revoked_at=? WHERE user_id=? AND principal='user' AND revoked_at IS NULL", (stamp, token["user_id"]))
            connection.execute("UPDATE logons SET ended_at=?,ended_reason='password_reset' WHERE user_id=? AND principal='user' AND ended_at IS NULL", (stamp, token["user_id"]))
            self._audit(connection, "password_reset_complete", "success", token["email"], "", "")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def request_otp(self, email: str, recovery_cookie: str, source_ip: str) -> str:
        email_norm = normalize_email(email)
        connection = self._connection()
        alerts: list[tuple[str, float]] = []
        outbound = None
        try:
            connection.execute("BEGIN IMMEDIATE")
            exceeded = self._rate_check(
                connection,
                "otp_resend",
                {
                    "cookie": (recovery_cookie, *OTP_LIMITS["cookie"]),
                    "ip": (source_ip or "unknown", *OTP_LIMITS["ip"]),
                },
            )
            self._audit(connection, "otp_request", "blocked" if exceeded else "requested", email_norm, recovery_cookie, source_ip)
            if exceeded:
                alerts = exceeded
            else:
                user = connection.execute(
                    "SELECT id,email FROM accounts WHERE email_norm=? AND verified_at IS NOT NULL AND disabled_at IS NULL",
                    (email_norm,),
                ).fetchone()
                if user:
                    code = f"{secrets.randbelow(10**OTP_DIGITS):0{OTP_DIGITS}d}"
                    salt = secrets.token_bytes(16)
                    digest = hashlib.scrypt(code.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32, maxmem=64 * 1024 * 1024)
                    connection.execute(
                        "INSERT INTO login_codes(user_id,code_salt,code_hash,created_at,expires_at,failed_count,used_at) "
                        "VALUES(?,?,?,?,?,0,NULL) ON CONFLICT(user_id) DO UPDATE SET "
                        "code_salt=excluded.code_salt,code_hash=excluded.code_hash,created_at=excluded.created_at,"
                        "expires_at=excluded.expires_at,failed_count=0,used_at=NULL",
                        (user["id"], salt.hex(), digest.hex(), now_ts(), now_ts() + TOKEN_SECONDS),
                    )
                    outbound = (user["email"], f"Your Sudoku Helper login code is {code}. It expires in 15 minutes and is replaced if you request another code.\n")
                    self._audit(connection, "otp_token", "issued", email_norm, recovery_cookie, source_ip)
                else:
                    self._audit(connection, "otp_request", "unknown_email", email_norm, recovery_cookie, source_ip)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        if outbound:
            try:
                self._send_email(outbound[0], "Your Sudoku Helper login code", outbound[1])
            except Exception:
                logging.exception("Could not send an OTP login email")
        if alerts:
            self._send_rate_alerts("OTP resend", email_norm, source_ip, alerts)
            return "OTP requests are blocked by a rate limit for 24 hours. Password login and anonymous play remain available."
        return "If a verified account exists for that email address, a login code has been sent."

    def login_otp(
        self,
        email: str,
        code: str,
        guest_workspace: str = "",
        source_ip: str = "",
        recovery_cookie: str = "",
    ) -> dict[str, Any]:
        email_norm = normalize_email(email)
        action = "otp_login"
        if self._login_blocked(action, recovery_cookie, source_ip):
            self._record_login_attempt(action, False, email_norm, recovery_cookie, source_ip)
            raise ValueError("Email or login code is not valid.")
        if not code.isdigit() or len(code) != OTP_DIGITS:
            self._record_login_attempt(action, False, email_norm, recovery_cookie, source_ip)
            raise ValueError("Email or login code is not valid.")
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT a.id,a.username,a.email,a.workspace_id,a.disabled_at,c.code_salt,c.code_hash,"
                "c.created_at,c.expires_at,c.failed_count,c.used_at FROM accounts a "
                "JOIN login_codes c ON c.user_id=a.id WHERE a.email_norm=? AND a.verified_at IS NOT NULL",
                (email_norm,),
            ).fetchone()
            stamp = now_ts()
            code_salt = bytes.fromhex(row["code_salt"]) if row else bytes(16)
            expected_hash = row["code_hash"] if row else DUMMY_OTP_HASH
            actual = hashlib.scrypt(code.encode(), salt=code_salt, n=2**14, r=8, p=1, dklen=32, maxmem=64 * 1024 * 1024)
            matches = hmac.compare_digest(actual.hex(), expected_hash)
            eligible = bool(
                row and not row["disabled_at"] and not row["used_at"]
                and row["expires_at"] >= stamp and row["failed_count"] < OTP_ATTEMPT_LIMIT
            )
            if not eligible:
                self._audit(connection, "otp_verify", "rejected", email_norm, recovery_cookie, source_ip)
                connection.commit()
                self._record_login_attempt(action, False, email_norm, recovery_cookie, source_ip)
                raise ValueError("Email or login code is not valid.")
            if not matches:
                failed = row["failed_count"] + 1
                connection.execute("UPDATE login_codes SET failed_count=?,used_at=? WHERE user_id=?", (failed, stamp if failed >= OTP_ATTEMPT_LIMIT else None, row["id"]))
                self._audit(connection, "otp_verify", "failed", email_norm, recovery_cookie, source_ip, f"failed_count={failed}")
                connection.commit()
                self._record_login_attempt(action, False, email_norm, recovery_cookie, source_ip)
                raise ValueError("Email or login code is not valid.")
            connection.execute("UPDATE login_codes SET used_at=? WHERE user_id=?", (stamp, row["id"]))
            self._audit(connection, "otp_verify", "success", email_norm, recovery_cookie, source_ip)
            connection.commit()
            self._record_login_attempt(action, True, email_norm, recovery_cookie, source_ip)
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
        finally:
            connection.close()
        # Account session creation performs its own short transaction.
        return self._create_user_session(row)

    def login_admin(self, username: str, password: str, recovery_cookie: str = "", source_ip: str = "") -> dict[str, Any]:
        action = "admin_login"
        if self._login_blocked(action, recovery_cookie, source_ip):
            self._record_login_attempt(action, False, "", recovery_cookie, source_ip)
            raise ValueError("Too many failed administrator sign-in attempts. Try again later.")
        credentials = load_admin_credentials(self.admin_file)
        valid = bool(
            credentials
            and username.casefold() == credentials["username"].casefold()
            and verify_password(password, credentials["password_hash"])
        )
        blocked = self._record_login_attempt(action, valid, "", recovery_cookie, source_ip)
        if not valid:
            if blocked:
                raise ValueError("Too many failed administrator sign-in attempts. Try again later.")
            raise ValueError("Administrator username or password is not correct.")
        raw = secrets.token_urlsafe(32)
        stamp = now_ts()
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO auth_sessions(token_hash,principal,user_id,workspace_id,credential_version,created_at,last_activity,expires_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (token_hash(raw), "admin", None, "admin", credentials["credential_version"], stamp, stamp, stamp + SESSION_SECONDS),
            )
            connection.execute(
                "INSERT INTO logons(principal,user_id,session_hash,started_at,last_activity,expires_at) VALUES('admin',NULL,?,?,?,?)",
                (token_hash(raw), stamp, stamp, stamp + SESSION_SECONDS),
            )
            connection.commit()
        finally:
            connection.close()
        return {"token": raw, "principal": "admin", "username": credentials["username"], "email": credentials["email"], "workspace_id": "admin"}

    def resolve_session(self, raw: str, admin_credentials: dict[str, Any] | None = None) -> dict[str, Any] | None:
        if not raw:
            return None
        stamp = now_ts()
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            self._prune_registered_sessions(connection, stamp)
            row = connection.execute(
                "SELECT s.*,a.username,a.email,a.disabled_at FROM auth_sessions s "
                "LEFT JOIN accounts a ON a.id=s.user_id WHERE s.token_hash=?",
                (token_hash(raw),),
            ).fetchone()
            if not row:
                connection.commit()
                return None
            if row["revoked_at"]:
                connection.commit()
                return None
            if row["expires_at"] <= stamp:
                connection.execute("UPDATE logons SET ended_at=?,ended_reason='expired' WHERE session_hash=? AND ended_at IS NULL", (stamp, token_hash(raw)))
                connection.execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash(raw),))
                connection.commit()
                return None
            if row["principal"] == "admin":
                if not admin_credentials or row["credential_version"] != admin_credentials["credential_version"]:
                    connection.execute("UPDATE auth_sessions SET revoked_at=? WHERE token_hash=?", (stamp, token_hash(raw)))
                    connection.execute("UPDATE logons SET ended_at=?,ended_reason='admin_credentials_changed' WHERE session_hash=? AND ended_at IS NULL", (stamp, token_hash(raw)))
                    connection.commit()
                    return None
                username, email = admin_credentials["username"], admin_credentials["email"]
            else:
                if row["disabled_at"] or not row["username"]:
                    connection.execute("UPDATE auth_sessions SET revoked_at=? WHERE token_hash=?", (stamp, token_hash(raw)))
                    connection.execute("UPDATE logons SET ended_at=?,ended_reason='account_disabled' WHERE session_hash=? AND ended_at IS NULL", (stamp, token_hash(raw)))
                    connection.commit()
                    return None
                username, email = row["username"], row["email"]
            expires = stamp + SESSION_SECONDS
            connection.execute("UPDATE auth_sessions SET last_activity=?,expires_at=? WHERE token_hash=?", (stamp, expires, token_hash(raw)))
            connection.execute("UPDATE logons SET last_activity=?,expires_at=? WHERE session_hash=?", (stamp, expires, token_hash(raw)))
            connection.commit()
            return {"principal": row["principal"], "user_id": row["user_id"], "username": username, "email": email, "workspace_id": row["workspace_id"], "expires_at": expires}
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
        finally:
            connection.close()

    def ensure_anonymous_session(self, raw: str, workspace_id: str) -> tuple[str, float, bool]:
        stamp = now_ts()
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            self._prune_anonymous_sessions(connection, stamp)
            row = None
            if raw:
                row = connection.execute("SELECT * FROM auth_sessions WHERE token_hash=? AND principal='anonymous'", (token_hash(raw),)).fetchone()
            if row and not row["revoked_at"] and row["expires_at"] > stamp:
                expires = stamp + SESSION_SECONDS
                connection.execute("UPDATE auth_sessions SET workspace_id=?,last_activity=?,expires_at=? WHERE token_hash=?", (workspace_id, stamp, expires, row["token_hash"]))
                connection.execute("UPDATE logons SET last_activity=?,expires_at=? WHERE session_hash=?", (stamp, expires, row["token_hash"]))
                connection.commit()
                return raw, expires, False
            if row:
                connection.execute("UPDATE auth_sessions SET revoked_at=? WHERE token_hash=?", (stamp, row["token_hash"]))
                connection.execute("UPDATE logons SET ended_at=?,ended_reason='expired' WHERE session_hash=? AND ended_at IS NULL", (stamp, row["token_hash"]))
            fresh = secrets.token_urlsafe(32)
            digest = token_hash(fresh)
            expires = stamp + SESSION_SECONDS
            connection.execute(
                "INSERT INTO auth_sessions(token_hash,principal,user_id,workspace_id,created_at,last_activity,expires_at) VALUES(?,'anonymous',NULL,?,?,?,?)",
                (digest, workspace_id, stamp, stamp, expires),
            )
            connection.execute(
                "INSERT INTO logons(principal,user_id,session_hash,started_at,last_activity,expires_at) VALUES('anonymous',NULL,?,?,?,?)",
                (digest, stamp, stamp, expires),
            )
            connection.commit()
            return fresh, expires, True
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _prune_registered_sessions(connection: sqlite3.Connection, stamp: float) -> None:
        cutoff = stamp - 48 * 3600
        connection.execute(
            "UPDATE logons SET ended_at=expires_at,ended_reason='expired' "
            "WHERE ended_at IS NULL AND session_hash IN ("
            "SELECT token_hash FROM auth_sessions WHERE principal!='anonymous' AND expires_at<?)",
            (cutoff,),
        )
        connection.execute(
            "DELETE FROM auth_sessions WHERE principal!='anonymous' "
            "AND ((expires_at<?) OR (revoked_at IS NOT NULL AND revoked_at<?))",
            (cutoff, cutoff),
        )

    @staticmethod
    def _prune_anonymous_sessions(connection: sqlite3.Connection, stamp: float) -> None:
        """Keep anonymous session detail briefly while preserving the total."""
        cutoff = stamp - 48 * 3600
        count = connection.execute(
            "SELECT COUNT(*) FROM logons WHERE principal='anonymous' AND expires_at<=?",
            (cutoff,),
        ).fetchone()[0]
        if not count:
            return
        connection.execute(
            "INSERT INTO activity_totals(metric,value) VALUES('anonymous_logons',?) "
            "ON CONFLICT(metric) DO UPDATE SET value=value+excluded.value",
            (count,),
        )
        connection.execute(
            "DELETE FROM auth_sessions WHERE principal='anonymous' AND expires_at<=?",
            (cutoff,),
        )
        connection.execute(
            "DELETE FROM logons WHERE principal='anonymous' AND expires_at<=?",
            (cutoff,),
        )

    def logout(self, raw: str) -> None:
        if not raw:
            return
        stamp = now_ts()
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            digest = token_hash(raw)
            connection.execute("UPDATE auth_sessions SET revoked_at=? WHERE token_hash=?", (stamp, digest))
            connection.execute("UPDATE logons SET ended_at=?,ended_reason='logout' WHERE session_hash=? AND ended_at IS NULL", (stamp, digest))
            connection.commit()
        finally:
            connection.close()

    def request_status(self, session: dict[str, Any] | None) -> dict[str, Any]:
        if not session:
            return {"principal": "anonymous", "username": "anonymous", "is_admin": False}
        return {"principal": session["principal"], "username": session["username"], "is_admin": session["principal"] == "admin"}

    def admin_users(self) -> list[dict[str, Any]]:
        connection = self._connection()
        stamp = now_ts()
        try:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                "SELECT a.id,a.username,a.email,a.workspace_id,a.password_reset_count,a.disabled_at,"
                "(SELECT COUNT(*) FROM logons l WHERE l.user_id=a.id AND l.principal='user') AS logon_count,"
                "(SELECT COUNT(*) FROM logons l WHERE l.user_id=a.id AND l.principal='user' AND l.ended_at IS NULL AND l.expires_at>? AND l.last_activity>?) AS active_count,"
                "(SELECT COUNT(*) FROM puzzle_attempts p WHERE p.workspace_id=a.workspace_id) AS puzzles_played,"
                "(SELECT COUNT(*) FROM puzzle_attempts p WHERE p.workspace_id=a.workspace_id AND p.solved_at IS NOT NULL) AS puzzles_solved,"
                "(SELECT COUNT(DISTINCT event_key) FROM puzzle_events e WHERE e.workspace_id=a.workspace_id AND e.event_type='puzzle_entered') AS puzzles_entered "
                "FROM accounts a ORDER BY a.username_norm",
                (stamp, stamp - 300),
            ).fetchall()
            users = []
            for row in rows:
                users.append({
                    "username": row["username"], "email": row["email"],
                    "logon_count": row["logon_count"], "password_reset_count": row["password_reset_count"],
                    "logged_on_now": row["active_count"] > 0, "puzzles_shared": 0,
                    "puzzles_played": row["puzzles_played"], "puzzles_solved": row["puzzles_solved"],
                    "puzzles_entered": row["puzzles_entered"], "disabled": bool(row["disabled_at"]),
                })
            self._prune_anonymous_sessions(connection, stamp)
            connection.commit()
            total_anon = connection.execute(
                "SELECT value FROM activity_totals WHERE metric='anonymous_logons'"
            ).fetchone()
            anon = connection.execute(
                "SELECT COUNT(*) AS logon_count,"
                "SUM(CASE WHEN ended_at IS NULL AND expires_at>? AND last_activity>? THEN 1 ELSE 0 END) AS active_count "
                "FROM logons WHERE principal='anonymous'",
                (stamp, stamp - 300),
            ).fetchone()
            anon_logon_count = (total_anon[0] if total_anon else 0) + (anon["logon_count"] or 0)
            ap = connection.execute(
                "SELECT COUNT(*) AS played, SUM(CASE WHEN solved_at IS NOT NULL THEN 1 ELSE 0 END) AS solved "
                "FROM puzzle_attempts WHERE workspace_id NOT IN (SELECT workspace_id FROM accounts)"
            ).fetchone()
            entered = connection.execute(
                "SELECT COUNT(DISTINCT event_key) FROM puzzle_events WHERE event_type='puzzle_entered' "
                "AND workspace_id NOT IN (SELECT workspace_id FROM accounts)"
            ).fetchone()[0]
            users.append({
                "username": "anonymous", "email": "", "logon_count": anon_logon_count,
                "password_reset_count": 0, "logged_on_now": (anon["active_count"] or 0) > 0,
                "puzzles_shared": 0, "puzzles_played": ap["played"] or 0,
                "puzzles_solved": ap["solved"] or 0, "puzzles_entered": entered,
                "disabled": False,
            })
            return users
        finally:
            if connection.in_transaction:
                connection.rollback()
            connection.close()

    def delete_account(self, username: str) -> None:
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT id,workspace_id FROM accounts WHERE username_norm=?", (username.casefold(),)).fetchone()
            if not row:
                raise ValueError("User not found.")
            connection.execute("DELETE FROM puzzle_attempts WHERE workspace_id=?", (row["workspace_id"],))
            connection.execute("DELETE FROM puzzle_events WHERE workspace_id=?", (row["workspace_id"],))
            connection.execute("DELETE FROM active_attempts WHERE workspace_id=?", (row["workspace_id"],))
            connection.execute("DELETE FROM puzzle_stores WHERE workspace_id=?", (row["workspace_id"],))
            connection.execute("DELETE FROM browser_sessions WHERE workspace_id=?", (row["workspace_id"],))
            connection.execute("DELETE FROM auth_sessions WHERE user_id=?", (row["id"],))
            connection.execute(
                "UPDATE logons SET principal='deleted',user_id=NULL,ended_at=COALESCE(ended_at,?),ended_reason=COALESCE(ended_reason,'account_deleted') WHERE user_id=?",
                (now_ts(), row["id"]),
            )
            self._audit(connection, "account_delete", "success", "", "", "", username)
            connection.execute("DELETE FROM accounts WHERE id=?", (row["id"],))
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def disable_account(self, username: str) -> None:
        connection = self._connection()
        stamp = now_ts()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT id FROM accounts WHERE username_norm=?", (username.casefold(),)
            ).fetchone()
            if not row:
                raise ValueError("User not found.")
            connection.execute("UPDATE accounts SET disabled_at=? WHERE id=?", (iso_time(stamp), row["id"]))
            connection.execute("UPDATE auth_sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL", (stamp, row["id"]))
            connection.execute("UPDATE logons SET ended_at=?,ended_reason='account_disabled' WHERE user_id=? AND ended_at IS NULL", (stamp, row["id"]))
            self._audit(connection, "account_disable", "success", "", "", "", username)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
