const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Same light stemming idea as labcompass/text.py, enough to highlight matched words.
function stem(w) {
  w = w.toLowerCase();
  if (w.length <= 3) return w;
  if (w.endsWith("ies") && w.length > 4) return w.slice(0, -3) + "y";
  if (w.endsWith("sses")) w = w.slice(0, -2);
  else if (w.endsWith("s") && !/(ss|us|is)$/.test(w)) w = w.slice(0, -1);
  for (const suf of ["ing", "ed"]) {
    if (w.endsWith(suf) && w.length - suf.length >= 4) {
      w = w.slice(0, -suf.length);
      if (w.at(-1) === w.at(-2) && !"lsz".includes(w.at(-1))) w = w.slice(0, -1);
      break;
    }
  }
  if (w.endsWith("e") && w.length > 4) w = w.slice(0, -1);
  return w;
}

function highlight(text, terms) {
  const set = new Set(terms || []);
  if (!set.size) return esc(text);
  return String(text).split(/([A-Za-z0-9]+)/).map((tok) =>
    /^[A-Za-z0-9]+$/.test(tok) && set.has(stem(tok)) ? `<mark>${esc(tok)}</mark>` : esc(tok)).join("");
}

function evidenceBlock(ev, heading) {
  if (!ev) return "";
  const year = ev.year ? ` (${ev.year})` : "";
  const src = ev.url ? ` <a href="${esc(ev.url)}" target="_blank" rel="noopener">source</a>` : "";
  return `<div class="why"><div class="label">${esc(heading || ev.label)}</div>
    <p>${highlight(ev.text, ev.matched_terms)}${year}${src}</p></div>`;
}

function card(r) {
  const best = r.evidence.best;
  const paper = r.evidence.paper && (!best || best.text !== r.evidence.paper.text) ? r.evidence.paper : null;
  const links = [`<a href="${esc(r.profile_url)}" target="_blank" rel="noopener">Illinois profile</a>`];
  if (r.lab && r.lab.url) links.push(`<a href="${esc(r.lab.url)}" target="_blank" rel="noopener">${esc(r.lab.name)}</a>`);
  for (const l of r.links || []) {
    if (r.lab && l.url === r.lab.url) continue;
    links.push(`<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.text)}</a>`);
  }
  let contact = "";
  const c = r.contact || {};
  if (c.instructions) {
    contact = `<div class="contact">Contact note: <q>${esc(c.instructions.text)}</q>
      <a href="${esc(c.instructions.url)}" target="_blank" rel="noopener">read it</a></div>`;
  } else if (c.email) {
    contact = `<div class="contact">No published instructions for prospective students found. Email listed on profile: ${esc(c.email)}</div>`;
  }
  return `<article class="card">
    <h3><span class="rank">${r.rank}</span><a href="${esc(r.profile_url)}" target="_blank" rel="noopener">${esc(r.name)}</a></h3>
    <div class="meta">${esc(r.title || "")} · ${esc(r.area || "")}</div>
    ${evidenceBlock(best, "Why this match · " + (best ? best.label : ""))}
    ${evidenceBlock(paper, "Relevant publication")}
    <div class="links">${links.join("")}</div>
    ${contact}
  </article>`;
}

async function run(method, q) {
  const res = await fetch(`/api/search?q=${encodeURIComponent(q)}&method=${method}&k=5`);
  const body = await res.json();
  if (!res.ok) throw new Error(body.error || res.statusText);
  return body.results;
}

const NAMES = { hybrid: "Hybrid (BM25 + semantic)", bm25: "BM25", semantic: "Semantic" };

async function search(e) {
  if (e) e.preventDefault();
  const q = $("#q").value.trim();
  if (!q) return;
  const compare = $("#compare").checked;
  const method = document.querySelector('input[name="method"]:checked').value;
  $("#status").textContent = "Searching…";
  try {
    const methods = compare ? ["bm25", "hybrid"] : [method];
    const lists = await Promise.all(methods.map((m) => run(m, q)));
    $("#results").className = compare ? "results two" : "results";
    $("#results").innerHTML = lists.map((rs, i) => `<section class="column">
      ${compare ? `<h2>${NAMES[methods[i]]}</h2>` : ""}
      ${rs.length ? rs.map(card).join("") : "<p>No faculty matched these words. Try the hybrid method or different wording.</p>"}
    </section>`).join("");
    $("#status").textContent = "";
  } catch (err) {
    $("#status").textContent = "Search failed: " + err.message;
  }
}

$("#search-form").addEventListener("submit", search);
$("#q").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) search(e); });
document.querySelectorAll(".chip").forEach((b) => b.addEventListener("click", () => { $("#q").value = b.textContent; search(); }));

fetch("/api/info").then((r) => r.json()).then((info) => {
  $("#info").textContent = `${info.n_faculty} faculty across ${info.areas.length} research areas: ${info.areas.join(" · ")}.`;
  if (!info.methods.includes("hybrid")) {
    document.querySelectorAll('input[name="method"]').forEach((el) => { if (el.value !== "bm25") el.disabled = true; });
    document.querySelector('input[value="bm25"]').checked = true;
    $("#compare").disabled = true;
  }
});
