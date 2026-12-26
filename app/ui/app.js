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
  failed: ["No working file", "status-bad"], stopped: ["Stopped", "status-bad"], interrupted: ["Interrupted", "status-bad"], running: ["Running", "status-warn"],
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
  const tries = el("ul", "tries");
  const det = el("details"); det.append(el("summary", "", "Live log")); const pre = el("pre"); det.append(pre);
  box.append(stage, tries, det);
  addMsg("bot", box);
  let next = 0;
  const tick = async () => {
    const p = await api.poll(next);
    next = p.next ?? next;
    if (p.lines && p.lines.length) {
      pre.textContent += p.lines.join("\n") + "\n";
      p.lines.forEach(line => {
        const m = line.match(/^try (\d+): (.*?) \((\d+) s\)$/);
        if (m) {
          const [ic, cls] = tryIcon(m[2]);
          tries.append(el("li", "", `<span class="${cls}">${ic}</span><span class="t">Try ${m[1]}</span><span>${esc(m[2])}</span><span class="s">${m[3]} s</span>`));
        } else if (/^try \d+: fixed automatically/.test(line)) {
          tries.append(el("li", "", `<span class="muted">·</span><span class="t"></span><span class="muted">${esc(line.replace(/^try \d+: /, ""))}</span><span></span>`));
        }
      });
    }
    stage.querySelector(".txt").textContent = p.stage || "";
    stage.querySelector(".el").textContent = p.elapsed != null ? ` · ${p.elapsed} s` : "";
    thread.scrollTop = thread.scrollHeight;
    if (p.state === "done") {
      stage.querySelector(".spinner").remove();
      setBusy(false);
      box.append(result(p.summary));
      thread.scrollTop = thread.scrollHeight;
      refreshRecent();
      return;
    }
    setTimeout(tick, 1000);
  };
  tick();
}

function result(s) {
  const r = el("div");
  r.append(banner(s));
  r.append(el("div", "muted path", `<br>Saved in <code>${esc(s.dir)}</code>`));
  const row = el("div", "row");
  const btn = (label, fn, cls = "secondary") => { const b = el("button", cls, label); b.onclick = fn; row.append(b); return b; };
  btn("Show in Finder", () => api.reveal(s.dir + "/" + (s.exodus || s.input_file || "project.json")));
  if (s.input_file) btn("Open .i", () => api.open(s.dir + "/" + s.input_file));
  if (s.exodus) btn("Open .e", () => api.open(s.dir + "/" + s.exodus));
  if (s.input_file) {
    const view = el("details"); view.append(el("summary", "", "Input file"));
    const code = el("pre"); view.append(code);
    view.ontoggle = async () => { if (view.open && !code.textContent) code.textContent = await api.read_text(s.dir + "/" + s.input_file); };
    r.append(row, view);
  } else r.append(row);
  btn("Edit and run again", () => { $("#prompt").value = s.request; $("#prompt").focus(); showTab("chat"); });
  if (navigator.platform && !/Mac/.test(navigator.platform)) row.firstChild.textContent = "Show folder";
  return r;
}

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
    const r = result(p); r.firstChild.remove(); r.querySelector(".path")?.remove();
    c.append(r);
    box.append(c);
  });
}
$("#filter").oninput = drawProjects;

async function refreshRecent() {
  const list = (await api.projects()).slice(0, 25);
  const box = $("#recent"); box.innerHTML = "";
  list.forEach(p => {
    const b = el("button", "", esc(p.title)); b.title = p.request;
    b.onclick = () => {
      showTab("chat");
      addMsg("user", document.createTextNode(p.request));
      const box = el("div"); box.append(el("div", "muted", `From ${esc((p.created || "").replace("T", " "))}`)); box.append(result(p));
      addMsg("bot", box);
    };
    box.append(b);
  });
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
  ["model", "moose_exe", "moose_env_bin", "projects_dir", "tries", "run_timeout", "ollama_host"].forEach(k => f[k].value = cfg[k] ?? "");
}
$("#settings").onsubmit = async e => {
  e.preventDefault();
  const f = e.target, cfg = {};
  ["model", "moose_exe", "moose_env_bin", "projects_dir", "tries", "run_timeout", "ollama_host"].forEach(k => cfg[k] = f[k].value.trim());
  await api.set_config(cfg);
  $("#saved").textContent = "Saved."; setTimeout(() => $("#saved").textContent = "", 2000);
  refreshStatus();
};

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
  if (s.busy) setBusy(true);
  setInterval(refreshStatus, 15000);
});
