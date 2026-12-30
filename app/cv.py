"""Reading CV files and checking their quality."""
import io
import re
import zipfile

from docx import Document
from pypdf import PdfReader

from .ml import predict_role
from .skills import find_skills


class CVError(ValueError):
    """A problem that the user can fix; the message is shown to them."""


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    try:
        if name.endswith(".pdf"):
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join(page.extract_text() or "" for page in reader.pages[:15])
        elif name.endswith(".docx"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist()) > 50_000_000:
                    raise CVError("This Word file is too large when opened.")
            doc = Document(io.BytesIO(data))
            parts = [p.text for p in doc.paragraphs]
            for table in doc.tables:
                for row in table.rows:
                    parts.extend(cell.text for cell in row.cells)
            text = "\n".join(parts)
        elif name.endswith(".txt"):
            text = data.decode("utf-8", errors="replace")
        else:
            raise CVError("Upload a PDF, DOCX or TXT file.")
    except CVError:
        raise
    except Exception as exc:
        raise CVError("This file could not be read. It may be damaged or password protected.") from exc
    return check_text(text)


def check_text(text: str) -> str:
    text = text.replace("\x00", "").strip()
    if len(text) < 80:
        raise CVError("Too little text was found. If the CV is a scan or an image, paste its text instead.")
    return text[:40_000]


def profile(text: str) -> dict:
    return {"skills": find_skills(text), "likely_roles": predict_role(text), "word_count": len(text.split())}


def review(text: str) -> dict:
    """Simple checks that recruiters and CV-screening software care about."""
    words = len(text.split())
    has = lambda pattern: bool(re.search(pattern, text, re.I))
    checks = [
        ("Email address", has(r"[\w.+-]+@[\w-]+\.\w+"), "Add a professional email address."),
        ("Phone number", has(r"\+?\d[\d\s()-]{8,}\d"), "Add a phone number with the country code."),
        ("LinkedIn, GitHub or portfolio link", has(r"linkedin|github|behance|portfolio"), "Add a LinkedIn, GitHub or portfolio link."),
        ("Education section", has(r"education|university|bachelor|\bbs\b|bscs"), "Add an Education section."),
        ("Projects or experience section", has(r"projects?|experience|internship"), "Add projects or internships, even small ones."),
        ("At least 5 recognised skills", len(find_skills(text)) >= 5, "Name your tools and technologies clearly in a Skills section."),
        ("Results with numbers", has(r"\d+\s?%|\b\d+\+?\s+(?:users|clients|customers|projects|members|students|pages|orders|reports|tests)"), "Add numbers, such as '200+ users' or 'cut load time by 30%', where they are true."),
        ("Good length (150 to 900 words)", 150 <= words <= 900, f"The CV has {words} words. Aim for one or two pages."),
    ]
    passed = sum(ok for _, ok, _ in checks)
    return {
        "passed": passed,
        "total": len(checks),
        "checks": [{"check": c, "ok": ok, "tip": None if ok else tip} for c, ok, tip in checks],
    }
