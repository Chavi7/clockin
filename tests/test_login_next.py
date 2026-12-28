"""Login must never send the browser to another site, whatever `next` says."""
import os
import tempfile
import unittest

# app.py builds its schema at import time, so point it at a throwaway database
# before importing it.
os.environ["CLOCKIN_DATA_DIR"] = tempfile.mkdtemp(prefix="clockin-login-test-")
os.environ.setdefault("CLOCKIN_SECRET", "test-only-secret")

import app as clockin  # noqa: E402


class LoginNextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        clockin.app.test_client().post("/setup", data={
            "full_name": "Test Teacher",
            "username": "teacher1",
            "password": "testpass123",
            "confirm": "testpass123",
        })

    def login(self, next_value=None):
        """Log in, optionally with a ?next= value, and return the response."""
        query = {} if next_value is None else {"next": next_value}
        return clockin.app.test_client().post(
            "/login",
            data={"username": "teacher1", "password": "testpass123"},
            query_string=query,
        )

    def assert_sent_to(self, next_value, expected):
        response = self.login(next_value)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], expected)

    def test_offsite_next_falls_back_to_dashboard(self):
        offsite = {
            "absolute url": "https://example.com/phish",
            "protocol relative": "//example.com",
            "backslash": "/\\example.com",
            "backslash inside path": "/a\\b",
            "scheme without slashes": "javascript:alert(1)",
            "tab before host": "\t/example.com",
            "tab between slashes": "/\t/evil.com",
            "newline between slashes": "/\n/evil.com",
            "carriage return": "/\r/evil.com",
            "empty": "",
        }
        for label, value in offsite.items():
            with self.subTest(label):
                self.assert_sent_to(value, "/dashboard")

    def test_missing_next_goes_to_dashboard(self):
        self.assert_sent_to(None, "/dashboard")

    def test_every_control_character_is_rejected(self):
        for code in list(range(0x00, 0x20)) + [0x7F]:
            with self.subTest(ord=code):
                self.assert_sent_to(f"/a{chr(code)}b", "/dashboard")

    def test_local_next_is_kept(self):
        for value in ("/roster", "/dashboard?period=A.M.", "/roster/1/history"):
            with self.subTest(value):
                self.assert_sent_to(value, value)

    def test_login_still_works(self):
        client = clockin.app.test_client()
        response = client.post(
            "/login",
            data={"username": "teacher1", "password": "testpass123"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/dashboard")
        self.assertEqual(client.get("/dashboard").status_code, 200)


if __name__ == "__main__":
    unittest.main()
