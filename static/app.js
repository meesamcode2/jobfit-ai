"use strict";
const $ = (id) => document.getElementById(id);
const state = { cvId: null, cvKey: null, jobId: null, jobKey: null, history: [], last: null, text: "", marks: [], url: null, company: "" };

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

function toast(text) {
  $("toast").textContent = text; $("toast").classList.add("on");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => $("toast").classList.remove("on"), 2500);
}
async function copy(text, done) {
  try { await navigator.clipboard.writeText(text); toast(done); }
  catch { toast("Copying is blocked in this browser. Select the text and copy it yourself."); }
}
function link(text, url) { const a = el("a", text); a.href = url; a.target = "_blank"; a.rel = "noopener"; return a; }

/* Tabs */
const tabs = [...document.querySelectorAll("[role=tab]")];
function openTab(id, focus) {
  for (const tab of tabs) {
    const on = tab.id === id;
    tab.setAttribute("aria-selected", on); tab.tabIndex = on ? 0 : -1;
    $(tab.getAttribute("aria-controls")).hidden = !on;
    if (on) { tab.scrollIntoView({ block: "nearest", inline: "nearest" }); if (focus) tab.focus(); }
  }
}
$("tabs").addEventListener("click", (e) => { if (e.target.matches("[role=tab]")) openTab(e.target.id); });
$("tabs").addEventListener("keydown", (e) => {
  const i = tabs.indexOf(document.activeElement), step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
  if (i >= 0 && step) { e.preventDefault(); openTab(tabs[(i + step + tabs.length) % tabs.length].id, true); }
});

/* Sending the CV and the job, only when they changed */
async function sync(needJob) {
  const file = $("file").files[0], text = $("cv").value.trim(), job = $("job").value.trim();
  const title = $("title").value.trim() || job.split("\n")[0].slice(0, 100);
  const cvKey = file ? `${file.name}:${file.size}:${file.lastModified}` : text, jobKey = `${title}\n${job}`;
  if (!cvKey) throw new Error("Add your CV first: upload a file or paste its text.");
  if (needJob && job.length < 30) throw new Error("Paste the full job advert (at least 30 characters).");
  if (state.cvKey !== cvKey) {
    let data;
    if (file) { const form = new FormData(); form.append("file", file); data = await api("/api/cv", { method: "POST", body: form }); }
    else data = await post("/api/cv/text", { text });
    state.cvId = data.cv_id; state.cvKey = cvKey; $("forget").hidden = false;
  }
  if (job.length < 30) state.jobId = state.jobKey = null;
  else if (state.jobKey !== jobKey) { state.jobId = (await post("/api/jobs", { description: job, title })).job_id; state.jobKey = jobKey; }
}
function forgetIds() { state.cvId = state.cvKey = state.jobId = state.jobKey = null; $("forget").hidden = true; }
// Saved items expire after an hour or a restart; then send them again once.
async function withRetry(needJob, work) {
  await sync(needJob);
  try { return await work(); }
  catch (error) { if (error.status !== 404) throw error; forgetIds(); await sync(needJob); return work(); }
}
const pair = () => ({ cv_id: state.cvId, job_id: state.jobId });
async function busy(button, text, work) {
  const label = button.textContent;
  button.disabled = true; button.textContent = text;
  try { await work(); }
  catch (error) { $("error").textContent = error.message; $("error").hidden = false; $("error").scrollIntoView({ block: "center" }); }
  button.disabled = false; button.textContent = label;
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
  state.text = data.text; state.marks = data.marks;
  const box = $("marked");
  box.replaceChildren();
  let at = 0;
  for (const m of data.marks) {
    const words = data.text.slice(m.start, m.end), b = el("button", words, m.kind === "spelling" ? "bad" : "odd");
    box.append(data.text.slice(at, m.start));
    b.type = "button"; b.title = m.tip; b.setAttribute("aria-label", `${words}: ${m.tip}`);
    const tell = () => { $("tip").textContent = `“${words.trim() || "space"}”: ${m.tip}`; };
    for (const event of ["click", "mouseenter", "focus"]) b.addEventListener(event, tell);
    box.append(b); at = m.end;
  }
  box.append(data.text.slice(at));
  $("tip").textContent = data.marks.length ? `${data.marks.length} places marked.` : "No mistakes were found to mark.";
}
$("copyFixed").addEventListener("click", () => {
  let text = state.text;
  for (const m of [...state.marks].reverse()) if (m.fix) text = text.slice(0, m.start) + m.fix + text.slice(m.end);
  copy(text, "Copied. Make the same changes in your CV file.");
});

function filled(on) {
  document.querySelectorAll("[data-empty]").forEach((n) => { n.hidden = on; });
  document.querySelectorAll("[data-filled]").forEach((n) => { n.hidden = !on; });
}
function clearWriting() { $("lines").replaceChildren(); $("letterBox").hidden = true; $("letter").value = ""; $("questions").replaceChildren(); }

function show(result, gap, highlights) {
  const match = result.match, cv = result.cv, chance = result.shortlist;
  filled(true);
  $("forJob").textContent = result.job_title;
  $("score").textContent = result.overall_score; $("bar").style.width = `${result.overall_score}%`;
  // Compare with the last check for the same job, so that fixing the CV shows progress
  const diff = state.last && state.last.job === state.jobKey ? result.overall_score - state.last.score : 0;
  $("change").textContent = diff ? `${diff > 0 ? "Up" : "Down"} ${Math.abs(diff)} since last check` : ""; $("change").className = diff > 0 ? "up" : "down";
  state.last = { job: state.jobKey, score: result.overall_score };
  const rows = [["Job match (70% of the score)", match.score, 100, ""], ["Your CV itself (30%)", cv.cv_score, 100, ""],
    ...["content", "formatting", "spelling"].map((k) => [k[0].toUpperCase() + k.slice(1), cv.parts[k].got, cv.parts[k].of, "sub"])];
  $("parts").replaceChildren(...rows.flatMap(([name, got, of, c]) => [el("dt", name, c), el("dd", got === null ? "not checked" : `${num(got)}/${of}`, c)]));
  const facts = [`This looks like a ${match.job_role} job.`];
  if (match.confidence === "low") facts.push("Few known skills were found in the advert, so treat this score as a rough guess.");
  $("facts").textContent = facts.join(" ");
  $("chance").dataset.level = chance.level; $("level").textContent = chance.level;
  $("reasons").replaceChildren(...[...chance.reasons, ...chance.raise_it].map((r) => el("li", r)));
  $("chanceNote").textContent = chance.note;
  $("feedback").replaceChildren(...result.feedback.map((f) => { const li = el("li", null, f.kind); li.append(el("b", f.kind === "good" ? "Good" : "To fix"), f.text); return li; }));
  chips("have", match.matched_skills, "mark", "None of the skills in this advert were found in your CV.");
  chips("must", match.missing_required, "span", "Nothing missing.");
  chips("nice", match.missing_nice_to_have, "span", "");
  $("niceBox").hidden = !match.missing_nice_to_have.length;
  $("planBox").hidden = !gap.plan.length;
  $("plan").replaceChildren(...gap.plan.map((p) => {
    const li = el("li"); li.append(el("strong", p.skill), ` (${p.priority} priority). ${p.proof_for_cv} `);
    if (p.learn_from) li.append(link("Start learning", p.learn_from));
    return li;
  }));
  checkList("formatting", "formatTitle", "Formatting", cv.parts.formatting, cv.formatting);
  checkList("content", "contentTitle", "Content", cv.parts.content, cv.content);
  const spell = cv.parts.spelling;
  $("spellTitle").textContent = spell.got === null ? "Spelling" : `Spelling: ${spell.got}/${spell.of}`;
  $("spelling").replaceChildren(...(!cv.spelling_checked ? [el("li", "Not checked. Spelling is only checked for English CVs.")]
    : cv.spelling.length ? cv.spelling.map((m) => { const li = el("li"); li.append(el("span", m.word, "bad"), ` → ${m.suggestion}${m.count > 1 ? ` (${m.count} times)` : ""}`); return li; })
    : [el("li", "No likely mistakes found.")]));
  showMarked(highlights);
}

async function check() {
  $("error").hidden = true;
  await busy($("go"), "Checking…", async () => {
    const before = `${state.cvKey}|${state.jobKey}`;
    const [result, gap, highlights] = await withRetry(true, () => Promise.all([post("/api/evaluate", pair()), post("/api/skill-gap", pair()), api(`/api/cv/${state.cvId}/highlights`)]));
    if (before !== `${state.cvKey}|${state.jobKey}`) clearWriting();
    show(result, gap, highlights); openTab("tab-score"); $("tabs").scrollIntoView();
  });
}
$("compare").addEventListener("submit", (e) => { e.preventDefault(); check(); });
$("example").addEventListener("click", () => { $("file").value = ""; $("cv").value = EXAMPLE_CV; $("title").value = "Junior Python Backend Developer"; $("job").value = EXAMPLE_JOB; $("company").value = ""; state.url = null; check(); });
$("cv").addEventListener("input", () => { $("file").value = ""; });
$("file").addEventListener("change", () => { if ($("file").files.length) $("cv").value = ""; });
$("job").addEventListener("input", () => { state.url = null; });
$("print").addEventListener("click", () => print());
$("forget").addEventListener("click", async () => {
  try { await api(`/api/cv/${state.cvId}`, { method: "DELETE" }); }
  catch (error) { $("error").textContent = error.message; $("error").hidden = false; return; }
  forgetIds(); Object.assign(state, { history: [], last: null, text: "", marks: [] });
  $("cv").value = ""; $("file").value = ""; $("log").replaceChildren(); $("marked").replaceChildren(); $("jobList").replaceChildren(); $("jobNote").textContent = "";
  clearWriting(); filled(false); toast("Your CV was deleted.");
});

/* Writing tools */
const byRules = () => el("p", "The AI is busy or switched off, so this draft comes from simple rules. Try again in a minute for a better one.", "small");
$("linesGo").addEventListener("click", () => busy($("linesGo"), "Rewriting…", async () => {
  $("error").hidden = true;
  const data = await withRetry(true, () => post("/api/improve-lines", pair()));
  const box = $("lines"); box.replaceChildren();
  if (!data.lines.length) { box.append(el("p", "No work or project lines were found. Add lines such as “Built a website with React”.", "empty")); return; }
  for (const line of data.lines) {
    const row = el("div", null, "pair"), better = el("p", null, "new"), button = el("button", "Copy", "quiet");
    line.better.split(/(\[[^\]]*\])/).forEach((part, i) => better.append(i % 2 ? el("span", part, "ph") : part));
    button.type = "button"; button.addEventListener("click", () => copy(line.better, "Copied."));
    row.append(el("p", `Now: ${line.original}`, "old"), better, button); box.append(row);
  }
  box.append(el("p", data.note, "small")); if (data.mode !== "ai") box.append(byRules());
}));
$("letterForm").addEventListener("submit", (e) => {
  e.preventDefault(); $("error").hidden = true;
  busy($("letterGo"), "Writing…", async () => {
    const data = await withRetry(true, () => post("/api/cover-letter", { ...pair(), company: $("company").value.trim() }));
    $("letter").value = data.letter; $("letterBox").hidden = false;
    $("letterWarnings").replaceChildren(...[...data.warnings, ...(data.mode === "ai" ? [] : ["The AI is busy or switched off, so this is a simple template. Try again in a minute for a better draft."])].map((w) => el("li", w)));
  });
});
$("copyLetter").addEventListener("click", () => {
  const left = ($("letter").value.match(/\[[^\]]*\]/g) || []).length;
  copy($("letter").value, left ? `Copied. ${left} [bracket] still to fill in.` : "Copied.");
});
$("interviewGo").addEventListener("click", () => busy($("interviewGo"), "Preparing…", async () => {
  $("error").hidden = true;
  const data = await withRetry(true, () => post("/api/interview", pair()));
  $("questions").replaceChildren(...data.questions.map((q) => { const li = el("li"); li.append(el("strong", q.question), el("p", `Why they ask: ${q.why}`, "small"), el("p", `Tip: ${q.tip}`)); return li; }));
}));

/* Job search */
$("jobForm").addEventListener("submit", (e) => {
  e.preventDefault(); $("error").hidden = true;
  busy($("jobGo"), "Searching…", async () => {
    const query = $("query").value.trim();
    const data = await withRetry(false, () => api(`/api/jobs?${new URLSearchParams({ query, cv_id: state.cvId, limit: 15 })}`));
    $("jobNote").textContent = data.source === "sample" ? "Live jobs are unavailable right now. These are sample jobs, not real ones."
      : !data.jobs.length ? "No live jobs found. Try a broader word." : data.keyword_match ? `${data.count} live jobs, best match first. Most are in Europe or remote.`
      : `No live job mentions “${query}”. These fit the skills in your CV instead.`;
    $("jobList").replaceChildren(...data.jobs.map((job) => {
      const li = el("li"), info = el("div"), act = el("div", null, "do"), title = el("h3"), skills = el("p", null, "chips");
      title.append(job.url ? link(job.title, job.url) : job.title);
      skills.append(...job.matched_skills.slice(0, 6).map((s) => el("mark", s)), ...job.missing_required.slice(0, 4).map((s) => el("span", s, "miss")));
      info.append(title, el("p", `${job.company}. ${job.location}. From ${job.source}.`, "small"), skills);
      const open = el("button", "Check this job"), keep = el("button", "Save", "quiet");
      open.type = keep.type = "button";
      open.addEventListener("click", () => busy(open, "Loading…", async () => {
        const full = await api(`/api/jobs/${encodeURIComponent(job.job_id)}`);
        $("title").value = full.title; $("job").value = full.description; $("company").value = full.source === "sample" ? "" : full.company; state.url = full.url;
        await check();
      }));
      keep.addEventListener("click", () => saveJob({ title: job.title, company: job.company, url: job.url, score: job.score }));
      act.append(open, keep); li.append(el("div", job.score, "n"), info, act);
      return li;
    }));
  });
});

/* My applications: kept in this browser only */
const KEY = "jobfit-applications", STATUSES = ["Saved", "Applied", "Interview", "Offer", "Rejected"];
function loadSaved() { try { const list = JSON.parse(localStorage.getItem(KEY)); return Array.isArray(list) ? list : []; } catch { return []; } }
function storeSaved(list) { try { localStorage.setItem(KEY, JSON.stringify(list)); return true; } catch { toast("This browser does not allow saving."); return false; } }
function saveJob(job) {
  const list = loadSaved(), same = list.find((j) => j.title === job.title && j.company === job.company);
  if (same) same.score = job.score; else list.unshift({ ...job, status: "Saved", date: new Date().toISOString().slice(0, 10) });
  if (storeSaved(list)) toast(same ? "Already saved. The score was updated." : "Saved to My applications.");
  renderSaved();
}
function renderSaved() {
  const list = loadSaved();
  $("savedEmpty").hidden = list.length > 0; $("savedTable").hidden = !list.length;
  $("saved").replaceChildren(...list.map((job, i) => {
    const row = el("tr"), name = el("td"), status = el("td"), gone = el("td"), select = el("select"), remove = el("button", "Remove", "quiet");
    name.append(/^https?:/.test(job.url || "") ? link(job.title, job.url) : job.title, el("div", job.company || "", "small"));
    select.setAttribute("aria-label", `Status of ${job.title}`);
    select.append(...STATUSES.map((s) => { const o = el("option", s); o.selected = s === job.status; return o; }));
    select.addEventListener("change", () => { const all = loadSaved(); all[i].status = select.value; storeSaved(all); });
    remove.type = "button"; remove.setAttribute("aria-label", `Remove ${job.title}`);
    remove.addEventListener("click", () => { const all = loadSaved(); all.splice(i, 1); storeSaved(all); renderSaved(); });
    status.append(select); gone.append(remove);
    row.append(name, el("td", `${job.score}/100`), el("td", job.date), status, gone);
    return row;
  }));
}
$("save").addEventListener("click", () => saveJob({ title: $("forJob").textContent, company: $("company").value.trim(), url: state.url, score: state.last.score }));
renderSaved();

/* Assistant */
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
