"""Machine learning part of JobFit AI.

1. A role classifier (TF-IDF + Logistic Regression) predicts which job family a
   text belongs to.
2. A match score combines skill coverage, TF-IDF text similarity and how close
   the predicted roles of the CV and the job are.

The classifier is trained when the app starts, on synthetic sentences built
from ROLE_TERMS. It is a teaching-sized model: replace make_dataset() with real
labelled job adverts to improve it.
"""
import random
import re

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import make_pipeline

from .skills import RESOURCES, alternatives, expand, split_job_skills

ROLE_TERMS = {
    "Frontend Developer": "react javascript typescript html css tailwind next.js vue angular responsive interface web pages frontend components browser bootstrap ui",
    "Backend Developer": "python java node.js fastapi django flask spring laravel php rest api microservices database postgresql mysql redis backend server authentication",
    "Mobile Developer": "flutter dart android kotlin ios swift react native mobile app firebase play store app store push notifications screens",
    "Data / AI Engineer": "machine learning deep learning python tensorflow pytorch nlp model training pandas numpy llm computer vision dataset neural network ai scikit-learn",
    "Data Analyst": "sql excel power bi tableau dashboard reports data analysis statistics kpi insights pandas visualization business trends spreadsheets",
    "DevOps Engineer": "docker kubernetes aws azure ci/cd terraform linux deployment monitoring infrastructure pipelines jenkins cloud automation reliability",
    "QA Engineer": "testing selenium cypress test cases bugs quality assurance automation regression manual testing pytest defects test plans",
    "UI/UX Designer": "figma wireframes prototypes user research design system usability typography ux ui mockups personas visual design",
    "Digital Marketer": "seo google ads social media campaigns content marketing analytics leads copywriting brand email marketing conversion engagement",
    "Cybersecurity Analyst": "security vulnerabilities penetration testing owasp siem firewall incident response threat risk network security compliance malware",
}
_TEMPLATES = ["Experience with {}", "We need someone skilled in {}", "Worked on {}", "Responsible for {}", "Built projects using {}"]


def make_dataset(per_role: int = 60, seed: int = 7) -> tuple[list[str], list[str]]:
    rng = random.Random(seed)
    texts, labels = [], []
    for role, terms in ROLE_TERMS.items():
        words = terms.split()
        others = [w for r, t in ROLE_TERMS.items() if r != role for w in t.split()]
        for _ in range(per_role):
            picked = rng.sample(words, 6) + rng.sample(others, 2)  # 2 noise words
            rng.shuffle(picked)
            texts.append(rng.choice(_TEMPLATES).format(" ".join(picked)))
            labels.append(role)
    return texts, labels


def build_classifier():
    return make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english"),
        LogisticRegression(max_iter=1000, C=5),
    )


_classifier = build_classifier().fit(*make_dataset())


def predict_role(text: str, top: int = 3) -> list[dict]:
    probs = _classifier.predict_proba([text])[0]
    order = np.argsort(probs)[::-1][:top]
    return [{"role": str(_classifier.classes_[i]), "probability": round(float(probs[i]), 3)} for i in order]


def _role_similarity(a: str, b: str) -> float:
    pa, pb = _classifier.predict_proba([a, b])
    return float(cosine_similarity([pa], [pb])[0][0])


def _text_similarity(a: str, b: str) -> float:
    if not all(any(w not in ENGLISH_STOP_WORDS for w in re.findall(r"\w\w+", t.lower())) for t in (a, b)):
        return 0.0
    vectors = TfidfVectorizer(stop_words="english", sublinear_tf=True, use_idf=False).fit_transform([a, b])
    return float(cosine_similarity(vectors[0], vectors[1])[0][0])


def required_years(text: str) -> int | None:
    span = r"(\d{1,2})\s*(?:\+|(?:-|–|to)\s*\d{1,2}\+?)?\s*years?"
    found = re.findall(rf"{span}[^.\n]{{0,50}}experience", text, re.I) + re.findall(rf"experience[^.\n]{{0,30}}?{span}", text, re.I)
    values = [int(v) for v in found if int(v) <= 20]
    return max(values) if values else None


def match(cv_text: str, cv_skills: list[str], job_text: str) -> dict:
    required, nice = split_job_skills(job_text)
    known = expand(cv_skills)
    covered = {s for pair in alternatives(job_text) if pair & known for s in pair - known}
    required = [s for s in required if s not in covered]
    nice = [s for s in nice if s not in covered]
    total = len(required) + 0.5 * len(nice)
    got = sum(s in known for s in required) + 0.5 * sum(s in known for s in nice)

    text_part = min(_text_similarity(cv_text, job_text) / 0.45, 1.0)  # 0.45 is already very similar
    role_part = _role_similarity(cv_text, job_text)
    if total:
        skill_part = got / total
        score = 0.65 * skill_part + 0.20 * text_part + 0.15 * role_part
    else:
        skill_part = None
        score = 0.55 * text_part + 0.45 * role_part
    score = round(100 * score)
    verdict = "Strong match" if score >= 70 else "Partial match" if score >= 45 else "Weak match"
    return {
        "score": score,
        "verdict": verdict,
        "confidence": "low" if total < 3 else "normal",
        "breakdown": {
            "skills": None if skill_part is None else round(100 * skill_part),
            "text_similarity": round(100 * text_part),
            "role_similarity": round(100 * role_part),
        },
        "matched_skills": [s for s in required + nice if s in known],
        "matched_required": sum(s in known for s in required),
        "missing_required": [s for s in required if s not in known],
        "missing_nice_to_have": [s for s in nice if s not in known],
        "job_role": predict_role(job_text, 1)[0]["role"],
        "years_mentioned_in_job": required_years(job_text),
        "note": "The score compares the CV with the advert. It is not the chance of being hired.",
    }


def skill_gap(result: dict) -> list[dict]:
    plan = []
    for priority, key in (("high", "missing_required"), ("medium", "missing_nice_to_have")):
        for skill in result[key]:
            url = RESOURCES[skill]
            plan.append({
                "skill": skill,
                "priority": priority,
                "learn_from": url or None,
                "proof_for_cv": f"Add one small project that uses {skill} and link its GitHub repo or demo."
                if url else f"Show {skill.lower()} with a real example from a team project or job.",
            })
    return plan
