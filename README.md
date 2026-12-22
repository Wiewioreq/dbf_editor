# DBF Editor — public demonstration

A standalone Python dBASE III reader and editor using synthetic inventory
records. This public portfolio edition is independent of the original
production-oriented implementation, which remains privately archived.

## Features

- Read-only inspection by default; desktop GUI and command-line interface.
- Character, numeric, date and logical fields with input validation.
- Skip logically deleted records.
- Create a byte-for-byte backup before an expressly confirmed edit.
- Export active records to CSV.

## Run

Python 3.11+ with the standard library (Tkinter for the GUI).

```powershell
python dbf_tool.py sample demo.dbf
python dbf_tool.py inspect demo.dbf
python dbf_tool.py edit demo.dbf 1 QTY 15
python dbf_tool.py edit demo.dbf 1 QTY 15 --apply
python dbf_tool.py export demo.dbf demo.csv
python gui.py
```

The edit command is a dry-run without `--apply`. The sample generator creates
only fictitious product records. The default code page is cp1252; CLI operations
accept `--encoding` for compatibility.

## Tests

```powershell
python -m unittest discover -v
```

The tests verify editing, backups, CSV export, rejected invalid input and
unsupported file formats. This limited implementation supports dBASE III
without memos. It does not support every DBF dialect, index format or concurrent
writer, and should not be used against live databases. No internal schemas,
customer data or proprietary file samples are included.
