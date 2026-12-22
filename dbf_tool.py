"""Standalone dBASE III demo: inspect, export and safely edit synthetic DBF data."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
import os
from pathlib import Path
import shutil
import struct
import tempfile
import uuid


@dataclass(frozen=True)
class Field:
    name: str
    kind: str
    length: int
    decimals: int = 0


def encode_value(field: Field, value: str, encoding: str) -> bytes:
    value = str(value)
    if field.kind == "C":
        raw = value.encode(encoding)
        if any(x < 32 for x in raw):
            raise ValueError("Control characters are not supported.")
        if len(raw) > field.length:
            raise ValueError("Text does not fit field.")
        return raw.ljust(field.length, b" ")
    if field.kind == "N":
        if not value.strip():
            return b" " * field.length
        try:
            number = Decimal(value)
            if not number.is_finite():
                raise ValueError("Numeric value must be finite.")
            scale = Decimal(1).scaleb(-field.decimals)
            if number.quantize(scale) != number:
                raise ValueError("Too many decimal places.")
            raw = format(number, f".{field.decimals}f").encode("ascii")
        except InvalidOperation as exc:
            raise ValueError("Invalid number.") from exc
        if len(raw) > field.length:
            raise ValueError("Number does not fit field.")
        return raw.rjust(field.length, b" ")
    if field.kind == "D":
        if not value:
            return b" " * 8
        return date.fromisoformat(value).strftime("%Y%m%d").encode("ascii")
    if field.kind == "L":
        v = value.strip().upper()
        if v not in ("T", "F", "?"):
            raise ValueError("Logical values must be T, F or ?.")
        return v.encode("ascii")
    raise ValueError("Unsupported field kind.")


class DBF:
    def __init__(self, path: Path, encoding="cp1252"):
        self.path = path
        self.encoding = encoding
        self.raw = path.read_bytes()
        if len(self.raw) < 33 or self.raw[0] != 0x03:
            raise ValueError("Only dBASE III tables without memo files are supported.")
        self.count, self.header_len, self.record_len = struct.unpack_from("<IHH", self.raw, 4)
        if self.header_len < 33 or self.header_len > len(self.raw) or self.raw[self.header_len - 1] != 0x0D:
            raise ValueError("Invalid field header.")
        if (self.header_len - 33) % 32 or self.header_len + self.count * self.record_len > len(self.raw):
            raise ValueError("Invalid DBF size.")
        self.fields = []
        offset = 1
        self.offsets = {}
        for i in range(32, self.header_len - 1, 32):
            desc = self.raw[i:i + 32]
            name = desc[:11].split(b"\0", 1)[0].decode("ascii")
            kind = chr(desc[11])
            size, decimals = desc[16:18]
            if not name or name.casefold() in {f.name.casefold() for f in self.fields} or kind not in "CNDL" or not size:
                raise ValueError("Unsupported or invalid field.")
            if (kind == "D" and size != 8) or (kind == "L" and size != 1) or (kind == "N" and decimals >= size):
                raise ValueError("Invalid field dimensions.")
            self.fields.append(Field(name, kind, size, decimals))
            self.offsets[name] = offset
            offset += size
        if offset != self.record_len:
            raise ValueError("Record length does not match header.")

    def records(self):
        for index in range(self.count):
            start = self.header_len + index * self.record_len
            marker = self.raw[start]
            if marker == 0x2A:
                continue
            if marker != 0x20:
                raise ValueError("Invalid deletion marker.")
            row = {}
            for field in self.fields:
                pos = start + self.offsets[field.name]
                raw = self.raw[pos:pos + field.length]
                value = raw.decode(self.encoding).strip()
                if field.kind == "D" and value:
                    value = date(int(value[:4]), int(value[4:6]), int(value[6:8])).isoformat()
                row[field.name] = value
            yield index + 1, row

    def edit(self, record: int, field_name: str, value: str) -> Path:
        if not 1 <= record <= self.count:
            raise ValueError("Record number out of range.")
        field = next((x for x in self.fields if x.name == field_name), None)
        if field is None:
            raise ValueError("Unknown field.")
        start = self.header_len + (record - 1) * self.record_len
        if self.raw[start] != 0x20:
            raise ValueError("Cannot modify a deleted or invalid record.")
        encoded = encode_value(field, value, self.encoding)
        if self.path.read_bytes() != self.raw:
            raise ValueError("DBF changed since it was opened.")
        backup = self.path.with_name(self.path.name + "." + uuid.uuid4().hex[:12] + ".bak")
        with backup.open("xb") as f:
            f.write(self.raw)
        updated = bytearray(self.raw)
        pos = start + self.offsets[field.name]
        updated[pos:pos + field.length] = encoded
        today = date.today()
        updated[1:4] = bytes([today.year - 1900, today.month, today.day])
        fd, tmp_name = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            tmp.write_bytes(updated)
            DBF(tmp, self.encoding)
            if self.path.read_bytes() != self.raw:
                raise ValueError("DBF changed during editing; original backup retained.")
            os.replace(tmp, self.path)
        finally:
            tmp.unlink(missing_ok=True)
        return backup

    def export_csv(self, path: Path):
        with path.open("x", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["record"] + [field.name for field in self.fields])
            writer.writeheader()
            for number, row in self.records():
                # Prevent spreadsheet formula injection when viewing exported text.
                row = {k: "'" + v if v.startswith(("=", "+", "-", "@")) and next(f.kind for f in self.fields if f.name == k) == "C" else v for k, v in row.items()}
                writer.writerow({"record": number, **row})


def make_sample(path: Path):
    fields = [Field("ITEM", "C", 16), Field("QTY", "N", 5), Field("PRICE", "N", 8, 2), Field("ACTIVE", "L", 1)]
    rows = [["Example pen", "12", "1.25", "T"], ["Demo notebook", "4", "3.50", "T"]]
    header_len = 32 + 32 * len(fields) + 1
    record_len = 1 + sum(f.length for f in fields)
    h = bytearray(32)
    today = date.today()
    h[:4] = bytes([0x03, today.year - 1900, today.month, today.day])
    struct.pack_into("<IHH", h, 4, len(rows), header_len, record_len)
    with path.open("xb") as out:
        out.write(h)
        for field in fields:
            desc = bytearray(32)
            desc[:len(field.name)] = field.name.encode("ascii")
            desc[11], desc[16], desc[17] = ord(field.kind), field.length, field.decimals
            out.write(desc)
        out.write(b"\r")
        for row in rows:
            out.write(b" " + b"".join(encode_value(f, v, "cp1252") for f, v in zip(fields, row)))
        out.write(b"\x1a")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("sample", "inspect", "export", "edit"):
        c = sub.add_parser(cmd)
        c.add_argument("file", type=Path)
        if cmd != "sample":
            c.add_argument("--encoding", default="cp1252")
        if cmd == "export":
            c.add_argument("csv", type=Path)
        if cmd == "edit":
            c.add_argument("record", type=int)
            c.add_argument("field")
            c.add_argument("value")
            c.add_argument("--apply", action="store_true")
    a = p.parse_args()
    if a.cmd == "sample":
        make_sample(a.file)
        return
    db = DBF(a.file, a.encoding)
    if a.cmd == "inspect":
        print([f.name for f in db.fields])
        for index, row in db.records():
            print(index, row)
    elif a.cmd == "export":
        db.export_csv(a.csv)
    elif a.apply:
        print("Updated; original backed up to", db.edit(a.record, a.field, a.value))
    else:
        print(f"Dry-run: record {a.record}, field {a.field}, proposed value {a.value!r}. Add --apply to edit.")


if __name__ == "__main__":
    main()
