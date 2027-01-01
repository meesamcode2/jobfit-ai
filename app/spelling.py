"""Finds likely spelling mistakes in an English CV.

CVs are full of names, places and technical words, so a plain dictionary check
would be wrong most of the time. A word is only reported when there is a close,
common replacement for it, and names (capitalised words) are only reported when
they are nearly the same as a typical CV word.
"""
import difflib
import re

from spellchecker import SpellChecker

from .skills import PATTERNS

# Capitalised words are only compared with these.
CV_WORDS = set("""
about academic achieved achievement achievements activities address administration analysis analyst application applications
assistant automation award awards bachelor backend business campaign career certificate certificates certification certifications
client clients college communication company completed computer contact content coordinator coursework created customer customers
data database databases degree deployed design designed designer developed developer development education electronics email
engineer engineering english environment excellent experience experienced final finance frontend functional government graduate
graduation hardware higher hobbies implemented improved information institute intermediate intern internship interests interpersonal
knowledge language languages leadership learning libraries linkedin maintained management manager marketing matriculation mathematics
member mobile national network objective operations organization organizational participated performance personal phone portfolio
presentation problem processing professional proficient profile programming project projects quality received references relevant
reports requirements research responsibilities responsibility responsible results school science secondary security semester senior
skills social software solution solutions solving statistics strong student students successfully summary supervisor support system
systems teaching team teamwork technical technologies technology testing tools training university urdu using various volunteer
website websites work worked working writing
""".split())

TYPOS = {  # real words or far-off spellings that are almost always mistakes in a CV
    "eduction": "education", "proffesional": "professional", "profesional": "professional", "experiance": "experience",
    "expirience": "experience", "exprience": "experience", "langauge": "language", "collage": "college", "pubic": "public",
    "manger": "manager", "referances": "references", "acheivements": "achievements", "recieve": "receive", "seperate": "separate",
    "definately": "definitely", "untill": "until", "begining": "beginning", "occured": "occurred", "carrer": "career",
    "sofware": "software", "softwere": "software", "enviornment": "environment", "buisness": "business", "maintainance": "maintenance",
}

ALLOWED = set("""
frontend backend fullstack dataset datasets chatbot chatbots github gitlab linkedin onboarding workflow workflows realtime analytics
matric fsc ics hssc ssc cgpa gpa bscs bsse bsit mcs mphil comsats numl nust fast uet lums giki ucp pucit hec nadra pseb
username usernames login logins signup plugin plugins app apps api apis url urls json yaml xml http https websocket websockets
middleware microservice microservices serverless devops config configs async init param params auth oauth jwt crud orm mvc sdk ide
repo repos codebase refactor refactoring refactored scraper scraping chatgpt openai groq hackathon hackathons bootcamp webinar webinars
ecommerce fintech edtech startup startups freelancing upwork fiverr canva photoshop illustrator premiere davinci capcut reels youtube
instagram tiktok facebook whatsapp google microsoft vercel netlify postman vscode jupyter matplotlib seaborn numpy pandas sklearn
preprocessing tokenization embeddings chatbot multimodal hyperparameter hyperparameters roadmap wireframe wireframes mockup mockups
prototyping responsiveness scalability usability accessibility debug debugged deployments containerized dockerized timeline timelines
stakeholder upskilling teamwork timeframe urdu punjabi pashto sindhi balochi saraiki programme programmes whilst
""".split())
_TECH = {w for name in PATTERNS for w in re.findall(r"[a-z]+", name.lower())}
_TECH_NAMES = {name.lower(): name for name in PATTERNS if name.isalpha() and len(name) >= 6}  # finds Pyhton, Dokcer
_WORD = re.compile(r"[A-Za-z]+(?:'[a-z]+)?")
_SKIP = re.compile(r"\S*(?:@|://|www\.|\.(?:com|org|net|edu|pk|io|dev|app|ai|me|co|js|py)\b)\S*", re.I)
_spell = SpellChecker(distance=1)


def _known(word: str) -> bool:
    if word in ALLOWED or word in _TECH or word in CV_WORDS or word in _spell:
        return True
    # British spellings: organised, colour, labelled, centre
    for old, new in (("is", "iz"), ("ys", "yz"), ("our", "or"), ("ll", "l"), ("tre", "ter"), ("ence", "ense")):
        if old in word and word.replace(old, new) in _spell:
            return True
    # Simple endings and prefixes on a known word
    for ending in ("s", "es", "ed", "d", "ing", "ly", "'s"):
        if word.endswith(ending) and len(word) - len(ending) > 3 and word[: -len(ending)] in _spell:
            return True
    return any(word.startswith(p) and word[len(p):] in _spell for p in ("re", "pre", "un", "non", "multi", "auto", "co", "sub"))


def _suggest(word: str, is_name: bool) -> str | None:
    if word in TYPOS:
        return TYPOS[word]
    if len(word) < 4 or _known(word):
        return None
    best = _spell.correction(word) if len(word) >= 5 and not is_name else None
    if best == word or (best and _spell.word_usage_frequency(best) <= 1e-6):
        best = None
    if best and best[-3:] == word[-3:]:
        return best
    close = difflib.get_close_matches(word, CV_WORDS, n=1, cutoff=0.86)
    if close:
        return close[0]
    tech = difflib.get_close_matches(word, _TECH_NAMES, n=1, cutoff=0.83)
    return _TECH_NAMES[tech[0]] if tech else best


def is_english(text: str) -> bool:
    words = [w.lower() for w in _WORD.findall(_SKIP.sub(" ", text)) if len(w) > 3]
    return len(words) > 8 and sum(_known(w) for w in words) / len(words) > 0.55


def find_mistakes(text: str) -> list[dict]:
    """Return [{word, suggestion, start, end}] in the order they appear."""
    skip = [m.span() for m in _SKIP.finditer(text)]
    cache: dict[tuple[str, bool], str | None] = {}
    found = []
    for m in _WORD.finditer(text):
        start, end = m.span()
        word = m.group()
        if any(a <= start < b for a, b in skip):
            continue
        # Part of a code-like token (C++, v2, node_modules) or a word split over two lines
        before, after = text[start - 1 : start], text[end : end + 1]
        if (before and (before.isdigit() or before in "_/\\#+.")) or (after and (after.isdigit() or after in "_/\\#+")):
            continue
        if re.match(r"-\s*\n", text[end : end + 3]) or re.search(r"-\s*\n\s*$", text[max(0, start - 6) : start]):
            continue
        if re.search(r"[a-z][A-Z]", word):  # JavaScript, LinkedIn
            continue
        key = (word.lower(), word[0].isupper())
        if key not in cache:
            cache[key] = _suggest(*key)
        fix = cache[key]
        if fix:
            fix = fix.upper() if word.isupper() else fix[0].upper() + fix[1:] if word[0].isupper() else fix
            found.append({"word": word, "suggestion": fix, "start": start, "end": end})
    return found
