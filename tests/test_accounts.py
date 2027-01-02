import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "python"))

from accounts import AccountService


class RecoveryRateLimitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        root = Path(self.temp_dir.name)
        self.service = AccountService(root / "accounts.sqlite3", root / "admin.json", "")

    def test_password_reset_cookie_and_ip_limits(self) -> None:
        generic = (
            "If a verified account exists for that email address, "
            "a password-reset link has been sent."
        )
        blocked = (
            "Password reset requests are blocked by a rate limit for 24 hours. "
            "You can still play anonymously."
        )
        with patch.object(self.service, "_send_rate_alerts"):
            for attempt in range(5):
                message, _ = self.service.request_password_reset(
                    f"cookie-{attempt}@example.com", "same-recovery-cookie",
                    f"198.51.100.{attempt + 1}",
                )
                self.assertEqual(generic, message)
            message, _ = self.service.request_password_reset(
                "cookie-extra@example.com", "same-recovery-cookie", "198.51.100.10",
            )
            self.assertEqual(blocked, message)

            for attempt in range(20):
                message, _ = self.service.request_password_reset(
                    f"ip-{attempt}@example.com", f"recovery-cookie-{attempt}",
                    "203.0.113.1",
                )
                self.assertEqual(generic, message)
            message, _ = self.service.request_password_reset(
                "ip-extra@example.com", "recovery-cookie-extra", "203.0.113.1",
            )
            self.assertEqual(blocked, message)

    def test_otp_email_cookie_and_ip_limits(self) -> None:
        generic = (
            "If a verified account exists for that email address, "
            "a login code has been sent."
        )
        blocked = (
            "OTP requests are blocked by a rate limit for 24 hours. "
            "Password login and anonymous play remain available."
        )
        with patch.object(self.service, "_send_rate_alerts"):
            for attempt in range(10):
                message = self.service.request_otp(
                    f"cookie-{attempt}@example.com", "same-recovery-cookie",
                    f"198.51.100.{attempt + 1}",
                )
                self.assertEqual(generic, message)
            message = self.service.request_otp(
                "cookie-extra@example.com", "same-recovery-cookie", "198.51.100.20",
            )
            self.assertEqual(blocked, message)

            for attempt in range(80):
                message = self.service.request_otp(
                    f"ip-{attempt}@example.com", f"recovery-cookie-{attempt}",
                    "203.0.113.2",
                )
                self.assertEqual(generic, message)
            message = self.service.request_otp(
                "ip-extra@example.com", "recovery-cookie-extra", "203.0.113.2",
            )
            self.assertEqual(blocked, message)


if __name__ == "__main__":
    unittest.main()
