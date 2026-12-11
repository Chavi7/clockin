"""Deployment-specific branding. Settings live in the existing application SQLite volume."""
import secrets
from flask import session

MODES = ("product", "organization", "combined")
MAX_LOGO_BYTES = 1024 * 1024

def setup_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS branding_settings (
        id INTEGER PRIMARY KEY CHECK(id = 1),
        mode TEXT NOT NULL DEFAULT 'organization',
        company_name TEXT NOT NULL DEFAULT 'Dragon Technologies',
        school_name TEXT NOT NULL DEFAULT 'CTEC',
        logo BLOB,
        logo_mime TEXT
    )""")
    conn.execute("""INSERT OR IGNORE INTO branding_settings
        (id, mode, company_name, school_name) VALUES (1, 'organization', 'Dragon Technologies', 'CTEC')""")
    conn.commit()

def get_brand(conn, product, product_logo):
    row = conn.execute("SELECT * FROM branding_settings WHERE id = 1").fetchone()
    mode = row["mode"] if row and row["mode"] in MODES else "organization"
    company = (row["company_name"] if row else "Dragon Technologies") or "Dragon Technologies"
    school = (row["school_name"] if row else "CTEC") or "CTEC"
    return {
        "mode": mode, "company": company, "school": school,
        "name": product if mode == "product" else company,
        "subtitle": ("Asset & Inventory Management" if product == "INVENTRA" else "Time & Attendance") if mode == "product" else school,
        "logo": product_logo if mode == "product" else ("/branding/logo" if row and row["logo"] else "img/dragonforge-icon-sm.png"),
        "custom_logo": bool(row and row["logo"]),
        "powered_by": product if mode == "combined" else "",
        "product": product,
    }

def validate_logo(data):
    if not data or len(data) > MAX_LOGO_BYTES:
        raise ValueError("Upload a PNG or JPEG smaller than 1 MB.")
    if data.startswith(b"\x89PNG\\r\\n\\x1a\\n"):
        return "image/png"
    if data.startswith(b"\xff\\xd8\\xff") and data.endswith(b"\xff\\xd9"):
        return "image/jpeg"
    raise ValueError("Only PNG or JPEG logo images are supported.")

def csrf_token():
    if "branding_csrf" not in session:
        session["branding_csrf"] = secrets.token_urlsafe(32)
    return session["branding_csrf"]

def valid_csrf(token):
    return bool(token) and secrets.compare_digest(token, session.get("branding_csrf", ""))
