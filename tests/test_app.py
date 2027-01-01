import asyncio
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sklearn.model_selection import cross_val_score

from app import cv, jobs, limits, ml, writer
from app.agent import _wrong_language, is_roman_urdu
from app.cv import read_file
from app.main import app
from app.review import review
from app.skills import find_skills, split_job_skills
from app.spelling import find_mistakes, is_english

ROOT = Path(__file__).resolve().parent.parent
CV = """Sara Khan, sara@example.com, github.com/sara
Education: BS Computer Science
Skills: Python, FastAPI, React, MySQL, Git
Projects: Built a booking website with FastAPI and React for 50 users."""
JOB = "Requirements:\nPython, REST APIs, SQL, Docker and Git.\nNice to have:\nAWS, React"


@pytest.fixture()
def api(monkeypatch):
    def offline(url):
        raise OSError("offline")
    monkeypatch.setattr(jobs, "_get", offline)
    jobs._cache.clear()
    limits._visits.clear()
    monkeypatch.setattr(writer, "enabled", lambda: False)
    return TestClient(app)


def ids(api):
    return (api.post("/api/cv/text", json={"text": CV}).json()["cv_id"],
            api.post("/api/jobs", json={"description": JOB}).json()["job_id"])


def test_skill_names_that_look_alike():
    assert find_skills("JavaScript only") == ["JavaScript"]
    assert find_skills("React Native") == ["React Native"]
    assert set(find_skills("C++, C# and .NET")) == {"C++", "C#", ".NET"}
    assert "Excel" not in find_skills("You will excel here")
    assert "Go" not in find_skills("Go to our site")


def test_required_and_optional_skills():
    required, nice = split_job_skills(JOB)
    assert set(required) == {"Python", "REST APIs", "SQL", "Docker", "Git"}
    assert set(nice) == {"AWS", "React"}
    assert split_job_skills("You know Python. Docker is a plus.") == (["Python"], ["Docker"])


def test_classifier():
    x, y = ml.make_dataset()
    assert cross_val_score(ml.build_classifier(), x, y, cv=5).mean() > 0.9
    assert ml.predict_role("Figma wireframes and user research")[0]["role"] == "UI/UX Designer"


def test_match(api):
    cv_id, job_id = ids(api)
    r = api.post("/api/match", json={"cv_id": cv_id, "job_id": job_id}).json()
    assert r["missing_required"] == ["Docker"] and r["missing_nice_to_have"] == ["AWS"]
    assert "SQL" in r["matched_skills"]  # implied by MySQL
    bad = api.post("/api/jobs", json={"description": "Requirements:\nFigma, SEO, Google Ads, Tableau and Excel"}).json()["job_id"]
    assert api.post("/api/match", json={"cv_id": cv_id, "job_id": bad}).json()["score"] < 30 < 60 < r["score"]
    plan = api.post("/api/skill-gap", json={"cv_id": cv_id, "job_id": job_id}).json()["plan"]
    assert [(p["skill"], p["priority"]) for p in plan] == [("Docker", "high"), ("AWS", "medium")]


def test_either_or_skills():
    job = "Requirements: FastAPI or Django, and Docker"
    assert ml.match(CV, ["FastAPI"], job)["missing_required"] == ["Docker"]
    assert ml.match(CV, ["Git"], job)["missing_required"] == ["FastAPI", "Django", "Docker"]


BAD_CV = """Ali Raza
ali@example.com | +92 300 1234567 | github.com/ali
CNIC: 35202-1234567-1
EDUCATION
BS Computer Science, NUML Islamabad, 2022 - 2026
Experience
Web Developer, Softech Lahore, Jan 2025 - 06/2025
• Developed a shop website using javascript and React
- Responsable for the database managment
• Worked with the the team on REST APIs
Skills
Python, FastAPI, React, MySQL, Git"""


def test_review_finds_mistakes():
    r = review(BAD_CV, {"kind": "text"})
    assert [(m["word"], m["suggestion"]) for m in r["spelling"]] == [("Responsable", "Responsible"), ("managment", "management")]
    assert r["parts"]["spelling"]["got"] == 12 and r["experience_years"] == 0.5
    lost = {c["check"] for c in r["formatting"] + r["content"] if c["ok"] is False}
    assert {"Headings look the same", "Same bullet symbol", "Same date format", "Technology names written correctly",
            "Spacing and punctuation", "No private details"} <= lost
    assert {BAD_CV[m["start"]:m["end"]] for m in r["marks"]} >= {"Responsable", "managment", "javascript", "the the", "EDUCATION"}


def test_spelling_leaves_names_and_tech_alone():
    text = """Muhammad Hamza Sheikh, Rawalpindi. Organised a hackathon at Comsats Wah. Fine-tuned a tokenizer, containerised microservices
    and optimised PostgreSQL. Deployed on Kubernetes with Grafana and Nginx. Matriculation from Army Public School, Jhelum."""
    assert is_english(text) and find_mistakes(text) == []
    assert not is_english("Ich habe drei Jahre Berufserfahrung in der Softwareentwicklung und suche eine neue Herausforderung")


def test_language_choice():
    for text in ("Meri CV par mujhe hire hone ke kitne chances hain?", "Mere liye React jobs dhoondo", "Mujhe kya seekhna chahiye?"):
        assert is_roman_urdu(text), text
    for text in ("Does my CV fit this job?", "Find Python jobs for me", "What should I learn?", "Review my CV", "Par for the course"):
        assert not is_roman_urdu(text), text
    assert _wrong_language("Your CV scores 62 out of 100 and the shortlist level is Medium for this job.", True, True)
    assert not _wrong_language("Aapki CV ka score 62 hai aur Docker nahi hai, pehle ye seekhein.", True, True)


def test_evaluate(api):
    cv_id = api.post("/api/cv/text", json={"text": BAD_CV}).json()["cv_id"]
    job = "Junior Developer\nRequirements:\n3+ years of experience\nPython, FastAPI, SQL, Git and Docker"
    job_id = api.post("/api/jobs", json={"description": job}).json()["job_id"]
    r = api.post("/api/evaluate", json={"cv_id": cv_id, "job_id": job_id}).json()
    assert r["overall_score"] == round(0.7 * r["match"]["score"] + 0.3 * r["cv"]["cv_score"])
    assert r["shortlist"]["level"] == "Low"  # 3 years asked, 6 months shown
    assert "Docker" in r["shortlist"]["raise_it"][0]
    told = " ".join(f["text"] for f in r["feedback"])
    assert "Developed a shop website" in told and "Responsable → Responsible" in told
    assert "ali@example.com" not in str(r) and "1234567" not in str(r)
    h = api.get(f"/api/cv/{cv_id}/highlights").json()
    assert h["text"] == BAD_CV and h["marks"]


JOB_DICT = {"title": "Backend Developer", "description": JOB}


def person(text):
    return {"text": text, **cv.profile(text)}


def with_model(monkeypatch, answer):
    async def ask(system, user):
        with_model.sent = user
        return answer
    monkeypatch.setattr(writer, "enabled", lambda: True)
    monkeypatch.setattr(writer, "_ask", ask)


def test_invented_facts_are_rejected(monkeypatch):
    text = "Sara\nProjects\n• Built a shop website with React\n• Made a chatbot using Python"
    with_model(monkeypatch, """Here: [{"n": 1, "better": "Built a React shop used by 500 customers"},
                                       {"n": 2, "better": "Developed a Python chatbot answering [number of questions] a day"}]""")
    lines = asyncio.run(writer.improve_lines(person(text), JOB_DICT))["lines"]
    assert lines[0]["by"] == "rules" and "500" not in lines[0]["better"]
    assert lines[1]["by"] == "ai"
    assert not writer.supported("Built a site with React and Docker", "Built a site with React")


def test_letter_is_fact_checked_and_hides_contact(monkeypatch):
    sent = []

    async def ask(system, user):
        sent.append(user)
        if "fact checker" in system:
            return '[{"sentence": "I led a team of designers.", "problem": "no team in CV"}, {"sentence": "Not in the letter.", "problem": "x"}]'
        return "Dear team, I know Docker and raised sales by 40%. I led a team of designers."
    monkeypatch.setattr(writer, "enabled", lambda: True)
    monkeypatch.setattr(writer, "_ask", ask)
    r = asyncio.run(writer.cover_letter(person(BAD_CV), JOB_DICT))
    assert r["mode"] == "ai" and len(r["warnings"]) == 3
    assert "Docker" in r["warnings"][0] and "40" in r["warnings"][1] and "led a team" in r["warnings"][2]
    for private in ("Ali Raza", "ali@example.com", "1234567", "github.com"):
        assert private not in "".join(sent)


def test_writing_falls_back_to_rules(monkeypatch):
    with_model(monkeypatch, "sorry, no list")
    assert asyncio.run(writer.interview_questions(person(CV), JOB_DICT))["mode"] == "rules"
    r = asyncio.run(writer.improve_lines(person(BAD_CV), JOB_DICT))
    assert r["lines"][1]["better"].startswith("Handled the database management")


def test_writing_endpoints_and_limit(api):
    cv_id, job_id = ids(api)
    both = {"cv_id": cv_id, "job_id": job_id}
    me = {"X-Forwarded-For": "9.9.9.9"}
    assert api.post("/api/cover-letter", json={**both, "company": "Acme"}, headers=me).json()["letter"].startswith("Dear Acme team")
    assert len(api.post("/api/interview", json=both, headers=me).json()["questions"]) >= 4
    codes = [api.post("/api/improve-lines", json=both, headers=me).status_code for _ in range(8)]
    assert codes == [200] * 6 + [429] * 2


def test_pages_and_headers(api):
    r = api.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert api.get("/privacy").status_code == 200 and "content-security-policy" not in api.get("/docs").headers
    job = api.get("/api/jobs/sample_1").json()
    assert "FastAPI" in job["description"]


def test_docx_layout(tmp_path):
    from docx import Document
    from docx.shared import Pt
    doc = Document()
    for i, font in enumerate(["Arial", "Georgia", "Courier New"]):
        run = doc.add_paragraph(style="List Bullet").add_run(f"Built project number {i} for the final year of the degree")
        run.font.name, run.font.size = font, Pt(8)
    doc.save(tmp_path / "a.docx")
    text, layout = read_file("a.docx", (tmp_path / "a.docx").read_bytes())
    assert text.startswith("• Built") and len(layout["fonts"]) == 3 and layout["body_size"] == 8
    lost = {c["check"] for c in review(text, layout)["formatting"] if c["ok"] is False}
    assert {"One or two fonts", "Readable text size"} <= lost


def test_files_and_errors(api):
    assert api.post("/api/cv", files={"file": ("a.txt", CV.encode())}).status_code == 200
    assert api.post("/api/cv", files={"file": ("a.pdf", b"not a pdf")}).status_code == 422
    assert api.post("/api/cv", files={"file": ("a.exe", b"x")}).status_code == 422
    assert api.post("/api/cv", files={"file": ("a.txt", b"x" * (3 * 1024 * 1024 + 1))}).status_code == 413
    assert api.post("/api/match", json={"cv_id": "no", "job_id": "no"}).status_code == 404


def test_docx(api, tmp_path):
    from docx import Document
    doc = Document()
    for line in CV.splitlines():
        doc.add_paragraph(line)
    doc.save(tmp_path / "cv.docx")
    r = api.post("/api/cv", files={"file": ("cv.docx", (tmp_path / "cv.docx").read_bytes())})
    assert "FastAPI" in r.json()["skills"]


def test_delete_cv(api):
    cv_id, _ = ids(api)
    assert api.delete(f"/api/cv/{cv_id}").status_code == 204
    assert api.get(f"/api/cv/{cv_id}/review").status_code == 404


def test_sample_jobs_are_labelled(api):
    cv_id, _ = ids(api)
    r = api.get("/api/jobs", params={"query": "python backend", "cv_id": cv_id}).json()
    assert r["source"] == "sample" and r["jobs"][0]["url"] is None
    assert [j["score"] for j in r["jobs"]] == sorted((j["score"] for j in r["jobs"]), reverse=True)


REMOTIVE = {"jobs": [{"id": 5, "title": "Office Assistant", "company_name": "X ", "url": "https://remotive.com/5",
                      "candidate_required_location": "", "description": "<p>Excel &amp; SQL</p><li>Git</li>"}]}
ARBEITNOW = {"data": [{"slug": "dev-1", "title": "Developer", "company_name": "Y", "url": "https://www.arbeitnow.com/dev-1",
                       "remote": True, "location": "Berlin", "description": "&lt;p&gt;React &amp;amp; JavaScript&lt;/p&gt;<p>Git</p>"}]}


@pytest.fixture()
def live(api, monkeypatch):
    monkeypatch.setattr(jobs, "_get", lambda url: REMOTIVE if "remotive" in url else ARBEITNOW)
    return api


def test_live_job_formats(live):
    assert jobs.fetch_remotive()[0]["description"] == "Excel & SQL\nGit"
    job = jobs.fetch_arbeitnow()[0]
    assert job["description"] == "React & JavaScript\nGit" and job["location"] == "Berlin (remote)"


def test_search_falls_back_to_cv_skills(live):
    cv_id, _ = ids(live)
    r = live.get("/api/jobs", params={"query": "react", "cv_id": cv_id}).json()
    assert r["source"] == "live" and r["keyword_match"] and len(r["jobs"]) == 1
    r = live.get("/api/jobs", params={"query": "java", "cv_id": cv_id}).json()  # must not match JavaScript
    assert not r["keyword_match"] and r["jobs"][0]["title"] == "Developer"
    assert live.get("/api/jobs", params={"query": "java"}).json()["jobs"] == []


def test_one_source_down(live, monkeypatch):
    def half(url):
        if "remotive" in url:
            raise OSError("down")
        return ARBEITNOW
    monkeypatch.setattr(jobs, "_get", half)
    assert [j["source"] for j in jobs.all_jobs()[0]] == ["Arbeitnow"]


# The tests below run the real server, so the agent starts the real MCP server.

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start(extra_env):
    port = free_port()
    env = {**os.environ, "PORT": str(port), "LLM_API_KEY": "", **extra_env}
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)], cwd=ROOT, env=env)
    client = httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=60, trust_env=False)
    for _ in range(100):
        try:
            client.get("/health")
            return process, client
        except httpx.ConnectError:
            time.sleep(0.2)
    process.kill()
    raise RuntimeError("server did not start")


def test_agent_through_mcp():
    process, client = start({})
    try:
        cv_id, job_id = ids(client)
        for message, tool in [("Does my CV fit this job?", "match_score"), ("Mujhe kya seekhna chahiye?", "skill_gap"),
                              ("Review my CV", "review_cv"), ("What are my chances?", "evaluate_application"), ("python jobs dhoondo", "search_jobs")]:
            r = client.post("/api/chat", json={"message": message, "cv_id": cv_id, "job_id": job_id}).json()
            assert [t["tool"] for t in r["tools_used"]] == [tool] and r["tools_used"][0]["ok"], r
    finally:
        process.terminate()
        process.wait()


def test_agent_with_a_fake_llm():
    """A stand-in for the model provider checks the tool-calling loop."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    seen = []

    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append(body)
            last = body["messages"][-1]
            if last["role"] == "tool":
                message = {"role": "assistant", "content": f"اسکور {json.loads(last['content'])['score']}"}  # wrong script
            elif "Write the same answer again" in last["content"]:
                message = {"role": "assistant", "content": "Aapki CV ka score theek hai"}
            else:
                system = body["messages"][0]["content"]
                args = {name: re.search(rf"{name}=(\S+)", system).group(1) for name in ("cv_id", "job_id")}
                message = {"role": "assistant", "content": None, "tool_calls": [
                    {"id": "1", "type": "function", "function": {"name": "match_score", "arguments": json.dumps(args)}}]}
            out = json.dumps({"id": "x", "object": "chat.completion", "created": 0, "model": "m",
                              "choices": [{"index": 0, "finish_reason": "stop", "message": message}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    process, client = start({"LLM_API_KEY": "test", "LLM_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1", "NO_PROXY": "127.0.0.1"})
    try:
        cv_id, job_id = ids(client)
        r = client.post("/api/chat", json={"message": "Kya meri CV theek hai?", "cv_id": cv_id, "job_id": job_id}).json()
        assert r["mode"] == "llm" and r["reply"] == "Aapki CV ka score theek hai" and r["tools_used"][0]["ok"], r
        assert seen[0]["tool_choice"] == "required" and seen[1]["tool_choice"] == "auto"
        assert "sara@example.com" not in json.dumps(seen)  # the CV text never goes to the model
    finally:
        process.terminate()
        process.wait()
        server.shutdown()
