"""JobFit AI: FastAPI backend (REST API) and website."""
import time
from collections import deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

load_dotenv()

from . import agent, cv, jobs, ml  # noqa: E402  (after load_dotenv)
from .store import TTLStore  # noqa: E402

STATIC = Path(__file__).resolve().parent.parent / "static"
MAX_UPLOAD = 3 * 1024 * 1024

app = FastAPI(title="JobFit AI", version="1.0.0", description="Compares a CV with job adverts. Used by the website and by the MCP server.")
cvs = TTLStore("cv")
custom_jobs = TTLStore("job")
_chat_times: deque[float] = deque()


class CVText(BaseModel):
    text: str = Field(max_length=100_000)


class JobText(BaseModel):
    description: str = Field(min_length=30, max_length=20_000)
    title: str = Field(default="Pasted job", max_length=200)


class Pair(BaseModel):
    cv_id: str
    job_id: str


class ChatTurn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=6000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    cv_id: str | None = None
    job_id: str | None = None
    history: list[ChatTurn] = Field(default=[], max_length=10)


def get_cv(cv_id: str) -> dict:
    item = cvs.get(cv_id)
    if not item:
        raise HTTPException(404, "CV not found or expired. Upload it again.")
    return item


def get_job(job_id: str) -> dict:
    item = custom_jobs.get(job_id) or jobs.find(job_id)
    if not item:
        raise HTTPException(404, "Job not found or expired. Add it again.")
    return item


def save_cv(text: str) -> dict:
    data = cv.profile(text)
    return {"cv_id": cvs.add({"text": text, **data}), **data}


@app.get("/health")
def health():
    return {"status": "ok", "agent_mode": "llm" if agent.llm_enabled() else "rule-based"}


@app.post("/api/cv", tags=["CV"])
def upload_cv(file: UploadFile = File(...)):
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "The file is larger than 3 MB.")
    try:
        return save_cv(cv.extract_text(file.filename or "", data))
    except cv.CVError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/cv/text", tags=["CV"])
def add_cv_text(body: CVText):
    try:
        return save_cv(cv.check_text(body.text))
    except cv.CVError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/cv/{cv_id}/review", tags=["CV"])
def review_cv(cv_id: str):
    return cv.review(get_cv(cv_id)["text"])


@app.delete("/api/cv/{cv_id}", tags=["CV"], status_code=204)
def delete_cv(cv_id: str):
    cvs.delete(cv_id)


@app.post("/api/jobs", tags=["Jobs"])
def add_job(body: JobText):
    job_id = custom_jobs.add({"title": body.title, "description": body.description})
    return {"job_id": job_id, "title": body.title}


@app.get("/api/jobs", tags=["Jobs"])
def search_jobs(query: str = Query("", max_length=200), cv_id: str | None = None, limit: int = Query(5, ge=1, le=20)):
    """Search jobs. With cv_id, the best keyword hits are ranked by match score."""
    found, source = jobs.search(query)
    person = get_cv(cv_id) if cv_id else None
    keyword_match = bool(found)
    if not found and person:  # nothing for these words: fall back to the skills in the CV
        found, source = jobs.search(" ".join(person["skills"]))
    results = []
    for job in found[: 40 if person else limit]:
        item = {k: job[k] for k in ("job_id", "title", "company", "location", "url", "source")}
        if person:
            result = ml.match(person["text"], person["skills"], job["description"])
            item |= {k: result[k] for k in ("score", "verdict", "matched_skills", "missing_required")}
        results.append(item)
    if person:
        results.sort(key=lambda j: -j["score"])
    return {"source": source, "keyword_match": keyword_match, "count": len(results[:limit]), "jobs": results[:limit]}


@app.post("/api/match", tags=["Matching"])
def match_score(body: Pair):
    person, job = get_cv(body.cv_id), get_job(body.job_id)
    return {"job_title": job["title"], **ml.match(person["text"], person["skills"], job["description"])}


@app.post("/api/skill-gap", tags=["Matching"])
def skill_gap(body: Pair):
    result = match_score(body)
    return {"job_title": result["job_title"], "score": result["score"], "plan": ml.skill_gap(result)}


@app.post("/api/chat", tags=["Agent"])
async def chat(body: ChatRequest):
    """Ask the AI agent. It reaches everything above only through MCP tools."""
    now = time.monotonic()
    while _chat_times and _chat_times[0] < now - 60:
        _chat_times.popleft()
    if len(_chat_times) >= 20:
        raise HTTPException(429, "Too many questions right now. Try again in a minute.")
    _chat_times.append(now)
    if body.cv_id:
        get_cv(body.cv_id)
    if body.job_id:
        get_job(body.job_id)
    return await agent.run(body.message, body.cv_id, body.job_id, [t.model_dump() for t in body.history])


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
