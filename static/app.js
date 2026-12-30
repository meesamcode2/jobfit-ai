"use strict";
const $ = (id) => document.getElementById(id);
const state = { cvId: null, cvKey: null, jobId: null, jobKey: null, history: [] };

const EXAMPLE_CV = `Sara Khan (example person)
sara@example.com | +92 300 0000000 | github.com/example
Education: BS Computer Science, final semester
Skills: Python, FastAPI, JavaScript, React, HTML, CSS, MySQL, Git
Projects: Built a booking website with React and FastAPI, tested by 50 users.
Trained a machine learning model with Pandas to predict exam results.`;
const EXAMPLE_JOB = `Junior Python Backend Developer
Requirements:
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

function show(match, gap, review) {
  $("empty").hidden = true; $("filled").hidden = false;
  $("score").textContent = match.score; $("bar").style.width = `${match.score}%`;
  $("verdict").textContent = match.verdict;
  const facts = [`This looks like a ${match.job_role} job.`];
  if (match.years_mentioned_in_job) facts.push(`The advert mentions ${match.years_mentioned_in_job} years; the score does not check experience.`);
  if (match.confidence === "low") facts.push("Few known skills were found in the advert, so treat this score as a rough guess.");
  $("facts").textContent = facts.join(" ");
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
  $("reviewScore").textContent = `${review.passed} of ${review.total} passed`;
  $("review").replaceChildren(...review.checks.map((c) => el("li", `${c.ok ? "Done" : "To fix"}: ${c.check}.${c.tip ? " " + c.tip : ""}`)));
  $("note").textContent = match.note;
}

$("compare").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("error").hidden = true; $("go").disabled = true; $("go").textContent = "Comparing…";
  try {
    const [match, gap, review] = await withRetry(true, () => {
      const pair = { cv_id: state.cvId, job_id: state.jobId };
      return Promise.all([post("/api/match", pair), post("/api/skill-gap", pair), api(`/api/cv/${state.cvId}/review`)]);
    });
    show(match, gap, review);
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
  $("log").replaceChildren(); $("filled").hidden = true; $("empty").hidden = false;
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
