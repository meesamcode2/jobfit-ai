"""Marks a CV out of 100: content (50), formatting (30) and spelling (20).

A check that cannot be made, such as fonts in pasted text, is left out and the
other marks are scaled up, so nobody loses marks for it.
"""
import re
from datetime import date

from .skills import find_skills
from .spelling import find_mistakes, is_english

BULLET = re.compile(r"^\s*([•●▪■◦‣∙·*\-–➢➤✓✔❖]|o(?=\s))\s+(?=\S)", re.M)
HEADING = re.compile(
    r"^\s*((?:professional |career |personal |work |academic |technical |key |soft |core |final year |additional |relevant )*"
    r"(?:summary|profile|objective|about me|education|qualifications?|experience|employment(?: history)?|internships?|projects?|skills?|"
    r"certifications?|certificates?|courses|achievements?|awards?|languages?|interests|hobbies|references?|volunteering|activities|publications?)"
    r"(?: (?:and|&) [a-z ]{3,25})?)\s*:?\s*$", re.I | re.M)
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)"
_MONTH_FULL = r"(?:january|february|march|april|june|july|august|september|october|november|december)"
DATE_STYLES = {
    "Jan 2025": re.compile(rf"\b{_MONTH}\.?,?\s+(?:19|20)\d\d\b", re.I),
    "January 2025": re.compile(rf"\b{_MONTH_FULL},?\s+(?:19|20)\d\d\b", re.I),
    "01/2025": re.compile(r"(?<![\d/.-])(?:0?[1-9]|1[0-2])[/.-](?:19|20)\d\d\b"),
    "01/01/2025": re.compile(r"\b\d{1,2}[/.-]\d{1,2}[/.-](?:19|20)\d\d\b"),
}
BRANDS = ["JavaScript", "TypeScript", "GitHub", "LinkedIn", "MySQL", "PostgreSQL", "MongoDB", "HTML", "CSS", "SQL", "PHP", "Python", "Java",
          "React", "Django", "FastAPI", "Docker", "WordPress", "TensorFlow", "PyTorch", "Figma", "AWS", "Laravel", "Flutter", "Firebase", "Kotlin"]
VERBS = re.compile(
    r"^(?:built|created|developed|designed|led|managed|improved|increased|reduced|implemented|wrote|tested|trained|deployed|automated|analy[sz]ed|"
    r"organi[sz]ed|launched|delivered|maintained|integrated|optimi[sz]ed|taught|coordinated|researched|prepared|handled|edited|ran|planned|"
    r"presented|collaborated|supported|solved|achieved|configured|conducted|assisted|produced|set up|made|worked)\b", re.I)
NUMBERS = re.compile(r"\d+\s?%|\b\d+\+?\s+(?:\w+\s)?(?:users|clients|customers|projects|members|students|pages|orders|reports|tests|campaigns|videos|people|hours|sales|leads|screens|products)", re.I)
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?\d[\d\s()-]{8,}\d")


def _section(text: str, pattern: str) -> str:
    """The text under the first heading that matches the pattern."""
    headings = list(HEADING.finditer(text))
    for i, h in enumerate(headings):
        if re.search(pattern, h.group(1), re.I):
            return text[h.end() : headings[i + 1].start() if i + 1 < len(headings) else len(text)]
    return ""


def experience_years(text: str) -> float:
    """Years of work, from a statement or from the dates under Experience."""
    said = [int(n) for n in re.findall(r"(\d{1,2})\s*\+?\s*years?(?:'|’)?\s+(?:of\s+)?(?:\w+\s+){0,3}experience", text, re.I)]
    months = set()
    today = date.today()
    names = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    point = rf"(?:({_MONTH})[a-z]*\.?,?\s*|(0?[1-9]|1[0-2])[/.-])?((?:19|20)\d\d)"
    short = rf"({_MONTH})[a-z]*\.?\s*(?:-|–|—|to)\s*({_MONTH})[a-z]*\.?,?\s*((?:19|20)\d\d)"  # July-September 2025
    work = _section(text, r"experience|employment|internship")

    def index(month, number, year, default):
        m = names.index(month.lower()[:3]) + 1 if month else int(number) if number else default
        return int(year) * 12 + m - 1

    now = today.year * 12 + today.month - 1
    for a, b, year in re.findall(short, work, re.I):
        months.update(range(index(a, None, year, 1), index(b, None, year, 1) + 1))
    for m in re.finditer(rf"{point}\s*(?:-|–|—|to|until)\s*(?:{point}|(present|current|now|ongoing|today))", work, re.I):
        g = m.groups()
        first = index(g[0], g[1], g[2], 1)
        last = now if g[6] else index(g[3], g[4], g[5], 12 if g[2] != g[5] and not g[0] else 1)
        if not g[6] and not g[3] and not g[4] and g[2] != g[5]:
            last = int(g[5]) * 12 - 1  # 2022 - 2024 counts as two years
            first = int(g[2]) * 12 if not (g[0] or g[1]) else first
        if 0 <= last - first < 600:
            months.update(range(first, min(last, now) + 1))
    return max([round(len(months) / 12, 2), *said]) if months or said else 0.0


def _check(name, points, ok, tip, marks=()):
    """ok is True, False, a share from 0 to 1, or None when it cannot be checked."""
    got = None if ok is None else round(points * float(ok), 1)
    return {"check": name, "points": points, "got": got, "ok": None if ok is None else float(ok) == 1.0,
            "tip": None if ok is None or float(ok) == 1.0 else tip, "marks": list(marks)}


def _spans(matches, tip):
    return [{"start": m.start(), "end": m.end(), "kind": "format", "tip": tip} for m in matches]


def _bullet_lines(text):
    return [(m, text[m.end() : (text.find("\n", m.end()) + 1 or len(text) + 1) - 1].strip()) for m in BULLET.finditer(text)]


def content_checks(text: str) -> list[dict]:
    words, has = len(text.split()), lambda p: bool(re.search(p, text, re.I))
    bullets = [line for _, line in _bullet_lines(text)]
    results = len(NUMBERS.findall(text))
    strong = sum(bool(VERBS.match(b)) for b in bullets) / len(bullets) if len(bullets) >= 3 else None
    private = [m for m in re.finditer(r"\bCNIC\b[^\n]*|\b\d{5}-\d{7}-\d\b|\b(?:marital status|religion|father(?:'|’)?s? name)\b[^\n]*", text, re.I)]
    skills = len(find_skills(text))
    return [
        _check("Email address", 5, has(r"[\w.+-]+@[\w-]+\.\w+"), "Add a professional email address."),
        _check("Phone number", 4, has(r"\+?\d[\d\s()-]{8,}\d"), "Add a phone number with the country code."),
        _check("LinkedIn, GitHub or portfolio link", 5, has(r"linkedin|github|behance|portfolio"), "Add a LinkedIn, GitHub or portfolio link."),
        _check("Education", 6, has(r"education|university|bachelor|\bbs\b|bscs"), "Add an Education section."),
        _check("Projects or experience", 8, has(r"projects?\b|experience|internship"), "Add projects or internships, even small ones."),
        _check("Skills named clearly", 6, min(skills / 5, 1), f"Only {skills} known skill(s) were found. Name your tools in a Skills section."),
        _check("Results with numbers", 7, min(results / 2, 1), "Add real numbers to at least two points, such as how many users or how much time you saved."),
        _check("Points start with an action", 4, None if strong is None else min(strong / 0.6, 1), "Start most bullet points with a verb, such as Built, Designed or Led."),
        _check("Length", 3, 150 <= words <= 900, f"The CV has {words} words. Most one or two page CVs have 150 to 900."),
        _check("No private details", 2, not private, "Remove CNIC number, religion, marital status and father's name. Employers rarely need them on a CV.",
               _spans(private, "Private detail: best left out")),
    ]


def formatting_checks(text: str, layout: dict) -> list[dict]:
    checks = []
    fonts, sizes, pages, kind = layout.get("fonts"), layout.get("sizes"), layout.get("pages"), layout.get("kind")
    checks.append(_check("At most 2 pages", 3, None if pages is None else pages <= 2, f"The CV has {pages} pages. Cut it to one or two."))
    checks.append(_check("One or two fonts", 4, None if not fonts else len(fonts) <= 2, f"{len(fonts or [])} fonts are used ({', '.join((fonts or [])[:5])}). Keep one or two."))
    checks.append(_check("Few font sizes", 3, None if not sizes else len(sizes) <= 4, f"{len(sizes or [])} font sizes are used. Three is enough: name, headings, text."))
    checks.append(_check("Readable text size", 3, None if not layout.get("body_size") else layout["body_size"] >= 9.5,
                         f"The main text is about {layout.get('body_size')} pt. Use 10 to 12 pt."))

    headings = list(HEADING.finditer(text))
    checks.append(_check("Clear section headings", 4, min(len(headings) / 3, 1), "Put each section under its own heading line: Education, Experience, Projects, Skills."))
    style = lambda h: "upper" if h.isupper() else "title" if h.istitle() or " and " in h and h[0].isupper() else "lower" if h.islower() else "sentence"
    used = {}
    for h in headings:
        # One-word headings look the same in title and sentence case
        s = style(h.group(1))
        used.setdefault("title" if s == "sentence" else s, []).append(h)
    if len(headings) < 3:
        checks.append(_check("Headings look the same", 3, None, ""))
    else:
        odd = [h for hs in sorted(used.values(), key=len)[:-1] for h in hs]
        checks.append(_check("Headings look the same", 3, not odd, "Write all headings the same way, for example all in capitals.",
                             [{"start": h.start(1), "end": h.end(1), "kind": "format", "tip": "This heading is written differently from the others"} for h in odd]))

    bullets = _bullet_lines(text)
    if len(bullets) < 2:
        long_text = len(text.split()) > 150
        checks.append(_check("Bullet points", 3, False if long_text and kind != "pdf" else None, "Use short bullet points for your work and projects."))
    else:
        symbols = {}
        for m, _ in bullets:
            symbols.setdefault(m.group(1), []).append(m)
        odd = [m for ms in sorted(symbols.values(), key=len)[:-1] for m in ms]
        checks.append(_check("Same bullet symbol", 3, not odd, f"{len(symbols)} bullet symbols are mixed: {' '.join(symbols)}. Use one.", _spans(odd, "Different bullet symbol")))
        ends = [line.endswith(".") for _, line in bullets]
        # PDF lines are cut at the margin, so their endings say nothing.
        checks.append(_check("Same bullet endings", 1, None if kind == "pdf" else len(set(ends)) == 1, "End all bullet points with a full stop, or none."))

    styles = {}
    for name, rx in DATE_STYLES.items():
        hits = list(rx.finditer(text))
        if hits:
            styles[name] = hits
    if sum(map(len, styles.values())) < 2:
        checks.append(_check("Same date format", 3, None, ""))
    else:
        odd = [m for ms in sorted(styles.values(), key=len)[:-1] for m in ms]
        checks.append(_check("Same date format", 3, not odd, f"Dates are written in {len(styles)} ways: {', '.join(hits[0].group() for hits in styles.values())}. Pick one.", _spans(odd, "Different date format")))

    wrong = [(m, b) for b in BRANDS for m in re.finditer(rf"(?<![\w./@-]){b}(?![\w./@-]|\.\w)", text, re.I) if m.group() != b and not m.group().isupper()
             and not (b == "React" and re.match(r"\s+(?:to|quickly|fast)\b", text[m.end() :]))]
    names = sorted({f"{m.group()} → {b}" for m, b in wrong})
    checks.append(_check("Technology names written correctly", 2, not wrong, f"Fix the capitals: {', '.join(names[:5])}.",
                         [{"start": m.start(), "end": m.end(), "kind": "format", "tip": f"Write it as {b}", "fix": b} for m, b in wrong]))

    first = list(re.finditer(r"\b(?:I|I'm|I’m|I've|my|My|me)\b(?!\.)", text))
    checks.append(_check("No 'I' or 'my'", 1, len(first) <= 1, "Leave out 'I' and 'my': write 'Built a website', not 'I built a website'.", _spans(first if len(first) > 1 else [], "Leave out I / my / me")))
    slips = list(re.finditer(r"\b(\w{2,})[ \t]+\1\b|[ \t]+[,;](?=\s)|,,+|\.\.(?!\.)", text, re.I))
    if kind != "pdf":  # PDF text has extra spaces of its own
        slips += list(re.finditer(r"(?<=\S)[ ]{2,3}(?=\S)|(?<=[a-z]),(?=[A-Za-z])", text))
    checks.append(_check("Spacing and punctuation", 2, max(0, 1 - len(slips) / 4), f"{len(slips)} slip(s): double spaces, repeated words or misplaced commas.", _spans(slips, "Spacing, repeated word or punctuation")))
    return checks


def _part(checks: list[dict], out_of: int) -> float | None:
    counted = [c for c in checks if c["got"] is not None]
    total = sum(c["points"] for c in counted)
    return round(out_of * sum(c["got"] for c in counted) / total, 1) if total else None


def review(text: str, layout: dict | None = None) -> dict:
    layout = layout or {}
    content, formatting = content_checks(text), formatting_checks(text, layout)
    english = is_english(text)
    mistakes = find_mistakes(text) if english else []
    unique = {}
    for m in mistakes:
        entry = unique.setdefault(m["word"].lower(), {"word": m["word"], "suggestion": m["suggestion"], "count": 0})
        entry["count"] += 1
    parts = {
        "content": {"got": _part(content, 50), "of": 50},
        "formatting": {"got": _part(formatting, 30), "of": 30},
        "spelling": {"got": max(0, 20 - 4 * len(unique)) if english else None, "of": 20},
    }
    counted = [p for p in parts.values() if p["got"] is not None]
    marks = [dict(start=m["start"], end=m["end"], kind="spelling", tip=f"Did you mean '{m['suggestion']}'?", fix=m["suggestion"]) for m in mistakes]
    for c in content + formatting:
        marks += c.pop("marks")
    return {
        "cv_score": round(100 * sum(p["got"] for p in counted) / sum(p["of"] for p in counted)),
        "parts": parts,
        "spelling": list(unique.values()),
        "spelling_checked": english,
        "content": content,
        "formatting": formatting,
        "experience_years": experience_years(text),
        "marks": _no_overlap(marks),
    }


def _no_overlap(marks: list[dict]) -> list[dict]:
    result, end = [], 0
    for m in sorted(marks, key=lambda m: (m["start"], m["kind"] != "spelling")):
        if m["start"] >= end and m["end"] > m["start"]:
            result.append(m)
            end = m["end"]
    return result
