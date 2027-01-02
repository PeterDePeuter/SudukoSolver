#!/usr/bin/env python3
"""Create or replace the private administrator credential file."""

from __future__ import annotations

import getpass
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile

from accounts import hash_password, load_admin_credentials, verify_password


ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = (
    ROOT.parent.parent
    if ROOT.name == "python" and ROOT.parent.name == "src"
    else ROOT
)
RUNTIME_ROOT = PROJECT_ROOT / "runtime" if PROJECT_ROOT != ROOT else ROOT / "localstorage"
DEFAULT_FILE = RUNTIME_ROOT / "admin_credentials.json"


def main() -> int:
    destination = Path(os.environ.get("SUDOKU_ADMIN_CREDENTIALS", str(DEFAULT_FILE))).expanduser().resolve()
    if sys.argv[1:] == ["--check"]:
        credentials = load_admin_credentials(destination)
        if not credentials:
            print(f"Administrator credential file is missing or invalid: {destination}")
            return 2
        password = getpass.getpass("Administrator password to verify: ")
        if verify_password(password, credentials["password_hash"]):
            print("The password matches the administrator credential file.")
            return 0
        print("The password does not match the administrator credential file.")
        return 1

    if sys.argv[1:]:
        print("Usage: python admin_credentials.py [--check]")
        return 2

    email = input("Administrator email: ").strip()
    if not email or "@" not in email or len(email) > 254:
        print("Enter a valid administrator email address.")
        return 2
    password = getpass.getpass("New administrator password (at least 12 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("The passwords do not match.")
        return 2
    try:
        password_hash = hash_password(password)
    except ValueError as error:
        print(error)
        return 2
    document = {
        "version": 1,
        "username": "admin",
        "email": email,
        "password_hash": password_hash,
        "credential_version": secrets.token_urlsafe(24),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".admin_credentials_", suffix=".tmp", dir=destination.parent
        )
        temporary_path = Path(temporary_name)
        if hasattr(os, "fchmod"):
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
            json.dump(document, output, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary_path, destination)
        if os.name == "posix":
            destination.chmod(0o600)
    except OSError as error:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
        print(f"Could not write administrator credential file: {error}")
        return 1
    print(f"Administrator credentials saved to {destination}")
    print("The previous administrator credential version is invalidated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
