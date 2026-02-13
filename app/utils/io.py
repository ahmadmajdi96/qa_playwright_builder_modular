import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional
from docx import Document
from docx.enum.text import WD_LINE_SPACING
from docx.shared import Pt
from app.core.config import settings

def write_docx(text: str, out_path: Path, title: Optional[str] = None) -> None:
    if not settings.write_docx:
        logging.getLogger(__name__).info("WRITE_DOCX disabled; skipping %s", out_path.name)
        return
    doc = Document()
    style = doc.styles["Normal"]
    font = style.font
    font.name = "Calibri"
    font.size = Pt(11)

    if title:
        doc.add_heading(title, level=1)

    lines = (text or "").splitlines()
    for line in lines:
        raw = line.rstrip()
        if not raw.strip():
            p = doc.add_paragraph("")
            p.paragraph_format.space_after = Pt(6)
            continue

        if raw.startswith("### "):
            doc.add_heading(raw[4:].strip(), level=3)
            continue
        if raw.startswith("## "):
            doc.add_heading(raw[3:].strip(), level=2)
            continue
        if raw.startswith("# "):
            doc.add_heading(raw[2:].strip(), level=1)
            continue

        p = doc.add_paragraph(raw)
        pf = p.paragraph_format
        pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        pf.line_spacing = 1.15
        pf.space_after = Pt(6)

    doc.save(str(out_path))

def write_text(text: str, out_path: Path) -> None:
    data = text or ""
    if len(data) > settings.max_output_chars:
        data = data[: settings.max_output_chars] + "\n\n[TRUNCATED]\n"
    out_path.write_text(data, encoding="utf-8")

def write_json(data: Dict[str, Any], out_path: Path) -> None:
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
