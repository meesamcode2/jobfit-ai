"""Puts the match and the CV review together for one application."""
import re

from . import ml
from .review import CONTACT, NUMBERS
from .skills import PATTERNS


def _list(items, limit=4):
    items = list(items)[:limit]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def _time(years: float) -> str:
    if not years:
        return "none with dates"
    return f"about {years:.1f} years" if years >= 1 else f"about {max(1, round(years * 12))} month(s)"


def _quote(line: str) -> str:
    line = CONTACT.sub("…", re.sub(r"^\W+", "", line)).strip()
    return line if len(line) <= 90 else line[:87].rsplit(" ", 1)[0] + "…"


def shortlist(person: dict, job_text: str, match: dict, review: dict) -> dict:
    """A rough band with its reasons. It is a rule, not a prediction from hiring data."""
    reasons, caps = [], []
    needed, missing = match["matched_required"] + len(match["missing_required"]), len(match["missing_required"])
    points = 0.75 * match["score"] + 0.25 * review["cv_score"]
    if needed:
        reasons.append(f"You have {needed - missing} of the {needed} required skills found in the advert.")
        if missing / needed > 0.5:
            caps.append("Low")
    years, have = match["years_mentioned_in_job"], review["experience_years"]
    if years:
        reasons.append(f"The advert asks for about {years} year(s) of experience and your CV shows {_time(have)}.")
        if years - have >= 2:
            caps.append("Low")
        elif have < years:
            caps.append("Medium")
    if review["cv_score"] < 60:
        reasons.append(f"The CV itself scores {review['cv_score']}/100, which can put a recruiter off before they read it.")
        caps.append("Medium")
    level = "High" if points >= 72 else "Medium" if points >= 48 else "Low"
    order = ["Low", "Medium", "High"]
    level = min([level, *caps], key=order.index)
    if match["confidence"] == "low":
        level, reasons = "Unclear", ["The advert names too few skills to judge. Paste the full advert."]

    raise_it = []
    for skill in match["missing_required"][:3]:
        better = ml.match(person["text"], [*person["skills"], skill], job_text)["score"]
        if better > match["score"]:
            raise_it.append(f"Learn {skill}: job match goes from {match['score']} to {better}.")
    return {
        "level": level,
        "reasons": reasons,
        "raise_it": raise_it,
        "note": "An estimate of being shortlisted, based only on this CV and this advert. Nobody can know the real chance: it also depends on other applicants, the interview and the employer.",
    }


def feedback(person: dict, match: dict, review: dict) -> list[dict]:
    """Messages about this CV, quoting its own lines."""
    out = []
    add = lambda kind, text: out.append({"kind": kind, "text": text})
    if match["matched_skills"]:
        add("good", f"For this job your strongest points are {_list(match['matched_skills'])}. Put them near the top.")
    cv_role, job_role = person["likely_roles"][0]["role"], match["job_role"]
    if cv_role != job_role and person["likely_roles"][0]["probability"] > 0.35:
        add("fix", f"Your CV reads like a {cv_role} CV, but this is a {job_role} job. Change the summary and the order of projects to fit.")

    lines = [l.strip() for l in person["text"].splitlines() if 5 <= len(l.split()) <= 45]
    wanted = [PATTERNS[s] for s in match["matched_skills"]]
    work = [l for l in lines if re.search(r"\b(?:built|created|developed|designed|made|worked|trained|managed|implemented)\b", l, re.I)]
    weak = [l for l in work if not NUMBERS.search(l)]
    weak.sort(key=lambda l: -sum(bool(rx.search(l)) for rx in wanted))
    good = next((l for l in work if NUMBERS.search(l)), None)
    if good:
        add("good", f"This line works well because it shows a result: “{_quote(good)}”")
    for line in weak[:2]:
        add("fix", f"This line says what you did but not the result: “{_quote(line)}” Add a real number, such as users, time saved or accuracy.")

    if match["missing_required"]:
        add("fix", f"The advert requires {_list(match['missing_required'])}, which your CV does not mention. If you know it, add it. If not, learn it first.")
    if review["spelling"]:
        words = [f"{m['word']} → {m['suggestion']}" for m in review["spelling"]]
        add("fix", f"Check the spelling of: {', '.join(words[:6])}.")
    lost = sorted((c for c in review["formatting"] + review["content"] if c["tip"]), key=lambda c: c["got"] - c["points"])
    for c in lost[:2]:
        if c["check"] != "Results with numbers":
            add("fix", c["tip"])
    return out


def evaluate(person: dict, job: dict, review: dict) -> dict:
    match = ml.match(person["text"], person["skills"], job["description"])
    return {
        "job_title": job["title"],
        "overall_score": round(0.7 * match["score"] + 0.3 * review["cv_score"]),
        "match": match,
        "cv": {k: v for k, v in review.items() if k != "marks"},
        "shortlist": shortlist(person, job["description"], match, review),
        "feedback": feedback(person, match, review),
    }
