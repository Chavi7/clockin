"""Times are stored in UTC and shown in the classroom's timezone."""
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone

# app.py builds its schema at import time, so point it at a throwaway database.
os.environ["CLOCKIN_DATA_DIR"] = tempfile.mkdtemp(prefix="clockin-time-test-")
os.environ.setdefault("CLOCKIN_SECRET", "test-only-secret")
os.environ["CLOCKIN_TZ"] = "America/New_York"

import app as clockin  # noqa: E402

REAL_DATETIME = datetime


def freeze_at(instant):
    """Make the app think 'now' is `instant` (a UTC datetime)."""
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return cls._instant.replace(tzinfo=None)
            return cls._instant.astimezone(tz)

    FrozenDatetime._instant = instant
    clockin.datetime = FrozenDatetime
    return FrozenDatetime


def unfreeze():
    clockin.datetime = REAL_DATETIME


class TimeTests(unittest.TestCase):
    def tearDown(self):
        unfreeze()

    # ---------- display ----------

    def test_winter_time_is_eastern_standard(self):
        # 00:30 UTC in December = 19:30 the evening before in New York.
        self.assertEqual(clockin.fmt_time("2026-12-28T00:30:00"), "7:30 PM")

    def test_summer_time_is_eastern_daylight(self):
        # 04:30 UTC in July = 00:30 in New York (UTC-4).
        self.assertEqual(clockin.fmt_time("2026-07-01T04:30:00"), "12:30 AM")

    def test_stored_offset_is_respected(self):
        self.assertEqual(clockin.fmt_time("2026-12-28T00:30:00+00:00"), "7:30 PM")

    def test_empty_and_junk_values(self):
        self.assertEqual(clockin.fmt_time(None), "—")
        self.assertEqual(clockin.fmt_time(""), "—")
        self.assertEqual(clockin.fmt_time("not a time"), "not a time")

    def test_template_filter_reads_database_timestamps(self):
        # SQLite stores "2026-12-28 00:30:00" with a space, not a T.
        self.assertEqual(clockin.local_time("2026-12-28 00:30:00"),
                         "2026-12-27 7:30 PM")
        self.assertEqual(clockin.local_time(None), "—")

    def test_duration_survives_the_dst_change(self):
        # 1:30 AM EDT to 2:30 AM EST on the night clocks go back: two hours.
        self.assertEqual(
            clockin.fmt_duration("2026-11-01T05:30:00", "2026-11-01T07:30:00"),
            "2h 0m",
        )

    # ---------- today and stored times ----------

    def test_today_follows_eastern_midnight(self):
        freeze_at(REAL_DATETIME(2026, 12, 28, 3, 30, tzinfo=timezone.utc))  # 22:30 EST, still the 27th
        self.assertEqual(clockin.today_str(), "2026-12-27")

        freeze_at(REAL_DATETIME(2026, 12, 28, 5, 30, tzinfo=timezone.utc))  # 00:30 EST, the 28th
        self.assertEqual(clockin.today_str(), "2026-12-28")


class ScanTimeTests(unittest.TestCase):
    def setUp(self):
        self.client = clockin.app.test_client()
        self.client.post("/setup", data={
            "full_name": "Test Teacher",
            "username": "teacher1",
            "password": "testpass123",
            "confirm": "testpass123",
        })
        self.client.post("/login", data={"username": "teacher1", "password": "testpass123"})

        db = self.db()
        db.execute("DELETE FROM shifts")
        db.execute("DELETE FROM employees")
        db.commit()
        db.close()

        self.client.post(
            "/roster/upload",
            data={"roster": (io.BytesIO(
                b"name,student_id,school,course,period\n"
                b"Alex Rivera,130001,CTEC,IT Fundamentals,A.M.\n"
            ), "roster.csv")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )

    def tearDown(self):
        unfreeze()

    def db(self):
        db = sqlite3.connect(clockin.DB_PATH)
        db.row_factory = sqlite3.Row
        return db

    def test_evening_scan_is_filed_on_the_eastern_date(self):
        # 03:30 UTC is 10:30 PM on the previous day in New York. A P.M. class
        # that runs late must stay on its own sheet.
        freeze_at(REAL_DATETIME(2026, 12, 28, 3, 30, tzinfo=timezone.utc))

        scan = self.client.post("/api/scan", json={"raw": "ITF-001"})
        self.assertEqual(scan.status_code, 200)
        self.assertEqual(scan.json["time"], "10:30 PM")

        db = self.db()
        shift = db.execute("SELECT * FROM shifts").fetchone()
        db.close()
        self.assertEqual(shift["date"], "2026-12-27")
        self.assertEqual(shift["clock_in_at"], "2026-12-28T03:30:00")

        dashboard = self.client.get("/dashboard")
        self.assertIn(b"10:30 PM", dashboard.data)
        self.assertIn(b"2026-12-27", dashboard.data)

    def test_morning_scan_stays_on_the_same_date(self):
        # 12:45 UTC = 7:45 AM EST — a normal A.M. clock-in.
        freeze_at(REAL_DATETIME(2026, 12, 28, 12, 45, tzinfo=timezone.utc))

        self.client.post("/api/scan", json={"raw": "ITF-001"})

        db = self.db()
        shift = db.execute("SELECT * FROM shifts").fetchone()
        db.close()
        self.assertEqual(shift["date"], "2026-12-28")
        self.assertEqual(shift["clock_in_at"], "2026-12-28T12:45:00")


if __name__ == "__main__":
    unittest.main()
