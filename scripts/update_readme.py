#!/usr/bin/env python3
"""Regenerate README.md automatically from latest weekly classification outputs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_JSON = ROOT / "data" / "fubon_funds_classified.json"
WEEKLY_HISTORY_JSON = ROOT / "data" / "weekly_history.json"
WEEKLY_TRANSITIONS_JSON = ROOT / "data" / "weekly_transitions.json"
README_PATH = ROOT / "README.md"


def fmt_pct(v: float | None) -> str:
    if v is None:
        return "N/A"
    return f"{'+' if v > 0 else ''}{v:.2f}%"


def fmt_delta(d: int, is_baseline: bool) -> str:
    if is_baseline:
        return "基準週"
    if d > 0:
        return f"+{d}"
    return str(d)


def render_table(rows: list[dict], cols: tuple[str, ...]) -> str:
    headers = {
        "f_code": "代碼",
        "name": "標的名稱",
        "meta": "類型 / 幣別",
        "streak": "狀態 / 週數",
        "wow_nav_pct": "週漲跌",
        "m1": "1個月",
        "m3": "3個月",
        "m6": "6個月",
        "ytd": "今年以來",
        "y1": "1年",
        "y2": "2年",
        "y3": "3年",
        "rr": "RR",
    }
    aligns = {
        "f_code": "---",
        "name": "---",
        "meta": "---",
        "streak": "---",
        "wow_nav_pct": "---:",
        "m1": "---:",
        "m3": "---:",
        "m6": "---:",
        "ytd": "---:",
        "y1": "---:",
        "y2": "---:",
        "y3": "---:",
        "rr": ":---:",
    }
    lines = [
        "| " + " | ".join(headers[c] for c in cols) + " |",
        "|" + "|".join(aligns[c] for c in cols) + "|",
    ]
    for f in rows:
        vals = []
        for c in cols:
            if c == "f_code":
                vals.append(f"`{f['f_code']}`")
            elif c == "name":
                name = f["name"]
                if f.get("flags"):
                    name += f" *({'/'.join(f['flags'])})*"
                vals.append(name)
            elif c == "meta":
                vals.append(f"{f['type']} / {f['ccy']}")
            elif c == "streak":
                if f.get("transition_type") not in ("unchanged", "baseline"):
                    vals.append(f"**{f['transition_zh']}**")
                else:
                    vals.append(f"連續 {f.get('streak_weeks', 1)} 週")
            elif c == "rr":
                vals.append(f["rr"])
            else:
                vals.append(fmt_pct(f.get(c)))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def main() -> None:
    funds = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    history = json.loads(WEEKLY_HISTORY_JSON.read_text(encoding="utf-8"))
    trans = json.loads(WEEKLY_TRANSITIONS_JSON.read_text(encoding="utf-8"))

    latest = history[-1]
    total = latest["total_funds"]
    counts = latest["counts"]
    deltas = latest["deltas"]
    is_base = trans["is_baseline"]

    rebound = sorted([f for f in funds if f["category"] == "rebound"], key=lambda x: -(x["m1"] or -999))[:12]
    uptrend = sorted(
        [f for f in funds if f["category"] == "uptrend" and f["type"] != "貨幣市場型"],
        key=lambda x: -(x["y1"] or -999),
    )[:12]
    downtrend = sorted([f for f in funds if f["category"] == "downtrend"], key=lambda x: (x["y1"] or 999))[:12]

    # Weekly history log table (newest first)
    hist_lines = [
        "| 週次 (ISO Week) | 基準日期 | 總檔數 | 跌深反彈 | 持續上漲 | 持續下跌 | 漲多拉回 | 震盪分歧 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for w in reversed(history[-12:]):
        wc = w["counts"]
        hist_lines.append(
            f"| `{w['week_id']}` | {w['as_of_date']} | {w['total_funds']} | "
            f"**{wc['rebound']}** | **{wc['uptrend']}** | **{wc['downtrend']}** | "
            f"{wc['pullback']} | {wc['mixed']} |"
        )

    # Weekly transitions section
    if is_base:
        trans_md = (
            f"> 本週（`{trans['week_id']}`，基準日 `{trans['as_of_date']}`）為首週基準快照。"
            "下週排程執行後，將自動比對前後兩週快照，列出 **「持續下跌 → 跌深反彈」**、"
            "**「跌深反彈 → 持續上漲」**、**「新進持續下跌」**、**「持續上漲中斷」** 及各檔 **週淨值漲跌幅（WoW）** 與 **連續維持週數**。"
        )
    else:
        sections = [
            f"對比 `{trans['prev_week_id']}`（{trans['prev_as_of_date']}）→ `{trans['week_id']}`（{trans['as_of_date']}），本週共 **{trans['total_changed']} 檔**基金發生狀態切換：\n"
        ]
        labels = [
            ("bottom_rebound", "底部轉強：持續下跌 → 跌深反彈"),
            ("confirmed_uptrend", "翻多確認：跌深反彈 → 持續上漲"),
            ("new_rebound", "新進跌深反彈（其他狀態轉入）"),
            ("new_uptrend", "新進持續上漲（其他狀態轉入）"),
            ("new_downtrend", "轉弱警示：新進持續下跌"),
            ("uptrend_broken", "漲勢中斷：離開持續上漲"),
        ]
        for key, title in labels:
            items = trans["groups"].get(key, [])
            if not items:
                continue
            top_str = "、".join(
                f"`{x['f_code']}` {x['name'][:14]}（週 {fmt_pct(x['wow_nav_pct'])} / 1M {fmt_pct(x['m1'])}）"
                for x in items[:8]
            )
            more = f" 等共 {len(items)} 檔" if len(items) > 8 else ""
            sections.append(f"- **{title}（{len(items)} 檔）**：{top_str}{more}")
        trans_md = "\n".join(sections)

    non_mm_up = sum(1 for f in funds if f["category"] == "uptrend" and f["type"] != "貨幣市場型")
    non_bond_dn = sum(1 for f in funds if f["category"] == "downtrend" and f["type"] != "債券型")

    readme = f"""# 富邦人壽基金每週趨勢分類追蹤（Fubon Life Fund Analysis）

本專案以**每週刻度（ISO Week）**自動抓取 [富邦人壽投資型保險專區－投資標的總覽](https://invest.fubonlife.com.tw/funds/overview) 全站基金數據，留存歷史週度快照，並追蹤 **跌深反彈**、**持續上漲** 與 **持續下跌** 三類基金的狀態變化、連續週數與週淨值漲跌幅（WoW）。

- **線上互動儀表板（每週自動更新）**：https://evantseng1-a11y.github.io/Fubon-Life-Fund-Dashboard/
- **最新更新週次**：`{latest['week_id']}`（淨值基準日：`{latest['as_of_date']}`，共 **{total} 檔**標的）
- **自動更新排程**：GitHub Actions 每週一 **09:00（UTC+8）** 自動抓取最新資料並重新部署網頁（亦可於 Actions 頁面手動觸發）

---

## 本週全市場結構總覽（`{latest['week_id']}`）

| 分類 | 量化判準 | 本週檔數 | 佔比 | 較上週變化 (WoW) |
|---|---|---:|---:|---:|
| **跌深反彈** | `1M > 0%`，且 `1Y < 0%` 或 `YTD < 0%` | **{counts['rebound']}** | {counts['rebound']/total*100:.1f}% | {fmt_delta(deltas['rebound'], is_base)} |
| **持續上漲** | `1M、3M、6M、YTD、1Y` 五期全為正（非貨幣 {non_mm_up} 檔） | **{counts['uptrend']}** | {counts['uptrend']/total*100:.1f}% | {fmt_delta(deltas['uptrend'], is_base)} |
| **持續下跌** | `1M、3M、6M、YTD、1Y` 五期全為負（非債券 {non_bond_dn} 檔） | **{counts['downtrend']}** | {counts['downtrend']/total*100:.1f}% | {fmt_delta(deltas['downtrend'], is_base)} |
| **漲多拉回（對照）** | `1Y > 0%`，但 `1M、3M、6M` 全為負 | **{counts['pullback']}** | {counts['pullback']/total*100:.1f}% | {fmt_delta(deltas['pullback'], is_base)} |
| **震盪分歧** | 短中長期正負交錯、無單邊趨勢 | **{counts['mixed']}** | {counts['mixed']/total*100:.1f}% | {fmt_delta(deltas['mixed'], is_base)} |
| **暫停交易 / 資料不足** | 缺乏完整 5 期報酬率 | **{counts['incomplete']}** | {counts['incomplete']/total*100:.1f}% | {fmt_delta(deltas['incomplete'], is_base)} |

---

## 每週刻度追蹤紀錄（Weekly Log）

{chr(10).join(hist_lines)}

### 本週狀態異動快報

{trans_md}

---

## 三大分類最新代表標的（`{latest['week_id']}`）

### 1. 跌深反彈（共 {counts['rebound']} 檔）— 近 1 月反彈前 12 名
{render_table(rebound, ("f_code", "name", "meta", "streak", "wow_nav_pct", "m1", "m3", "m6", "ytd", "y1", "rr"))}

### 2. 持續上漲（共 {counts['uptrend']} 檔；非貨幣型 {non_mm_up} 檔）— 近 1 年領漲前 12 名
{render_table(uptrend, ("f_code", "name", "meta", "streak", "wow_nav_pct", "m1", "m3", "m6", "ytd", "y1", "rr"))}

### 3. 持續下跌（共 {counts['downtrend']} 檔；非債券 {non_bond_dn} 檔）— 近 1 年跌幅最深前 12 名
{render_table(downtrend, ("f_code", "name", "meta", "streak", "wow_nav_pct", "m1", "m3", "m6", "ytd", "y1", "rr"))}

---

## 專案架構與自動化流程

```text
.
├── .github/workflows/weekly-update.yml   # 每週一 09:00 (UTC+8) 自動抓取、分析、建置並推送
├── index.html                            # 全 601 檔互動式儀表板（含每週趨勢圖、狀態異動與四象限圖）
├── data/
│   ├── fubon_funds_raw.xlsx              # 最新下載之富邦人壽官方 Excel
│   ├── fubon_funds_classified.csv        # 最新全體分類結果（UTF-8 BOM，含週漲跌、狀態異動與連續週數）
│   ├── fubon_funds_classified.json       # 最新全體分類 JSON
│   ├── weekly_history.json               # 各週分類檔數與較上週增減時間序列
│   ├── weekly_transitions.json           # 本週狀態轉換明細（底部轉強、翻多確認、轉弱警示等）
│   └── history/YYYY-Www.json             # 每週歷史快照歸檔
├── scripts/
│   ├── fetch_fubon.py                    # Playwright 自動下載並驗證官網最新 Excel
│   ├── analyze_funds.py                  # 計算分類、每週快照歸檔、WoW 週漲跌、連續週數與狀態異動
│   ├── build_dashboard.py                # 產出免外連 CDN 之互動式 index.html
│   └── update_readme.py                  # 自動更新本 README 報告與每週追蹤紀錄
└── README.md
```

### 手動執行完整更新

```bash
# 1. 下載富邦人壽最新 Excel（需安裝 playwright）
python3 scripts/fetch_fubon.py

# 2. 更新每週快照、狀態異動與分類數據（僅需 Python 3 標準函式庫）
python3 scripts/analyze_funds.py

# 3. 重建互動式儀表板與 README
python3 scripts/build_dashboard.py
python3 scripts/update_readme.py
```

---

> **免責聲明**：本專案係依富邦人壽官網公開歷史報酬率進行每週客觀量化追蹤，僅供研究參考，不構成任何投資建議。過去績效不代表未來表現，投資前請詳閱公開說明書並留意匯率及配息來源風險。
"""
    README_PATH.write_text(readme, encoding="utf-8")
    print(f"Updated {README_PATH} for {latest['week_id']} ({latest['as_of_date']})")


if __name__ == "__main__":
    main()
