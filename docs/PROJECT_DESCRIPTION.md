# JobFit AI: Project Description

**GitHub repository:** https://github.com/meesamcode2/jobfit-ai
**Live website:** https://jobfit-ai-bgb9.onrender.com

## Purpose

Fresh graduates often apply for jobs without knowing whether their CV fits the advert or which skills are missing. JobFit AI compares a CV with a job advert, explains the result and suggests what to learn next. It also searches live jobs and ranks them against the CV.

## Features

- **CV reading:** accepts PDF, DOCX, TXT or pasted text and finds skills in it.
- **Match score:** gives a score from 0 to 100 with matched and missing skills. Required and optional skills are treated differently.
- **Learning plan:** lists missing skills by priority, most with a link to learn from.
- **CV marks:** gives the CV a mark out of 100 for content (50), formatting (30) and spelling (20), and highlights the mistakes in the text.
- **Shortlist estimate:** says whether the chance of being shortlisted is low, medium or high, with the reasons.
- **Personal feedback:** quotes lines from the user's own CV and says what to change.
- **Better lines:** rewrites weak CV lines. A suggestion that adds a number or tool not in the original line is rejected.
- **Cover letter and interview questions:** drafts based on the CV and the job, with warnings about unsupported claims.
- **My applications:** a list of saved jobs with their status, kept only in the user's browser.
- **Job search:** gets live jobs from the Remotive and Arbeitnow APIs and ranks them by match score.
- **AI assistant:** answers questions in chat and shows which MCP tools it used.

## How it works

1. The user adds a CV and a job advert on the website.
2. The website calls the FastAPI backend, which reads the CV and calculates the score.
3. When the user asks the assistant a question, the agent starts an MCP client and connects to the MCP server.
4. The agent chooses a tool. The MCP tool calls a REST endpoint, and FastAPI returns JSON.
5. The agent writes the answer from that data.

## Required components

| Component | Where it is in the project |
|---|---|
| MCP server and tools | `app/mcp_server.py`, with 10 tools |
| MCP client and AI agent | `app/agent.py` |
| FastAPI backend | `app/main.py` |
| REST API integration | Each MCP tool calls a FastAPI endpoint |
| API-based data exchange | JSON requests and responses, checked with Pydantic |
| External services | Remotive and Arbeitnow jobs APIs and a language model API |
| Machine learning | `app/ml.py`: TF-IDF, cosine similarity and Logistic Regression |

## MCP tools

| Tool | REST endpoint | What it does |
|---|---|---|
| `parse_cv` | `POST /api/cv/text` | Finds skills and likely job roles in a CV |
| `add_job` | `POST /api/jobs` | Saves a job advert |
| `match_score` | `POST /api/match` | Scores the CV against the job |
| `skill_gap` | `POST /api/skill-gap` | Makes a learning plan |
| `search_jobs` | `GET /api/jobs` | Searches and ranks live jobs |
| `evaluate_application` | `POST /api/evaluate` | Overall score, shortlist estimate and feedback |
| `improve_cv_lines` | `POST /api/improve-lines` | Rewrites weak CV lines |
| `write_cover_letter` | `POST /api/cover-letter` | Drafts a cover letter |
| `interview_questions` | `POST /api/interview` | Lists questions to prepare |
| `review_cv` | `GET /api/cv/{cv_id}/review` | Marks content, formatting and spelling |

## Machine learning

The overall score is 70% job match and 30% CV marks. The job match combines three parts: skill coverage (65%), TF-IDF text similarity (20%) and similarity of the predicted job roles (15%). A Logistic Regression classifier predicts the role from 10 job families.

## Privacy

CVs stay in server memory for up to one hour and are not saved to disk. The user can delete a CV at any time. For the cover letter and interview questions, the CV text is sent to the language model (Groq) after the name line and contact details are removed. Better lines sends only work and project lines. In the chat, the model receives tool results such as skills, scores, misspelled words and short lines from the CV with contact details removed, plus whatever the user types in the chat.

## Limitations

- The role classifier is trained on synthetic text, so it needs real job adverts to become more accurate.
- Only skills in the built-in dictionary are recognised.
- The shortlist estimate is a set of rules, not a prediction from real hiring data. It cannot know the real chance of being hired.
- Spelling is only checked in English, and unusual words can be missed or wrongly marked.
- Fonts and sizes can only be checked in PDF and Word files.
- Scanned CVs are not supported because there is no OCR.
- If live jobs are unavailable, the app shows sample jobs and labels them clearly.

## Future work

Train on real job adverts, add OCR and Urdu CV support, and include local Pakistani job sources.
