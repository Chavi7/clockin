"""Smoke tests for per-installation branding and image validation."""
import io
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "."))
from branding import setup_schema, get_brand, validate_logo
from PIL import Image


class BrandingTests(unittest.TestCase):
    def connect(self, existing=False):
        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE teachers (id INTEGER PRIMARY KEY)")
        if existing:
            db.execute("INSERT INTO teachers(id) VALUES (1)")
        setup_schema(db)
        return db

    def test_new_install_defaults_to_product(self):
        with self.connect() as db:
            brand = get_brand(db, "PRODUCT_NAME", "img/product-mark.svg")
            self.assertEqual(brand["mode"], "product")
            self.assertEqual(brand["name"], "PRODUCT_NAME")

    def test_existing_install_retains_organization(self):
        with self.connect(existing=True) as db:
            brand = get_brand(db, "PRODUCT_NAME", "img/product-mark.svg")
            self.assertEqual(brand["mode"], "organization")
            self.assertEqual(brand["name"], "Dragon Technologies")
            self.assertEqual(brand["school"], "CTEC")

    def test_existing_setting_not_overwritten(self):
        with self.connect() as db:
            db.execute("UPDATE branding_settings SET mode='combined', company_name='Example School'")
            db.commit()
            setup_schema(db)
            brand = get_brand(db, "PRODUCT_NAME", "img/product-mark.svg")
            self.assertEqual(brand["mode"], "combined")
            self.assertEqual(brand["name"], "Example School")

    def test_png_and_bad_upload(self):
        png = io.BytesIO()
        Image.new("RGB", (16, 16), "blue").save(png, "PNG")
        self.assertEqual(validate_logo(png.getvalue()), "image/png")
        with self.assertRaises(ValueError):
            validate_logo(b"not an image")


if __name__ == "__main__":
    unittest.main()
