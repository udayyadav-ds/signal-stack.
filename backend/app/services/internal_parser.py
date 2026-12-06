import csv
import io
from pathlib import Path
import openpyxl
from pypdf import PdfReader

def parse_internal_file(filename: str, raw_bytes: bytes) -> list[dict]:
    ext = Path(filename).suffix.lower()
    extracted_lines: list[str] = []

    if ext == ".csv":
        text = raw_bytes.decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(text))
        for row in reader:
            joined = " | ".join([c.strip() for c in row if c and c.strip()])
            if joined:
                extracted_lines.append(joined)
    elif ext in (".xlsx", ".xlsm"):
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
        for sheet in wb.sheetnames:
            ws = wb[sheet]
            for row in ws.iter_rows(values_only=True):
                vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if vals:
                    extracted_lines.append(f"[{sheet}] " + " | ".join(vals))
    elif ext == ".pdf":
        reader = PdfReader(io.BytesIO(raw_bytes))
        for idx, page in enumerate(reader.pages):
            txt = (page.extract_text() or "").strip()
            if txt:
                for line in txt.splitlines():
                    if line.strip():
                        extracted_lines.append(f"[p.{idx + 1}] {line.strip()}")
    else:
        text = raw_bytes.decode("utf-8", errors="replace")
        for line in text.splitlines():
            if line.strip():
                extracted_lines.append(line.strip())

    # Group lines into compact signal chunks (up to 15 per upload)
    chunks: list[dict] = []
    chunk_size = 4
    for i in range(0, min(len(extracted_lines), chunk_size * 15), chunk_size):
        snippet = " / ".join(extracted_lines[i:i + chunk_size])[:350]
        if snippet:
            chunks.append({
                "title": f"{filename} — Internal Note {(i // chunk_size) + 1}",
                "evidence_snippet": snippet,
                "source_url": f"internal://{filename}",
                "category": "Internal",
                "is_verified": True,
            })

    if not chunks:
        chunks.append({
            "title": f"{filename} — Empty or Unreadable Content",
            "evidence_snippet": "Uploaded file contained no extractable text rows.",
            "source_url": f"internal://{filename}",
            "category": "Internal",
            "is_verified": False,
        })

    return chunks
