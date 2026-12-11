"""Deployment-specific branding. Settings live in the existing application SQLite volume."""
import secrets
import io
from PIL import Image, UnidentifiedImageError
from flask import session

MODES = ("product", "organization", "combined")
MAX_LOGO_BYTES = 1024 * 1024

def setup_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS branding_settings (
        id INTEGER PRIMARY KEY CHECK(id = 1),
        mode TEXT NOT NULL DEFAULT 'product',
        company_name TEXT NOT NULL DEFAULT 'Dragon Technologies',
        school_name TEXT NOT NULL DEFAULT 'CTEC',
        logo BLOB,
        logo_mime TEXT
    )""")
    # Preserve Dragon Technologies for already-configured classroom installations;
    # fresh installations start with the standalone product identity.
    existing = conn.execute("SELECT COUNT(*) FROM teachers").fetchone()[0] > 0
    initial_mode = "organization" if existing else "product"
    conn.execute("""INSERT OR IGNORE INTO branding_settings
        (id, mode, company_name, school_name) VALUES (1, ?, 'Dragon Technologies', 'CTEC')""", (initial_mode,))
    conn.commit()

def get_brand(conn, product, product_logo):
    row = conn.execute("SELECT * FROM branding_settings WHERE id = 1").fetchone()
    mode = row["mode"] if row and row["mode"] in MODES else "product"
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
    try:
        with Image.open(io.BytesIO(data)) as picture:
            if picture.format not in ("PNG", "JPEG"):
                raise ValueError("Only PNG or JPEG images are supported.")
            if picture.width > 2048 or picture.height > 2048:
                raise ValueError("Logo dimensions must be at most 2048 x 2048.")
            picture.verify()
            return "image/png" if picture.format == "PNG" else "image/jpeg"
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("The uploaded image is invalid.")

def csrf_token():
    if "branding_csrf" not in session:
        session["branding_csrf"] = secrets.token_urlsafe(32)
    return session["branding_csrf"]

def valid_csrf(token):
    return bool(token) and secrets.compare_digest(token, session.get("branding_csrf", ""))
