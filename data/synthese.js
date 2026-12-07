// data/synthese.js
(function () {
  const DATA_URL = "data/synthese.json";

  const clean = (v) => {
    if (v === undefined || v === null) return "-";
    const s = String(v).trim();
    return s === "" ? "-" : s;
  };

  function ensureContainer() {
    let root =
      document.getElementById("synthese-app") ||
      document.getElementById("synthese-reunions-app");
    if (!root) {
      root = document.createElement("div");
      root.id = "synthese-app";
      const target = document.querySelector("main") || document.body;
      target.prepend(root);
    }
    root.style.margin = "12px 0";
    root.style.color = "#e5e7eb";
    root.style.fontFamily = "system-ui, -apple-system, sans-serif";
    return root;
  }

  function groupByReunion(races) {
    const map = new Map();
    races.forEach((race, idx) => {
      const h = race.header || {};
      const reunionKey = clean(race.reunion || h.reunion || `R${idx + 1}`);
      if (!map.has(reunionKey)) {
        map.set(reunionKey, {
          reunion: reunionKey,
          track: clean(h.track),
          date: clean(h.date),
          courses: []
        });
      }
      const code = clean(h.race);
      const rType = clean(h.race_type);
      const label = rType !== "-" ? `${code}. ${rType}` : code;
      map.get(reunionKey).courses.push({
        index: idx,
        id: race.id || `race_${idx + 1}`,
        reunion: reunionKey,
        code,
        raceType: rType,
        label,
        header: h,
        rows: Array.isArray(race.rows) ? race.rows : []
      });
    });
    return Array.from(map.values());
  }

  function renderTableForCourse(course, container) {
    const h = course.header || {};
    const titleText = `${clean(h.track)} — ${clean(h.race)} (${clean(h.distance)}) — ${clean(h.track)} (${clean(h.date)})`;
    const metaText = `Réunion: ${clean(course.reunion || "-")} | Type: ${clean(h.race_type)} | Surface: ${clean(h.surface)}`;

    const rowsHtml = course.rows.length
      ? course.rows
          .map((r) => {
            const num = clean(r["N°"] ?? r.number);
            const horse = clean(r["CHEVAL"] ?? r.horse);
            const cnt = clean(r["HIST_COUNT"] ?? r.histCount ?? "(0/8)");
            const vts = clean(r["MOY VTS"] ?? r.moyVts);
            const g = clean(r["MOY G."] ?? r.moyG);
            const m200 = clean(r["MOY 200M"] ?? r.moy200m);
            const pm100 = clean(r["200M +/-100"] ?? r.seg200Pm100);
            const jh = clean(r["J/H"] ?? r.jh);
            const comm = clean(r["COMMENTAIRE"] ?? r.commentaire);
            return `
              <tr>
                <td style="padding:8px;border-bottom:1px solid #1f2937;">${num}</td>
                <td style="padding:8px;border-bottom:1px solid #1f2937;">▸ ${horse} <span style="opacity:.75;">${cnt}</span></td>
                <td style="padding:8px;border-bottom:1px solid #1f2937;">${vts}</td>
                <td style="padding:8px;border-bottom:1px solid #1f2937;">${g}</td>
                <td style="padding:8px;border-bottom:1px solid #1f2937;">${m200}</td>
                <td style="padding:8px;border-bottom:1px solid #1f2937;">${pm100}</td>
                <td style="padding:8px;border-bottom:1px solid #1f2937;">${jh}</td>
                <td style="padding:8px;border-bottom:1px solid #1f2937;">${comm}</td>
              </tr>
            `;
          })
          .join("")
      : `<tr><td colspan="8" style="padding:10px;text-align:center;">-</td></tr>`;

    container.innerHTML = `
      <div style="background:#0b192c;border:1px solid #1e3a5f;border-radius:8px;overflow:hidden;margin-top:10px;">
        <div style="background:#0f4c81;padding:10px 12px;font-weight:700;">${titleText}</div>
        <div style="padding:6px 12px;font-size:12px;background:#10243e;color:#cbd5e1;">${metaText}</div>
        <div style="overflow-x:auto;">
          <table style="width:100%;border-collapse:collapse;font-size:13px;text-align:left;">
            <thead>
              <tr style="background:#112946;color:#93c5fd;">
                <th style="padding:8px;">N°</th>
                <th style="padding:8px;">CHEVAL</th>
                <th style="padding:8px;">MOY VTS</th>
                <th style="padding:8px;">MOY G.</th>
                <th style="padding:8px;">MOY 200M</th>
                <th style="padding:8px;">200M +/-100</th>
                <th style="padding:8px;">J/H</th>
                <th style="padding:8px;">COMMENTAIRE</th>
              </tr>
            </thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        </div>
      </div>
    `;
  }

  function renderReunionsUI(payload) {
    const root = ensureContainer();
    const races =
      Array.isArray(payload?.races) && payload.races.length
        ? payload.races
        : [{ id: "default", header: payload?.header || {}, rows: payload?.rows || [] }];

    const groups = groupByReunion(races);
    root.innerHTML = "";

    const navBox = document.createElement("div");
    navBox.style.display = "flex";
    navBox.style.flexDirection = "column";
    navBox.style.gap = "8px";

    const tableBox = document.createElement("div");

    groups.forEach((grp, gIdx) => {
      const rWrapper = document.createElement("div");
      rWrapper.style.background = "#0b192c";
      rWrapper.style.border = "1px solid #1e3a5f";
      rWrapper.style.borderRadius = "8px";
      rWrapper.style.padding = "8px 10px";

      const rBtn = document.createElement("button");
      rBtn.type = "button";
      rBtn.style.width = "100%";
      rBtn.style.display = "flex";
      rBtn.style.justifyContent = "space-between";
      rBtn.style.alignItems = "center";
      rBtn.style.background = "#0f4c81";
      rBtn.style.color = "#fff";
      rBtn.style.border = "none";
      rBtn.style.borderRadius = "6px";
      rBtn.style.padding = "8px 10px";
      rBtn.style.fontWeight = "700";
      rBtn.style.cursor = "pointer";
      rBtn.innerHTML = `<span>${grp.reunion} — ${grp.track} (${grp.date})</span><span class="r-arrow">${gIdx === 0 ? "▾" : "▸"}</span>`;

      const coursesList = document.createElement("div");
      coursesList.style.display = gIdx === 0 ? "flex" : "none";
      coursesList.style.flexDirection = "column";
      coursesList.style.gap = "6px";
      coursesList.style.marginTop = "8px";

      grp.courses.forEach((course) => {
        const cBtn = document.createElement("button");
        cBtn.type = "button";
        cBtn.style.display = "flex";
        cBtn.style.justifyContent = "space-between";
        cBtn.style.alignItems = "center";
        cBtn.style.background = "#10243e";
        cBtn.style.color = "#e2e8f0";
        cBtn.style.border = "1px solid #1e3a5f";
        cBtn.style.borderRadius = "6px";
        cBtn.style.padding = "7px 10px";
        cBtn.style.cursor = "pointer";
        cBtn.style.fontSize = "13px";
        cBtn.innerHTML = `<span>${course.label} (${clean(course.header.distance)} | ${clean(course.header.surface)})</span><span>▸</span>`;

        cBtn.addEventListener("click", () => {
          course.reunion = grp.reunion;
          renderTableForCourse(course, tableBox);
        });

        coursesList.appendChild(cBtn);
      });

      rBtn.addEventListener("click", () => {
        const open = coursesList.style.display !== "none";
        coursesList.style.display = open ? "none" : "flex";
        rBtn.querySelector(".r-arrow").textContent = open ? "▸" : "▾";
      });

      rWrapper.appendChild(rBtn);
      rWrapper.appendChild(coursesList);
      navBox.appendChild(rWrapper);
    });

    root.appendChild(navBox);
    root.appendChild(tableBox);

    if (groups.length > 0 && groups[0].courses.length > 0) {
      const firstCourse = { ...groups[0].courses[0], reunion: groups[0].reunion };
      renderTableForCourse(firstCourse, tableBox);
    }
  }

  async function init() {
    const root = ensureContainer();
    try {
      const res = await fetch(`${DATA_URL}?v=${Date.now()}`, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      window.SYNTHESE_DATA = data;
      renderReunionsUI(data);
      window.dispatchEvent(new CustomEvent("synthese:ready", { detail: data }));
    } catch (err) {
      root.innerHTML = `<div style="padding:12px;background:#0b192c;border:1px solid #1e3a5f;border-radius:8px;color:#e5e7eb;">تعذر تحميل data/synthese.json (${err.message})</div>`;
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

