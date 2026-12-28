"""Roster upload: re-uploading a roster must update students, not copy them."""
import csv
import io
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

# app.py builds its schema at import time, so point it at a throwaway database
# before importing it.
os.environ["CLOCKIN_DATA_DIR"] = tempfile.mkdtemp(prefix="clockin-roster-test-")
os.environ.setdefault("CLOCKIN_SECRET", "test-only-secret")

import app as clockin  # noqa: E402

SAMPLE_CSV = (Path(__file__).resolve().parents[1] / "sample_roster.csv").read_bytes()
HEADER = ["employee_id", "student_id", "first_name", "last_name", "course",
          "school", "period", "role"]


def make_csv(rows):
    """Build a CSV in the older first_name/last_name style."""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=HEADER, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return out.getvalue().encode("utf-8")


class RosterUploadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = clockin.app.test_client()

    def setUp(self):
        client = self.client
        client.post("/setup", data={
            "full_name": "Test Teacher",
            "username": "teacher1",
            "password": "testpass123",
            "confirm": "testpass123",
        })
        client.post("/login", data={"username": "teacher1", "password": "testpass123"})

        # Every test starts with an empty roster; accounts are kept.
        db = self.db()
        db.execute("DELETE FROM employees")
        db.commit()
        db.close()

    # ---------- helpers ----------

    def db(self):
        db = sqlite3.connect(clockin.DB_PATH)
        db.row_factory = sqlite3.Row
        return db

    def teacher_id(self, username):
        db = self.db()
        row = db.execute("SELECT id FROM teachers WHERE username = ?", (username,)).fetchone()
        db.close()
        return row["id"] if row else None

    def employees(self):
        db = self.db()
        rows = db.execute("SELECT * FROM employees ORDER BY id").fetchall()
        db.close()
        return rows

    def upload(self, csv_bytes, client=None):
        client = client or self.client
        return client.post(
            "/roster/upload",
            data={"roster": (io.BytesIO(csv_bytes), "roster.csv")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )

    # ---------- tests ----------

    def test_sample_roster_uploads_then_re_uploads_without_duplicates(self):
        first = self.upload(SAMPLE_CSV)
        self.assertEqual(len(self.employees()), 23)
        self.assertIn(b"Added 23", first.data)
        first_ids = {e["student_id"]: e["employee_id"] for e in self.employees()}

        second = self.upload(SAMPLE_CSV)
        self.assertIn(b"Added 0, updated 23", second.data)
        self.assertEqual(len(self.employees()), 23)

        # Every student keeps the employee id from the first upload, so
        # badges printed before the re-upload still scan.
        second_ids = {e["student_id"]: e["employee_id"] for e in self.employees()}
        self.assertEqual(first_ids, second_ids)

    def test_blank_employee_id_matches_on_student_id(self):
        self.upload(make_csv([
            {"student_id": "777", "first_name": "Ada", "last_name": "Byron",
             "course": "IT Fundamentals", "school": "CTEC", "period": "A.M.",
             "role": "Help Desk Technician"},
        ]))
        before = self.employees()[0]

        self.upload(make_csv([
            {"student_id": "777", "first_name": "Ada", "last_name": "Byron",
             "course": "IT Fundamentals", "school": "CTEC", "period": "P.M.",
             "role": "6S Manager"},
        ]))
        after = self.employees()
        self.assertEqual(len(after), 1)
        self.assertEqual(after[0]["employee_id"], before["employee_id"])
        self.assertEqual(after[0]["role"], "6S Manager")
        self.assertEqual(after[0]["period"], "P.M.")

    def test_filled_employee_id_wins_over_student_id(self):
        self.upload(SAMPLE_CSV)
        target = next(e for e in self.employees() if e["employee_id"] == "ITF-001")

        self.upload(make_csv([
            {"employee_id": "ITF-001", "student_id": "999999",
             "first_name": target["first_name"], "last_name": target["last_name"],
             "course": "IT Fundamentals", "school": "CTEC", "period": "A.M.",
             "role": target["role"]},
        ]))
        rows = self.employees()
        self.assertEqual(len(rows), 23)
        changed = next(e for e in rows if e["employee_id"] == "ITF-001")
        self.assertEqual(changed["student_id"], "999999")

    def test_match_only_looks_at_the_uploading_teachers_students(self):
        admin_client = self.client
        admin_client.post("/teachers/new", data={
            "full_name": "Second Teacher",
            "username": "teacher2",
            "password": "testpass123",
            "role": "teacher",
        })
        teacher2 = clockin.app.test_client()
        teacher2.post("/login", data={"username": "teacher2", "password": "testpass123"})
        # A new account must pick its own password before it can do anything.
        teacher2.post("/profile", data={
            "new_password": "teacher2pass",
            "confirm": "teacher2pass",
        })

        self.upload(make_csv([
            {"student_id": "555", "first_name": "Robin", "last_name": "Vale",
             "course": "IT Fundamentals", "school": "CTEC", "period": "A.M."},
        ]), client=teacher2)
        original = self.employees()[0]
        self.assertEqual(original["owner_teacher_id"], self.teacher_id("teacher2"))

        # Admin uploads the same student ID: not one of the admin's own
        # students, so a separate row is created and teacher2's is untouched.
        self.upload(make_csv([
            {"student_id": "555", "first_name": "Robin", "last_name": "Vale",
             "course": "IT Fundamentals", "school": "CTEC", "period": "P.M."},
        ]))
        rows = self.employees()
        self.assertEqual(len(rows), 2)
        still = next(e for e in rows if e["employee_id"] == original["employee_id"])
        self.assertEqual(still["owner_teacher_id"], original["owner_teacher_id"])
        self.assertEqual(still["period"], "A.M.")

    def test_two_existing_students_with_one_student_id_are_left_alone(self):
        db = self.db()
        owner = self.teacher_id("teacher1")
        for eid, name in (("ITF-901", "First Copy"), ("ITF-902", "Second Copy")):
            db.execute(
                "INSERT INTO employees (employee_id, school, first_name, last_name,"
                " student_id, course, period, owner_teacher_id)"
                " VALUES (?, 'CTEC', ?, 'Dup', '424242', 'IT Fundamentals', 'A.M.', ?)",
                (eid, name, owner),
            )
        db.commit()
        db.close()

        response = self.upload(make_csv([
            {"student_id": "424242", "first_name": "Brand", "last_name": "New",
             "course": "IT Fundamentals", "school": "CTEC", "period": "P.M."},
        ]))

        rows = self.employees()
        self.assertEqual(len(rows), 2)
        self.assertEqual([e["first_name"] for e in rows], ["First Copy", "Second Copy"])
        self.assertIn(b"skipped", response.data)
        self.assertIn(b"2 existing students", response.data)

    def test_same_student_id_twice_in_one_file_makes_one_student(self):
        response = self.upload(make_csv([
            {"student_id": "808", "first_name": "Kim", "last_name": "Ruiz",
             "course": "IT Fundamentals", "school": "CTEC", "period": "A.M."},
            {"student_id": "808", "first_name": "Kim", "last_name": "Ruiz",
             "course": "IT Fundamentals", "school": "CTEC", "period": "A.M."},
        ]))
        self.assertEqual(len(self.employees()), 1)
        self.assertIn(b"Added 1, updated 1", response.data)

    def test_blank_student_id_still_inserts_a_new_student(self):
        row = {"first_name": "Sky", "last_name": "Blue",
               "course": "IT Fundamentals", "school": "CTEC", "period": "A.M."}
        self.upload(make_csv([row]))
        self.upload(make_csv([row]))
        rows = self.employees()
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0]["employee_id"], rows[1]["employee_id"])


if __name__ == "__main__":
    unittest.main()
