#!/usr/bin/env python3
"""Generate standalone interactive HTML dashboard (index.html) with weekly state tracking."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_JSON = ROOT / "data" / "fubon_funds_classified.json"
WEEKLY_HISTORY_JSON = ROOT / "data" / "weekly_history.json"
WEEKLY_TRANSITIONS_JSON = ROOT / "data" / "weekly_transitions.json"
OUT_HTML = ROOT / "index.html"

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>富邦人壽基金每週趨勢分類追蹤儀表板</title>
  <style>
    :root {
      --bg: #f8fafc;
      --card: #ffffff;
      --border: #e2e8f0;
      --fg: #0f172a;
      --muted: #64748b;
      --primary: #2563eb;
      --success: #059669;
      --warning: #d97706;
      --error: #dc2626;
      --pullback: #6366f1;
      --mixed: #64748b;
      --row-hover: #f1f5f9;
    }
    html.dark {
      --bg: #0b1120;
      --card: #111827;
      --border: #1f2937;
      --fg: #f1f5f9;
      --muted: #94a3b8;
      --primary: #60a5fa;
      --success: #34d399;
      --warning: #fbbf24;
      --error: #f87171;
      --pullback: #818cf8;
      --mixed: #94a3b8;
      --row-hover: #1e293b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 20px;
      background: var(--bg);
      color: var(--fg);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans TC", "PingFang TC", "Microsoft JhengHei", sans-serif;
      font-size: 14px;
      line-height: 1.5;
    }
    .container { max-width: 1320px; margin: 0 auto; display: flex; flex-direction: column; gap: 20px; }
    header {
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 12px;
      padding-bottom: 16px; border-bottom: 1px solid var(--border);
    }
    h1 { margin: 0; font-size: 22px; font-weight: 700; }
    .subtitle { margin: 4px 0 0; font-size: 13px; color: var(--muted); }
    .badge {
      display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px;
      border: 1px solid var(--border); background: var(--card); color: var(--muted);
    }
    .badge-primary {
      border-color: var(--primary); color: var(--primary); font-weight: 600;
    }
    .theme-btn {
      padding: 6px 12px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--card); color: var(--fg); font-size: 12px; cursor: pointer;
    }
    .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
    .kpi {
      text-align: left; padding: 16px; border-radius: 12px;
      background: var(--card); border: 1px solid var(--border); cursor: pointer;
      color: inherit; transition: border-color .15s, box-shadow .15s;
    }
    .kpi:hover { border-color: var(--primary); }
    .kpi.active { box-shadow: 0 0 0 2px var(--primary); }
    .kpi-head { display: flex; justify-content: space-between; font-size: 12px; font-weight: 600; }
    .kpi-num { font-size: 28px; font-weight: 700; font-variant-numeric: tabular-nums; margin: 4px 0; display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
    .kpi-delta { font-size: 12px; font-weight: 600; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
    .kpi-desc { margin: 0; font-size: 12px; color: var(--muted); }

    .grid-2 { display: grid; grid-template-columns: 3fr 2fr; gap: 16px; }
    @media (max-width: 960px) { .grid-2 { grid-template-columns: 1fr; } }
    .panel {
      background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px;
      min-width: 0;
    }
    .panel h2 { margin: 0 0 4px; font-size: 15px; font-weight: 600; }
    .legend { display: flex; flex-wrap: wrap; gap: 12px; font-size: 12px; color: var(--muted); margin: 8px 0; }
    .dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }
    .canvas-wrap { position: relative; width: 100%; height: 320px; }
    .canvas-wrap-sm { position: relative; width: 100%; height: 220px; }
    canvas { width: 100%; height: 100%; display: block; border-radius: 8px; }
    #tooltip {
      display: none; position: absolute; z-index: 20; pointer-events: none;
      background: var(--card); border: 1px solid var(--border); border-radius: 8px;
      padding: 8px 10px; font-size: 12px; box-shadow: 0 8px 24px rgba(0,0,0,.18); max-width: 260px;
    }
    .trans-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; margin-top: 12px; }
    .trans-card {
      padding: 10px 12px; border-radius: 10px; background: var(--bg);
      border: 1px solid var(--border); font-size: 12px;
    }
    .trans-card .title { font-weight: 600; margin-bottom: 4px; }
    .trans-card .cnt { font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; }
    .trans-list { margin: 8px 0 0; padding: 0; list-style: none; font-size: 12px; }
    .trans-list li { padding: 3px 0; border-top: 1px dashed var(--border); display: flex; justify-content: space-between; gap: 6px; }

    .table-panel { padding: 0; overflow: hidden; }
    .tabs {
      display: flex; gap: 4px; overflow-x: auto; padding: 10px 16px 0;
      border-bottom: 1px solid var(--border); white-space: nowrap;
    }
    .tab-btn {
      padding: 8px 12px; background: none; border: none; border-bottom: 2px solid transparent;
      color: var(--muted); font-size: 13px; font-weight: 500; cursor: pointer;
    }
    .tab-btn.active { color: var(--fg); border-bottom-color: var(--primary); font-weight: 600; }
    .filters {
      display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
      padding: 12px 16px; background: var(--bg); border-bottom: 1px solid var(--border); font-size: 12px;
    }
    .filters input[type="text"], .filters select {
      padding: 6px 10px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--card); color: var(--fg); font-size: 12px;
    }
    .filters input[type="text"] { flex: 1; min-width: 200px; }
    .filters label { display: inline-flex; align-items: center; gap: 5px; color: var(--muted); cursor: pointer; }
    .table-wrap { width: 100%; overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    th, td { padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; }
    th { background: var(--bg); color: var(--muted); font-weight: 600; white-space: nowrap; }
    th.sortable { cursor: pointer; user-select: none; }
    th.sortable:hover { color: var(--fg); }
    td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
    tbody tr:hover { background: var(--row-hover); }
    tbody tr.hl { background: var(--row-hover); outline: 1px solid var(--primary); }
    .pos { color: var(--success); }
    .neg { color: var(--error); }
    .muted { color: var(--muted); }
    .cat-pill {
      display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 12px;
      border: 1px solid currentColor; white-space: nowrap;
    }
    .flag-pill {
      display: inline-block; margin-left: 6px; padding: 1px 6px; border-radius: 4px; font-size: 11px;
      border: 1px solid var(--warning); color: var(--warning);
    }
    .streak-pill {
      display: inline-block; padding: 1px 7px; border-radius: 6px; font-size: 11px;
      background: var(--bg); border: 1px solid var(--border); color: var(--muted); white-space: nowrap;
    }
    .changed-pill {
      border-color: var(--primary); color: var(--primary); font-weight: 600;
    }
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
    footer { font-size: 12px; color: var(--muted); padding-bottom: 8px; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <h1>富邦人壽基金每週趨勢分類追蹤</h1>
          <span id="weekBadge" class="badge badge-primary"></span>
          <span id="totalBadge" class="badge"></span>
        </div>
        <p class="subtitle">資料來源：<a href="https://invest.fubonlife.com.tw/funds/overview" target="_blank" rel="noopener" style="color:var(--primary)">富邦人壽投資標的總覽</a>（每週一 09:00 UTC+8 自動更新並留存週度快照，計算週漲跌與狀態異動）</p>
      </div>
      <button id="themeBtn" class="theme-btn">切換深色 / 淺色</button>
    </header>

    <!-- KPI Cards -->
    <section id="kpiGrid" class="kpi-grid"></section>

    <!-- Weekly Granularity Section -->
    <section class="grid-2">
      <div class="panel">
        <h2>每週刻度趨勢圖（三大核心分類檔數演變）</h2>
        <div class="legend">
          <span><span class="dot" style="background:var(--warning)"></span>跌深反彈</span>
          <span><span class="dot" style="background:var(--success)"></span>持續上漲</span>
          <span><span class="dot" style="background:var(--error)"></span>持續下跌</span>
        </div>
        <div class="canvas-wrap-sm">
          <canvas id="weeklyChart"></canvas>
        </div>
      </div>

      <div class="panel">
        <h2 id="transHeading">本週狀態異動快報（WoW Transitions）</h2>
        <p id="transSub" class="subtitle" style="margin-top:2px"></p>
        <div id="transBody"></div>
      </div>
    </section>

    <!-- Four-Quadrant Scatter Plot -->
    <section class="panel">
      <h2>全市場四象限績效散點圖（1 年報酬率 vs 1 個月報酬率）</h2>
      <div class="legend">
        <span><span class="dot" style="background:var(--warning)"></span>跌深反彈</span>
        <span><span class="dot" style="background:var(--success)"></span>持續上漲</span>
        <span><span class="dot" style="background:var(--error)"></span>持續下跌</span>
        <span><span class="dot" style="background:var(--pullback)"></span>漲多拉回</span>
        <span><span class="dot" style="background:var(--mixed)"></span>震盪分歧</span>
        <span class="muted">（點擊圓點直接定位下方標的）</span>
      </div>
      <div class="canvas-wrap">
        <canvas id="scatter"></canvas>
        <div id="tooltip"></div>
      </div>
    </section>

    <!-- Interactive Table -->
    <section class="panel table-panel">
      <div id="tabBar" class="tabs"></div>
      <div class="filters">
        <input id="q" type="text" placeholder="搜尋代碼或基金名稱（例如：印度、生技、中國、美債）..." />
        <select id="typeSel"><option value="">全部類型</option></select>
        <select id="ccySel"><option value="">全部幣別</option></select>
        <select id="rrSel">
          <option value="">全部 RR</option>
          <option value="RR5">RR5</option><option value="RR4">RR4</option>
          <option value="RR3">RR3</option><option value="RR2">RR2</option><option value="RR1">RR1</option>
        </select>
        <label><input id="onlyChanged" type="checkbox" /> 僅看本週狀態異動</label>
        <label><input id="hideMoney" type="checkbox" /> 排除貨幣型</label>
        <label><input id="hideFlags" type="checkbox" /> 隱藏暫停/清算</label>
        <span id="countLabel" class="mono muted" style="margin-left:auto"></span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>代碼</th>
              <th style="min-width:210px">標的名稱</th>
              <th>本週分類</th>
              <th>週狀態 / 連續週數</th>
              <th>類型 / 幣別</th>
              <th class="num sortable" data-col="wow_nav_pct">週漲跌 ↕</th>
              <th class="num sortable" data-col="m1">1個月 ↕</th>
              <th class="num sortable" data-col="m3">3個月 ↕</th>
              <th class="num sortable" data-col="m6">6個月 ↕</th>
              <th class="num sortable" data-col="ytd">今年以來 ↕</th>
              <th class="num sortable" data-col="y1">1年 ↕</th>
              <th style="text-align:center">RR</th>
            </tr>
          </thead>
          <tbody id="tbody"></tbody>
        </table>
      </div>
    </section>

    <footer>免責聲明：本分析係依富邦人壽官網公開歷史報酬率進行每週客觀量化追蹤，非投資建議。過去績效不代表未來表現，投資前請詳閱公開說明書。</footer>
  </div>

  <script>
    const FUNDS = __FUNDS_JSON__;
    const WEEKLY_HISTORY = __WEEKLY_HISTORY_JSON__;
    const TRANSITIONS = __WEEKLY_TRANSITIONS_JSON__;

    const CAT = {
      rebound: { label: '跌深反彈', varName: '--warning', desc: '1M > 0% 且 1Y 或 YTD < 0%' },
      uptrend: { label: '持續上漲', varName: '--success', desc: '1M / 3M / 6M / YTD / 1Y 五期全正' },
      downtrend: { label: '持續下跌', varName: '--error', desc: '1M / 3M / 6M / YTD / 1Y 五期全負' },
      pullback: { label: '漲多拉回（對照）', varName: '--pullback', desc: '1Y > 0% 但 1M / 3M / 6M 全負' },
      mixed: { label: '震盪分歧', varName: '--mixed', desc: '短中長期正負交錯' },
      incomplete: { label: '資料不足 / 暫停', varName: '--muted', desc: '暫停交易或成立未滿一年' }
    };

    if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
      document.documentElement.classList.add('dark');
    }

    const latestWeek = WEEKLY_HISTORY[WEEKLY_HISTORY.length - 1];
    document.getElementById('weekBadge').textContent = `${latestWeek.week_id} · 基準日 ${latestWeek.as_of_date}`;
    document.getElementById('totalBadge').textContent = `追蹤 ${latestWeek.total_funds} 檔 · 已累積 ${WEEKLY_HISTORY.length} 週快照`;

    const fmtDelta = (d) => {
      if (WEEKLY_HISTORY.length < 2) return '<span class="kpi-delta muted">基準週</span>';
      if (d > 0) return `<span class="kpi-delta pos">WoW +${d}</span>`;
      if (d < 0) return `<span class="kpi-delta neg">WoW ${d}</span>`;
      return '<span class="kpi-delta muted">WoW ±0</span>';
    };

    // Render KPI cards dynamically
    const kpiGrid = document.getElementById('kpiGrid');
    ['rebound', 'uptrend', 'downtrend', 'pullback'].forEach(key => {
      const cnt = latestWeek.counts[key] || 0;
      const pct = (cnt / latestWeek.total_funds * 100).toFixed(1);
      const btn = document.createElement('button');
      btn.className = 'kpi';
      btn.dataset.kpi = key;
      btn.innerHTML = `
        <div class="kpi-head"><span style="color:var(${CAT[key].varName})">${CAT[key].label}</span><span class="muted">${pct}%</span></div>
        <div class="kpi-num">${cnt} <span style="font-size:12px;font-weight:400" class="muted">檔</span> ${fmtDelta(latestWeek.deltas[key] || 0)}</div>
        <p class="kpi-desc">${CAT[key].desc}</p>`;
      kpiGrid.appendChild(btn);
    });

    // Render Tabs dynamically
    const tabBar = document.getElementById('tabBar');
    ['rebound', 'uptrend', 'downtrend', 'pullback', 'mixed', 'incomplete', 'all'].forEach(key => {
      const btn = document.createElement('button');
      btn.className = 'tab-btn';
      btn.dataset.tab = key;
      const cnt = key === 'all' ? latestWeek.total_funds : (latestWeek.counts[key] || 0);
      const label = key === 'all' ? '全部標的' : CAT[key].label;
      btn.textContent = `${label} (${cnt})`;
      tabBar.appendChild(btn);
    });

    // Render Weekly Transitions Panel
    const transSub = document.getElementById('transSub');
    const transBody = document.getElementById('transBody');
    if (TRANSITIONS.is_baseline) {
      transSub.textContent = `目前為首週基準快照（${TRANSITIONS.week_id}）。下週自動更新後，將立即呈現各基金的跨週狀態轉換訊號。`;
      transBody.innerHTML = `
        <div class="trans-grid">
          <div class="trans-card"><div class="title" style="color:var(--warning)">持續下跌 → 跌深反彈</div><div class="cnt muted">—</div><div class="muted">底部轉強訊號</div></div>
          <div class="trans-card"><div class="title" style="color:var(--success)">跌深反彈 → 持續上漲</div><div class="cnt muted">—</div><div class="muted">翻多確認訊號</div></div>
          <div class="trans-card"><div class="title" style="color:var(--error)">新進持續下跌</div><div class="cnt muted">—</div><div class="muted">弱勢警示訊號</div></div>
          <div class="trans-card"><div class="title" style="color:var(--pullback)">持續上漲中斷</div><div class="cnt muted">—</div><div class="muted">高檔轉弱提醒</div></div>
        </div>`;
    } else {
      transSub.textContent = `對比 ${TRANSITIONS.prev_week_id}（${TRANSITIONS.prev_as_of_date}）→ ${TRANSITIONS.week_id}（${TRANSITIONS.as_of_date}），共 ${TRANSITIONS.total_changed} 檔狀態異動`;
      const cards = [
        { key: 'bottom_rebound', title: '持續下跌 → 跌深反彈', color: '--warning' },
        { key: 'confirmed_uptrend', title: '跌深反彈 → 持續上漲', color: '--success' },
        { key: 'new_downtrend', title: '新進持續下跌', color: '--error' },
        { key: 'uptrend_broken', title: '持續上漲中斷', color: '--pullback' }
      ];
      transBody.innerHTML = `<div class="trans-grid">${cards.map(c => {
        const list = TRANSITIONS.groups[c.key] || [];
        const top3 = list.slice(0, 3).map(x => `<li><span>${x.f_code} ${x.name.slice(0, 10)}</span><span class="mono">${x.wow_nav_pct !== null ? (x.wow_nav_pct > 0 ? '+' : '') + x.wow_nav_pct.toFixed(2) + '%' : ''}</span></li>`).join('');
        return `<div class="trans-card">
          <div class="title" style="color:var(${c.color})">${c.title}</div>
          <div class="cnt">${list.length} <span style="font-size:12px;font-weight:400" class="muted">檔</span></div>
          ${top3 ? `<ul class="trans-list">${top3}</ul>` : '<div class="muted" style="margin-top:6px">本週無異動</div>'}
        </div>`;
      }).join('')}</div>`;
    }

    const types = [...new Set(FUNDS.map(f => f.type).filter(Boolean))].sort();
    const ccys = [...new Set(FUNDS.map(f => f.ccy).filter(Boolean))].sort();
    const typeSel = document.getElementById('typeSel');
    const ccySel = document.getElementById('ccySel');
    types.forEach(t => { const o = document.createElement('option'); o.value = t; o.textContent = t; typeSel.appendChild(o); });
    ccys.forEach(c => { const o = document.createElement('option'); o.value = c; o.textContent = c; ccySel.appendChild(o); });

    const state = { tab: 'rebound', sortCol: 'm1', sortDir: 'desc', q: '', type: '', ccy: '', rr: '', onlyChanged: false, hideMoney: false, hideFlags: false, hl: null };
    const defaultSort = (tab) => tab === 'rebound' ? ['m1', 'desc'] : (tab === 'downtrend' ? ['y1', 'asc'] : ['y1', 'desc']);
    const fmt = (v) => {
      if (v === null || v === undefined) return '<span class="muted">N/A</span>';
      const cls = v > 0 ? 'pos' : (v < 0 ? 'neg' : 'muted');
      return `<span class="mono ${cls}">${v > 0 ? '+' : ''}${v.toFixed(2)}%</span>`;
    };

    function filtered() {
      const q = state.q.trim().toLowerCase();
      return FUNDS.filter(f => {
        if (state.tab !== 'all' && f.category !== state.tab) return false;
        if (state.type && f.type !== state.type) return false;
        if (state.ccy && f.ccy !== state.ccy) return false;
        if (state.rr && f.rr !== state.rr) return false;
        if (state.onlyChanged && (f.transition_type === 'unchanged' || f.transition_type === 'baseline')) return false;
        if (state.hideMoney && f.type === '貨幣市場型') return false;
        if (state.hideFlags && f.flags.length) return false;
        if (q && !(f.f_code.toLowerCase().includes(q) || f.name.toLowerCase().includes(q))) return false;
        return true;
      }).sort((a, b) => {
        const av = a[state.sortCol], bv = b[state.sortCol];
        if (av === null && bv === null) return 0;
        if (av === null) return 1;
        if (bv === null) return -1;
        return state.sortDir === 'desc' ? bv - av : av - bv;
      });
    }

    function render() {
      const rows = filtered();
      document.getElementById('countLabel').textContent = `顯示 ${rows.length} / ${FUNDS.length} 筆`;
      const tbody = document.getElementById('tbody');
      if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="12" style="text-align:center;padding:28px" class="muted">查無符合篩選條件的標的</td></tr>';
      } else {
        tbody.innerHTML = rows.map(f => {
          const c = CAT[f.category];
          const flags = f.flags.length ? `<span class="flag-pill">${f.flags.join(' / ')}</span>` : '';
          const isChanged = f.transition_type !== 'unchanged' && f.transition_type !== 'baseline';
          const statusBadge = isChanged
            ? `<span class="streak-pill changed-pill">${f.transition_zh}</span>`
            : `<span class="streak-pill">${f.transition_type === 'baseline' ? '基準週 · 第 1 週' : `連續 ${f.streak_weeks} 週`}</span>`;
          return `<tr data-code="${f.f_code}" class="${state.hl === f.f_code ? 'hl' : ''}">
            <td class="mono" style="font-weight:600;white-space:nowrap">${f.f_code}</td>
            <td>${f.name}${flags}</td>
            <td><span class="cat-pill" style="color:var(${c.varName})">${c.label}</span></td>
            <td>${statusBadge}</td>
            <td class="muted" style="white-space:nowrap">${f.type} · ${f.ccy}</td>
            <td class="num">${fmt(f.wow_nav_pct)}</td>
            <td class="num">${fmt(f.m1)}</td>
            <td class="num">${fmt(f.m3)}</td>
            <td class="num">${fmt(f.m6)}</td>
            <td class="num">${fmt(f.ytd)}</td>
            <td class="num" style="font-weight:600">${fmt(f.y1)}</td>
            <td class="mono muted" style="text-align:center">${f.rr}</td>
          </tr>`;
        }).join('');
      }
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === state.tab));
      document.querySelectorAll('.kpi').forEach(k => k.classList.toggle('active', k.dataset.kpi === state.tab));
      drawWeeklyChart();
      drawScatter(rows);
    }

    function drawWeeklyChart() {
      const canvas = document.getElementById('weeklyChart');
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.round(rect.width * dpr);
      canvas.height = Math.round(rect.height * dpr);
      const ctx = canvas.getContext('2d');
      ctx.scale(dpr, dpr);

      const cs = getComputedStyle(document.documentElement);
      const get = k => cs.getPropertyValue(k).trim();
      const W = rect.width, H = rect.height;
      const pad = { l: 42, r: 24, t: 18, b: 30 };
      const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;

      ctx.fillStyle = get('--bg');
      ctx.fillRect(0, 0, W, H);

      const series = [
        { key: 'rebound', color: get('--warning'), label: '跌深反彈' },
        { key: 'uptrend', color: get('--success'), label: '持續上漲' },
        { key: 'downtrend', color: get('--error'), label: '持續下跌' }
      ];
      const maxVal = Math.max(20, ...WEEKLY_HISTORY.flatMap(w => series.map(s => w.counts[s.key] || 0))) * 1.15;
      const sy = v => pad.t + (1 - v / maxVal) * ph;
      const sx = idx => WEEKLY_HISTORY.length === 1 ? pad.l + pw / 2 : pad.l + (idx / (WEEKLY_HISTORY.length - 1)) * pw;

      ctx.strokeStyle = get('--border');
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 3]);
      for (let i = 0; i <= 4; i++) {
        const v = Math.round((maxVal / 4) * i);
        const y = sy(v);
        ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(pad.l + pw, y); ctx.stroke();
        ctx.fillStyle = get('--muted'); ctx.font = '12px sans-serif'; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
        ctx.fillText(String(v), pad.l - 6, y);
      }
      ctx.setLineDash([]);

      WEEKLY_HISTORY.forEach((w, idx) => {
        ctx.fillStyle = get('--muted'); ctx.font = '12px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        ctx.fillText(w.week_id, sx(idx), pad.t + ph + 8);
      });

      series.forEach(s => {
        ctx.strokeStyle = s.color;
        ctx.fillStyle = s.color;
        ctx.lineWidth = 2.2;
        if (WEEKLY_HISTORY.length > 1) {
          ctx.beginPath();
          WEEKLY_HISTORY.forEach((w, idx) => {
            const x = sx(idx), y = sy(w.counts[s.key] || 0);
            if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
          });
          ctx.stroke();
        }
        WEEKLY_HISTORY.forEach((w, idx) => {
          const val = w.counts[s.key] || 0;
          const x = sx(idx), y = sy(val);
          ctx.beginPath(); ctx.arc(x, y, 4.5, 0, Math.PI * 2); ctx.fill();
          if (idx === WEEKLY_HISTORY.length - 1) {
            ctx.font = '600 12px sans-serif';
            ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
            ctx.fillText(`${s.label} ${val}`, x + 8, y);
          }
        });
      });
    }

    let plotted = [];
    function drawScatter(activeRows) {
      const canvas = document.getElementById('scatter');
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.round(rect.width * dpr);
      canvas.height = Math.round(rect.height * dpr);
      const ctx = canvas.getContext('2d');
      ctx.scale(dpr, dpr);

      const cs = getComputedStyle(document.documentElement);
      const get = k => cs.getPropertyValue(k).trim();
      const colors = { rebound: get('--warning'), uptrend: get('--success'), downtrend: get('--error'), pullback: get('--pullback'), mixed: get('--mixed') };

      const W = rect.width, H = rect.height;
      const pad = { l: 48, r: 18, t: 22, b: 34 };
      const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
      const xMin = -30, xMax = 130, yMin = -12, yMax = 15;
      const sx = x => pad.l + ((Math.max(xMin, Math.min(xMax, x)) - xMin) / (xMax - xMin)) * pw;
      const sy = y => pad.t + (1 - (Math.max(yMin, Math.min(yMax, y)) - yMin) / (yMax - yMin)) * ph;

      ctx.fillStyle = get('--bg'); ctx.fillRect(0, 0, W, H);
      ctx.strokeStyle = get('--border'); ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
      [-20, 0, 20, 40, 60, 80, 100, 120].forEach(xv => { const x = sx(xv); ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, pad.t + ph); ctx.stroke(); });
      [-10, -5, 0, 5, 10, 15].forEach(yv => { const y = sy(yv); ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(pad.l + pw, y); ctx.stroke(); });
      ctx.setLineDash([]);

      ctx.strokeStyle = get('--muted'); ctx.lineWidth = 1.25;
      ctx.beginPath(); ctx.moveTo(sx(0), pad.t); ctx.lineTo(sx(0), pad.t + ph); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(pad.l, sy(0)); ctx.lineTo(pad.l + pw, sy(0)); ctx.stroke();

      ctx.fillStyle = get('--muted'); ctx.font = '12px sans-serif'; ctx.textAlign = 'center';
      [-20, 0, 20, 40, 60, 80, 100, 120].forEach(xv => { if (W < 420 && xv % 40 !== 0) return; ctx.fillText(xv + '%', sx(xv), H - 14); });
      ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
      [-10, -5, 0, 5, 10, 15].forEach(yv => ctx.fillText(yv + '%', pad.l - 6, sy(yv)));

      ctx.font = '600 12px sans-serif';
      ctx.textBaseline = 'top'; ctx.textAlign = 'left'; ctx.fillStyle = colors.rebound; ctx.fillText('↖ 跌深反彈', pad.l + 6, pad.t + 4);
      ctx.textAlign = 'right'; ctx.fillStyle = colors.uptrend; ctx.fillText('持續上漲 ↗', pad.l + pw - 6, pad.t + 4);
      ctx.textBaseline = 'bottom'; ctx.textAlign = 'left'; ctx.fillStyle = colors.downtrend; ctx.fillText('↙ 持續下跌', pad.l + 6, pad.t + ph - 4);
      ctx.textAlign = 'right'; ctx.fillStyle = colors.pullback; ctx.fillText('漲多拉回 ↘', pad.l + pw - 6, pad.t + ph - 4);

      ctx.fillStyle = get('--muted'); ctx.font = '12px sans-serif'; ctx.textAlign = 'center';
      ctx.fillText('1 年報酬率 (%)', pad.l + pw / 2, H - 1);

      const activeSet = new Set(activeRows.map(r => r.f_code));
      plotted = [];
      FUNDS.forEach(f => {
        if (f.y1 === null || f.m1 === null || f.category === 'incomplete') return;
        const px = sx(f.y1), py = sy(f.m1);
        const isAct = activeSet.has(f.f_code);
        const isHl = state.hl === f.f_code;
        ctx.beginPath(); ctx.arc(px, py, isHl ? 6.5 : (isAct ? 4.2 : 2.6), 0, Math.PI * 2);
        ctx.fillStyle = colors[f.category] || get('--muted');
        ctx.globalAlpha = isHl ? 1 : (isAct ? 0.85 : 0.14);
        ctx.fill();
        if (isHl) { ctx.lineWidth = 2; ctx.strokeStyle = get('--primary'); ctx.stroke(); }
        ctx.globalAlpha = 1;
        plotted.push({ x: px, y: py, f });
      });
    }

    const canvas = document.getElementById('scatter');
    const tip = document.getElementById('tooltip');
    const nearest = (mx, my) => {
      let best = null, bd = 14;
      for (const p of plotted) { const d = Math.hypot(p.x - mx, p.y - my); if (d < bd) { bd = d; best = p; } }
      return best;
    };
    canvas.addEventListener('mousemove', e => {
      const r = canvas.getBoundingClientRect();
      const hit = nearest(e.clientX - r.left, e.clientY - r.top);
      if (hit) {
        const f = hit.f;
        tip.innerHTML = `<div style="font-weight:600">${f.f_code} · ${CAT[f.category].label}</div>
          <div class="muted" style="margin:2px 0 4px">${f.name}</div>
          <div class="mono">週漲跌: ${fmt(f.wow_nav_pct)} ｜ 連續 ${f.streak_weeks} 週<br/>1M: ${fmt(f.m1)} ｜ 1Y: ${fmt(f.y1)}</div>`;
        tip.style.display = 'block';
        tip.style.left = Math.min(r.width - 250, Math.max(8, e.clientX - r.left + 12)) + 'px';
        tip.style.top = (e.clientY - r.top > r.height / 2 ? Math.max(8, e.clientY - r.top - 96) : e.clientY - r.top + 12) + 'px';
        canvas.style.cursor = 'pointer';
      } else { tip.style.display = 'none'; canvas.style.cursor = 'default'; }
    });
    canvas.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
    canvas.addEventListener('click', e => {
      const r = canvas.getBoundingClientRect();
      const hit = nearest(e.clientX - r.left, e.clientY - r.top);
      if (hit) {
        state.tab = hit.f.category;
        [state.sortCol, state.sortDir] = defaultSort(state.tab);
        state.hl = hit.f.f_code;
        render();
        const tr = document.querySelector(`tr[data-code="${hit.f.f_code}"]`);
        if (tr) tr.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    });

    const switchTab = (tab) => { state.tab = tab; state.hl = null; [state.sortCol, state.sortDir] = defaultSort(tab); render(); };
    document.querySelectorAll('.tab-btn').forEach(b => b.addEventListener('click', () => switchTab(b.dataset.tab)));
    document.querySelectorAll('.kpi').forEach(k => k.addEventListener('click', () => switchTab(k.dataset.kpi)));
    document.querySelectorAll('th.sortable').forEach(th => th.addEventListener('click', () => {
      const col = th.dataset.col;
      if (state.sortCol === col) state.sortDir = state.sortDir === 'desc' ? 'asc' : 'desc';
      else { state.sortCol = col; state.sortDir = 'desc'; }
      render();
    }));

    document.getElementById('q').addEventListener('input', e => { state.q = e.target.value; render(); });
    typeSel.addEventListener('change', e => { state.type = e.target.value; render(); });
    ccySel.addEventListener('change', e => { state.ccy = e.target.value; render(); });
    document.getElementById('rrSel').addEventListener('change', e => { state.rr = e.target.value; render(); });
    document.getElementById('onlyChanged').addEventListener('change', e => { state.onlyChanged = e.target.checked; render(); });
    document.getElementById('hideMoney').addEventListener('change', e => { state.hideMoney = e.target.checked; render(); });
    document.getElementById('hideFlags').addEventListener('change', e => { state.hideFlags = e.target.checked; render(); });
    document.getElementById('themeBtn').addEventListener('click', () => { document.documentElement.classList.toggle('dark'); render(); });
    window.addEventListener('resize', () => render());

    render();
  </script>
</body>
</html>
"""


def main() -> None:
    funds = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    weekly_history = json.loads(WEEKLY_HISTORY_JSON.read_text(encoding="utf-8"))
    transitions = json.loads(WEEKLY_TRANSITIONS_JSON.read_text(encoding="utf-8"))

    compact = [
        {
            "f_code": f["f_code"],
            "name": f["name"],
            "type": f["type"],
            "ccy": f["ccy"],
            "m1": f["m1"],
            "m3": f["m3"],
            "m6": f["m6"],
            "ytd": f["ytd"],
            "y1": f["y1"],
            "y2": f["y2"],
            "y3": f["y3"],
            "rr": f["rr"],
            "category": f["category"],
            "flags": f["flags"],
            "streak_weeks": f.get("streak_weeks", 1),
            "transition_type": f.get("transition_type", "baseline"),
            "transition_zh": f.get("transition_zh", "基準週建檔"),
            "wow_nav_pct": f.get("wow_nav_pct"),
        }
        for f in funds
    ]

    html = (
        HTML_TEMPLATE.replace("__FUNDS_JSON__", json.dumps(compact, ensure_ascii=False, separators=(",", ":")))
        .replace("__WEEKLY_HISTORY_JSON__", json.dumps(weekly_history, ensure_ascii=False, separators=(",", ":")))
        .replace("__WEEKLY_TRANSITIONS_JSON__", json.dumps(transitions, ensure_ascii=False, separators=(",", ":")))
    )
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes) with {len(compact)} funds & {len(weekly_history)} week(s)")


if __name__ == "__main__":
    main()
