import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sklearn.model_selection import cross_val_score

from app import jobs, ml
from app.main import app
from app.skills import find_skills, split_job_skills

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
                              ("Review my CV", "review_cv"), ("python jobs dhoondo", "search_jobs")]:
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
            elif "Latin letters only" in last["content"]:
                message = {"role": "assistant", "content": "Score theek hai"}
            else:
                system = body["messages"][0]["content"].split("Current cv_id: ")[1]
                args = {"cv_id": system.split(".")[0], "job_id": system.split("job_id: ")[1].split(".")[0]}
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
        r = client.post("/api/chat", json={"message": "fit?", "cv_id": cv_id, "job_id": job_id}).json()
        assert r["mode"] == "llm" and r["reply"] == "Score theek hai" and r["tools_used"][0]["ok"], r
        assert "sara@example.com" not in json.dumps(seen)  # the CV text never goes to the model
    finally:
        process.terminate()
        process.wait()
        server.shutdown()
