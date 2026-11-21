// Shared by the match page (app.js) and the browse page (browse.js).
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const AREA_COLORS = {
  "Artificial Intelligence": "var(--accent)",
  "Bioinformatics and Computational Biology": "var(--sky)",
  "Compilers, Architecture, and Parallel Computing": "var(--industrial)",
  "Computers and Education": "var(--accent-pale)",
  "Data and Information Systems": "var(--arches)",
  "Interactive Computing": "var(--altgeld)",
  "Programming Languages / Formal Methods / Software Engineering": "var(--navy)",
  "Scientific Computing": "var(--soft-2)",
  "Security and Privacy": "var(--altgeld)",
  "Systems and Networking": "var(--industrial)",
  "Theory and Algorithms": "var(--navy)",
};

// Short names for filter chips; full names stay in tooltips and card metadata.
const AREA_SHORT = {
  "Artificial Intelligence": "AI",
  "Bioinformatics and Computational Biology": "Bioinformatics",
  "Compilers, Architecture, and Parallel Computing": "Architecture & Parallel",
  "Computers and Education": "CS Education",
  "Data and Information Systems": "Data & Info Systems",
  "Interactive Computing": "Interactive Computing",
  "Programming Languages / Formal Methods / Software Engineering": "PL / FM / SE",
  "Scientific Computing": "Scientific Computing",
  "Security and Privacy": "Security & Privacy",
  "Systems and Networking": "Systems & Networking",
  "Theory and Algorithms": "Theory & Algorithms",
};

const linkBtn = (url, text) =>
  `<a class="btn btn-line btn-sm" href="${esc(url)}" target="_blank" rel="noopener">${esc(text)} <span class="arrow">&#9656;</span></a>`;

const areaLink = (area) => `<a class="area-link" href="/browse?area=${encodeURIComponent(area)}">${esc(area)}</a>`;

// Toggle chips for picking research areas. Calls onChange(selectedAreas) after each click.
function renderAreaChips(container, areas, counts, selected, onChange) {
  const draw = () => {
    container.innerHTML =
      `<button type="button" class="area-chip" data-area="" aria-pressed="${selected.size === 0}">All areas</button>` +
      areas.map((a) => `<button type="button" class="area-chip" data-area="${esc(a)}" aria-pressed="${selected.has(a)}" title="${esc(a)}">
        <span class="dot" style="background:${AREA_COLORS[a] || "var(--soft-2)"}"></span>${esc(AREA_SHORT[a] || a)}${counts ? ` <span class="count">${counts[a] || 0}</span>` : ""}</button>`).join("");
  };
  container.addEventListener("click", (e) => {
    const b = e.target.closest(".area-chip");
    if (!b) return;
    const a = b.dataset.area;
    if (!a) selected.clear();
    else if (selected.has(a)) selected.delete(a);
    else selected.add(a);
    draw();
    onChange(selected);
  });
  draw();
}
