/* EcoQuest AI – Lightweight SVG Data Visualizations */

window.EcoCharts = (() => {
  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = String(text ?? "");
    return div.innerHTML;
  }

  function renderTrendChart(container, series) {
    if (!container) return;
    if (!series || !series.length) {
      container.innerHTML = `<div class="empty-state"><p>No activity trend data yet.</p></div>`;
      return;
    }

    const width = 520;
    const height = 220;
    const padL = 36;
    const padR = 16;
    const padT = 22;
    const padB = 34;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;

    const maxCo2 = Math.max(5, ...series.map((d) => Number(d.co2_kg || 0)));
    const stepX = plotW / Math.max(1, series.length - 1);

    const points = series.map((d, idx) => {
      const x = padL + idx * stepX;
      const val = Number(d.co2_kg || 0);
      const y = padT + plotH - (val / maxCo2) * plotH;
      return { x, y, val, label: d.date, actions: d.actions };
    });

    const polyline = points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const areaPath =
      `M ${points[0].x.toFixed(1)} ${(padT + plotH).toFixed(1)} ` +
      points.map((p) => `L ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ") +
      ` L ${points[points.length - 1].x.toFixed(1)} ${(padT + plotH).toFixed(1)} Z`;

    const gridLines = [0, 0.5, 1].map((frac) => {
      const y = padT + plotH - frac * plotH;
      const lbl = (frac * maxCo2).toFixed(0);
      return `
        <line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="#dceee4" stroke-dasharray="3 3" />
        <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="#4b675b">${lbl}kg</text>
      `;
    });

    const dotsAndLabels = points.map((p) => `
      <circle cx="${p.x}" cy="${p.y}" r="4.5" fill="#059669" stroke="#ffffff" stroke-width="2">
        <title>${escapeHtml(p.label)}: ${p.val} kg CO2 (${p.actions} actions)</title>
      </circle>
      <text x="${p.x}" y="${height - 10}" text-anchor="middle" font-size="10.5" fill="#4b675b">${escapeHtml(p.label)}</text>
    `);

    container.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" width="100%" height="220" role="img" aria-label="7-day CO2 offset trend">
        <defs>
          <linearGradient id="ecoAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#10b981" stop-opacity="0.38" />
            <stop offset="100%" stop-color="#10b981" stop-opacity="0.02" />
          </linearGradient>
        </defs>
        ${gridLines.join("")}
        <path d="${areaPath}" fill="url(#ecoAreaGrad)" />
        <polyline fill="none" stroke="#059669" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" points="${polyline}" />
        ${dotsAndLabels.join("")}
      </svg>
    `;
  }

  function renderCategoryBreakdown(container, items) {
    if (!container) return;
    if (!items || !items.length) {
      container.innerHTML = `<div class="empty-state"><p>No category breakdown yet.</p></div>`;
      return;
    }

    const maxCount = Math.max(1, ...items.map((i) => Number(i.count || 0)));
    const palette = ["#059669", "#0d9488", "#16a34a", "#0284c7", "#65a30d", "#d97706"];

    container.innerHTML = items
      .map((item, idx) => {
        const pct = Math.round((Number(item.count || 0) / maxCount) * 100);
        const color = palette[idx % palette.length];
        return `
          <div class="prob-bar-row" style="margin-bottom: 12px;">
            <div class="prob-bar-label">
              <span>${escapeHtml(item.label)}</span>
              <span>${item.count} verified</span>
            </div>
            <div class="prob-track" style="height: 10px;">
              <div class="prob-fill" style="width: ${pct}%; background: ${color};"></div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  return { renderTrendChart, renderCategoryBreakdown };
})();
