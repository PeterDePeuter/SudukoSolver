#!/usr/bin/env python3
"""Upload the runtime files to the Sudoku Helper FTP host."""

from __future__ import annotations

from ftplib import FTP, error_perm
from pathlib import Path
import sys


HOST = "sudoku.depeuter.org"
USERNAME = "sudoku"
DEPLOY_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = DEPLOY_ROOT.parent
PASSWORD_FILE = PROJECT_ROOT / ".ftp_password"
PYTHON_ROOT = PROJECT_ROOT / "src" / "python"
WEB_ROOT = PROJECT_ROOT / "src" / "web"
RUNTIME_ROOT = PROJECT_ROOT / "runtime"
UPLOADS = (
    (PYTHON_ROOT / "app.py", "app.py"),
    (PYTHON_ROOT / "accounts.py", "accounts.py"),
    (WEB_ROOT / "gear.svg", "gear.svg"),
    (DEPLOY_ROOT / ".htaccess", ".htaccess"),
    (PYTHON_ROOT / "index.py", "index.py"),
    # This file contains only the admin password hash and is deployed directly
    # to the protected localstorage directory; it is never added to Git.
    (RUNTIME_ROOT / "admin_credentials.json", "localstorage/admin_credentials.json"),
    (WEB_ROOT / "index.html", "index.html"),
    (WEB_ROOT / "app.js", "app.js"),
    (WEB_ROOT / "account.html", "account.html"),
    (WEB_ROOT / "account.js", "account.js"),
    (WEB_ROOT / "admin.html", "admin.html"),
    (WEB_ROOT / "admin.js", "admin.js"),
    (WEB_ROOT / "styles.css", "styles.css"),
)


def ensure_directory(ftp: FTP, name: str) -> None:
    """Create a directory relative to the current remote directory if needed."""
    try:
        ftp.cwd(name)
    except error_perm:
        ftp.mkd(name)
        ftp.cwd(name)
    ftp.cwd("..")


def main() -> int:
    if not PASSWORD_FILE.is_file():
        print(f"Missing FTP password file: {PASSWORD_FILE}", file=sys.stderr)
        return 2
    missing_files = [str(local_path) for local_path, _ in UPLOADS if not local_path.is_file()]
    if missing_files:
        print("Missing deployment files:", file=sys.stderr)
        for missing_file in missing_files:
            print(f"  {missing_file}", file=sys.stderr)
        return 2
    password = PASSWORD_FILE.read_text(encoding="utf-8").strip()
    if not password:
        print(f"FTP password file is empty: {PASSWORD_FILE}", file=sys.stderr)
        return 2

    try:
        with FTP(HOST, timeout=30) as ftp:
            ftp.login(USERNAME, password)
            ensure_directory(ftp, "localstorage")

            for local_path, remote_path in UPLOADS:
                with local_path.open("rb") as source:
                    ftp.storbinary(f"STOR {remote_path}", source)
                print(f"Uploaded {remote_path}")

            # SITE CHMOD is the FTP equivalent of the requested quote command.
            print(ftp.sendcmd("SITE CHMOD 755 index.py"))
    except (OSError, error_perm) as error:
        print(f"FTP deployment failed: {error}", file=sys.stderr)
        return 1

    print("Deployment complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
