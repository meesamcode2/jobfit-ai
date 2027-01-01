"""Live jobs from two free public APIs, with a sample fallback.

Remotive (remote jobs) has a small free feed and asks for about four fetches a
day. Arbeitnow (mostly Germany and Europe) returns about 300 recent jobs. Both
ask for a link back. Lists are cached for six hours and searched locally.
"""
import html
import logging
import re
import threading
import time

import httpx

from .sample_jobs import SAMPLE_JOBS
from .skills import PATTERNS

REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
CACHE_SECONDS = 6 * 3600
RETRY_SECONDS = 15 * 60
log = logging.getLogger("jobfit.jobs")
_lock = threading.Lock()
_cache: dict[str, dict] = {}


def strip_html(value: str) -> str:
    if "&lt;" in value:  # some adverts arrive with their HTML escaped
        value = html.unescape(value)
    value = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div)[^>]*>", "\n", value)
    value = html.unescape(re.sub(r"<[^>]+>", " ", value))
    value = re.sub(r"[ \t\xa0]+", " ", value)
    return re.sub(r" ?\n\s*", "\n", value).strip()


def _get(url: str) -> dict:
    response = httpx.get(url, timeout=20, follow_redirects=True)
    response.raise_for_status()
    return response.json()


def fetch_remotive() -> list[dict]:
    return [
        {
            "job_id": f"remotive_{j['id']}",
            "title": j["title"],
            "company": j["company_name"].strip(),
            "location": f"Remote: {j.get('candidate_required_location') or 'anywhere'}",
            "url": j["url"],
            "source": "Remotive",
            "description": strip_html(j.get("description") or "")[:6000],
        }
        for j in _get(REMOTIVE_URL)["jobs"]
    ]


def fetch_arbeitnow() -> list[dict]:
    return [
        {
            "job_id": f"arbeitnow_{j['slug']}",
            "title": j["title"],
            "company": j["company_name"].strip(),
            "location": (j.get("location") or "Europe") + (" (remote)" if j.get("remote") else ""),
            "url": j["url"],
            "source": "Arbeitnow",
            "description": strip_html(j.get("description") or "")[:6000],
        }
        for j in _get(ARBEITNOW_URL)["data"]
    ]


def _cached(name: str, fetch) -> list[dict]:
    entry = _cache.setdefault(name, {"until": 0.0, "jobs": []})
    if time.time() >= entry["until"]:
        try:
            entry["jobs"] = fetch()
            entry["until"] = time.time() + CACHE_SECONDS
        except Exception as exc:
            log.warning("%s jobs unavailable: %s", name, exc)
            entry["until"] = time.time() + RETRY_SECONDS  # keep the old list meanwhile
    return entry["jobs"]


def all_jobs() -> tuple[list[dict], str]:
    """Return (jobs, source); source is 'live' or 'sample'."""
    with _lock:
        jobs = _cached("Remotive", fetch_remotive) + _cached("Arbeitnow", fetch_arbeitnow)
    return (jobs, "live") if jobs else (SAMPLE_JOBS, "sample")


def find(job_id: str) -> dict | None:
    # Look in both lists: a job shown earlier may be a sample one.
    return next((j for j in [*all_jobs()[0], *SAMPLE_JOBS] if j["job_id"] == job_id), None)


def _patterns(query: str) -> list[re.Pattern]:
    words = {w.strip(".") for w in re.findall(r"[\w+#.]+", query.lower())} - {""}
    skills = {name.lower(): rx for name, rx in PATTERNS.items()}  # "react" the library, not the verb
    return [skills.get(w) or re.compile(rf"(?<!\w){re.escape(w)}(?!\w)", re.I) for w in words]


def search(query: str) -> tuple[list[tuple[int, dict]], str]:
    """Return ([(keyword hits, job)], source), best keyword hits first."""
    jobs, source = all_jobs()
    patterns = _patterns(query)
    if not patterns:
        return [(0, j) for j in jobs], source
    scored = [(sum(3 * bool(p.search(j["title"])) + bool(p.search(j["description"])) for p in patterns), j) for j in jobs]
    return sorted([x for x in scored if x[0]], key=lambda x: -x[0]), source
