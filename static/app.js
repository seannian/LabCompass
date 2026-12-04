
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

function evidenceBlock(ev, heading, cls = "") {
  if (!ev) return "";
  const year = ev.year ? ` (${ev.year})` : "";
  const src = ev.url ? `<a class="src" href="${esc(ev.url)}" target="_blank" rel="noopener">source &#9656;</a>` : "";
  const abstractSource = ev.abstract_source && ev.abstract_source !== ev.url
    ? `<a class="src" href="${esc(ev.abstract_source)}" target="_blank" rel="noopener">source &#9656;</a>` : "";
  return `<div class="why ${cls}"><div class="label">:: ${esc(heading)}</div>
    <p>${highlight(ev.text, ev.matched_terms)}${year}${src}</p>
    ${ev.abstract ? `<details><summary>Abstract</summary><p>${highlight(ev.abstract, ev.matched_terms)}${abstractSource}</p></details>` : ""}</div>`;
}

function card(r, saved = false, key = "") {
  const best = r.evidence.best;
  const paper = r.evidence.paper && (!best || best.text !== r.evidence.paper.text) ? r.evidence.paper : null;
  const links = [linkBtn(r.profile_url, "Illinois profile")];
  if (r.lab && r.lab.url) links.push(linkBtn(r.lab.url, r.lab.name));
  for (const l of r.links || []) {
    if (r.lab && l.url === r.lab.url) continue;
    links.push(linkBtn(l.url, l.text));
  }
  let contact = "";
  const c = r.contact || {};
  if (c.instructions) {
    contact = `<div class="contact"><span class="label">:: For prospective students</span><br><q>${esc(c.instructions.text)}</q>
      <a href="${esc(c.instructions.url)}" target="_blank" rel="noopener">read it &#9656;</a></div>`;
  } else if (c.email) {
    contact = `<div class="contact"><span class="label">:: Contact</span><br>No published instructions for prospective students found. Profile email: ${esc(c.email)}</div>`;
  }
  const swatch = AREA_COLORS[r.area] || "var(--soft-2)";
  const topics = r.evidence.interests;
  const evidence = topics ? topics.map(({topic, required, best}) => {
    const heading = required ? `${topic} (required)` : topic;
    return evidenceBlock(best, heading) ||
      `<div class="why"><div class="label">${esc(heading)}</div><p>No supporting passage found.</p></div>`;
  }).join("") : evidenceBlock(best, "Why this match · " + (best ? best.label : ""));
  const shown = new Set((topics || []).map(({best}) => best?.text));
  const papers = (topics ? r.evidence.papers.filter((p) => !shown.has(p.text)) : [paper]).map((p) =>
    evidenceBlock(p, "Relevant publication", "paper")).join("");
  return `<article class="card panel">
    <div class="card-head">
      <span class="rank">${saved ? "" : String(r.rank).padStart(2, "0")}</span>
      <div>
        <h3><a href="${esc(r.profile_url)}" target="_blank" rel="noopener">${esc(r.name)}</a></h3>
        <div class="meta">${esc(r.title || "")} · ${areaLink(r.area || "")}</div>
      </div>
      <span class="swatch" style="background:${swatch}" title="${esc(r.area || "")}"></span>
    </div>
    ${saved ? `<p class="small">Saved from ${esc(r.query)} · ${esc(NAMES[r.method])}</p>` : ""}
    ${evidence}
    ${papers}
    <div class="links">${links.join("")}
      <button type="button" class="btn btn-line btn-sm" data-action="${saved ? "remove" : "save"}"
        data-id="${esc(r.id)}" data-key="${esc(key)}" ${!saved && shortlist.has(r.id) ? "disabled" : ""}>${saved ? "Remove" : shortlist.has(r.id) ? "Saved" : "Save to shortlist"}</button>
    </div>
    ${contact}
  </article>`;
}

const selectedAreas = new Set();
const storageKey = "labcompass-shortlist";
const shortlist = new Map();
let displayed = new Map();
let requestNumber = 0;
let usingResume = false;
let resumeRequest = 0;

async function apiJson(response) {
  const type = response.headers.get("content-type") || "";
  if (!type.includes("application/json")) {
    if (response.status === 404 || response.status === 405) {
      throw new Error("This feature is unavailable on the running server. Restart LabCompass and reload the page.");
    }
    throw new Error(`LabCompass returned an unexpected response (HTTP ${response.status}).`);
  }
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || response.statusText);
  return body;
}

async function run(method, options) {
  const {query, interests, required, papersOnly} = options;
  const params = new URLSearchParams({ q: query, method, k: 5 });
  for (const a of selectedAreas) params.append("area", a);
  for (const topic of interests) params.append("interest", topic);
  for (const topic of required) params.append("required", topic);
  if (papersOnly) params.set("mode", "papers");
  const res = await fetch("/api/search", {method: "POST", body: params});
  const body = await apiJson(res);
  return body.results;
}

const NAMES = { hybrid: "Hybrid · BM25 + semantic", bm25: "BM25 baseline", semantic: "Semantic" };

function searchOptions(query) {
  const extra = [2, 3].map((n) => ({
    topic: $(`#interest-${n}`).value.trim(), required: $(`#required-${n}`).checked,
  })).filter(({topic}) => topic);
  const required = extra.filter((interest) => interest.required).map((interest) => interest.topic);
  if ($("#required-q").checked) required.push(query);
  return {
    query, required, interests: extra.map(({topic}) => topic),
    papersOnly: $("#papers-only").checked, usingResume,
  };
}

function renderResults(lists, methods, compare, options) {
  displayed = new Map();
  $("#results").className = compare ? "results two" : "results";
  $("#results").innerHTML = lists.map((results, i) => {
    const method = methods[i];
    const heading = compare ? `<div><span class="tag tag-dark">:: ${NAMES[method]}</span></div>` : "";
    const cards = results.map((result) => {
      const key = `${i}:${result.id}`;
      if (options.usingResume && result.evidence.interests) {
        for (const interest of result.evidence.interests) {
          if (interest.topic === options.query) interest.topic = "Résumé";
        }
      }
      displayed.set(key, {...result, query: options.usingResume ? "Résumé" : options.query, method});
      return card(result, false, key);
    }).join("");
    const empty = '<p class="panel empty">No faculty matched these search options. Try changing the interests, requirements, or areas.</p>';
    return `<section class="column">${heading}${cards || empty}</section>`;
  }).join("");
}

async function search(e) {
  e?.preventDefault();
  const query = $("#q").value.trim();
  if (!query) return;
  const request = ++requestNumber;
  const options = searchOptions(query);
  const compare = $("#compare").checked;
  const method = document.querySelector('input[name="method"]:checked').value;
  $("#status").textContent = ":: Searching…";
  try {
    const methods = compare ? ["bm25", "hybrid"] : [method];
    const lists = await Promise.all(methods.map((m) => run(m, options)));
    if (request !== requestNumber) return;
    renderResults(lists, methods, compare, options);
    $("#status").textContent = "";
  } catch (err) {
    if (request === requestNumber) $("#status").textContent = "Search failed: " + err.message;
  }
}

function renderShortlist(message) {
  $("#saved-results").innerHTML = [...shortlist.values()].map((r) => card(r, true)).join("");
  $("#shortlist-status").textContent = message || (shortlist.size ? "" : "Save faculty from your search results to compare them here.");
  for (const button of $("#results").querySelectorAll('[data-action="save"]')) {
    button.disabled = shortlist.has(button.dataset.id);
    button.textContent = button.disabled ? "Saved" : "Save to shortlist";
  }
}

try {
  for (const result of JSON.parse(localStorage.getItem(storageKey) || "[]")) shortlist.set(result.id, result);
  renderShortlist();
} catch {
  renderShortlist("Your saved shortlist could not be loaded.");
}

for (const container of [$("#results"), $("#saved-results")]) {
  container.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    const {action, id, key} = button.dataset;
    const result = action === "save" ? displayed.get(key) : shortlist.get(id);
    if (!result) return;
    if (action === "save") shortlist.set(id, result);
    else shortlist.delete(id);
    try {
      localStorage.setItem(storageKey, JSON.stringify([...shortlist.values()]));
      renderShortlist(`${result.name} ${action === "save" ? "saved to" : "removed from"} your shortlist.`);
    } catch {
      renderShortlist("Your shortlist changed on this page but could not be saved in this browser.");
    }
  });
}

$("#search-form").addEventListener("submit", search);

async function readResume() {
  const input = $("#resume-file");
  const status = $("#resume-status");
  const file = input.files[0];
  if (!file) {
    status.textContent = "Choose a PDF, PNG, or JPEG file.";
    return;
  }
  const button = $("#read-resume");
  const query = $("#q");
  const provider = $("#resume-provider").value;
  const keyInput = $("#gemini-key");
  const apiKey = keyInput.value.trim();
  if (provider === "gemini" && !apiKey) {
    status.textContent = "Enter your Gemini API key.";
    keyInput.focus();
    return;
  }
  const request = ++resumeRequest;
  const originalQuery = query.value;
  const form = new FormData();
  form.append("resume", file);
  form.append("provider", provider);
  if (provider === "gemini") form.append("api_key", apiKey);
  button.disabled = input.disabled = true;
  status.textContent = "Reading résumé…";
  try {
    const response = await fetch("/api/resume", {method: "POST", body: form});
    const body = await apiJson(response);
    if (request !== resumeRequest) return;
    if (query.value !== originalQuery) {
      status.textContent = "Your search text changed. Extract again to replace it with the résumé.";
      return;
    }
    query.value = body.text;
    usingResume = true;
    $("#clear-resume").hidden = false;
    status.textContent = provider === "gemini"
      ? "Review the research interests Gemini found, then select Find faculty."
      : "Review or trim the extracted text, then select Find faculty.";
    query.focus();
  } catch (error) {
    if (request === resumeRequest) status.textContent = error.message;
  } finally {
    button.disabled = input.disabled = false;
  }
}

function clearResume() {
  resumeRequest++;
  if (usingResume) $("#q").value = "";
  usingResume = false;
  $("#resume-file").value = "";
  $("#gemini-key").value = "";
  $("#clear-resume").hidden = true;
  $("#resume-status").textContent = "";
}

$("#read-resume").addEventListener("click", readResume);
$("#clear-resume").addEventListener("click", clearResume);
$("#resume-provider").addEventListener("change", () => {
  $("#gemini-settings").hidden = $("#resume-provider").value !== "gemini";
  if ($("#gemini-settings").hidden) $("#gemini-key").value = "";
});

// "Find similar" on the Browse page links here with ?q=<their interests>.
const initialQuery = new URLSearchParams(location.search).get("q");
if (initialQuery) $("#q").value = initialQuery;
$("#q").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) search(e); });
document.querySelectorAll(".chip").forEach((button) => button.addEventListener("click", () => {
  clearResume();
  $("#q").value = button.textContent;
  search();
}));

fetch("/api/info").then((r) => r.json()).then((info) => {
  renderAreaChips($("#area-chips"), info.areas, null, selectedAreas, () => { if ($("#q").value.trim()) search(); });
  $("#info").textContent = `${info.n_faculty} research faculty in the Siebel School of Computing and Data Science, across ${info.areas.length} research areas: ${info.areas.join(" · ")}.`;
  if (!info.methods.includes("hybrid")) {
    document.querySelectorAll('input[name="method"]').forEach((el) => { if (el.value !== "bm25") el.disabled = true; });
    document.querySelector('input[value="bm25"]').checked = true;
    $("#compare").disabled = true;
  }
  if (initialQuery) search();
});
