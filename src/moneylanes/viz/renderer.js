(function () {
  const VIEW = window.MONEYLANES_VIEW;
  if (!VIEW) {
    document.body.innerHTML = '<div style="padding:24px;color:var(--error)">Missing window.MONEYLANES_VIEW data.</div>';
    return;
  }

  const I18N = {
    en: {
      allPeriods: 'All',
      scenario: 'Scenario',
      labelsOn: 'Labels: On',
      labelsOff: 'Labels: Off',
      resetOrder: '↺ Groups',
      resetOrderTitle: 'Reset group order to default',
      dragHint: 'Drag up or down to reorder groups',
      groupCol: 'GROUP',
      accountCol: 'ACCOUNT (hover)',
      startCol: 'Start',
      endCol: 'End',
      totalPrefix: 'Total',
      minLabel: 'min',
      separateBadge: 'separate currencies',
      warningBadge: 'Warning',
      groupShares: 'Group shares',
      offChart: 'Off-chart accounts',
      noOffChart: 'All accounts with positive balances appear in the chart.',
      noFlows: 'No transfers in this period.',
      footnote: 'Each currency is totaled separately; sizing rates affect ribbon width only.'
    },
    ru: {
      allPeriods: 'Все',
      scenario: 'Сценарий',
      labelsOn: 'Суммы: Вкл',
      labelsOff: 'Суммы: Выкл',
      resetOrder: '↺ Группы',
      resetOrderTitle: 'Вернуть порядок групп по умолчанию',
      dragHint: 'Перетащите вверх/вниз, чтобы поменять порядок групп',
      groupCol: 'ГРУППА',
      accountCol: 'СЧЁТ (наведите)',
      startCol: 'Старт',
      endCol: 'Итог',
      totalPrefix: 'Итого',
      minLabel: 'мин.',
      separateBadge: 'валюты отдельно',
      warningBadge: 'Внимание',
      groupShares: 'Доли групп',
      offChart: 'Счета вне графика',
      noOffChart: 'Все счета с положительным остатком показаны на графике.',
      noFlows: 'В этом периоде нет переводов.',
      footnote: 'Итоги считаются по каждой валюте отдельно; курсы используются только для ширины лент.'
    }
  };

  const locale = VIEW.locale || 'en';
  const langKey = locale.toLowerCase().startsWith('ru') ? 'ru' : 'en';
  const T = I18N[langKey];

  const groupMap = {};
  (VIEW.groups || []).forEach(g => { groupMap[g.id] = g; });
  const defaultGroupOrder = (VIEW.groups || []).map(g => g.id);

  const state = {
    scenarioId: VIEW.scenarios && VIEW.scenarios[0] ? VIEW.scenarios[0].id : '',
    periodId: 'all',
    showLabels: true,
    groupOrder: defaultGroupOrder.slice()
  };

  const shortDateFmt = new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short' });
  const numFmt = new Intl.NumberFormat(locale, { maximumFractionDigits: 0 });
  const decFmt = new Intl.NumberFormat(locale, { minimumFractionDigits: 0, maximumFractionDigits: 2 });

  function esc(value) {
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function fmtDateIso(iso) {
    const parts = String(iso).split('-').map(Number);
    if (parts.length !== 3 || parts.some(Number.isNaN)) return String(iso);
    return shortDateFmt.format(new Date(Date.UTC(parts[0], parts[1] - 1, parts[2])));
  }

  function fmtColDate(col) {
    if (col.from === col.to) return fmtDateIso(col.from);
    return fmtDateIso(col.from) + ' – ' + fmtDateIso(col.to);
  }

  function applyCurrency(valueStr, code) {
    const spec = (VIEW.currencies && VIEW.currencies[code]) || { symbol: code, position: 'suffix' };
    return spec.position === 'prefix' ? (spec.symbol + valueStr) : (valueStr + ' ' + spec.symbol);
  }

  function fmtMoney(amount, code, compact) {
    const abs = Math.abs(amount);
    const sign = amount < 0 ? '−' : '';
    let body;
    if (compact) {
      const sep = langKey === 'ru' ? ',' : '.';
      if (abs >= 1e6) {
        body = (abs / 1e6).toFixed(2).replace('.', sep) + 'M';
      } else if (abs >= 1e5) {
        body = Math.round(abs / 1e3) + 'k';
      } else if (abs >= 1e3) {
        body = (abs / 1e3).toFixed(1).replace(/\.0$/, '').replace('.', sep) + 'k';
      } else {
        body = numFmt.format(abs);
      }
    } else {
      body = Math.abs(abs - Math.round(abs)) < 0.005 ? numFmt.format(Math.round(abs)) : decFmt.format(abs);
    }
    return applyCurrency(sign + body, code);
  }

  function currentScenario() {
    return VIEW.scenarios.find(s => s.id === state.scenarioId) || VIEW.scenarios[0];
  }

  function syncToolbar() {
    const scenarioBar = document.getElementById('scenarioBar');
    if (VIEW.scenarios.length > 1) {
      scenarioBar.hidden = false;
      scenarioBar.innerHTML =
        `<span class="scenario-lbl">${esc(T.scenario)}</span>` +
        VIEW.scenarios.map(s =>
          `<button class="pill-btn s-tab${s.id === state.scenarioId ? ' active' : ''}" data-s="${esc(s.id)}">${esc(s.label)}</button>`
        ).join('');
      scenarioBar.querySelectorAll('.s-tab').forEach(btn => {
        btn.addEventListener('click', () => {
          state.scenarioId = btn.dataset.s;
          const sc = currentScenario();
          if (state.periodId !== 'all' && !sc.periods.some(p => p.id === state.periodId)) {
            state.periodId = 'all';
          }
          syncToolbar();
          renderAll();
        });
      });
    } else {
      scenarioBar.hidden = true;
    }

    const sc = currentScenario();
    const tabsEl = document.getElementById('periodTabs');
    const items = [{ id: 'all', label: T.allPeriods }].concat(sc.periods.map(p => ({ id: p.id, label: p.label })));
    tabsEl.innerHTML = items.map(it =>
      `<button class="pill-btn p-tab${state.periodId === it.id ? ' active' : ''}" data-p="${esc(it.id)}">${esc(it.label)}</button>`
    ).join('');
    tabsEl.querySelectorAll('.p-tab').forEach(btn => {
      btn.addEventListener('click', () => {
        state.periodId = btn.dataset.p;
        syncToolbar();
        renderAll();
      });
    });

    const btnLabels = document.getElementById('btnLabels');
    btnLabels.textContent = state.showLabels ? T.labelsOn : T.labelsOff;
    btnLabels.classList.toggle('active', state.showLabels);

    const btnReset = document.getElementById('btnResetOrder');
    btnReset.textContent = T.resetOrder;
    btnReset.title = T.resetOrderTitle;
  }

  function initHeader() {
    document.getElementById('pageTitle').textContent = VIEW.title;
    document.getElementById('pageSubtitle').textContent = VIEW.subtitle || '';
    const curList = Object.keys(VIEW.currencies || {}).join(' · ');
    document.getElementById('currencyBadge').textContent = curList + ' · ' + T.separateBadge;
    document.getElementById('pageFootnote').textContent = T.footnote;

    document.getElementById('btnLabels').addEventListener('click', () => {
      state.showLabels = !state.showLabels;
      document.body.classList.toggle('hide-labels', !state.showLabels);
      syncToolbar();
    });
    document.getElementById('btnResetOrder').addEventListener('click', () => {
      state.groupOrder = defaultGroupOrder.slice();
      renderAll();
    });
    syncToolbar();
  }

  function buildPeriodSVG(period) {
    if (!period.links || period.links.length === 0) {
      return { svg: `<div class="empty-note" style="padding:20px">${esc(T.noFlows)}</div>`, ribbons: [] };
    }
    const groupColW = 104;
    const accColW = 166;
    const leftW = groupColW + accColW;
    const rightPad = 148;
    const numCols = period.columns.length;
    const colStep = numCols >= 6 ? 156 : (numCols === 5 ? 176 : 210);
    const W = leftW + Math.max(1, numCols - 1) * colStep + rightPad + 36;
    const axisH = 48;
    const nodeW = 16;
    const bandPadY = 16;
    const minNodeH = 12;
    const maxNodeH = 120;
    const laneGapY = 16;
    const minLaneH = 34;

    const nodeMap = {};
    period.nodes.forEach(n => {
      nodeMap[n.id] = { ...n, inSum: 0, outSum: 0, inLinks: [], outLinks: [] };
    });

    period.links.forEach((l, idx) => {
      if (!nodeMap[l.s] || !nodeMap[l.t] || l.v <= 0) return;
      const edge = { ...l, idx };
      nodeMap[l.s].outSum += l.v;
      nodeMap[l.s].outLinks.push(edge);
      nodeMap[l.t].inSum += l.v;
      nodeMap[l.t].inLinks.push(edge);
    });

    const activeNodes = period.nodes
      .map(n => {
        const nd = nodeMap[n.id];
        nd.val = Math.max(nd.inSum, nd.outSum);
        return nd;
      })
      .filter(nd => nd.val > 0);

    const maxVal = activeNodes.reduce((m, nd) => Math.max(m, nd.val), 1);
    const pxPerVal = Math.min(0.08, maxNodeH / maxVal);
    const colX = ci => leftW + 22 + ci * colStep;
    const laneOrder = VIEW.lane_order || [];

    activeNodes.forEach(nd => {
      nd.h = Math.max(minNodeH, Math.min(maxNodeH, nd.val * pxPerVal));
      nd.laneId = nd.group + ':' + nd.lane;
    });

    const orderedGroups = state.groupOrder.map(id => groupMap[id]).filter(Boolean);
    const activeGroups = orderedGroups.filter(g => activeNodes.some(nd => nd.group === g.id));

    let curY = axisH;
    const bandRects = [];
    const laneRects = [];

    activeGroups.forEach(g => {
      const gNodes = activeNodes.filter(nd => nd.group === g.id);
      const presentLanes = Array.from(new Set(gNodes.map(nd => nd.lane))).sort((a, b) => {
        const ia = laneOrder.indexOf(a);
        const ib = laneOrder.indexOf(b);
        return (ia === -1 ? 999 : ia) - (ib === -1 ? 999 : ib);
      });

      let ly = curY + bandPadY;
      const lanePos = {};
      presentLanes.forEach((laneKey, idx) => {
        const lNodes = gNodes.filter(nd => nd.lane === laneKey);
        const lh = Math.max(minLaneH, ...lNodes.map(nd => nd.h));
        const laneColor = lNodes[0].color || g.accent;
        const laneTitle = lNodes[0].label || laneKey;
        const lid = g.id + ':' + laneKey;
        lanePos[laneKey] = { y: ly, h: lh };
        laneRects.push({ laneId: lid, group: g.id, title: laneTitle, color: laneColor, y: ly, h: lh });
        ly += lh + (idx < presentLanes.length - 1 ? laneGapY : 0);
      });

      const bandH = Math.max(58, (ly - curY) + bandPadY);
      bandRects.push({ ...g, y: curY, h: bandH });

      gNodes.forEach(nd => {
        const lp = lanePos[nd.lane];
        nd.x = colX(nd.col);
        nd.y = lp.y + (lp.h - nd.h) / 2;
      });
      curY += bandH;
    });

    const H = curY + 8;
    const edgeGeo = {};
    activeNodes.forEach(nd => {
      nd.outLinks.sort((a, b) => {
        const dy = nodeMap[a.t].y - nodeMap[b.t].y;
        return dy !== 0 ? dy : (nodeMap[a.t].col - nodeMap[b.t].col);
      });
      const outScale = nd.outSum > 0 ? nd.h / nd.outSum : 0;
      let outOff = 0;
      nd.outLinks.forEach(e => {
        const h1 = Math.max(2, e.v * outScale);
        if (!edgeGeo[e.idx]) edgeGeo[e.idx] = {};
        edgeGeo[e.idx].y1Top = nd.y + outOff;
        edgeGeo[e.idx].y1Bot = Math.min(nd.y + nd.h, nd.y + outOff + h1);
        outOff += e.v * outScale;
      });

      nd.inLinks.sort((a, b) => {
        const dy = nodeMap[a.s].y - nodeMap[b.s].y;
        return dy !== 0 ? dy : (nodeMap[a.s].col - nodeMap[b.s].col);
      });
      const inScale = nd.inSum > 0 ? nd.h / nd.inSum : 0;
      let inOff = 0;
      nd.inLinks.forEach(e => {
        const h2 = Math.max(2, e.v * inScale);
        if (!edgeGeo[e.idx]) edgeGeo[e.idx] = {};
        edgeGeo[e.idx].y2Top = nd.y + inOff;
        edgeGeo[e.idx].y2Bot = Math.min(nd.y + nd.h, nd.y + inOff + h2);
        inOff += e.v * inScale;
      });
    });

    const ribbons = [];
    activeNodes.forEach(src => {
      src.outLinks.forEach(e => {
        const dst = nodeMap[e.t];
        const geo = edgeGeo[e.idx];
        let path;
        if (src.col === dst.col) {
          const x = src.x + nodeW;
          const bulge = 34;
          path = `M ${x} ${geo.y1Top} C ${x + bulge} ${geo.y1Top}, ${x + bulge} ${geo.y2Top}, ${x} ${geo.y2Top} L ${x} ${geo.y2Bot} C ${x + bulge - 6} ${geo.y2Bot}, ${x + bulge - 6} ${geo.y1Bot}, ${x} ${geo.y1Bot} Z`;
        } else {
          const x1 = src.x + nodeW;
          const x2 = dst.x;
          const dx = Math.max(24, (x2 - x1) * 0.48);
          path = `M ${x1} ${geo.y1Top} C ${x1 + dx} ${geo.y1Top}, ${x2 - dx} ${geo.y2Top}, ${x2} ${geo.y2Top} L ${x2} ${geo.y2Bot} C ${x2 - dx} ${geo.y2Bot}, ${x1 + dx} ${geo.y1Bot}, ${x1} ${geo.y1Bot} Z`;
        }
        ribbons.push({
          ...e,
          color: dst.color,
          srcLabel: src.label,
          dstLabel: dst.label,
          srcLane: src.laneId,
          dstLane: dst.laneId,
          path
        });
      });
    });

    let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" style="display:block;user-select:none;min-width:${Math.min(W, 960)}px">`;
    svg += `<rect x="0" y="0" width="${W}" height="${axisH}" fill="color-mix(in srgb, var(--secondary) 55%, transparent)"/>`;
    svg += `<line x1="0" y1="${axisH}" x2="${W}" y2="${axisH}" stroke="var(--border)" stroke-width="1"/>`;
    svg += `<line x1="${groupColW}" y1="0" x2="${groupColW}" y2="${H}" stroke="var(--border)" stroke-width="1"/>`;
    svg += `<line x1="${leftW}" y1="0" x2="${leftW}" y2="${H}" stroke="var(--border)" stroke-width="1"/>`;
    svg += `<text x="12" y="29" font-size="11" font-weight="600" fill="var(--muted-foreground)">${esc(T.groupCol)}</text>`;
    svg += `<text x="${groupColW + 10}" y="29" font-size="11" font-weight="600" fill="var(--muted-foreground)">${esc(T.accountCol)}</text>`;

    period.columns.forEach((col, ci) => {
      const cx = colX(ci) + nodeW / 2;
      const roleTitle = col.kind === 'start' ? T.startCol : (col.kind === 'end' ? T.endCol : '');
      svg += `<line x1="${cx}" y1="${axisH}" x2="${cx}" y2="${H}" stroke="var(--border)" stroke-dasharray="3 4" stroke-width="1"/>`;
      svg += `<circle cx="${cx}" cy="${axisH}" r="3.5" fill="var(--primary)"/>`;
      svg += `<text x="${cx}" y="19" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--foreground)">${esc(fmtColDate(col))}</text>`;
      if (roleTitle) {
        svg += `<text x="${cx}" y="35" text-anchor="middle" font-size="10.5" fill="var(--muted-foreground)">${esc(roleTitle)}</text>`;
      }
    });

    bandRects.forEach((br, bi) => {
      const shade = bi % 2 === 0 ? 'transparent' : 'color-mix(in srgb, var(--secondary) 36%, transparent)';
      svg += `<rect x="0" y="${br.y}" width="${W}" height="${br.h}" fill="${shade}"/>`;
      svg += `<line x1="0" y1="${br.y + br.h}" x2="${W}" y2="${br.y + br.h}" stroke="var(--border)" stroke-width="1"/>`;
      svg += `<g class="group-drag" data-group="${esc(br.id)}" data-y="${br.y}" data-h="${br.h}">`;
      svg += `<title>${esc(T.dragHint)}</title>`;
      svg += `<rect x="0" y="${br.y}" width="${groupColW}" height="${br.h}" fill="transparent"/>`;
      svg += `<rect x="0" y="${br.y}" width="4" height="${br.h}" fill="${br.accent}"/>`;
      const gy = br.y + br.h / 2 - 5;
      svg += `<g fill="var(--muted-foreground)" opacity="0.55">`;
      svg += `<circle cx="10" cy="${gy}" r="1.1"/><circle cx="14" cy="${gy}" r="1.1"/>`;
      svg += `<circle cx="10" cy="${gy + 4}" r="1.1"/><circle cx="14" cy="${gy + 4}" r="1.1"/>`;
      svg += `<circle cx="10" cy="${gy + 8}" r="1.1"/><circle cx="14" cy="${gy + 8}" r="1.1"/>`;
      svg += `</g>`;
      const gLabel = br.label.length > 13 ? br.label.slice(0, 12) + '…' : br.label;
      svg += `<text x="20" y="${br.sub ? br.y + br.h / 2 - 3 : br.y + br.h / 2 + 4}" font-size="11.5" font-weight="700" fill="var(--foreground)">${esc(gLabel)}</text>`;
      if (br.sub) {
        svg += `<text x="20" y="${br.y + br.h / 2 + 11}" font-size="10" fill="var(--muted-foreground)">${esc(br.sub)}</text>`;
      }
      svg += `</g>`;
    });

    laneRects.forEach(lr => {
      const mid = lr.y + lr.h / 2;
      const shortTitle = lr.title.length > 20 ? lr.title.slice(0, 19) + '…' : lr.title;
      svg += `<g class="lane-bg" data-lane="${esc(lr.laneId)}">`;
      svg += `<rect x="${groupColW + 1}" y="${lr.y - 3}" width="${W - groupColW - 1}" height="${lr.h + 6}" fill="color-mix(in srgb, var(--primary) 7%, transparent)" opacity="0"/>`;
      svg += `<line x1="${leftW}" y1="${lr.y + lr.h + 5}" x2="${W}" y2="${lr.y + lr.h + 5}" stroke="var(--border)" stroke-opacity="0.35" stroke-dasharray="2 4" stroke-width="0.75"/>`;
      svg += `</g>`;
      svg += `<g class="lane-trigger" data-lane="${esc(lr.laneId)}">`;
      svg += `<rect x="${groupColW + 2}" y="${lr.y - 2}" width="${accColW - 4}" height="${lr.h + 4}" rx="4" fill="transparent"/>`;
      svg += `<circle cx="${groupColW + 12}" cy="${mid}" r="3.5" fill="${lr.color}"/>`;
      svg += `<text x="${groupColW + 21}" y="${mid + 4}" font-size="11" font-weight="500" fill="var(--foreground)">${esc(shortTitle)}</text>`;
      svg += `</g>`;
    });

    ribbons.forEach((r, ri) => {
      svg += `<path class="sankey-link" data-p="${esc(period.id)}" data-ri="${ri}" data-src-lane="${esc(r.srcLane)}" data-dst-lane="${esc(r.dstLane)}" d="${r.path}" fill="${r.color}" fill-opacity="0.36" stroke="${r.color}" stroke-opacity="0.16" stroke-width="0.6"/>`;
    });

    activeNodes.forEach(nd => {
      svg += `<rect class="sankey-node" data-lane="${esc(nd.laneId)}" x="${nd.x}" y="${nd.y}" width="${nodeW}" height="${nd.h}" rx="3" fill="${nd.color}"/>`;
      const amtText = fmtMoney(nd.amount, nd.currency, true);
      const pillW = Math.max(54, Math.min(92, amtText.length * 7.1 + 14));
      const pillH = 19;
      const py = nd.y + nd.h / 2 - pillH / 2;
      const px = nd.x + nodeW + 5;
      svg += `<g class="node-label" data-lane="${esc(nd.laneId)}">`;
      svg += `<rect x="${px}" y="${py}" width="${pillW}" height="${pillH}" rx="4" fill="var(--card)" fill-opacity="0.72" stroke="var(--border)" stroke-opacity="0.55" stroke-width="0.75"/>`;
      svg += `<text x="${px + pillW / 2}" y="${py + 13}" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--foreground)">${esc(amtText)}</text>`;
      svg += `</g>`;
    });

    svg += `</svg>`;
    return { svg, ribbons };
  }

  function renderDonut(code, total, shares) {
    const r = 38;
    const circ = 2 * Math.PI * r;
    let accPct = 0;
    const slices = shares.map(s => {
      const len = (s.pct / 100) * circ;
      const offset = -accPct * circ / 100;
      accPct += s.pct;
      return `<circle cx="52" cy="52" r="${r}" fill="none" stroke="${s.color}" stroke-width="15" stroke-dasharray="${Math.max(0, len - 1).toFixed(2)} ${circ.toFixed(2)}" stroke-dashoffset="${offset.toFixed(2)}" transform="rotate(-90 52 52)"><title>${esc(s.label)}: ${esc(fmtMoney(s.amount, code, false))} (${s.pct.toFixed(1)}%)</title></circle>`;
    }).join('');
    return `<div class="donut-wrap"><svg viewBox="0 0 104 104" width="104" height="104">
      <circle cx="52" cy="52" r="${r}" fill="none" stroke="var(--border)" stroke-opacity="0.35" stroke-width="15"/>
      ${slices}
      <text x="52" y="50" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--foreground)">${esc(fmtMoney(total, code, true))}</text>
      <text x="52" y="63" text-anchor="middle" font-size="9" fill="var(--muted-foreground)">${esc(code)}</text>
    </svg></div>`;
  }

  function renderSharesCard(period) {
    const entries = Object.entries(period.group_shares_by_currency || {});
    if (!entries.length) {
      return '';
    }
    const blocks = entries.map(([code, shares]) => {
      const total = (period.totals_by_currency && period.totals_by_currency[code]) || 0;
      const rows = shares.map(s => `<div class="foot-row" title="${esc(s.label)}: ${esc(fmtMoney(s.amount, code, false))}">
        <span class="foot-row-left">
          <span class="dot" style="background:${s.color}"></span>
          <span class="foot-row-name">${esc(s.label)}</span>
        </span>
        <span class="foot-row-right tabular">
          <span style="color:var(--muted-foreground)">${esc(fmtMoney(s.amount, code, true))}</span>
          <strong class="pct-val">${s.pct.toFixed(0)}%</strong>
        </span>
      </div>`).join('');
      return `<div class="shares-body">
        <div class="shares-list">${rows}</div>
        ${renderDonut(code, total, shares)}
      </div>`;
    }).join('');
    return `<div class="foot-card">
      <div class="foot-head">
        <span class="foot-title">${esc(T.groupShares)}</span>
        <span class="foot-meta">${esc(fmtDateIso(period.end))}</span>
      </div>
      <div class="shares-grid">${blocks}</div>
    </div>`;
  }

  function renderOffChartCard(period) {
    const list = period.off_chart || [];
    const body = list.length
      ? `<div class="off-grid">${list.map(item => `<div class="foot-row" title="${esc(item.group_label)} · ${esc(item.label)}: ${esc(fmtMoney(item.amount, item.currency, false))}">
          <span class="foot-row-name" style="color:var(--muted-foreground)"><strong style="color:var(--foreground);font-weight:500">${esc(item.group_label)}</strong> · ${esc(item.label)}</span>
          <span class="tabular" style="font-weight:600;flex-shrink:0">${esc(fmtMoney(item.amount, item.currency, true))}</span>
        </div>`).join('')}</div>`
      : `<div class="empty-note">${esc(T.noOffChart)}</div>`;
    return `<div class="foot-card">
      <div class="foot-head">
        <span class="foot-title">${esc(T.offChart)}</span>
        <span class="foot-meta">${esc(fmtDateIso(period.end))}</span>
      </div>
      ${body}
    </div>`;
  }

  function renderAll() {
    const sc = currentScenario();
    const visible = state.periodId === 'all' ? sc.periods : sc.periods.filter(p => p.id === state.periodId);
    const root = document.getElementById('chartsRoot');
    const ribbonsByPeriod = {};

    root.innerHTML = visible.map(period => {
      const built = buildPeriodSVG(period);
      ribbonsByPeriod[period.id] = built.ribbons;
      const hasWarn = (period.annotations || []).some(a => a.level === 'warn') || (period.kpis || []).some(k => k.warn);

      const totalCells = Object.entries(period.totals_by_currency || {}).map(([code, val]) =>
        `<div class="kpi-cell">
          <span class="kpi-lbl">${esc(T.totalPrefix)} ${esc(code)}</span>
          <span class="kpi-val tabular">${esc(fmtMoney(val, code, true))}</span>
        </div>`
      ).join('');
      const kpiCells = (period.kpis || []).map(k =>
        `<div class="kpi-cell" title="${k.min !== null ? esc(T.minLabel) + ': ' + esc(fmtMoney(k.min, k.currency, false)) : ''}">
          <span class="kpi-lbl">${esc(k.label)}</span>
          <span class="kpi-val tabular" style="color:${k.warn ? 'var(--warning)' : 'var(--success)'}">${esc(fmtMoney(k.value, k.currency, true))}</span>
        </div>`
      ).join('');

      const annHtml = (period.annotations || []).length
        ? `<div class="ann-list">${period.annotations.map(a =>
            `<span class="ann-pill${a.level === 'warn' ? ' warn' : ''}">${esc(fmtDateIso(a.date))} · ${esc(a.text)}</span>`
          ).join('')}</div>`
        : '';

      return `<section class="period-card">
        <div class="period-head">
          <div>
            <div class="period-title-row">
              <h2 class="period-title">${esc(period.label)}</h2>
              <span class="period-date-pill">${esc(fmtDateIso(period.start))} – ${esc(fmtDateIso(period.end))}</span>
              ${hasWarn ? `<span class="badge-warn">${esc(T.warningBadge)}</span>` : ''}
            </div>
          </div>
          <div class="kpi-strip">${totalCells}${kpiCells}</div>
        </div>
        ${annHtml}
        <div class="chart-body scroll-thin">${built.svg}</div>
        <div class="period-foot">
          ${renderSharesCard(period)}
          ${renderOffChartCard(period)}
        </div>
      </section>`;
    }).join('');

    bindInteractions(root, ribbonsByPeriod);
  }

  function positionTooltip(ev, tip) {
    const pad = 14;
    const tw = tip.offsetWidth || 300;
    const th = tip.offsetHeight || 110;
    let x = ev.clientX + pad;
    let y = ev.clientY + pad;
    if (x + tw > window.innerWidth - 10) x = ev.clientX - tw - pad;
    if (y + th > window.innerHeight - 10) y = ev.clientY - th - pad;
    tip.style.left = Math.max(8, x) + 'px';
    tip.style.top = Math.max(8, y) + 'px';
  }

  function bindInteractions(root, ribbonsByPeriod) {
    const tip = document.getElementById('tooltip');

    function hideTooltip() {
      tip.style.display = 'none';
      root.querySelectorAll('svg.has-hover').forEach(s => s.classList.remove('has-hover'));
      root.querySelectorAll('.is-hi').forEach(x => x.classList.remove('is-hi'));
    }

    root.querySelectorAll('svg').forEach(svgEl => svgEl.addEventListener('mouseleave', hideTooltip));
    if (!window.__mlGlobalBound) {
      window.__mlGlobalBound = true;
      window.addEventListener('scroll', hideTooltip, { passive: true });
      window.addEventListener('blur', hideTooltip);
    }

    root.querySelectorAll('.sankey-link').forEach(el => {
      el.addEventListener('mouseenter', ev => {
        hideTooltip();
        const r = ribbonsByPeriod[el.dataset.p][Number(el.dataset.ri)];
        const svgEl = el.closest('svg');
        if (svgEl) svgEl.classList.add('has-hover');
        el.classList.add('is-hi');
        const amtStr = r.currency !== r.to_currency
          ? fmtMoney(r.amount, r.currency, false) + ' → ' + fmtMoney(r.to_amount, r.to_currency, false)
          : fmtMoney(r.amount, r.currency, false);
        const dateStr = r.date.includes('..')
          ? r.date.split('..').map(fmtDateIso).join(' – ')
          : fmtDateIso(r.date);
        tip.innerHTML = `<div class="tip-head"><span>${esc(dateStr)}</span><span class="tabular">${esc(amtStr)}</span></div>
          <div class="tip-route">${esc(r.srcLabel)} <span style="color:var(--muted-foreground)">→</span> ${esc(r.dstLabel)}</div>
          <div class="tip-note">${esc(r.note || '')}</div>`;
        tip.style.display = 'block';
        positionTooltip(ev, tip);
      });
      el.addEventListener('mousemove', ev => positionTooltip(ev, tip));
      el.addEventListener('mouseleave', hideTooltip);
    });

    function highlightLane(svgEl, laneId) {
      if (!svgEl) return;
      svgEl.classList.add('has-hover');
      svgEl.querySelectorAll('.lane-bg').forEach(b => b.classList.toggle('is-hi', b.dataset.lane === laneId));
      svgEl.querySelectorAll('.sankey-node').forEach(n => n.classList.toggle('is-hi', n.dataset.lane === laneId));
      svgEl.querySelectorAll('.sankey-link').forEach(l => {
        l.classList.toggle('is-hi', l.dataset.srcLane === laneId || l.dataset.dstLane === laneId);
      });
      svgEl.querySelectorAll('.node-label').forEach(lb => lb.classList.toggle('is-hi', lb.dataset.lane === laneId));
    }

    root.querySelectorAll('.lane-trigger, .sankey-node').forEach(el => {
      el.addEventListener('mouseenter', () => highlightLane(el.closest('svg'), el.dataset.lane));
      el.addEventListener('mouseleave', hideTooltip);
    });

    root.querySelectorAll('.group-drag').forEach(el => {
      el.addEventListener('pointerdown', ev => {
        ev.preventDefault();
        const svgEl = el.closest('svg');
        if (!svgEl) return;
        const srcGroup = el.dataset.group;
        el.classList.add('dragging');
        const bands = Array.from(svgEl.querySelectorAll('.group-drag')).map(g => ({
          el: g,
          id: g.dataset.group,
          y: Number(g.dataset.y),
          h: Number(g.dataset.h)
        }));
        let targetGroup = null;

        function onMove(e) {
          const rect = svgEl.getBoundingClientRect();
          const vb = svgEl.viewBox.baseVal;
          const svgY = ((e.clientY - rect.top) / rect.height) * vb.height;
          let found = null;
          bands.forEach(b => {
            const hit = svgY >= b.y && svgY <= b.y + b.h && b.id !== srcGroup;
            b.el.classList.toggle('drop-target', hit);
            if (hit) found = b.id;
          });
          targetGroup = found;
        }

        function onUp() {
          window.removeEventListener('pointermove', onMove);
          window.removeEventListener('pointerup', onUp);
          el.classList.remove('dragging');
          bands.forEach(b => b.el.classList.remove('drop-target'));
          if (targetGroup && targetGroup !== srcGroup) {
            const arr = state.groupOrder.slice();
            const fi = arr.indexOf(srcGroup);
            const ti = arr.indexOf(targetGroup);
            if (fi !== -1 && ti !== -1) {
              arr.splice(fi, 1);
              arr.splice(ti, 0, srcGroup);
              state.groupOrder = arr;
              renderAll();
            }
          }
        }

        window.addEventListener('pointermove', onMove);
        window.addEventListener('pointerup', onUp);
      });
    });
  }

  initHeader();
  renderAll();
})();
