"""
Чтение пакетов xls/xlsx/csv без потери ведущих нулей и дат.
"""
import csv
import io
from pathlib import Path
from typing import List, Dict, Any
import pandas as pd


class FileReadResult:
    def __init__(self, headers: List[str], rows: List[Dict[str, Any]], meta: Dict[str, Any]):
        self.headers = headers
        self.rows = rows
        self.meta = meta


def _detect_encoding(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    try:
        raw.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        raw.decode("cp1251")
        return "cp1251"
    except UnicodeDecodeError:
        return "latin-1"


def _detect_delimiter(text_sample: str) -> str:
    for d in (";", "\t"):
        if text_sample.count(d) > text_sample.count(","):
            return d
    return "," if "," in text_sample else ";"


def read_package(path: Path) -> FileReadResult:
    ext = path.suffix.lower()
    meta: Dict[str, Any] = {"ext": ext, "size_bytes": path.stat().st_size}
    raw_bytes = path.read_bytes()

    meta["is_zip"] = raw_bytes[:2] == b"PK"
    meta["is_ole2"] = raw_bytes[:4] == b"\xd0\xcf\x11\xe0"
    meta["has_vba"] = b"vbaProject.bin" in raw_bytes

    if ext == ".csv":
        enc = _detect_encoding(raw_bytes)
        meta["encoding"] = enc
        text = raw_bytes.decode(enc, errors="replace")
        delim = _detect_delimiter(text[:10000])
        meta["delimiter"] = delim
        reader = csv.reader(io.StringIO(text), delimiter=delim)
        all_rows = [r for r in reader]
        if not all_rows:
            return FileReadResult([], [], meta)
        headers = [h.strip() for h in all_rows[0]]
        rows = []
        for r in all_rows[1:]:
            if not any(cell.strip() for cell in r):
                continue
            row = {headers[i]: (r[i] if i < len(r) else "") for i in range(len(headers))}
            rows.append(row)
        return FileReadResult(headers, rows, meta)

        # определить все листы
    try:
        xls = pd.ExcelFile(path)
        if len(xls.sheet_names) > 1:
            meta["extra_sheets"] = xls.sheet_names[1:]
    except Exception:
        pass

    df = pd.read_excel(path, dtype=str, keep_default_na=False, header=0)
    headers = [str(h).strip() for h in df.columns]
    rows = []
    for _, r in df.iterrows():
        row = {headers[i]: str(r.iloc[i]) if not pd.isna(r.iloc[i]) else "" for i in range(len(headers))}
        rows.append(row)
    return FileReadResult(headers, rows, meta)