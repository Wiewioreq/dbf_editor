import csv
from pathlib import Path
import tempfile
import unittest
from dbf_tool import DBF, make_sample


class DBFTests(unittest.TestCase):
    def test_roundtrip_and_backup(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "example.dbf"
            make_sample(p)
            original = p.read_bytes()
            db = DBF(p)
            self.assertEqual(list(db.records())[0][1]["QTY"], "12")
            backup = db.edit(1, "QTY", "15")
            self.assertEqual(backup.read_bytes(), original)
            self.assertEqual(list(DBF(p).records())[0][1]["QTY"], "15")
            out = p.with_suffix(".csv")
            DBF(p).export_csv(out)
            with out.open(newline="") as f:
                self.assertEqual(next(csv.DictReader(f))["QTY"], "15")

    def test_invalid_edit_does_not_modify(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "example.dbf"
            make_sample(p)
            before = p.read_bytes()
            with self.assertRaises(ValueError):
                DBF(p).edit(1, "QTY", "10000000")
            self.assertEqual(p.read_bytes(), before)

    def test_unsupported_format(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.dbf"
            p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                DBF(p)


if __name__ == "__main__":
    unittest.main()
