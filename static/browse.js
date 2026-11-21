// Browse page: every faculty member, grouped by area, with name/keyword search and area filters.
const fold = (s) => String(s ?? "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();
const lastName = (name) => fold(name).replace(/,?\s+jr\.?$/, "").split(/\s+/).pop();

const params = new URLSearchParams(location.search);
const selected = new Set(params.getAll("area"));
let faculty = [];

function haystack(f) {
  return fold([f.name, f.title, f.area, ...(f.interests || []), f.lab?.name, f.latest_paper?.title].join(" \u0001 "));
}

function facCard(f, q) {
  const tags = (f.interests || []).slice(0, 4).map((t) => `<span class="itag">${esc(t)}</span>`).join("");
  const more = (f.interests || []).length > 4 ? `<span class="itag more">+${f.interests.length - 4}</span>` : "";
  const p = f.latest_paper;
  const paper = p ? `<div class="latest"><span class="label">:: Recent paper</span>
      <a href="${esc(p.url || p.source)}" target="_blank" rel="noopener">${esc(p.title)}</a>${p.year ? ` (${p.year})` : ""}</div>` : "";
  const links = [linkBtn(f.profile_url, "Profile")];
  if (f.lab && f.lab.url) links.push(linkBtn(f.lab.url, f.lab.name));
  const similar = (f.interests || []).join(", ") || p?.title;
  if (similar) {
    links.push(`<a class="btn btn-dark btn-sm" href="/?q=${encodeURIComponent(similar)}">Find similar <span class="arrow">&#9656;</span></a>`);
  }
  const c = f.contact || {};
  const contact = c.instructions
    ? `<a href="${esc(c.instructions.url)}" target="_blank" rel="noopener">Note for prospective students &#9656;</a>`
    : c.email ? esc(c.email) : "";
  return `<article class="fac-card panel">
    <div class="fac-head">
      <span class="swatch" style="background:${AREA_COLORS[f.area] || "var(--soft-2)"}" title="${esc(f.area)}"></span>
      <div>
        <h3><a href="${esc(f.profile_url)}" target="_blank" rel="noopener">${esc(f.name)}</a></h3>
        <div class="meta">${esc(f.title || "")}</div>
      </div>
    </div>
    ${tags || more ? `<div class="itags">${tags}${more}</div>` : `<p class="sparse">No research interests listed on their profile.</p>`}
    ${paper}
    <div class="links">${links.join("")}</div>
    ${contact ? `<div class="contact">${contact}</div>` : ""}
  </article>`;
}

function render() {
  const q = fold($("#find").value.trim());
  const words = q.split(/\s+/).filter(Boolean);
  const shown = faculty.filter((f) =>
    (!selected.size || selected.has(f.area)) && words.every((w) => f._hay.includes(w)));

  const areas = [...new Set(shown.map((f) => f.area))].sort();
  $("#directory").innerHTML = areas.length
    ? areas.map((a) => {
        const people = shown.filter((f) => f.area === a);
        return `<section class="area-section">
          <div class="area-head"><span class="swatch" style="background:${AREA_COLORS[a] || "var(--soft-2)"}"></span>
            <h2>${esc(a)}</h2><span class="tag tag-light">${people.length}</span></div>
          <div class="fac-grid">${people.map((f) => facCard(f, q)).join("")}</div>
        </section>`;
      }).join("")
    : `<p class="panel empty">Nobody matches${q ? ` “${esc($("#find").value.trim())}”` : ""}${selected.size ? " in the selected areas" : ""}.</p>`;
  $("#count").textContent = `Showing ${shown.length} of ${faculty.length}`;

  const next = new URLSearchParams();
  if (q) next.set("q", $("#find").value.trim());
  for (const a of selected) next.append("area", a);
  history.replaceState(null, "", next.toString() ? `?${next}` : location.pathname);
}

fetch("/api/faculty").then((r) => r.json()).then((body) => {
  faculty = body.faculty.map((f) => ({ ...f, _hay: haystack(f) }))
    .sort((a, b) => lastName(a.name).localeCompare(lastName(b.name)));
  const counts = {};
  for (const f of faculty) counts[f.area] = (counts[f.area] || 0) + 1;
  const areas = Object.keys(counts).sort();
  for (const a of [...selected]) if (!counts[a]) selected.delete(a);
  renderAreaChips($("#area-chips"), areas, counts, selected, render);
  $("#info").textContent = `${faculty.length} research faculty in the Siebel School of Computing and Data Science, across ${areas.length} research areas.`;
  $("#find").value = params.get("q") || "";
  render();
});

$("#find").addEventListener("input", render);
