"""Reading CV files: their text and their layout."""
import io
import re
import unicodedata
import zipfile
from collections import Counter

from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader

from .ml import predict_role
from .skills import find_skills


class CVError(ValueError):
    """A problem that the user can fix; the message is shown to them."""


_SYMBOL_FONTS = re.compile(r"symbol|wingdings|dingbats|awesome|icon|material", re.I)


def _family(font: str) -> str:
    """'/ABCDEF+Calibri-Bold' -> 'Calibri'"""
    name = re.sub(r"^/?(?:[A-Z]{6}\+)?", "", font)
    name = re.split(r"[-,]", name)[0]
    return re.sub(r"(?:PS)?(?:MT)?(?:Bold|Italic|Regular|Light|Medium|SemiBold)*(?:MT)?$", "", name) or name


def _layout(kind: str, fonts: Counter, sizes: Counter, pages: int | None = None) -> dict:
    """Keep only fonts and sizes used for at least 2% of the letters."""
    def main(counter):
        total = sum(counter.values())
        return [k for k, n in counter.most_common() if n >= 0.02 * total]
    return {"kind": kind, "pages": pages, "fonts": main(fonts), "sizes": main(sizes), "body_size": sizes.most_common(1)[0][0] if sizes else None}


def _read_pdf(data: bytes) -> tuple[str, dict]:
    reader = PdfReader(io.BytesIO(data))
    fonts, sizes = Counter(), Counter()

    def visit(text, cm, tm, font, size):
        letters = len(text.strip())
        if not letters or not font or not _family(str(font.get("/BaseFont", ""))) or _SYMBOL_FONTS.search(str(font.get("/BaseFont", ""))):
            return
        scale = abs((tm[0] * tm[3] - tm[1] * tm[2]) * (cm[0] * cm[3] - cm[1] * cm[2])) ** 0.5
        fonts[_family(str(font.get("/BaseFont", "")))] += letters
        sizes[round(size * scale * 2) / 2] += letters

    text = "\n".join(page.extract_text(visitor_text=visit) or "" for page in reader.pages[:15])
    return text, _layout("pdf", fonts, sizes, len(reader.pages))


def _read_docx(data: bytes) -> tuple[str, dict]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > 50_000_000:
            raise CVError("This Word file is too large when opened.")
    doc = Document(io.BytesIO(data))
    fonts, sizes, parts = Counter(), Counter(), []
    default = doc.styles.element.find(f".//{qn('w:docDefaults')}//{qn('w:sz')}")
    default_size = int(default.get(qn("w:val"))) / 2 if default is not None else 10

    def add(paragraph):
        is_list = paragraph._p.pPr is not None and paragraph._p.pPr.numPr is not None or "List" in (paragraph.style.name or "")
        parts.append(("• " if is_list and paragraph.text.strip() else "") + paragraph.text)
        for run in paragraph.runs:
            letters = len(run.text.strip())
            styles = [run.font, paragraph.style.font, doc.styles["Normal"].font]
            font = next((f.name for f in styles if f.name), "Default font")
            size = next((f.size.pt for f in styles if f.size), default_size)
            if letters and not _SYMBOL_FONTS.search(font):
                fonts[font] += letters
                sizes[size] += letters

    for paragraph in doc.paragraphs:
        add(paragraph)
    for table in doc.tables:
        seen = set()
        for row in table.rows:
            for cell in row.cells:
                if cell._tc not in seen:  # merged cells come back more than once
                    seen.add(cell._tc)
                    for paragraph in cell.paragraphs:
                        add(paragraph)
    return "\n".join(parts), _layout("docx", fonts, sizes)


def read_file(filename: str, data: bytes) -> tuple[str, dict]:
    """Return (text, layout) of an uploaded CV."""
    name = filename.lower()
    try:
        if name.endswith(".pdf"):
            text, layout = _read_pdf(data)
        elif name.endswith(".docx"):
            text, layout = _read_docx(data)
        elif name.endswith(".txt"):
            text, layout = data.decode("utf-8", errors="replace"), {"kind": "text"}
        else:
            raise CVError("Upload a PDF, DOCX or TXT file.")
    except CVError:
        raise
    except Exception as exc:
        raise CVError("This file could not be read. It may be damaged or password protected.") from exc
    return check_text(text), layout


def check_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\uf0b7", "•")
    text = re.sub(r"[\ufb00-\ufb06]", lambda m: unicodedata.normalize("NFKC", m.group()), text).strip()  # fi, fl ligatures
    if len(text) < 80:
        raise CVError("Too little text was found. If the CV is a scan or an image, paste its text instead.")
    return text[:40_000]


def profile(text: str) -> dict:
    return {"skills": find_skills(text), "likely_roles": predict_role(text), "word_count": len(text.split())}
