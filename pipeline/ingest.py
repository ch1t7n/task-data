"""
Step 1 - Ingest PDFs.

For every paper:
  * extract the text layer page by page (PyMuPDF), both raw and block-reflowed;
  * try PyMuPDF's table finder on every page and save any tables it detects;
  * render every page to PNG (used for visual verification and as optional
    image input to the LLM);
  * OCR a page with tesseract only if its text layer is (nearly) empty;
  * record a SHA-256 of the PDF so outputs can be tied to an exact input file.

Output: data/interim/<paper>/pages.json, page_XX.png, manifest.json
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys

import fitz  # PyMuPDF

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from config import INTERIM, OCR_MIN_CHARS, PAPERS, PAPERS_DIR, RENDER_DPI  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ocr_page(png_path):
    if not shutil.which("tesseract"):
        return None
    res = subprocess.run(["tesseract", str(png_path), "-", "--psm", "6"], capture_output=True, text=True)
    return res.stdout if res.returncode == 0 else None


def ingest(paper):
    pdf = PAPERS_DIR / f"{paper}.pdf"
    out = INTERIM / paper
    out.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf)
    pages = []
    for i, page in enumerate(doc):
        png = out / f"page_{i + 1:02d}.png"
        page.get_pixmap(dpi=RENDER_DPI).save(png)
        raw = page.get_text()
        blocks = [re.sub(r"\s+", " ", b[4]).strip() for b in page.get_text("blocks")]
        reflowed = "\n".join(b for b in blocks if b)
        tables = []
        try:
            for t in page.find_tables().tables:
                tables.append(t.extract())
        except Exception as e:  # table finder is best-effort only
            tables.append({"error": str(e)})
        rec = {
            "page": i + 1,
            "n_chars": len(raw),
            "n_images": len(page.get_images()),
            "n_vector_paths": len(page.get_drawings()),
            "text": reflowed,
            "tables_detected": tables,
            "ocr_used": False,
        }
        if len(raw.strip()) < OCR_MIN_CHARS and i + 1 < doc.page_count:
            txt = ocr_page(png)
            if txt:
                rec["text"] = txt
                rec["ocr_used"] = True
        pages.append(rec)
    (out / "pages.json").write_text(json.dumps(pages, indent=1, ensure_ascii=False), encoding="utf-8")
    manifest = {"paper": paper, "pdf": str(pdf.name), "sha256": sha256(pdf), "n_pages": doc.page_count,
                "metadata": doc.metadata,
                "ocr_pages": [p["page"] for p in pages if p["ocr_used"]],
                "pages_with_tables_detected": [p["page"] for p in pages if p["tables_detected"]]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"[ingest] {paper}: {doc.page_count} pages, OCR pages={manifest['ocr_pages']}, "
          f"table-finder hits on pages {manifest['pages_with_tables_detected']}")
    return manifest


def main():
    for p in PAPERS:
        ingest(p)


if __name__ == "__main__":
    main()
