"""
SMARTDEPT - Event Documentation Secure Storage, Parsing & Spreadsheet Matching Engine
Supports:
  - Secure local file validation & sandboxed storage under UPLOAD_DIR/<activity_id>/
  - Real parsing for .xlsx (openpyxl if present, or pure-stdlib OOXML zip/xml), .csv,
    .pdf (pdfplumber text + tables), .docx (python-docx paragraphs + tables),
    and images (.jpg/.jpeg/.png via PIL EXIF + optional tesseract OCR check).
  - Never fabricates missing text or OCR results.
  - Matches uploaded participant USNs against PostgreSQL students without creating
    duplicate student profiles or auto-converting unmatched records.
"""
import csv
import io
import json
import os
from pathlib import Path
import re
import shutil
from typing import Any, Dict, List, Optional, Tuple
import uuid
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ExifTags
import docx
import pdfplumber

from config import get_settings

ALLOWED_EXTENSIONS = {".xlsx", ".csv", ".pdf", ".docx", ".jpg", ".jpeg", ".png", ".txt"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._\-]+")


def get_upload_root() -> Path:
    settings = get_settings()
    root = Path(settings.UPLOAD_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def sanitize_filename(original_name: str) -> str:
    base = os.path.basename(original_name or "document")
    cleaned = SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned[:120] or f"file_{uuid.uuid4().hex[:8]}"


def validate_upload_bytes(filename: str, content: bytes) -> Tuple[str, str]:
    """Validate extension, file size, and basic magic bytes. Returns (safe_name, ext)."""
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if not content:
        raise ValueError("Uploaded file is empty.")
    if len(content) > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.")

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file extension '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}."
        )

    # Magic byte signatures guard against disguised executables/scripts
    if ext == ".pdf" and not content[:8].startswith(b"%PDF"):
        raise ValueError("Invalid PDF signature: file header does not start with %PDF.")
    if ext in (".xlsx", ".docx") and not content[:4].startswith(b"PK\x03\x04"):
        raise ValueError(f"Invalid OOXML archive signature for '{ext}' file.")
    if ext == ".png" and not content[:8].startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid PNG image signature.")
    if ext in (".jpg", ".jpeg") and not content[:3].startswith(b"\xff\xd8\xff"):
        raise ValueError("Invalid JPEG image signature.")

    return safe_name, ext


def save_secure_file(scope_folder: str, filename: str, content: bytes) -> str:
    """Save validated bytes to a randomized storage_key inside UPLOAD_DIR and return relative key."""
    safe_scope = SAFE_NAME_RE.sub("_", scope_folder)
    safe_name = sanitize_filename(filename)
    root = get_upload_root()
    target_dir = (root / safe_scope).resolve()
    if root not in target_dir.parents and target_dir != root:
        raise ValueError("Unsafe storage scope.")
    target_dir.mkdir(parents=True, exist_ok=True)
    disk_name = f"{uuid.uuid4().hex}_{safe_name}"
    target_path = (target_dir / disk_name).resolve()
    if target_dir not in target_path.parents:
        raise ValueError("Unsafe storage path.")
    target_path.write_bytes(content)
    return f"{safe_scope}/{disk_name}"


def resolve_secure_path(storage_key: str) -> Path:
    root = get_upload_root()
    target = (root / storage_key).resolve()
    if root not in target.parents:
        raise ValueError("Invalid storage key.")
    return target


def format_size_label(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{round(num_bytes / 1024, 1)} KB"
    return f"{round(num_bytes / (1024 * 1024), 2)} MB"


# ── Pure-Stdlib XLSX OOXML Parser ─────────────────────────────────────────

def _col_letters_to_idx(ref: str) -> int:
    col = "".join(ch for ch in ref if ch.isalpha())
    idx = 0
    for ch in col.upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _parse_xlsx_bytes(content: bytes) -> Dict[str, Any]:
    sheets: List[Dict[str, Any]] = []
    with zipfile.ZipFile(io.BytesIO(content), "r") as zf:
        names = set(zf.namelist())
        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in names:
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root:
                parts = [elem.text or "" for elem in si.iter() if elem.tag.endswith("}t") or elem.tag == "t"]
                shared_strings.append("".join(parts))

        # Map sheet names from workbook.xml + workbook.xml.rels
        sheet_defs: List[Tuple[str, str]] = []
        if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
            rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            rid_to_target = {}
            for rel in rels_root:
                rid = rel.attrib.get("Id")
                tgt = rel.attrib.get("Target", "").lstrip("/")
                if rid and tgt:
                    rid_to_target[rid] = tgt if tgt.startswith("xl/") else f"xl/{tgt}"
            wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
            for elem in wb_root.iter():
                if elem.tag.endswith("}sheet") or elem.tag == "sheet":
                    sname = elem.attrib.get("name", "Sheet")
                    rid = next((v for k, v in elem.attrib.items() if k.endswith("}id") or k == "id"), None)
                    if rid and rid in rid_to_target:
                        sheet_defs.append((sname, rid_to_target[rid]))

        if not sheet_defs:
            ws_files = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            sheet_defs = [(Path(wf).stem, wf) for wf in ws_files]

        for sname, spath in sheet_defs:
            if spath not in names:
                continue
            ws_root = ET.fromstring(zf.read(spath))
            raw_rows: List[List[str]] = []
            for row_el in ws_root.iter():
                if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                    continue
                row_vals: Dict[int, str] = {}
                max_col = -1
                for cell in row_el:
                    if not (cell.tag.endswith("}c") or cell.tag == "c"):
                        continue
                    c_ref = cell.attrib.get("r", "")
                    c_idx = _col_letters_to_idx(c_ref) if c_ref else (max_col + 1)
                    max_col = max(max_col, c_idx)
                    c_type = cell.attrib.get("t", "")
                    val_str = ""
                    if c_type == "inlineStr":
                        val_str = "".join(t.text or "" for t in cell.iter() if t.tag.endswith("}t") or t.tag == "t")
                    else:
                        v_el = next((ch for ch in cell if ch.tag.endswith("}v") or ch.tag == "v"), None)
                        if v_el is not None and v_el.text is not None:
                            if c_type == "s":
                                try:
                                    val_str = shared_strings[int(v_el.text)]
                                except Exception:
                                    val_str = v_el.text
                            else:
                                val_str = v_el.text
                    row_vals[c_idx] = val_str.strip()
                if row_vals:
                    arr = [row_vals.get(i, "") for i in range(max_col + 1)]
                    if any(cell != "" for cell in arr):
                        raw_rows.append(arr)

            headers = raw_rows[0] if raw_rows else []
            data_rows = []
            for r in raw_rows[1:]:
                row_dict = {
                    (headers[i] if i < len(headers) and headers[i] else f"Column_{i + 1}"): (r[i] if i < len(r) else "")
                    for i in range(max(len(headers), len(r)))
                }
                data_rows.append(row_dict)

            sheets.append({
                "sheet_name": sname,
                "headers": headers,
                "row_count": len(data_rows),
                "rows": data_rows[:250],
            })

    return {"sheets": sheets, "sheet_count": len(sheets)}


def _parse_csv_bytes(content: bytes) -> Dict[str, Any]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1", errors="replace")
    reader = csv.reader(io.StringIO(text))
    raw_rows = [r for r in reader if any(c.strip() for c in r)]
    headers = [h.strip() for h in raw_rows[0]] if raw_rows else []
    data_rows = []
    for r in raw_rows[1:]:
        row_dict = {
            (headers[i] if i < len(headers) and headers[i] else f"Column_{i + 1}"): (r[i].strip() if i < len(r) else "")
            for i in range(max(len(headers), len(r)))
        }
        data_rows.append(row_dict)
    return {
        "sheets": [{
            "sheet_name": "CSV Data",
            "headers": headers,
            "row_count": len(data_rows),
            "rows": data_rows[:250],
        }],
        "sheet_count": 1,
    }


def _parse_pdf_bytes(content: bytes) -> Dict[str, Any]:
    pages_text: List[Dict[str, Any]] = []
    tables_out: List[Dict[str, Any]] = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            txt = (page.extract_text() or "").strip()
            pages_text.append({"page": idx, "text": txt[:4000]})
            for t_idx, tbl in enumerate(page.extract_tables() or [], start=1):
                cleaned_tbl = [[(cell or "").strip() for cell in row] for row in tbl if any((cell or "").strip() for cell in row)]
                if cleaned_tbl:
                    headers = cleaned_tbl[0]
                    rows = [
                        {headers[i] if i < len(headers) and headers[i] else f"Col_{i+1}": r[i] if i < len(r) else "" for i in range(len(headers))}
                        for r in cleaned_tbl[1:]
                    ]
                    tables_out.append({
                        "sheet_name": f"Page {idx} Table {t_idx}",
                        "headers": headers,
                        "row_count": len(rows),
                        "rows": rows[:150],
                    })
    combined_text = "\n\n".join(p["text"] for p in pages_text if p["text"])
    return {
        "page_count": len(pages_text),
        "text_preview": combined_text[:8000],
        "pages": pages_text,
        "sheets": tables_out,
        "scanned_warning": not bool(combined_text.strip()),
    }


def _parse_docx_bytes(content: bytes) -> Dict[str, Any]:
    d = docx.Document(io.BytesIO(content))
    paragraphs = [p.text.strip() for p in d.paragraphs if p.text and p.text.strip()]
    tables_out = []
    for idx, tbl in enumerate(d.tables, start=1):
        raw_rows = [[c.text.strip() for c in row.cells] for row in tbl.rows]
        raw_rows = [r for r in raw_rows if any(c for c in r)]
        if raw_rows:
            headers = raw_rows[0]
            rows = [
                {headers[i] if i < len(headers) and headers[i] else f"Col_{i+1}": r[i] if i < len(r) else "" for i in range(len(headers))}
                for r in raw_rows[1:]
            ]
            tables_out.append({
                "sheet_name": f"Word Table {idx}",
                "headers": headers,
                "row_count": len(rows),
                "rows": rows[:150],
            })
    return {
        "paragraph_count": len(paragraphs),
        "text_preview": "\n".join(paragraphs)[:8000],
        "sheets": tables_out,
    }


def _parse_image_bytes(content: bytes) -> Dict[str, Any]:
    img = Image.open(io.BytesIO(content))
    width, height = img.size
    exif_meta = {}
    try:
        raw_exif = img._getexif() or {}
        for k, v in raw_exif.items():
            tag = ExifTags.TAGS.get(k, str(k))
            if tag in ("DateTime", "DateTimeOriginal", "Make", "Model", "Software"):
                exif_meta[tag] = str(v)
    except Exception:
        pass

    ocr_text = None
    ocr_available = False
    ocr_note = "Tesseract OCR binary is not installed on server; image EXIF metadata extracted cleanly and visual photo is ready for captioning & report inclusion."
    if shutil.which("tesseract"):
        try:
            import pytesseract
            ocr_available = True
            ocr_text = pytesseract.image_to_string(img).strip()
            ocr_note = "OCR completed with Tesseract — verify uncertain text before approving."
        except Exception as exc:
            ocr_note = f"OCR skipped: {exc}"

    return {
        "width": width,
        "height": height,
        "format": img.format,
        "mode": img.mode,
        "exif": exif_meta,
        "ocr_available": ocr_available,
        "ocr_text": ocr_text,
        "uncertain_requires_review": True,
        "ocr_note": ocr_note,
    }


def _detect_entity_type(category: str, parsed: Dict[str, Any], ext: str) -> str:
    cat_low = (category or "").lower()
    if ext in IMAGE_EXTENSIONS or "photo" in cat_low or "image" in cat_low:
        return "image_metadata"
    headers_all = " ".join(
        str(h).lower()
        for s in (parsed.get("sheets") or [])
        for h in (s.get("headers") or [])
    )
    if "usn" in headers_all or "participant" in cat_low:
        if "attendance" in cat_low or "present" in headers_all:
            return "attendance"
        return "participants"
    if "budget" in cat_low or "allocated" in headers_all or "spent" in headers_all or "expense" in headers_all:
        return "budget"
    if "feedback" in cat_low or "rating" in headers_all:
        return "feedback"
    if "attendance" in cat_low:
        return "attendance"
    if "schedule" in cat_low:
        return "schedule"
    return "document_text"


def extract_document_payload(filename: str, ext: str, category: str, content: bytes) -> Dict[str, Any]:
    """Run real deterministic extraction based on verified file type."""
    if ext == ".xlsx":
        parsed = _parse_xlsx_bytes(content)
        parser_used = "OOXML Spreadsheet Parser"
        status = "Extracted"
    elif ext == ".csv":
        parsed = _parse_csv_bytes(content)
        parser_used = "CSV Tabular Parser"
        status = "Extracted"
    elif ext == ".pdf":
        parsed = _parse_pdf_bytes(content)
        parser_used = "pdfplumber Text & Table Extractor"
        status = "Extracted" if (parsed.get("text_preview") or parsed.get("sheets")) else "Unavailable"
    elif ext == ".docx":
        parsed = _parse_docx_bytes(content)
        parser_used = "python-docx Text & Table Extractor"
        status = "Extracted"
    elif ext in IMAGE_EXTENSIONS:
        parsed = _parse_image_bytes(content)
        parser_used = "Pillow Image Metadata + OCR Probe"
        status = "Extracted"
    elif ext == ".txt":
        txt = content.decode("utf-8", errors="replace")[:8000]
        parsed = {"text_preview": txt, "sheets": []}
        parser_used = "Plain Text Reader"
        status = "Extracted"
    else:
        parsed = {"sheets": []}
        parser_used = "Binary Storage"
        status = "Unavailable"

    entity_type = _detect_entity_type(category, parsed, ext)
    return {
        "extraction_status": status,
        "parser_used": parser_used,
        "detected_entity_type": entity_type,
        "parsed": parsed,
    }


def _find_col(headers: List[str], candidates: Tuple[str, ...]) -> Optional[str]:
    for h in headers:
        h_low = str(h).strip().lower()
        for c in candidates:
            if c == h_low or c in h_low:
                return h
    return None


def analyze_participant_rows(
    sheets: List[Dict[str, Any]],
    students_by_usn: Dict[str, Any],
    existing_event_usns: set,
    portal_registered_usns: set,
    dept_codes: Dict[str, str],
) -> Dict[str, Any]:
    """
    Match uploaded participant spreadsheet rows against PostgreSQL Student records by USN.
    Distinguishes:
      - valid: matches PostgreSQL student and not already present
      - duplicate: repeated in file or already registered/imported
      - unmatched: USN not found in PostgreSQL students (never auto-creates Student rows)
    """
    valid: List[Dict[str, Any]] = []
    duplicate: List[Dict[str, Any]] = []
    unmatched: List[Dict[str, Any]] = []
    seen_usns_in_upload = set()

    for sheet in sheets:
        headers = sheet.get("headers") or []
        sname = sheet.get("sheet_name") or "Sheet"
        col_name = _find_col(headers, ("student name", "participant name", "full name", "name"))
        col_usn = _find_col(headers, ("usn", "roll", "reg no", "registration no"))
        col_email = _find_col(headers, ("email", "e-mail", "mail"))
        col_dept = _find_col(headers, ("department", "dept", "branch"))
        col_year = _find_col(headers, ("academic year", "year", "sem"))
        col_team = _find_col(headers, ("team", "group"))
        col_phone = _find_col(headers, ("phone", "mobile", "contact"))

        if not col_usn and not col_name:
            continue

        for idx, row in enumerate(sheet.get("rows") or [], start=2):
            usn = str(row.get(col_usn, "") if col_usn else "").strip().upper()
            name = str(row.get(col_name, "") if col_name else "").strip()
            email = str(row.get(col_email, "") if col_email else "").strip().lower()
            dept = str(row.get(col_dept, "") if col_dept else "").strip()
            year = str(row.get(col_year, "") if col_year else "").strip()
            team = str(row.get(col_team, "") if col_team else "").strip() or "Individual"
            phone = str(row.get(col_phone, "") if col_phone else "").strip()

            if not usn and not name:
                continue

            item = {
                "sheet": sname,
                "row_number": idx,
                "usn": usn,
                "name": name,
                "email": email or None,
                "department": dept or None,
                "academic_year": year or None,
                "team_members": team,
                "phone": phone or None,
            }

            if not usn:
                item["reason"] = "Missing USN identifier."
                unmatched.append(item)
                continue

            if usn in seen_usns_in_upload or usn in existing_event_usns or usn in portal_registered_usns:
                if usn in portal_registered_usns:
                    item["reason"] = "Already registered via SMARTDEPT Student Portal."
                elif usn in existing_event_usns:
                    item["reason"] = "Already present in this event's participant list."
                else:
                    item["reason"] = "Duplicate USN within uploaded file."
                duplicate.append(item)
                continue

            seen_usns_in_upload.add(usn)
            db_stu = students_by_usn.get(usn)
            if not db_stu:
                item["reason"] = "USN does not exist in PostgreSQL student directory (will not auto-register)."
                unmatched.append(item)
                continue

            warnings = []
            if name and db_stu.name.strip().lower() != name.lower():
                warnings.append(f"Name mismatch (DB: '{db_stu.name}' vs File: '{name}')")
            stu_dept_code = dept_codes.get(db_stu.department_id, db_stu.department_id)
            if dept and stu_dept_code.lower() not in dept.lower() and dept.lower() not in stu_dept_code.lower():
                warnings.append(f"Dept mismatch (DB: '{stu_dept_code}' vs File: '{dept}')")

            item["matched_student_id"] = str(db_stu.id)
            item["db_name"] = db_stu.name
            item["db_email"] = db_stu.email
            item["db_department"] = stu_dept_code
            item["db_academic_year"] = db_stu.academic_year
            item["mismatch_warning"] = "; ".join(warnings) if warnings else None
            valid.append(item)

    return {
        "valid_count": len(valid),
        "duplicate_count": len(duplicate),
        "unmatched_count": len(unmatched),
        "valid": valid,
        "duplicate": duplicate,
        "unmatched": unmatched,
    }
