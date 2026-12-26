// Small Markdown renderer for the README (headings, paragraphs, lists, tables, code, links, bold/italics).
// Fenced blocks marked ```prompt become example prompts with a "Use this prompt" button.
function mdEscape(s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }
function mdInline(s) {
  s = mdEscape(s);
  s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
  s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
  s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (m, t, u) => /^https?:/.test(u) ? `<a href="${u}" target="_blank" rel="noopener">${t}</a>` : `<a href="#${u.replace(/^#/, "")}">${t}</a>`);
  return s;
}
function renderMarkdown(src) {
  const lines = src.replace(/\r/g, "").split("\n");
  let html = "", i = 0, prompts = [], meshes = [], heading = "";
  while (i < lines.length) {
    let l = lines[i];
    const fence = l.match(/^```(\w*)/);
    if (fence) {
      const buf = []; i++;
      while (i < lines.length && !lines[i].startsWith("```")) buf.push(lines[i++]);
      i++;
      if (fence[1] === "prompt") {
        prompts.push({ text: buf.join("\n"), title: heading });
        html += `<div class="prompt"><pre>${mdEscape(buf.join("\n"))}</pre><button data-prompt="${prompts.length - 1}">Use this prompt</button></div>`;
      } else if (fence[1] === "mesh") {
        meshes.push({ text: buf.join("\n"), title: heading });
        html += `<div class="meshblock"><div class="mesh-actions"><button data-mesh-use="${meshes.length - 1}">Use in prompt</button><button class="secondary" data-mesh-check="${meshes.length - 1}">Check</button><button class="secondary" data-mesh-copy="${meshes.length - 1}">Copy</button></div><pre><code>${mdEscape(buf.join("\n"))}</code></pre></div>`;
      } else html += `<pre><code>${mdEscape(buf.join("\n"))}</code></pre>`;
      continue;
    }
    const h = l.match(/^(#{1,4})\s+(.*)/);
    if (h) {
      heading = h[2].replace(/[`*]/g, "");
      const id = h[2].toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      html += `<h${h[1].length} id="${id}">${mdInline(h[2])}</h${h[1].length}>`; i++; continue;
    }
    if (/^\|/.test(l)) {
      const rows = [];
      while (i < lines.length && /^\|/.test(lines[i])) rows.push(lines[i++]);
      const cells = r => r.replace(/^\||\|$/g, "").split("|").map(c => c.trim());
      html += "<table><thead><tr>" + cells(rows[0]).map(c => `<th>${mdInline(c)}</th>`).join("") + "</tr></thead><tbody>";
      rows.slice(2).forEach(r => { html += "<tr>" + cells(r).map(c => `<td>${mdInline(c)}</td>`).join("") + "</tr>"; });
      html += "</tbody></table>"; continue;
    }
    if (/^\s*([-*]|\d+\.)\s+/.test(l)) {
      const ordered = /^\s*\d+\./.test(l), tag = ordered ? "ol" : "ul";
      const n0 = ordered ? parseInt(l, 10) : 1;
      html += ordered && n0 > 1 ? `<ol start="${n0}">` : `<${tag}>`;
      while (i < lines.length && /^\s*([-*]|\d+\.)\s+/.test(lines[i])) {
        let item = lines[i++].replace(/^\s*([-*]|\d+\.)\s+/, "");
        while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s*([-*]|\d+\.)\s+/.test(lines[i])) item += " " + lines[i++].trim();
        html += `<li>${mdInline(item)}</li>`;
      }
      html += `</${tag}>`; continue;
    }
    if (/^>\s?/.test(l)) {
      const buf = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) buf.push(lines[i++].replace(/^>\s?/, ""));
      html += `<blockquote>${mdInline(buf.join(" "))}</blockquote>`; continue;
    }
    if (!l.trim()) { i++; continue; }
    const buf = [];
    while (i < lines.length && lines[i].trim() && !/^(#|```|\||>|\s*([-*]|\d+\.)\s)/.test(lines[i])) buf.push(lines[i++]);
    html += `<p>${mdInline(buf.join(" "))}</p>`;
  }
  return { html, prompts, meshes };
}
