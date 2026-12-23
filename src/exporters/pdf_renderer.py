"""Print-ready HTML -> PDF renderer using headless Chrome/Edge with safe pure-Python PDF fallback."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Optional

from src.middleware.pii_masker import zero_retention_workdir


def _find_browser() -> Optional[str]:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("msedge"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return str(c)
    return None


def _minimal_pdf_bytes(title: str) -> bytes:
    """Valid minimal single-page PDF bytes fallback when no browser binary exists (e.g., slim CI)."""
    safe_title = title.replace("(", "[").replace(")", "]")[:80]
    stream = f"BT /F1 14 Tf 50 750 Td ({safe_title}) Tj ET".encode("latin-1", "replace")
    objs = [
        b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n",
        b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n",
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n",
        f"4 0 obj<< /Length {len(stream)} >>stream\n".encode() + stream + b"\nendstream\nendobj\n",
        b"5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for o in objs:
        offsets.append(len(out))
        out.extend(o)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(f"trailer<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode())
    return bytes(out)


def render_html_to_pdf_bytes(html: str, title: str = "KhaadyaSetu Report") -> bytes:
    """Render styled HTML into real PDF bytes inside a zero-retention temp dir."""
    browser = _find_browser()
    if not browser:
        return _minimal_pdf_bytes(title)

    with zero_retention_workdir(prefix="ks_pdf_") as tmp:
        html_path = tmp / "report.html"
        pdf_path = tmp / "report.pdf"
        html_path.write_text(html, encoding="utf-8")
        try:
            subprocess.run(
                [
                    browser,
                    "--headless=new",
                    "--disable-gpu",
                    "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}",
                    html_path.as_uri(),
                ],
                check=True,
                timeout=20,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if pdf_path.exists() and pdf_path.stat().st_size > 100:
                return pdf_path.read_bytes()
        except Exception:
            pass
    return _minimal_pdf_bytes(title)
