"""Gear page: shows what each student has checked out in Inventra."""
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

# app.py builds its schema at import time, so point it at a throwaway database.
os.environ["CLOCKIN_DATA_DIR"] = tempfile.mkdtemp(prefix="clockin-gear-test-")
os.environ.setdefault("CLOCKIN_SECRET", "test-only-secret")

import app as clockin  # noqa: E402

KEY = "test-key"


class FakeInventra(BaseHTTPRequestHandler):
    status = 200
    body = b""
    seen_auth = None

    def do_GET(self):
        type(self).seen_auth = self.headers.get("Authorization")
        self.send_response(self.status)
        self.end_headers()
        self.wfile.write(self.body)

    def log_message(self, *args):
        pass


def checkout(employee_id, item, overdue=False, name="Someone"):
    return {"employee_id": employee_id, "student_name": name,
            "item_code": item, "item_name": "Laptop",
            "checkout_at": "2026-12-28T14:00:00",
            "due_at": "2027-01-04T14:00:00", "overdue": overdue}


class GearTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeInventra)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.admin = clockin.app.test_client()
        login = {"username": "teacher1", "password": "testpass123"}
        cls.admin.post("/setup", data={
            **login, "full_name": "Test Teacher", "confirm": "testpass123"})
        cls.admin.post("/login", data=login)

        db = sqlite3.connect(clockin.DB_PATH)
        cls.admin_id = db.execute(
            "SELECT id FROM teachers WHERE username = 'teacher1'").fetchone()[0]
        db.execute("DELETE FROM teachers WHERE username = 'gearteacher'")
        other = db.execute(
            "INSERT INTO teachers (username, password_hash, full_name)"
            " VALUES ('gearteacher', ?, 'Other')",
            (clockin.hash_password("testpass123"),)).lastrowid
        db.execute("DELETE FROM employees")
        for eid, first, owner in (("ITF-001", "Alex", cls.admin_id),
                                  ("CYB1-001", "Bailey", other)):
            db.execute(
                "INSERT INTO employees (employee_id, school, first_name,"
                " last_name, course, period, owner_teacher_id)"
                " VALUES (?, 'CTEC', ?, 'Test', 'IT Fundamentals', 'A.M.', ?)",
                (eid, first, owner))
        db.commit()
        db.close()
        cls.teacher = clockin.app.test_client()
        cls.teacher.post("/login", data={
            "username": "gearteacher", "password": "testpass123"})

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        os.environ["INVENTRA_URL"] = f"http://127.0.0.1:{self.server.server_port}"
        os.environ["CLOCKIN_API_KEY"] = KEY
        self.addCleanup(os.environ.pop, "INVENTRA_URL", None)
        self.addCleanup(os.environ.pop, "CLOCKIN_API_KEY", None)
        FakeInventra.status = 200
        self.serve(checkout("ITF-001", "DT-LAP-001"),
                   checkout("CYB1-001", "DT-LAP-002", overdue=True),
                   checkout("HAND-001", "DT-LAP-003", name="Hand Added"))

    def serve(self, *rows):
        FakeInventra.body = json.dumps({"checkouts": rows}).encode()

    # ---------- who sees what ----------

    def test_teacher_sees_only_their_own_students_gear(self):
        page = self.teacher.get("/gear?scope=all").text
        self.assertIn("DT-LAP-002", page)
        self.assertIn("Bailey Test", page)
        self.assertIn("OVERDUE", page)
        self.assertNotIn("DT-LAP-001", page)
        self.assertNotIn("DT-LAP-003", page)

    def test_admin_all_view_includes_students_missing_from_clockin(self):
        page = self.admin.get("/gear?scope=all").text
        for text in ("DT-LAP-001", "DT-LAP-002", "DT-LAP-003", "Hand Added",
                     "Jan 04, 2027"):
            self.assertIn(text, page)

    def test_admin_default_view_is_their_own_students(self):
        page = self.admin.get("/gear").text
        self.assertIn("DT-LAP-001", page)
        self.assertNotIn("DT-LAP-002", page)

    def test_gear_needs_a_login(self):
        self.assertEqual(
            clockin.app.test_client().get("/gear").status_code, 302)

    def test_key_is_sent_in_the_header(self):
        self.admin.get("/gear")
        self.assertEqual(FakeInventra.seen_auth, f"Bearer {KEY}")

    # ---------- when Inventra can't answer ----------

    def test_problems_are_explained_instead_of_crashing(self):
        for status, body, message in (
                (401, b"", "rejected the key"),
                (503, b"", "not set there"),
                (404, b"", "needs updating"),
                (500, b"", "HTTP 500"),
                (200, b"<html>setup</html>", "unexpected answer"),
                (200, b"[]", "unexpected answer"),
                (200, b'{"checkouts": [1]}', "unexpected answer")):
            with self.subTest(status=status, body=body):
                FakeInventra.status, FakeInventra.body = status, body
                response = self.admin.get("/gear")
                self.assertEqual(response.status_code, 200)
                self.assertIn(message, response.text)

    def test_unreachable_inventra_is_explained(self):
        os.environ["INVENTRA_URL"] = "http://127.0.0.1:9"
        self.assertIn("Could not reach Inventra", self.admin.get("/gear").text)

    def test_unconfigured_link_is_explained_and_hidden_from_the_menu(self):
        self.assertIn('href="/gear"', self.admin.get("/roster").text)
        del os.environ["INVENTRA_URL"]
        self.assertIn("not set up", self.admin.get("/gear").text)
        self.assertNotIn('href="/gear"', self.admin.get("/roster").text)
        os.environ["INVENTRA_URL"] = "x"  # so cleanup finds it

    # ---------- roster API ----------

    def test_roster_api_includes_course(self):
        for url in ("/api/roster", "/api/roster?active=1"):
            rows = self.admin.get(url, headers={
                "Authorization": f"Bearer {KEY}"}).json["employees"]
            self.assertEqual(rows[0]["course"], "IT Fundamentals")


if __name__ == "__main__":
    unittest.main()
