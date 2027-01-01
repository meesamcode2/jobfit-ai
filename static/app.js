"use strict";
const $ = (id) => document.getElementById(id);
const state = { cvId: null, cvKey: null, jobId: null, jobKey: null, history: [] };

const EXAMPLE_CV = `Sara Khan (example person)
sara@example.com | +92 300 0000000 | github.com/example

Education
BS Computer Science, final semester, Example Universty

Experience
Web Developer Intern, Example Company, June 2026 - 08/2026
• Developed web pages with React and javascript
- Responsable for testing the booking form

Projects
• Built a booking website with React and FastAPI, tested by 50 users
• Trained a machine learning model with Pandas to predict exam results

SKILLS
Python, FastAPI, JavaScript, React, HTML, CSS, MySQL, Git`;
const EXAMPLE_JOB = `Junior Python Backend Developer
Requirements:
1+ years of experience
Python and FastAPI or Django
REST APIs, SQL and Git
Docker
Nice to have:
AWS, Redis, React`;

async function api(path, options = {}) {
  let response;
  try { response = await fetch(path, options); }
  catch { throw new Error("The server did not answer. Check your connection and try again."); }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(typeof data.detail === "string" ? data.detail : "Please check what you entered and try again.");
    error.status = response.status;
    throw error;
  }
  return data;
}
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

// Upload the CV or job only when it has changed.
async function sync(needJob) {
  const file = $("file").files[0], text = $("cv").value.trim(), job = $("job").value.trim();
  const cvKey = file ? `${file.name}:${file.size}:${file.lastModified}` : text;
  if (!cvKey) throw new Error("Add your CV first: upload a file or paste its text.");
  if (state.cvKey !== cvKey) {
    let data;
    if (file) {
      const form = new FormData();
      form.append("file", file);
      data = await api("/api/cv", { method: "POST", body: form });
    } else data = await post("/api/cv/text", { text });
    state.cvId = data.cv_id; state.cvKey = cvKey; $("forget").hidden = false;
  }
  if (needJob && job.length < 30) throw new Error("Paste the full job advert (at least 30 characters).");
  if (job.length < 30) { state.jobId = state.jobKey = null; }
  else if (state.jobKey !== job) {
    const data = await post("/api/jobs", { description: job, title: job.split("\n")[0].slice(0, 100) });
    state.jobId = data.job_id; state.jobKey = job;
  }
}
function forgetIds() { state.cvId = state.cvKey = state.jobId = state.jobKey = null; $("forget").hidden = true; }

// Saved items expire after an hour or a restart; then send them again once.
async function withRetry(needJob, work) {
  await sync(needJob);
  try { return await work(); }
  catch (error) {
    if (error.status !== 404) throw error;
    forgetIds(); await sync(needJob); return work();
  }
}

function chips(id, items, tag, emptyText) {
  $(id).replaceChildren(...(items.length ? items.map((s) => el(tag, s, tag === "span" ? "miss" : "")) : [el("span", emptyText, "small")]));
}

const num = (n) => (Number.isInteger(n) ? n : n.toFixed(1));

function checkList(id, title, name, part, checks) {
  $(title).textContent = part.got === null ? name : `${name}: ${num(part.got)}/${part.of}`;
  $(id).replaceChildren(...checks.map((c) => {
    const li = el("li", null, c.ok === false ? "lost" : ""), row = el("div", null, "row");
    row.append(el("span", c.check), el("span", c.got === null ? "not checked" : `${num(c.got)}/${c.points}`));
    li.append(row);
    if (c.tip) li.append(el("p", c.tip, "small"));
    return li;
  }));
}

function showMarked(data) {
  const box = $("marked");
  box.replaceChildren();
  let at = 0;
  for (const m of data.marks) {
    box.append(data.text.slice(at, m.start));
    const b = el("button", data.text.slice(m.start, m.end), m.kind === "spelling" ? "bad" : "odd");
    b.type = "button"; b.title = m.tip;
    b.setAttribute("aria-label", `${data.text.slice(m.start, m.end)}: ${m.tip}`);
    const tell = () => { $("tip").textContent = `“${data.text.slice(m.start, m.end).trim() || "space"}”: ${m.tip}`; };
    b.addEventListener("click", tell); b.addEventListener("mouseenter", tell); b.addEventListener("focus", tell);
    box.append(b);
    at = m.end;
  }
  box.append(data.text.slice(at));
  $("tip").textContent = data.marks.length ? `${data.marks.length} places marked.` : "No mistakes were found to mark.";
}

function show(result, gap, highlights) {
  const match = result.match, cv = result.cv;
  $("empty").hidden = true; $("filled").hidden = false; $("feedbackBox").hidden = false;
  $("score").textContent = result.overall_score; $("bar").style.width = `${result.overall_score}%`;
  const rows = [["Job match (70% of the score)", match.score, 100, ""], ["Your CV itself (30%)", cv.cv_score, 100, ""],
    ...["content", "formatting", "spelling"].map((k) => [k[0].toUpperCase() + k.slice(1), cv.parts[k].got, cv.parts[k].of, "sub"])];
  $("parts").replaceChildren(...rows.flatMap(([name, got, of, c]) => [el("dt", name, c), el("dd", got === null ? "not checked" : `${num(got)}/${of}`, c)]));
  const facts = [`This looks like a ${match.job_role} job.`];
  if (match.confidence === "low") facts.push("Few known skills were found in the advert, so treat this score as a rough guess.");
  $("facts").textContent = facts.join(" ");
  const chance = result.shortlist;
  $("chance").dataset.level = chance.level; $("level").textContent = chance.level;
  $("reasons").replaceChildren(...[...chance.reasons, ...chance.raise_it].map((r) => el("li", r)));
  $("chanceNote").textContent = chance.note;
  $("feedback").replaceChildren(...result.feedback.map((f) => { const li = el("li", null, f.kind); li.append(el("b", f.kind === "good" ? "Good" : "To fix"), f.text); return li; }));
  checkList("formatting", "formatTitle", "Formatting", cv.parts.formatting, cv.formatting);
  checkList("content", "contentTitle", "Content", cv.parts.content, cv.content);
  const spell = cv.parts.spelling;
  $("spellTitle").textContent = spell.got === null ? "Spelling" : `Spelling: ${spell.got}/${spell.of}`;
  $("spelling").replaceChildren(...(!cv.spelling_checked ? [el("li", "Not checked. Spelling is only checked for English CVs.")]
    : cv.spelling.length ? cv.spelling.map((m) => { const li = el("li"); li.append(el("span", m.word, "bad"), ` → ${m.suggestion}${m.count > 1 ? ` (${m.count} times)` : ""}`); return li; })
    : [el("li", "No likely mistakes found.")]));
  showMarked(highlights);
  chips("have", match.matched_skills, "mark", "None of the skills in this advert were found in your CV.");
  chips("must", match.missing_required, "span", "Nothing missing.");
  chips("nice", match.missing_nice_to_have, "span", "");
  $("niceBox").hidden = !match.missing_nice_to_have.length;
  $("planBox").hidden = !gap.plan.length;
  $("plan").replaceChildren(...gap.plan.map((p) => {
    const li = el("li"); li.append(el("strong", p.skill), ` (${p.priority} priority). ${p.proof_for_cv} `);
    if (p.learn_from) { const a = el("a", "Start learning"); a.href = p.learn_from; a.target = "_blank"; a.rel = "noopener"; li.append(a); }
    return li;
  }));
}

$("compare").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("error").hidden = true; $("go").disabled = true; $("go").textContent = "Comparing…";
  try {
    const [result, gap, highlights] = await withRetry(true, () => {
      const pair = { cv_id: state.cvId, job_id: state.jobId };
      return Promise.all([post("/api/evaluate", pair), post("/api/skill-gap", pair), api(`/api/cv/${state.cvId}/highlights`)]);
    });
    show(result, gap, highlights);
    if (innerWidth <= 800) $("result").scrollIntoView();
  } catch (error) { $("error").textContent = error.message; $("error").hidden = false; }
  $("go").disabled = false; $("go").textContent = "Compare CV and job";
});
$("example").addEventListener("click", () => { $("file").value = ""; $("cv").value = EXAMPLE_CV; $("job").value = EXAMPLE_JOB; $("compare").requestSubmit(); });
$("cv").addEventListener("input", () => { $("file").value = ""; });
$("file").addEventListener("change", () => { if ($("file").files.length) $("cv").value = ""; });
$("forget").addEventListener("click", async () => {
  try { await api(`/api/cv/${state.cvId}`, { method: "DELETE" }); }
  catch (error) { $("error").textContent = error.message; $("error").hidden = false; return; }
  forgetIds(); state.history = []; $("cv").value = ""; $("file").value = "";
  $("log").replaceChildren(); $("filled").hidden = $("feedbackBox").hidden = true; $("marked").replaceChildren(); $("empty").hidden = false;
});

function addMessage(text, mine, tools) {
  const box = el("div", null, mine ? "msg me" : "msg");
  // Turn web addresses into links and **text** into bold; the rest stays plain text.
  text.split(/(https?:\/\/[^\s<>"')\]*]+)/).forEach((part, i) => {
    if (i % 2) { const a = el("a", part); a.href = part; a.target = "_blank"; a.rel = "noopener"; box.append(a); }
    else part.split(/\*\*(.+?)\*\*/).forEach((piece, k) => box.append(k % 2 ? el("strong", piece) : piece));
  });
  if (tools?.length) box.append(el("span", `MCP tools used: ${tools.map((t) => t.tool + (t.ok ? "" : " (failed)")).join(" → ")}`, "tools"));
  $("log").append(box); $("log").scrollTop = $("log").scrollHeight;
  return box;
}
async function ask(message) {
  if (!message || $("send").disabled) return;
  $("send").disabled = true; $("msg").value = "";
  addMessage(message, true);
  const wait = addMessage("Working…", false);
  try {
    const data = await withRetry(false, () => post("/api/chat", { message, cv_id: state.cvId, job_id: state.jobId, history: state.history.slice(-6) }));
    wait.remove(); addMessage(data.reply, false, data.tools_used);
    state.history.push({ role: "user", content: message }, { role: "assistant", content: data.reply.slice(0, 6000) });
  } catch (error) { wait.remove(); addMessage(error.message, false); }
  $("send").disabled = false;
}
$("ask").addEventListener("submit", (event) => { event.preventDefault(); ask($("msg").value.trim()); });
$("suggest").addEventListener("click", (event) => { if (event.target.matches("button")) ask(event.target.textContent); });
