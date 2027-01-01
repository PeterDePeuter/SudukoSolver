#!/usr/bin/python3
"""Server-independent CGI entry point for Sudoku gameplay and accounts."""

from __future__ import annotations

import html
import ipaddress
import json
import os
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import traceback
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlencode, urlsplit


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
import accounts  # noqa: E402


MAX_BODY_SIZE = 16_384
WORKSPACE_COOKIE = "sudoku_workspace"
SESSION_COOKIE = "sudoku_browser_session"
AUTH_COOKIE = "sudoku_login"
ANONYMOUS_COOKIE = "sudoku_anonymous_session"
RECOVERY_COOKIE = "sudoku_recovery_client"
WORKSPACE_COOKIE_AGE = 10 * 365 * 24 * 60 * 60
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{40,96}\Z")
CONTENT_TYPES = {
    "/app.js": "text/javascript; charset=utf-8",
    "/account.js": "text/javascript; charset=utf-8",
    "/admin.js": "text/javascript; charset=utf-8",
    "/styles.css": "text/css; charset=utf-8",
    "/gear.svg": "image/svg+xml",
}


def cookie_value(cookies: SimpleCookie, name: str) -> str | None:
    """Return a well-formed opaque cookie token, if present."""
    morsel = cookies.get(name)
    if morsel is None or not TOKEN_PATTERN.fullmatch(morsel.value):
        return None
    return morsel.value


def cookie_header(name: str, value: str, secure: str, max_age: int | None = None) -> str:
    age = f"; Max-Age={max_age}" if max_age is not None else ""
    return f"{name}={value}; Path=/; HttpOnly; SameSite=Lax{age}{secure}"


def clear_cookie(name: str, secure: str) -> str:
    return f"{name}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax{secure}"


def send_response(
    status: int,
    content_type: str,
    body: bytes,
    set_cookies: list[str],
    no_store: bool = True,
) -> None:
    """Write a complete CGI response without sending diagnostics to stdout."""
    status_text = {
        200: "OK",
        400: "Bad Request",
        403: "Forbidden",
        404: "Not Found",
        405: "Method Not Allowed",
        409: "Conflict",
        413: "Payload Too Large",
        500: "Internal Server Error",
        503: "Service Unavailable",
    }.get(status, "Error")
    headers = [
        f"Status: {status} {status_text}",
        f"Content-Type: {content_type}",
        f"Content-Length: {len(body)}",
        "X-Content-Type-Options: nosniff",
        f"Cache-Control: {'no-store' if no_store else 'no-cache'}",
        "Referrer-Policy: same-origin",
    ]
    headers.extend(f"Set-Cookie: {cookie}" for cookie in set_cookies)
    sys.stdout.buffer.write(("\r\n".join(headers) + "\r\n\r\n").encode("ascii"))
    sys.stdout.buffer.write(body)


def json_response(status: int, value: object, set_cookies: list[str]) -> None:
    body = json.dumps(value, separators=(",", ":")).encode("utf-8")
    send_response(status, "application/json; charset=utf-8", body, set_cookies)


def log_exception() -> None:
    """Keep CGI tracebacks in protected storage when IIS hides stderr."""
    log_path = ROOT / "localstorage" / "cgi_errors.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as output:
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            output.write(f"\n[{stamp}] CGI request failed\n")
            output.write(traceback.format_exc())
            output.flush()
        if os.name == "posix":
            log_path.chmod(0o600)
    except OSError:
        traceback.print_exc(file=sys.stderr)


def public_environment() -> list[dict[str, str | bool]]:
    """Return CGI environment values while masking credentials and session data."""
    sensitive_markers = (
        "PASSWORD", "PASSWD", "SECRET", "TOKEN", "CREDENTIAL", "COOKIE",
        "AUTHORIZATION", "PRIVATE_KEY", "API_KEY",
    )
    result: list[dict[str, str | bool]] = []
    for name, value in sorted(os.environ.items(), key=lambda item: item[0].casefold()):
        upper_name = name.upper()
        sensitive = any(marker in upper_name for marker in sensitive_markers)
        if sensitive:
            display_value = "[redacted; set]" if value else "[not set]"
        else:
            display_value = value if value else "[empty]"
        result.append({"name": name, "value": display_value, "redacted": sensitive})
    return result


def read_json_body() -> dict:
    """Read a bounded JSON object from the CGI request body."""
    raw_length = os.environ.get("CONTENT_LENGTH", "")
    try:
        length = int(raw_length)
    except ValueError as error:
        raise ValueError("Request body must be valid JSON.") from error
    if not 0 < length <= MAX_BODY_SIZE:
        raise ValueError("Request body must be between 1 and 16384 bytes.")
    body = sys.stdin.buffer.read(length)
    if len(body) != length:
        raise ValueError("Request body ended before its declared length.")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Request body must contain valid UTF-8 JSON.") from error
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")
    return payload


def request_origin_is_local() -> bool:
    """Reject cross-origin browser POSTs while allowing non-browser clients."""
    origin = os.environ.get("HTTP_ORIGIN", "").strip()
    if not origin:
        return True
    parsed = urlsplit(origin)
    host = os.environ.get("HTTP_HOST", "").strip().casefold()
    scheme = "https" if os.environ.get("HTTPS", "").lower() in {"on", "1", "true"} else "http"
    current = urlsplit(f"//{host}")
    if not parsed.hostname or not current.hostname or parsed.scheme.casefold() != scheme:
        return False
    try:
        origin_port = parsed.port or (443 if scheme == "https" else 80)
        current_port = current.port or (443 if scheme == "https" else 80)
    except ValueError:
        return False
    return parsed.hostname.casefold() == current.hostname.casefold() and origin_port == current_port


def request_is_https_or_local() -> bool:
    if os.environ.get("HTTPS", "").lower() in {"on", "1", "true"}:
        return True
    hostname = urlsplit(f"//{os.environ.get('HTTP_HOST', '')}").hostname or ""
    hostname = hostname.casefold()
    if hostname == "localhost" or hostname.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def database_path() -> Path:
    path = Path(
        accounts.environment_setting(
            "SUDOKU_CGI_DATABASE", str(ROOT / "localstorage" / "sudoku_cgi.sqlite3")
        )
    ).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def account_service(database: Path) -> accounts.AccountService:
    admin_file = Path(
        accounts.environment_setting(
            "SUDOKU_ADMIN_CREDENTIALS", str(ROOT / "localstorage" / "admin_credentials.json")
        )
    ).expanduser().resolve()
    return accounts.AccountService(
        database,
        admin_file,
        accounts.environment_setting("SUDOKU_PUBLIC_URL").strip(),
    )


def public_status(session: dict | None) -> dict:
    if not session:
        return {"principal": "anonymous", "username": "anonymous", "is_admin": False}
    return {
        "principal": session["principal"],
        "username": session["username"],
        "email": session.get("email", ""),
        "is_admin": session["principal"] == "admin",
    }


def script_json(value: object) -> str:
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def page_response(
    script_name: str,
    set_cookies: list[str],
    session: dict | None,
) -> None:
    """Serve the game with asset and account URLs routed through this CGI."""
    page = (app.WEB_ROOT / "index.html").read_text(encoding="utf-8")
    endpoint = script_name or "/index.py"
    stylesheet_url = f"{endpoint}?{urlencode({'route': '/styles.css'})}"
    javascript_url = f"{endpoint}?{urlencode({'route': '/app.js'})}"
    gear_url = f"{endpoint}?{urlencode({'route': '/gear.svg'})}"
    account_url = f"{endpoint}?{urlencode({'route': '/account'})}"
    page = page.replace('href="/styles.css"', f'href="{html.escape(stylesheet_url, quote=True)}"')
    page = page.replace('src="/app.js"', f'src="{html.escape(javascript_url, quote=True)}"')
    page = page.replace('src="/gear.svg"', f'src="{html.escape(gear_url, quote=True)}"')
    account_label = public_status(session)["username"] if session else "Log In"
    account_link = (
        f'<a id="account-link" class="button secondary" href="{html.escape(account_url, quote=True)}">'
        f'{html.escape(account_label)}</a>'
    )
    page = page.replace('<div class="top-actions">', '<div class="top-actions">\n          ' + account_link, 1)
    bootstrap = f"<script>window.SUDOKU_CGI_ENDPOINT={script_json(endpoint)};window.SUDOKU_ACCOUNT={script_json(public_status(session))};</script>"
    page = page.replace("<head>", "<head>\n    " + bootstrap, 1)
    send_response(200, "text/html; charset=utf-8", page.encode("utf-8"), set_cookies, no_store=False)


def routed_page(
    filename: str,
    script_name: str,
    set_cookies: list[str],
    query: dict[str, list[str]],
    session: dict | None,
) -> None:
    page = (app.WEB_ROOT / filename).read_text(encoding="utf-8")
    endpoint = script_name or "/index.py"
    css_url = f"{endpoint}?{urlencode({'route': '/styles.css'})}"
    js_route = "/admin.js" if filename == "admin.html" else "/account.js"
    js_url = f"{endpoint}?{urlencode({'route': js_route})}"
    page = page.replace('href="/styles.css"', f'href="{html.escape(css_url, quote=True)}"')
    page = page.replace('src="/account.js"', f'src="{html.escape(js_url, quote=True)}"')
    page = page.replace('src="/admin.js"', f'src="{html.escape(js_url, quote=True)}"')
    if filename == "account.html":
        flow = html.escape(query.get("flow", [""])[0], quote=True)
        token = html.escape(query.get("token", [""])[0], quote=True)
        page = page.replace('data-flow="" data-token=""', f'data-flow="{flow}" data-token="{token}"', 1)
    bootstrap = f"<script>window.SUDOKU_CGI_ENDPOINT={script_json(endpoint)};window.SUDOKU_ACCOUNT={script_json(public_status(session))};</script>"
    page = page.replace("<head>", "<head>\n    " + bootstrap, 1)
    send_response(200, "text/html; charset=utf-8", page.encode("utf-8"), set_cookies, no_store=False)


def handle_request() -> None:
    """Route one CGI invocation and keep persistence under localstorage."""
    os.umask(0o077)
    try:
        cookies = SimpleCookie()
        cookies.load(os.environ.get("HTTP_COOKIE", ""))
    except CookieError:
        cookies = SimpleCookie()

    secure = "; Secure" if os.environ.get("HTTPS", "").lower() in {"on", "1", "true"} else ""
    workspace_id = cookie_value(cookies, WORKSPACE_COOKIE)
    browser_session_id = cookie_value(cookies, SESSION_COOKIE)
    auth_token = cookie_value(cookies, AUTH_COOKIE)
    anonymous_token = cookie_value(cookies, ANONYMOUS_COOKIE)
    recovery_key = cookie_value(cookies, RECOVERY_COOKIE)
    set_cookies: list[str] = []
    if workspace_id is None:
        workspace_id = "guest-" + secrets.token_urlsafe(32)
        set_cookies.append(cookie_header(WORKSPACE_COOKIE, workspace_id, secure, WORKSPACE_COOKIE_AGE))
    if browser_session_id is None:
        browser_session_id = secrets.token_urlsafe(32)
        set_cookies.append(cookie_header(SESSION_COOKIE, browser_session_id, secure))
    if recovery_key is None:
        recovery_key = secrets.token_urlsafe(32)
        set_cookies.append(cookie_header(RECOVERY_COOKIE, recovery_key, secure, WORKSPACE_COOKIE_AGE))

    method = os.environ.get("REQUEST_METHOD", "GET").upper()
    query = parse_qs(os.environ.get("QUERY_STRING", ""), keep_blank_values=True)
    route = query.get("route", ["/"])[0]
    account_route = route in {"/account", "/admin"} or route.startswith("/api/account/") or route.startswith("/api/admin/")
    if (account_route or auth_token) and not request_is_https_or_local():
        json_response(403, {"error": "Use HTTPS to sign in or access an account."}, set_cookies)
        return
    try:
        database = database_path()
        service = account_service(database)
        credentials = accounts.load_admin_credentials(service.admin_file)
        session = service.resolve_session(auth_token or "", credentials)
        if session and auth_token:
            set_cookies.append(cookie_header(AUTH_COOKIE, auth_token, secure, accounts.SESSION_SECONDS))
            if anonymous_token:
                service.logout(anonymous_token)
                set_cookies.append(clear_cookie(ANONYMOUS_COOKIE, secure))
        elif auth_token:
            set_cookies.append(clear_cookie(AUTH_COOKIE, secure))

        script_name = os.environ.get("SCRIPT_NAME", "/index.py")
        if method == "GET" and route == "/":
            page_response(script_name, set_cookies, session)
            return
        if method == "GET" and route == "/account":
            routed_page("account.html", script_name, set_cookies, query, session)
            return
        if method == "GET" and route == "/admin":
            routed_page("admin.html", script_name, set_cookies, query, session)
            return
        if method == "GET" and route in CONTENT_TYPES:
            asset_path = (
                app.ROOT / "gear.svg"
                if route == "/gear.svg"
                else app.WEB_ROOT / route.lstrip("/")
            )
            body = asset_path.read_bytes()
            send_response(200, CONTENT_TYPES[route], body, set_cookies, no_store=False)
            return

        if method == "POST" and not request_origin_is_local():
            json_response(403, {"error": "Cross-origin requests are not accepted."}, set_cookies)
            return

        if route.startswith("/api/account/") or route.startswith("/api/admin/"):
            try:
                handle_account_api(
                    route, method, service, session, workspace_id, recovery_key,
                    os.environ.get("REMOTE_ADDR", ""), auth_token or "", anonymous_token or "",
                    secure, set_cookies,
                )
            except ValueError as error:
                json_response(400, {"error": str(error)}, set_cookies)
            except RuntimeError as error:
                json_response(503, {"error": str(error)}, set_cookies)
            except sqlite3.OperationalError:
                log_exception()
                json_response(503, {"error": "Account storage is temporarily busy."}, set_cookies)
            except (OSError, sqlite3.Error):
                log_exception()
                json_response(500, {"error": "Could not complete the account request."}, set_cookies)
            except Exception:
                log_exception()
                json_response(500, {"error": "The account request failed. Check the protected CGI error log."}, set_cookies)
            return

        gameplay_routes = {"/api/state", "/api/history", "/api/action"}
        if route not in gameplay_routes:
            json_response(404, {"error": "Not found."}, set_cookies)
            return
        if (method == "POST") != (route == "/api/action"):
            json_response(405, {"error": "Method not allowed."}, set_cookies)
            return
        if auth_token and not session:
            json_response(403, {"error": "Your login session expired. Sign in again to continue your account puzzles.", "session_expired": True}, set_cookies)
            return
        if session and session["principal"] == "admin":
            json_response(403, {"error": "The administrator account cannot open a puzzle workspace."}, set_cookies)
            return

        if not session:
            anonymous_token, _, _ = service.ensure_anonymous_session(anonymous_token or "", workspace_id)
            set_cookies.append(cookie_header(ANONYMOUS_COOKIE, anonymous_token, secure, accounts.SESSION_SECONDS))
        owner_workspace = session["workspace_id"] if session else workspace_id
        store = None
        try:
            store = app.CGIPuzzleStore(
                database,
                owner_workspace,
                browser_session_id,
                write_transaction=route == "/api/action",
            )
            if route == "/api/state":
                include_techniques = query.get("include_techniques") == ["1"]
                result = store.get_state(include_techniques=include_techniques)
                store.close()
                result["account"] = public_status(session)
                json_response(200, result, set_cookies)
                return
            if route == "/api/history":
                result = {"history": store.get_history(), "account": public_status(session)}
                store.close()
                json_response(200, result, set_cookies)
                return

            payload = read_json_body()
            if not isinstance(payload.get("action"), str):
                raise ValueError("Invalid action request.")
            if type(payload.get("include_techniques", False)) is not bool:
                raise ValueError("include_techniques must be a boolean.")
            restored_index = app.perform_action(store, payload)
            store.close()
            result = {
                "state": store.get_state(include_techniques=payload.get("include_techniques", False)),
                "account": public_status(session),
            }
            if restored_index is not None:
                result["restored_checkpoint_index"] = restored_index
            json_response(200, result, set_cookies)
        except ValueError as error:
            if store is not None:
                store.close(commit=False)
            json_response(400, {"error": str(error)}, set_cookies)
        except sqlite3.OperationalError:
            if store is not None:
                store.close(commit=False)
            log_exception()
            json_response(503, {"error": "Puzzle storage is temporarily busy."}, set_cookies)
        except (OSError, sqlite3.Error):
            if store is not None:
                store.close(commit=False)
            log_exception()
            json_response(500, {"error": "Could not read or save puzzle data."}, set_cookies)
    except Exception:
        log_exception()
        json_response(500, {"error": "The application could not complete the request. Check the protected CGI error log."}, set_cookies)


def handle_account_api(
    route: str,
    method: str,
    service: accounts.AccountService,
    session: dict | None,
    guest_workspace: str,
    recovery_key: str,
    source_ip: str,
    auth_token: str,
    anonymous_token: str,
    secure: str,
    set_cookies: list[str],
) -> None:
    """Apply account use cases and enforce authorization on each CGI request."""
    get_routes = {"/api/account/status", "/api/account/logons", "/api/admin/users", "/api/admin/environment"}
    if (method == "GET") != (route in get_routes):
        json_response(405, {"error": "Method not allowed."}, set_cookies)
        return
    if route == "/api/account/status":
        account = public_status(session)
        if session and session["principal"] == "user":
            account["can_claim_guest_puzzle"] = service.can_claim_workspace(session["user_id"], guest_workspace)
        json_response(200, {"account": account}, set_cookies)
        return
    if route == "/api/account/logons":
        if not session or session["principal"] not in {"user", "admin"}:
            json_response(403, {"error": "Sign in to view your login history."}, set_cookies)
            return
        json_response(200, {"logons": service.login_history(session["principal"], session.get("user_id"))}, set_cookies)
        return
    if route == "/api/account/register":
        payload = read_json_body()
        message = service.register(str(payload.get("username", "")), str(payload.get("email", "")), guest_workspace)
        json_response(200, {"message": message}, set_cookies)
        return
    if route == "/api/account/verify":
        payload = read_json_body()
        service.verify_registration(str(payload.get("token", "")), str(payload.get("password", "")))
        json_response(200, {"message": "Your email is verified. You can now sign in."}, set_cookies)
        return
    if route == "/api/account/login":
        payload = read_json_body()
        result = service.login_password(
            str(payload.get("email", "")),
            str(payload.get("password", "")),
            source_ip=source_ip,
            recovery_cookie=recovery_key,
        )
        if auth_token:
            service.logout(auth_token)
        set_cookies.append(cookie_header(AUTH_COOKIE, result["token"], secure, accounts.SESSION_SECONDS))
        if anonymous_token:
            service.logout(anonymous_token)
            set_cookies.append(clear_cookie(ANONYMOUS_COOKIE, secure))
        json_response(200, {"message": f"Signed in as {result['username']}.", "account": public_status(result)}, set_cookies)
        return
    if route == "/api/account/otp/request":
        payload = read_json_body()
        message = service.request_otp(str(payload.get("email", "")), recovery_key, source_ip)
        json_response(200, {"message": message}, set_cookies)
        return
    if route == "/api/account/otp/login":
        payload = read_json_body()
        result = service.login_otp(
            str(payload.get("email", "")),
            str(payload.get("code", "")),
            source_ip=source_ip,
            recovery_cookie=recovery_key,
        )
        if auth_token:
            service.logout(auth_token)
        set_cookies.append(cookie_header(AUTH_COOKIE, result["token"], secure, accounts.SESSION_SECONDS))
        if anonymous_token:
            service.logout(anonymous_token)
            set_cookies.append(clear_cookie(ANONYMOUS_COOKIE, secure))
        json_response(200, {"message": f"Signed in as {result['username']}.", "account": public_status(result)}, set_cookies)
        return
    if route == "/api/account/password/request":
        payload = read_json_body()
        message, _ = service.request_password_reset(str(payload.get("email", "")), recovery_key, source_ip)
        json_response(200, {"message": message}, set_cookies)
        return
    if route == "/api/account/password/reset":
        payload = read_json_body()
        service.reset_password(str(payload.get("token", "")), str(payload.get("password", "")))
        if auth_token:
            set_cookies.append(clear_cookie(AUTH_COOKIE, secure))
        json_response(200, {"message": "Password updated. Sign in with your new password."}, set_cookies)
        return
    if route == "/api/account/claim_guest":
        if not session or session["principal"] != "user":
            json_response(403, {"error": "Sign in to attach this anonymous puzzle."}, set_cookies)
            return
        payload = read_json_body()
        if payload.get("confirm") is not True:
            json_response(400, {"error": "Confirm that you want to attach this puzzle."}, set_cookies)
            return
        claimed = service.claim_workspace(session["user_id"], guest_workspace)
        message = "Anonymous puzzle attached to your account." if claimed else "There is no saved anonymous puzzle to attach."
        json_response(200, {"message": message}, set_cookies)
        return
    if route == "/api/account/logout" or route == "/api/admin/logout":
        if route == "/api/admin/logout" and (not session or session["principal"] != "admin"):
            json_response(403, {"error": "Administrator sign-in is required."}, set_cookies)
            return
        service.logout(auth_token)
        set_cookies.append(clear_cookie(AUTH_COOKIE, secure))
        json_response(200, {"message": "Signed out."}, set_cookies)
        return
    if route == "/api/admin/login":
        payload = read_json_body()
        result = service.login_admin(
            str(payload.get("username", "")),
            str(payload.get("password", "")),
            recovery_key,
            source_ip,
        )
        if auth_token:
            service.logout(auth_token)
        set_cookies.append(cookie_header(AUTH_COOKIE, result["token"], secure, accounts.SESSION_SECONDS))
        if anonymous_token:
            service.logout(anonymous_token)
            set_cookies.append(clear_cookie(ANONYMOUS_COOKIE, secure))
        json_response(200, {"message": "Administrator signed in.", "account": public_status(result)}, set_cookies)
        return
    if route == "/api/admin/users":
        if not session or session["principal"] != "admin":
            json_response(403, {"error": "Administrator sign-in is required."}, set_cookies)
            return
        json_response(200, {"users": service.admin_users()}, set_cookies)
        return
    if route == "/api/admin/environment":
        if not session or session["principal"] != "admin":
            json_response(403, {"error": "Administrator sign-in is required."}, set_cookies)
            return
        json_response(200, {"environment": public_environment()}, set_cookies)
        return
    if route in {"/api/admin/users/delete", "/api/admin/users/disable"}:
        if not session or session["principal"] != "admin":
            json_response(403, {"error": "Administrator sign-in is required."}, set_cookies)
            return
        payload = read_json_body()
        username = str(payload.get("username", ""))
        if route.endswith("/delete"):
            service.delete_account(username)
        else:
            service.disable_account(username)
        json_response(200, {"message": f"Account {username} updated."}, set_cookies)
        return
    json_response(404, {"error": "Not found."}, set_cookies)


if __name__ == "__main__":
    handle_request()
