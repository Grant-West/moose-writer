// MOOSE Writer front end. Talks to app/main.py through pywebview's js_api, or over HTTP in --browser mode.
let api = null;
const $ = s => document.querySelector(s);
const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

function httpApi() {
  const call = name => (...args) => fetch("/api/" + name, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(args) }).then(r => r.json());
  return new Proxy({}, { get: (_, name) => (name === "then" || typeof name !== "string") ? undefined : call(name) });
}
function ready() {
  return new Promise(resolve => {
    if (window.pywebview && window.pywebview.api) return resolve(window.pywebview.api);
    window.addEventListener("pywebviewready", () => resolve(window.pywebview.api));
    setTimeout(() => resolve(window.pywebview && window.pywebview.api ? window.pywebview.api : httpApi()), 1500);
  });
}

// ---------------------------------------------------------------- formatting
function fmt(v) {
  if (v == null || isNaN(v)) return "–";
  const a = Math.abs(v);
  if (a !== 0 && (a >= 1e6 || a < 1e-3)) return v.toExponential(3).replace(/\.?0+e/, "e");
  return String(+v.toPrecision(4));
}
const STATUS = {
  ok: ["Ran", "status-ok"], runs_with_warnings: ["Ran, with warnings", "status-warn"], check_only: ["Passes check, did not run", "status-warn"],
  failed: ["No working file", "status-bad"], edit_failed: ["Edited file did not run", "status-bad"], stopped: ["Stopped", "status-bad"], interrupted: ["Interrupted", "status-bad"], running: ["Running", "status-warn"],
};
function banner(s) {
  const b = el("div", "banner");
  const st = STATUS[s.status] || [s.status, ""];
  b.append(el("span", "chip " + st[1], esc(st[0])));
  if (s.exodus) b.append(el("span", "chip file", `<b>${esc(s.exodus)}</b>`));
  else if (s.input_file) b.append(el("span", "chip file", `<b>${esc(s.input_file)}</b>`));
  (s.headline || []).forEach(h => b.append(el("span", "chip", `${esc(h.label)}: <b>${fmt(h.value)}</b>${h.unit ? " " + esc(h.unit) : ""}`)));
  Object.entries(s.values || {}).slice(0, 8).forEach(([k, v]) => b.append(el("span", "chip", `${esc(k)} = <b>${fmt(v)}</b>`)));
  if (s.wall_s != null) b.append(el("span", "chip", `${s.wall_s} s`));
  return b;
}
function tryIcon(status) {
  if (/^runs$/.test(status)) return ["✓", "ok"];
  if (/^runs/.test(status)) return ["~", "warn"];
  if (/passes check/.test(status)) return ["!", "warn"];
  return ["✗", "bad"];
}

// Keep a scroll box pinned to the bottom only while the reader is already at the bottom,
// so scrolling up to read earlier output during a run is not undone by the next update.
function nearBottom(box, slack = 80) { return box.scrollHeight - box.scrollTop - box.clientHeight < slack; }
function stick(box, change) { const pin = nearBottom(box); change(); if (pin) box.scrollTop = box.scrollHeight; }

// ---------------------------------------------------------------- tabs
function showTab(name) {
  document.querySelectorAll(".tab").forEach(t => t.classList.toggle("active", t.dataset.tab === name));
  document.querySelectorAll(".pane").forEach(p => p.classList.toggle("active", p.id === "tab-" + name));
  if (name === "projects") loadProjects();
}
document.querySelectorAll(".tab").forEach(t => t.onclick = () => showTab(t.dataset.tab));

// ---------------------------------------------------------------- chat
const thread = $("#thread");
function addMsg(who, node) {
  $("#welcome")?.remove();
  const m = el("div", "msg " + who);
  m.append(el("div", "who", who === "user" ? "You" : "MOOSE Writer"));
  const b = el("div", "bubble"); b.append(node); m.append(b);
  thread.append(m); thread.scrollTop = thread.scrollHeight;
  return b;
}
function setBusy(busy) {
  $("#runBtn").disabled = busy; $("#stopBtn").hidden = !busy; $("#newBtn").disabled = busy;
}

async function submit() {
  api = api || await apiReady;
  const request = $("#prompt").value.trim();
  if (!request) return;
  const title = $("#title").value.trim();
  addMsg("user", document.createTextNode(request));
  $("#prompt").value = ""; $("#title").value = "";
  const qs = await api.questions(request);
  if (qs.length) return askQuestions(request, title, qs);
  start(request, title);
}

function askQuestions(request, title, qs) {
  const box = el("div");
  box.append(el("div", "", "A few details look missing. Answer the ones you know, or leave them blank and let the model choose."));
  const form = el("form", "qform");
  qs.forEach((q, i) => { const l = el("label", "", esc(q.question)); const inp = el("input"); inp.name = "q" + i; l.append(inp); form.append(l); });
  const row = el("div", "row");
  const go = el("button", "", "Run with these answers"); go.type = "submit";
  const skip = el("button", "secondary", "Run as written"); skip.type = "button";
  row.append(go, skip); form.append(row); box.append(form);
  const bubble = addMsg("bot", box);
  const done = text => { form.querySelectorAll("input,button").forEach(x => x.disabled = true); start(text, title); };
  form.onsubmit = e => {
    e.preventDefault();
    const extra = qs.map((q, i) => { const a = form["q" + i].value.trim().replace(/\.$/, ""); return a ? `${q.label}: ${a}.` : ""; }).filter(Boolean);
    const text = extra.length ? request + " " + extra.join(" ") : request;
    if (extra.length) bubble.append(el("div", "muted", "<br>Request used: " + esc(text)));
    done(text);
  };
  skip.onclick = () => done(request);
  form.querySelector("input")?.focus();
}

async function start(request, title) {
  const res = await api.start(request, title);
  if (res.error) { addMsg("bot", el("div", "bad", esc(res.error))); return; }
  setBusy(true);
  const box = el("div");
  const stage = el("div", "stage", `<span class="spinner"></span><span class="txt">Starting</span><span class="muted el"></span>`);
  const steps = el("div", "steps", ["write", "check", "run"].map(k => `<span data-step="${k}">${{ write: "Write the file", check: "Check with MOOSE", run: "Run the simulation" }[k]}</span>`).join('<span class="arrow">→</span>'));
  const tries = el("ul", "tries");
  const det = el("details"); det.append(el("summary", "", "Live log")); const pre = el("pre"); det.append(pre);
  box.append(stage, steps, tries, det);
  addMsg("bot", box);
  let next = 0, shown = 0;
  const tick = async () => {
    const p = await api.poll(next);
    next = p.next ?? next;
    const pinned = nearBottom(thread);
    if (p.lines && p.lines.length) {
      stick(pre, () => pre.textContent += p.lines.join("\n") + "\n");
    }
    (p.tries || []).slice(shown).forEach(t => {
      const [ic, cls] = tryIcon(t.status);
      const li = el("li", "", `<span class="${cls}">${ic}</span><span class="t">Try ${t.try}</span><span>${esc(t.status)}</span>`);
      const v = el("button", "link view", t.seconds != null ? `${t.seconds} s · View` : "View"); v.onclick = () => openTry(t, p.dir, true); li.append(v);
      tries.append(li);
      if (!t.good && autoOpenOk()) openTry(t, p.dir, true);  // show the failed file on the right
    });
    shown = Math.max(shown, (p.tries || []).length);
    stage.querySelector(".txt").textContent = p.stage || "";
    const lim = p.step === "run" ? ` of ${p.run_timeout} s limit` : "";
    stage.querySelector(".el").textContent = p.state === "running" && p.step_elapsed != null
      ? ` · ${p.step_elapsed} s${lim} · ${p.elapsed} s total` : (p.elapsed != null ? ` · ${p.elapsed} s` : "");
    steps.querySelectorAll("[data-step]").forEach(x => x.classList.toggle("now", p.state === "running" && x.dataset.step === p.step));
    steps.hidden = p.state !== "running" || !["write", "check", "run"].includes(p.step);
    if (ed.kind === "try" && ed.dir === p.dir) edTryButtons(p.state === "running");
    if (p.state === "done") {
      stage.querySelector(".spinner").remove();
      setBusy(false);
      if (p.summary.stopped_for_fix) box.append(el("div", "muted", "<br>You stopped the model to run your own fix. Its progress is in the editor on the right."));
      box.append(result(p.summary));
      if (pinned) thread.scrollTop = thread.scrollHeight;
      refreshRecent();
      return;
    }
    if (pinned) thread.scrollTop = thread.scrollHeight;
    setTimeout(tick, 1000);
  };
  tick();
}

function result(s, where = "chat") {
  const r = el("div");
  r.append(banner(s));
  r.append(el("div", "muted path", `<br>Saved in <code>${esc(s.dir)}</code>`));
  const row = el("div", "row");
  const btn = (label, fn, cls = "secondary") => { const b = el("button", cls, label); b.onclick = fn; row.append(b); return b; };
  btn("Show in Finder", () => api.reveal(s.dir + "/" + (s.exodus || s.input_file || "project.json")));
  if (s.input_file) btn("Open .i", () => { if (where !== "chat") showProjectInChat(s); openEditor(s); });
  if (s.exodus) btn("Open .e", () => api.open(s.dir + "/" + s.exodus));
  if (s.input_file) {
    const view = el("details"); view.append(el("summary", "", "Input file"));
    const code = el("pre"); view.append(code);
    view.ontoggle = async () => { if (view.open && !code.textContent) code.textContent = await api.read_text(s.dir + "/" + s.input_file); };
    r.append(row, view);
  } else r.append(row);
  if (s.tries && s.tries.length) {
    const tv = el("details"); tv.append(el("summary", "", `Tries (${s.tries.length})`));
    const ul = el("ul", "tries"); tv.append(ul);
    tv.ontoggle = async () => {
      if (!tv.open || ul.children.length) return;
      (await api.tries(s.dir)).forEach(t => {
        const [ic, cls] = tryIcon(t.status);
        const li = el("li", "", `<span class="${cls}">${ic}</span><span class="t">Try ${t.try}</span><span>${esc(t.status)}</span>`);
        const v = el("button", "link view", "View"); v.onclick = () => { if (where !== "chat") showProjectInChat(s); openTry(t, s.dir, false); };
        li.append(v); ul.append(li);
      });
    };
    r.append(tv);
  }
  btn("Edit and run again", () => { $("#prompt").value = s.request; $("#prompt").focus(); showTab("chat"); });
  if (navigator.platform && !/Mac/.test(navigator.platform)) row.firstChild.textContent = "Show folder";
  return r;
}

// ---------------------------------------------------------------- input-file editor (right panel)
const ed = { path: null, dir: null, kind: "file", tryInfo: null, saved: "", next: 0, polling: false };
const edText = $("#edText"), edGutter = $("#edGutter"), edLog = $("#edLog");
function edMsg(text, cls = "muted") { const m = $("#edMsg"); m.className = cls; m.textContent = text; if (text) setTimeout(() => { if (m.textContent === text) m.textContent = ""; }, 3000); }
function edLines() {
  const n = edText.value.split("\n").length;
  if (+edGutter.dataset.n !== n) { edGutter.textContent = Array.from({ length: n }, (_, i) => i + 1).join("\n") + "\n"; edGutter.dataset.n = n; }
  edGutter.scrollTop = edText.scrollTop;
}
function edIsDirty() { return ed.path != null && edText.value !== ed.saved; }
function edMarkDirty() { $("#edDirty").textContent = edIsDirty() ? "● unsaved" : ""; }
let edPending = null;
function edGuard(action) {  // run action now, or after the user answers the unsaved-changes bar
  if (!edIsDirty()) return action();
  edPending = action; $("#edConfirm").hidden = false;
}
$("#edConfirmSave").onclick = async () => { $("#edConfirm").hidden = true; if (await edSave()) edPending?.(); edPending = null; };
$("#edConfirmDiscard").onclick = () => { $("#edConfirm").hidden = true; edText.value = ed.saved; edMarkDirty(); edPending?.(); edPending = null; };
$("#edConfirmCancel").onclick = () => { $("#edConfirm").hidden = true; edPending = null; };

function openEditor(p) { return openPath(p.dir + "/" + p.input_file, { dir: p.dir, kind: "file" }); }
function openTry(t, dir, live) { return openPath(t.file, { dir, kind: "try", tryInfo: t, live }); }
function autoOpenOk() { return $("#editor").hidden || (ed.kind === "try" && !edIsDirty() && $("#edConfirm").hidden); }
async function openPath(path, opts) {
  api = api || await apiReady;
  if (path === ed.path && !$("#editor").hidden) return edText.focus();
  edGuard(async () => {
    const text = await api.read_text(path);
    Object.assign(ed, { path, saved: text, kind: opts.kind, dir: opts.dir, tryInfo: opts.tryInfo || null });
    edText.value = text; edText.scrollTop = 0; edMarkDirty(); edLines();
    const name = path.split("/").pop();
    $("#edName").textContent = opts.kind === "try" ? `Try ${opts.tryInfo.try} · ${name}` : name;
    $("#edPath").textContent = opts.kind === "try" ? opts.dir + "/tries" : opts.dir;
    showParallel(await api.get_config(), await api.status());
    const ti = $("#edTry");
    if (opts.kind === "try") {
      const t = opts.tryInfo, [ic, cls] = tryIcon(t.status);
      ti.innerHTML = `<div><span class="${cls}">${ic}</span> <b>Try ${t.try}:</b> ${esc(t.status)}</div>` +
        (t.fix && !t.good ? `<details><summary>What was sent back to the model</summary><pre>${esc(t.fix)}</pre></details>` : "") +
        `<div class="muted small">Spot the problem? Fix it here and press the button below to stop the model and run your version.</div>`;
      ti.hidden = false;
      edTryButtons(!!opts.live && (await api.poll(0)).state === "running");
    } else { ti.hidden = true; edTryButtons(null); }
    $("#editor").hidden = false; $(".app").classList.add("with-editor");
    const f = await api.poll_file(0);  // a run of this same file may still be going
    if (f.state !== "idle" && f.path === path) edFollow(true); else { $("#edRunBox").hidden = true; edRunning(false); }
    if (opts.kind === "try") { const m = (opts.tryInfo.status.match(/line (\d+)/) || [])[1]; if (m) edGoto(+m); }
  });
}
function edTryButtons(running) {  // running: true/false for a try file, null for a normal file
  const isTry = running !== null;
  $("#edRun").hidden = isTry; $("#edFix").hidden = !isTry;
  if (isTry) $("#edFix").textContent = running ? "Stop the model and run my fix" : "Run this as the project's file";
}
async function edUseFix() {
  if (!ed.dir) return;
  const text = edText.value;
  if (edIsDirty()) await edSave();
  const res = await api.use_fix(ed.dir, text);
  if (res.error) return edMsg(res.error, "bad");
  Object.assign(ed, { path: res.path, saved: text, kind: "file", tryInfo: null });
  $("#edName").textContent = res.input_file; $("#edPath").textContent = res.dir; $("#edTry").hidden = true; edTryButtons(null);
  edMarkDirty();
  edFollow(false);
}
function closeEditor() {
  edGuard(() => { $("#editor").hidden = true; $(".app").classList.remove("with-editor"); ed.path = null; });
}
async function edSave() {
  if (!ed.path) return false;
  const text = edText.value;
  const res = await api.write_text(ed.path, text);
  if (res.error) { edMsg(res.error, "bad"); return false; }
  ed.saved = text; edMarkDirty();
  edMsg(res.backup ? `Saved. The model's version is kept as ${res.backup}` : "Saved.");
  return true;
}
function edRunning(on) { $("#edRun").disabled = on; $("#edStop").hidden = !on; }
async function edRun() {
  if (!ed.path || !(await edSave())) return;
  const res = await api.run_file(ed.path);
  if (res.error) return edMsg(res.error, "bad");
  edFollow(false);
}
function edFollow(resume) {  // show the run box and poll the edited-file run until it ends
  $("#edRunBox").hidden = false; edRunning(true);
  $("#edResult").innerHTML = ""; edLog.textContent = "";
  $("#edStage").innerHTML = `<span class="spinner"></span><span class="txt">MOOSE is running</span><span class="muted el"></span>`;
  ed.next = 0;
  if (ed.polling) return;
  ed.polling = true;
  const tick = async () => {
    const p = await api.poll_file(ed.next);
    if (p.state === "idle") { ed.polling = false; edRunning(false); return; }
    ed.next = p.next ?? ed.next;
    if (p.lines && p.lines.length) stick(edLog, () => {
      edLog.textContent += p.lines.join("\n") + "\n";
      if (edLog.textContent.length > 400000) edLog.textContent = edLog.textContent.slice(-300000);  // long transients
    });
    const el_ = $("#edStage .el"); if (el_) el_.textContent = p.elapsed != null ? ` · ${p.elapsed} s` : "";
    if (p.state === "done") {
      ed.polling = false; edRunning(false);
      const s = p.summary, good = s.status === "ok";
      $("#edStage").innerHTML = good ? `<span class="ok">✓</span> Ran in ${s.wall_s} s` : s.status === "stopped" ? "Stopped" : `<span class="bad">✗</span> MOOSE stopped with this error:`;
      const box = $("#edResult"); box.innerHTML = "";
      if (good) {
        box.append(banner(s));
        const row = el("div", "row");
        if (s.exodus) { const o = el("button", "secondary", "Open .e"); o.onclick = () => api.open(s.dir + "/" + s.exodus); row.append(o); }
        const f = el("button", "secondary", "Show in Finder"); f.onclick = () => api.reveal(s.dir + "/" + (s.exodus || s.input_file)); row.append(f);
        box.append(row);
      }
      if (!good && s.error) {
        box.append(el("pre", "ed-error", esc(s.error)));
        const row = el("div", "row");
        [...new Set([...s.error.matchAll(/line (\d+):/g)].map(m => +m[1]))].slice(0, 4).forEach(n => {
          const b = el("button", "secondary", `Go to line ${n}`); b.onclick = () => edGoto(n); row.append(b);
        });
        if (row.children.length) box.append(row);
      }
      if (!good) edLog.scrollTop = edLog.scrollHeight;
      refreshRecent();
      if ($("#tab-projects").classList.contains("active")) loadProjects();
      return;
    }
    setTimeout(tick, 700);
  };
  tick();
}
function edGoto(n) {
  const lines = edText.value.split("\n"); n = Math.min(Math.max(n, 1), lines.length);
  const start = lines.slice(0, n - 1).join("\n").length + (n > 1 ? 1 : 0);
  edText.focus(); edText.setSelectionRange(start, start + lines[n - 1].length);
  const lh = parseFloat(getComputedStyle(edText).lineHeight) || 19;
  edText.scrollTop = Math.max(0, (n - 4) * lh); edLines();
}
edText.addEventListener("input", () => { edLines(); edMarkDirty(); });
edText.addEventListener("scroll", () => { edGutter.scrollTop = edText.scrollTop; });
edText.addEventListener("keydown", e => {
  const mod = e.metaKey || e.ctrlKey;
  if (mod && e.key.toLowerCase() === "s") { e.preventDefault(); edSave(); }
  else if (mod && e.key === "Enter") { e.preventDefault(); ed.kind === "try" ? edUseFix() : edRun(); }
  else if (e.key === "Tab" && !mod && !e.altKey) { e.preventDefault(); document.execCommand("insertText", false, "  "); }
});
$("#edSave").onclick = edSave;
$("#edRun").onclick = edRun;
$("#edFix").onclick = edUseFix;
$("#edStop").onclick = () => api.stop_file();
$("#edRevert").onclick = () => { edText.value = ed.saved; edLines(); edMarkDirty(); edMsg("Back to the saved file."); };
$("#edExternal").onclick = () => edGuard(() => api.open(ed.path));
$("#edClose").onclick = closeEditor;
$("#edExeChange").onclick = () => { showTab("settings"); document.querySelector('#settings [name="moose_exe"]').focus(); };
// ---------------------------------------------------------------- adjustable layout
// Sidebar width, editor width and message-box height are set by dragging; sizes are remembered on this computer.
const layout = (() => { try { return JSON.parse(localStorage.getItem("mw-layout") || "{}"); } catch (e) { return {}; } })();
function saveLayout() { try { localStorage.setItem("mw-layout", JSON.stringify(layout)); } catch (e) { /* storage off: sizes reset next time */ } }
function applyLayout() {
  const root = document.documentElement.style;
  if (layout.sidew) root.setProperty("--sidew", layout.sidew + "px");
  if (layout.edw) root.setProperty("--edw", layout.edw + "px");
  if (layout.composerh) root.setProperty("--composerh", layout.composerh + "px");
  $(".app").classList.toggle("side-hidden", !!layout.sideHidden);
  $("#sideShow").hidden = !layout.sideHidden;
}
function dragger(handle, onMove) {
  handle.addEventListener("mousedown", e => {
    e.preventDefault(); handle.classList.add("drag"); document.body.classList.add("dragging");
    const move = ev => onMove(ev);
    const up = () => { handle.classList.remove("drag"); document.body.classList.remove("dragging"); saveLayout();
      removeEventListener("mousemove", move); removeEventListener("mouseup", up); };
    addEventListener("mousemove", move); addEventListener("mouseup", up);
  });
}
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), Math.max(lo, hi));
dragger($("#resizer"), ev => {  // editor: drag its left edge
  layout.edw = Math.round(clamp(window.innerWidth - ev.clientX, 320, window.innerWidth - (layout.sideHidden ? 0 : (layout.sidew || 250)) - 320));
  applyLayout();
});
dragger($("#sideSplit"), ev => {  // sidebar: drag its right edge
  layout.sidew = Math.round(clamp(ev.clientX, 170, 420));
  applyLayout();
});
dragger($("#composerSplit"), ev => {  // message box: drag the line above it
  const pane = $("#tab-chat").getBoundingClientRect();
  const rowH = $(".composer-row").offsetHeight + 40;  // name field + Run button + padding
  layout.composerh = Math.round(clamp(pane.bottom - ev.clientY - rowH, 44, pane.height * 0.75));
  applyLayout();
});
const setSide = hidden => { layout.sideHidden = hidden; saveLayout(); applyLayout(); };
$("#sideSplit").ondblclick = () => setSide(true);
$("#sideHide").onclick = () => setSide(true);
$("#sideShow").onclick = () => setSide(false);
applyLayout();

// ---------------------------------------------------------------- projects
let allProjects = [];
async function loadProjects() {
  allProjects = await api.projects();
  const st = await api.status();
  $("#projRoot").innerHTML = `Folder: <code>${esc(st.projects_dir)}</code>`;
  drawProjects();
}
function drawProjects() {
  const q = $("#filter").value.toLowerCase();
  const box = $("#projects"); box.innerHTML = "";
  const list = allProjects.filter(p => !q || (p.request + " " + p.title).toLowerCase().includes(q));
  if (!list.length) box.append(el("p", "muted", allProjects.length ? "No project matches." : "No projects yet. Run a request in Chat."));
  list.forEach(p => {
    const c = el("div", "card");
    c.append(el("h3", "", esc(p.title)));
    c.append(el("div", "meta", `${esc((p.created || "").replace("T", " "))} · ${esc(p.model || "")}${p.tries ? ` · ${p.tries.length} tries` : ""}`));
    c.append(banner(p));
    c.append(el("div", "path", esc(p.dir)));
    const r = result(p, "projects"); r.firstChild.remove(); r.querySelector(".path")?.remove();
    const row = r.querySelector(".row");
    const del = el("button", "secondary danger", "Delete"); row.append(del);
    del.onclick = () => {
      const ask = el("div", "ed-confirm", `<span>Move this project's folder to the Trash?</span>`);
      const yes = el("button", "", "Move to Trash"), no = el("button", "secondary", "Cancel");
      ask.append(yes, no); c.append(ask); del.disabled = true;
      no.onclick = () => { ask.remove(); del.disabled = false; };
      yes.onclick = async () => {
        const res = await api.delete_project(p.dir);
        if (res.error) { ask.innerHTML = `<span class="bad">${esc(res.error)}</span>`; del.disabled = false; return; }
        if (ed.path && ed.path.startsWith(p.dir + "/")) { ed.saved = edText.value; closeEditor(); }
        allProjects = allProjects.filter(x => x.dir !== p.dir); drawProjects(); refreshRecent();
      };
    };
    c.append(r);
    box.append(c);
  });
}
$("#filter").oninput = drawProjects;

async function refreshRecent() {
  const list = (await api.projects()).filter(p => !p.hidden_recent).slice(0, 25);
  const box = $("#recent"); box.innerHTML = "";
  $("#recentClear").hidden = !list.length;
  list.forEach(p => {
    const item = el("div", "recent-item");
    const b = el("button", "", esc(p.title)); b.title = p.request;
    b.onclick = () => showProjectInChat(p);
    const x = el("button", "x", "×"); x.title = "Remove from Recent (the project stays in Projects)";
    x.onclick = async () => { await api.hide_recent(p.id); refreshRecent(); };
    item.append(b, x); box.append(item);
  });
}

function showProjectInChat(p) {
  showTab("chat");
  addMsg("user", document.createTextNode(p.request || p.title));
  const box = el("div");
  box.append(el("div", "muted", `From ${esc((p.created || "").replace("T", " "))}${p.edited ? ` · file edited ${esc(p.edited.replace("T", " "))}` : ""}`));
  box.append(result(p));
  addMsg("bot", box);
}

async function refreshStatus() {
  const s = await api.status();
  const line = (ok, text) => `<div><span class="dot ${ok ? "ok" : "bad"}"></span>${esc(text)}</div>`;
  const cfg = await api.get_config();
  $("#status").innerHTML = line(s.ollama, s.ollama ? "Ollama running" : "Ollama not running") +
    line(s.model_ok, s.model_ok ? cfg.model : cfg.model + " not installed") +
    line(s.exe_ok, s.exe_ok ? "MOOSE found" : "MOOSE not found (Settings)");
  $("#modelList").innerHTML = s.models.map(m => `<option value="${esc(m)}">`).join("");
}

// ---------------------------------------------------------------- how to + starters
async function loadHowto() {
  const md = await api.readme();
  const { html, prompts } = renderMarkdown(md);
  $("#howto").innerHTML = html;
  $("#howto").querySelectorAll("button[data-prompt]").forEach(b => b.onclick = () => {
    $("#prompt").value = prompts[+b.dataset.prompt].text; showTab("chat"); $("#prompt").focus();
  });
  $("#howto").querySelectorAll('a[href^="#"]').forEach(a => a.onclick = e => {
    e.preventDefault(); document.getElementById(a.getAttribute("href").slice(1))?.scrollIntoView({ behavior: "smooth" });
  });
  const st = $("#starters");
  if (st) prompts.slice(0, 4).forEach(p => {
    const b = el("button", "starter", `<b>${esc(p.title)}</b><span>${esc(p.text)}</span>`);
    b.onclick = () => { $("#prompt").value = p.text; $("#prompt").focus(); };
    st.append(b);
  });
}

// ---------------------------------------------------------------- meshing
function meshResult(res) {
  const box = el("div", "mesh-result");
  if (!res.ok) { box.append(el("div", "bad", "<b>MOOSE could not build this mesh.</b>")); box.append(el("pre", "", esc(res.error))); return box; }
  const s = res.summary, lo = s.bbox ? s.bbox[0] : null, hi = s.bbox ? s.bbox[1] : null;
  const axes = "xyz".slice(0, Math.max(1, s.dim || 3));
  const size = { 1: "Length", 2: "Area", 3: "Volume" }[s.dim] || "Size";
  const types = [...new Set(s.blocks.map(b => b.type))].join(", ");
  box.append(el("div", "ok", `<b>Builds.</b> ${s.dim}D, ${s.elems} ${esc(types)} elements, ${s.nodes} nodes. ${size} ${fmt(s.volume)}.` +
    (lo ? ` Box: ${[...axes].map((a, i) => `${a} ${fmt(Math.abs(lo[i]) < 1e-9 ? 0 : lo[i])} to ${fmt(hi[i])}`).join(", ")}.` : "")));
  const t = (head, rows) => rows.length ? `<table><thead><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>` : "";
  const nm = b => b.name ? `<code>${esc(b.name)}</code>` : `<span class="muted">id ${b.id} (unnamed)</span>`;
  box.append(el("div", "", t(["Block", "Elements", "Type", size], s.blocks.map(b => [nm(b), b.elems, esc(b.type), fmt(b.volume)]))));
  box.append(el("div", "", t(["Boundary (sideset)", "Sides", s.dim === 3 ? "Area" : "Length"], s.sidesets.map(b => [nm(b), b.sides, fmt(b.area)]))));
  const sideNames = s.sidesets.map(b => b.name);
  const extra = s.nodesets.filter(b => !sideNames.includes(b.name));
  if (extra.length) box.append(el("div", "", t(["Node set", "Nodes"], extra.map(b => [nm(b), b.nodes]))));
  if (res.exodus) {
    const row = el("div", "row");
    const o = el("button", "secondary", "Open mesh (.e)"); o.onclick = () => api.open(res.exodus);
    const f = el("button", "secondary", "Show in Finder"); f.onclick = () => api.reveal(res.exodus);
    row.append(o, f); box.append(row);
  }
  return box;
}
async function checkMesh(text) {
  api = api || await apiReady;
  $("#meshText").value = text;
  $("#meshBusy").textContent = "Building the mesh…"; $("#meshResult").innerHTML = "";
  $("#tab-meshing").scrollTo({ top: 0, behavior: "smooth" });
  const res = await api.check_mesh(text);
  $("#meshBusy").textContent = "";
  $("#meshResult").append(meshResult(res));
}
async function useMesh(text) {
  api = api || await apiReady;
  $("#meshBusy").textContent = "Checking the mesh and reading its boundary names…";
  const res = await api.mesh_prompt(text);
  $("#meshBusy").textContent = "";
  if (!res.ok) { $("#meshText").value = text; $("#meshResult").innerHTML = ""; $("#meshResult").append(meshResult(res)); return; }
  $("#prompt").value = res.text; showTab("chat");
  const p = $("#prompt"); p.focus();
  const k = res.text.indexOf("(Describe the physics"); if (k >= 0) p.setSelectionRange(k, res.text.length);
}
async function loadMeshing() {
  const { html, meshes } = renderMarkdown(await api.meshing_doc());
  const doc = $("#meshing"); doc.innerHTML = html;
  doc.querySelectorAll("button[data-mesh-use]").forEach(b => b.onclick = () => useMesh(meshes[+b.dataset.meshUse].text));
  doc.querySelectorAll("button[data-mesh-check]").forEach(b => b.onclick = () => checkMesh(meshes[+b.dataset.meshCheck].text));
  doc.querySelectorAll("button[data-mesh-copy]").forEach(b => b.onclick = async () => {
    try { await navigator.clipboard.writeText(meshes[+b.dataset.meshCopy].text); b.textContent = "Copied"; }
    catch (e) { $("#meshText").value = meshes[+b.dataset.meshCopy].text; $("#meshText").select(); document.execCommand("copy"); b.textContent = "Copied"; }
    setTimeout(() => b.textContent = "Copy", 1500);
  });
  doc.querySelectorAll('a[href^="#"]').forEach(a => a.onclick = e => {
    e.preventDefault(); document.getElementById(a.getAttribute("href").slice(1))?.scrollIntoView({ behavior: "smooth" });
  });
}
$("#meshCheckBtn").onclick = () => checkMesh($("#meshText").value);
$("#meshUseBtn").onclick = () => useMesh($("#meshText").value);

// ---------------------------------------------------------------- settings
async function loadSettings() {
  const cfg = await api.get_config();
  const f = $("#settings");
  ["model", "moose_exe", "moose_env_bin", "projects_dir", "tries", "run_timeout", "ollama_host", "mpi_n"].forEach(k => f[k].value = cfg[k] ?? "");
  f.mpi.checked = !!cfg.mpi; f.mpi_tries.checked = !!cfg.mpi_tries;
  showParallel(cfg, await api.status());
}
$("#settings").onsubmit = async e => {
  e.preventDefault();
  const f = e.target, cfg = {};
  ["model", "moose_exe", "moose_env_bin", "projects_dir", "tries", "run_timeout", "ollama_host", "mpi_n"].forEach(k => cfg[k] = f[k].value.trim());
  cfg.mpi = f.mpi.checked; cfg.mpi_tries = f.mpi_tries.checked;
  const st = await api.set_config(cfg);
  showParallel(await api.get_config(), st);
  $("#saved").textContent = "Saved."; setTimeout(() => $("#saved").textContent = "", 2000);
  refreshStatus();
};

$("#recentClear").onclick = async () => { await api.hide_recent("*"); refreshRecent(); };

// ---------------------------------------------------------------- parallel (mpiexec) toggle, kept in sync everywhere
function showParallel(cfg, st) {
  document.querySelectorAll(".mpiOn").forEach(x => { x.checked = !!cfg.mpi; x.disabled = !st.mpiexec; });
  document.querySelectorAll(".mpiN").forEach(x => { x.value = cfg.mpi_n || 4; });
  const f = $("#settings"); f.mpi.checked = !!cfg.mpi; f.mpi_n.value = cfg.mpi_n || 4; f.mpi_tries.checked = !!cfg.mpi_tries;
  $("#mpiInfo").innerHTML = st.mpiexec ? `Uses <code>${esc(st.mpiexec)}</code>` : `<span class="bad">No mpiexec found in the MOOSE environment's bin folder or on PATH.</span>`;
  $("#edExe").textContent = st.moose_cmd || cfg.moose_exe || "not set";
}
async function setParallel(on, n) {
  api = api || await apiReady;
  const st = await api.set_config({ mpi: on, mpi_n: Math.max(2, parseInt(n) || 4) });
  showParallel(await api.get_config(), st);
}
document.querySelectorAll(".mpiOn").forEach(x => x.onchange = () => setParallel(x.checked, x.parentElement.querySelector(".mpiN").value));
document.querySelectorAll(".mpiN").forEach(x => x.onchange = () => setParallel(x.parentElement.querySelector(".mpiOn").checked, x.value));

// ---------------------------------------------------------------- mesh only (editor)
async function edMeshOnly() {
  if (!ed.path || !(await edSave())) return;
  $("#edRunBox").hidden = false; edLog.textContent = "";
  $("#edStage").innerHTML = `<span class="spinner"></span><span class="txt">Building the mesh only</span>`;
  $("#edResult").innerHTML = ""; $("#edMesh").disabled = true;
  const res = await api.mesh_file(ed.path);
  $("#edMesh").disabled = false;
  $("#edStage").innerHTML = res.ok ? `<span class="ok">✓</span> Mesh built in ${res.seconds} s. Stopped there (no solve).` : `<span class="bad">✗</span> MOOSE could not build the mesh:`;
  const box = meshResult(res);
  if (res.ok && res.command) box.append(el("div", "mesh-cmd", "Ran: " + esc(res.command)));
  if (!res.ok) {
    const row = el("div", "row");
    [...new Set([...res.error.matchAll(/line (\d+):/g)].map(m => +m[1]))].slice(0, 4).forEach(n => {
      const b = el("button", "secondary", `Go to line ${n}`); b.onclick = () => edGoto(n); row.append(b);
    });
    if (row.children.length) box.append(row);
  }
  $("#edResult").append(box);
}
$("#edMesh").onclick = edMeshOnly;

// ---------------------------------------------------------------- start up
$("#runBtn").onclick = submit;
$("#stopBtn").onclick = () => api.stop();
$("#newBtn").onclick = () => { thread.innerHTML = ""; showTab("chat"); $("#prompt").focus(); };
$("#prompt").addEventListener("keydown", e => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit(); });

const apiReady = ready();
apiReady.then(async a => {
  api = a;
  await Promise.all([refreshStatus(), loadHowto(), loadMeshing(), loadSettings(), refreshRecent()]);
  const s = await api.status();
  showParallel(await api.get_config(), s);
  if (s.busy) setBusy(true);
  setInterval(refreshStatus, 15000);
});
