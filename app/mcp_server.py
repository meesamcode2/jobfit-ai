"""JobFit AI MCP server.

Each tool calls one REST endpoint of the FastAPI backend, so any MCP client
(our own agent, Claude Desktop, Cursor and so on) can use the same features.
Start the backend first, then run:  python -m app.mcp_server
"""
import os

import httpx
from mcp.server.mcpserver import MCPServer

API = os.getenv("API_BASE_URL") or f"http://127.0.0.1:{os.getenv('PORT', '8000')}"
mcp = MCPServer("jobfit-ai", instructions="Tools that compare a CV with job adverts. Get a cv_id and a job_id first.", log_level="WARNING")


async def call(method: str, path: str, **kwargs) -> dict:
    try:
        # trust_env=False: a system proxy must not catch calls to our own backend.
        async with httpx.AsyncClient(base_url=API, timeout=60, trust_env=False) as client:
            response = await client.request(method, path, **kwargs)
    except httpx.HTTPError as exc:
        return {"error": f"The JobFit API at {API} did not answer ({type(exc).__name__})."}
    if response.is_error:
        try:
            return {"error": response.json()["detail"]}
        except (ValueError, KeyError):
            return {"error": f"HTTP {response.status_code}"}
    return response.json()


def only_problems(cv: dict) -> dict:
    """Drop the checks that were passed, so the language model reads less."""
    for part in ("content", "formatting"):
        if part in cv:
            cv[part] = [{"check": c["check"], "got": c["got"], "points": c["points"], "tip": c["tip"]} for c in cv[part] if c["tip"]]
    return cv


@mcp.tool()
async def parse_cv(cv_text: str) -> dict:
    """Read the text of a CV. Returns a cv_id, the skills found and the likely job roles."""
    return await call("POST", "/api/cv/text", json={"text": cv_text})


@mcp.tool()
async def add_job(description: str, title: str = "Pasted job") -> dict:
    """Save the text of a job advert. Returns a job_id for match_score and skill_gap."""
    return await call("POST", "/api/jobs", json={"description": description, "title": title})


@mcp.tool()
async def match_score(cv_id: str, job_id: str) -> dict:
    """Score from 0 to 100 how well a CV fits a job, with matched and missing skills."""
    return await call("POST", "/api/match", json={"cv_id": cv_id, "job_id": job_id})


@mcp.tool()
async def skill_gap(cv_id: str, job_id: str) -> dict:
    """List the skills missing for a job, by priority, with a place to learn each one."""
    return await call("POST", "/api/skill-gap", json={"cv_id": cv_id, "job_id": job_id})


@mcp.tool()
async def search_jobs(query: str, cv_id: str = "", limit: int = 5) -> dict:
    """Search live jobs by keywords such as 'react developer'. With a cv_id, results are ranked by match score.
    If keyword_match is false, no job had those words and the results fit the skills in the CV instead."""
    params = {"query": query, "limit": max(1, min(limit, 20))}
    if cv_id:
        params["cv_id"] = cv_id
    return await call("GET", "/api/jobs", params=params)


@mcp.tool()
async def evaluate_application(cv_id: str, job_id: str) -> dict:
    """Overall result for one CV and one job: overall score, CV marks, shortlist chance (Low, Medium, High) with reasons, and personal feedback.
    Use it for questions about the chance of being hired or shortlisted, or for feedback on a CV for this job."""
    result = await call("POST", "/api/evaluate", json={"cv_id": cv_id, "job_id": job_id})
    if "cv" in result:
        only_problems(result["cv"])
    return result


@mcp.tool()
async def review_cv(cv_id: str) -> dict:
    """Mark a CV out of 100 for content, formatting and spelling, with the mistakes found and tips."""
    return only_problems(await call("GET", f"/api/cv/{cv_id}/review"))


@mcp.tool()
async def improve_cv_lines(cv_id: str, job_id: str) -> dict:
    """Rewrite weak lines of a CV. Lines with invented numbers or tools are rejected; [placeholders] are for the person to fill in."""
    return await call("POST", "/api/improve-lines", json={"cv_id": cv_id, "job_id": job_id})


@mcp.tool()
async def write_cover_letter(cv_id: str, job_id: str, company: str = "") -> dict:
    """Draft a cover letter from the facts in a CV, with warnings about unsupported claims."""
    return await call("POST", "/api/cover-letter", json={"cv_id": cv_id, "job_id": job_id, "company": company})


@mcp.tool()
async def interview_questions(cv_id: str, job_id: str) -> dict:
    """List interview questions to prepare for this CV and job, each with a reason and a tip."""
    return await call("POST", "/api/interview", json={"cv_id": cv_id, "job_id": job_id})


if __name__ == "__main__":
    mcp.run()  # stdio transport
