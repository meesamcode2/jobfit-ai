"""Live jobs from the public Remotive API, with a sample fallback.

Remotive asks for about four fetches a day, so the whole list is cached for six
hours and searched locally. Its terms also require a link back to each advert.
"""
import html
import logging
import re
import threading
import time

import httpx

from .sample_jobs import SAMPLE_JOBS

URL = "https://remotive.com/api/remote-jobs"
CACHE_SECONDS = 6 * 3600
RETRY_SECONDS = 15 * 60
log = logging.getLogger("jobfit.jobs")
_lock = threading.Lock()
_cache: dict = {"until": 0.0, "jobs": [], "source": "sample"}


def strip_html(value: str) -> str:
    value = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div)[^>]*>", "\n", value)
    value = html.unescape(re.sub(r"<[^>]+>", " ", value))
    value = re.sub(r"[ \t\xa0]+", " ", value)
    return re.sub(r" ?\n\s*", "\n", value).strip()


def _fetch() -> list[dict]:
    response = httpx.get(URL, timeout=20, follow_redirects=True)
    response.raise_for_status()
    return [
        {
            "job_id": f"remotive_{j['id']}",
            "title": j["title"],
            "company": j["company_name"],
            "location": j.get("candidate_required_location") or "Remote",
            "url": j["url"],
            "description": strip_html(j.get("description") or "")[:8000],
        }
        for j in response.json()["jobs"]
    ]


def all_jobs() -> tuple[list[dict], str]:
    """Return (jobs, source); source is 'Remotive' or 'sample'."""
    with _lock:
        if time.time() >= _cache["until"]:
            try:
                jobs = _fetch()
                if not jobs:
                    raise ValueError("empty job list")
                _cache.update(jobs=jobs, source="Remotive", until=time.time() + CACHE_SECONDS)
            except Exception as exc:
                log.warning("Live jobs unavailable: %s", exc)
                if not _cache["jobs"]:
                    _cache.update(jobs=SAMPLE_JOBS, source="sample")
                _cache["until"] = time.time() + RETRY_SECONDS
        return _cache["jobs"], _cache["source"]


def find(job_id: str) -> dict | None:
    return next((j for j in all_jobs()[0] if j["job_id"] == job_id), None)


def search(query: str) -> tuple[list[dict], str]:
    """Jobs that contain any query word, best keyword hits first."""
    jobs, source = all_jobs()
    words = [w for w in re.findall(r"[\w+#.]+", query.lower()) if len(w) > 1]
    if not words:
        return jobs, source

    def hits(job: dict) -> int:
        title, body = job["title"].lower(), job["description"].lower()
        return sum(3 * (w in title) + (w in body) for w in words)

    scored = [(hits(j), j) for j in jobs]
    return [j for h, j in sorted(scored, key=lambda x: -x[0]) if h], source
