#!/usr/bin/env python3
"""Parse Fubon Life fund overview Excel export and maintain weekly state history.

Reads ``data/fubon_funds_raw.xlsx``, classifies all funds into mutually
exclusive trend buckets (跌深反彈, 持續上漲, 持續下跌, 漲多拉回, 震盪分歧,
暫停交易或資料不足), archives a weekly ISO-week snapshot under
``data/history/YYYY-Www.json``, and computes week-over-week (WoW) state
transitions, consecutive streak weeks, and NAV changes.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_XLSX = ROOT / "data" / "fubon_funds_raw.xlsx"
HISTORY_DIR = ROOT / "data" / "history"
OUT_CSV = ROOT / "data" / "fubon_funds_classified.csv"
OUT_JSON = ROOT / "data" / "fubon_funds_classified.json"
OUT_WEEKLY_HISTORY = ROOT / "data" / "weekly_history.json"
OUT_WEEKLY_TRANSITIONS = ROOT / "data" / "weekly_transitions.json"

CATEGORY_LABELS = {
    "rebound": "跌深反彈",
    "uptrend": "持續上漲",
    "downtrend": "持續下跌",
    "pullback": "漲多拉回",
    "mixed": "震盪分歧",
    "incomplete": "暫停交易或資料不足",
}


def parse_float(value: str | None) -> float | None:
    text = (value or "").strip()
    if not text or text in {"N/A", "-", "--"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_date(value: str | None) -> dt.date | None:
    text = (value or "").strip()
    if not text:
        return None
    for fmt in ("%Y/%m/%d", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def read_xlsx_rows(path: Path) -> list[list[str]]:
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall("s:si", ns):
                shared_strings.append("".join(t.text or "" for t in si.findall(".//s:t", ns)))

        sheet = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        rows: list[list[str]] = []
        for row_el in sheet.findall(".//s:sheetData/s:row", ns):
            row: list[str] = []
            for cell in row_el.findall("s:c", ns):
                ref = cell.attrib.get("r", "")
                col_letters = "".join(ch for ch in ref if ch.isalpha())
                col_idx = 0
                for ch in col_letters:
                    col_idx = col_idx * 26 + (ord(ch) - ord("A") + 1)
                col_idx -= 1
                while len(row) < col_idx:
                    row.append("")

                cell_type = cell.attrib.get("t")
                val_el = cell.find("s:v", ns)
                if val_el is not None and val_el.text is not None:
                    val = shared_strings[int(val_el.text)] if cell_type == "s" else val_el.text
                else:
                    inline_el = cell.find("s:is", ns)
                    val = (
                        "".join(t.text or "" for t in inline_el.findall(".//s:t", ns))
                        if inline_el is not None
                        else ""
                    )
                row.append(val)
            rows.append(row)
    return rows


def classify_fund(fund: dict) -> str:
    keys = ("m1", "m3", "m6", "ytd", "y1")
    if any(fund[k] is None for k in keys):
        return "incomplete"
    m1, m3, m6, ytd, y1 = (fund[k] for k in keys)
    if m1 > 0 and m3 > 0 and m6 > 0 and ytd > 0 and y1 > 0:
        return "uptrend"
    if m1 < 0 and m3 < 0 and m6 < 0 and ytd < 0 and y1 < 0:
        return "downtrend"
    if m1 > 0 and (y1 < 0 or ytd < 0):
        return "rebound"
    if y1 > 0 and m1 < 0 and m3 < 0 and m6 < 0:
        return "pullback"
    return "mixed"


def infer_week_metadata(funds: list[dict]) -> tuple[str, str]:
    parsed_dates = [d for d in (parse_date(f.get("date")) for f in funds) if d is not None]
    as_of = max(parsed_dates) if parsed_dates else dt.date.today()
    iso_year, iso_week, _ = as_of.isocalendar()
    return f"{iso_year}-W{iso_week:02d}", as_of.strftime("%Y/%m/%d")


def load_and_classify(xlsx_path: Path = RAW_XLSX) -> list[dict]:
    rows = read_xlsx_rows(xlsx_path)
    header = rows[0]
    funds: list[dict] = []

    for raw in rows[1:]:
        padded = raw + [""] * max(0, len(header) - len(raw))
        rec = dict(zip(header, padded))
        f_code = rec.get("F-代碼", "").strip()
        a_code = rec.get("A-代碼", "").strip()
        if not (f_code or a_code):
            continue

        full_name = rec.get("標的名稱", "").strip()
        short_name = full_name.split("/(")[0].strip()
        flags: list[str] = []
        if "暫停交易" in full_name:
            flags.append("暫停交易")
        if "暫停申購" in full_name:
            flags.append("暫停申購")
        if "清算" in full_name:
            flags.append("即將清算")

        fund = {
            "f_code": f_code,
            "a_code": a_code,
            "name": short_name,
            "full_name": full_name,
            "type": rec.get("標的類型", "").strip(),
            "date": rec.get("日期", "").strip(),
            "nav": parse_float(rec.get("淨值")),
            "ccy": rec.get("幣別", "").strip(),
            "daily_change": parse_float(rec.get("漲跌")),
            "daily_change_pct": parse_float(rec.get("漲跌幅")),
            "ytd": parse_float(rec.get("今年以來")),
            "m1": parse_float(rec.get("一個月")),
            "m3": parse_float(rec.get("三個月")),
            "m6": parse_float(rec.get("六個月")),
            "y1": parse_float(rec.get("一年")),
            "y2": parse_float(rec.get("二年")),
            "y3": parse_float(rec.get("三年")),
            "y5": parse_float(rec.get("五年")),
            "since_inception": parse_float(rec.get("成立以來")),
            "rr": rec.get("風險報酬等級", "").strip(),
            "std_dev": parse_float(rec.get("年化標準差")),
            "sharpe": parse_float(rec.get("夏普值")),
            "beta": parse_float(rec.get("Beta係數")),
            "flags": flags,
        }
        cat = classify_fund(fund)
        fund["category"] = cat
        fund["category_zh"] = CATEGORY_LABELS[cat]
        funds.append(fund)

    return funds


def save_weekly_snapshot(
    funds: list[dict], week_id: str, as_of_date: str, history_dir: Path = HISTORY_DIR
) -> Path:
    history_dir.mkdir(parents=True, exist_ok=True)
    snap_path = history_dir / f"{week_id}.json"
    counts = Counter(f["category"] for f in funds)
    payload = {
        "week_id": week_id,
        "as_of_date": as_of_date,
        "total_funds": len(funds),
        "counts": {k: counts.get(k, 0) for k in CATEGORY_LABELS},
        "funds": {
            f["f_code"]: {
                "name": f["name"],
                "type": f["type"],
                "ccy": f["ccy"],
                "date": f["date"],
                "nav": f["nav"],
                "m1": f["m1"],
                "m3": f["m3"],
                "m6": f["m6"],
                "ytd": f["ytd"],
                "y1": f["y1"],
                "rr": f["rr"],
                "category": f["category"],
                "category_zh": f["category_zh"],
            }
            for f in funds
        },
    }
    snap_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return snap_path


def load_all_snapshots(history_dir: Path = HISTORY_DIR) -> list[dict]:
    if not history_dir.exists():
        return []
    snaps = []
    for p in sorted(history_dir.glob("*.json")):
        snaps.append(json.loads(p.read_text(encoding="utf-8")))
    snaps.sort(key=lambda s: s["week_id"])
    return snaps


def classify_transition(prev_cat: str | None, curr_cat: str) -> tuple[str, str]:
    if prev_cat is None:
        return "new_listing", f"新納編（{CATEGORY_LABELS[curr_cat]}）"
    if prev_cat == curr_cat:
        return "unchanged", "維持原狀態"
    if prev_cat == "downtrend" and curr_cat == "rebound":
        return "bottom_rebound", "持續下跌 → 跌深反彈"
    if prev_cat == "rebound" and curr_cat == "uptrend":
        return "confirmed_uptrend", "跌深反彈 → 持續上漲"
    if curr_cat == "rebound":
        return "new_rebound", f"{CATEGORY_LABELS[prev_cat]} → 跌深反彈"
    if curr_cat == "uptrend":
        return "new_uptrend", f"{CATEGORY_LABELS[prev_cat]} → 持續上漲"
    if curr_cat == "downtrend":
        return "new_downtrend", f"{CATEGORY_LABELS[prev_cat]} → 持續下跌"
    if prev_cat == "uptrend":
        return "uptrend_broken", f"持續上漲 → {CATEGORY_LABELS[curr_cat]}"
    return "other_change", f"{CATEGORY_LABELS[prev_cat]} → {CATEGORY_LABELS[curr_cat]}"


def compute_weekly_enrichment(
    funds: list[dict], snapshots: list[dict]
) -> tuple[list[dict], dict]:
    """Attach weekly streak, WoW NAV change, and state transitions to ``funds``."""
    latest_snap = snapshots[-1]
    prev_snap = snapshots[-2] if len(snapshots) >= 2 else None
    week_id = latest_snap["week_id"]
    prev_week_id = prev_snap["week_id"] if prev_snap else None

    transitions_by_type: dict[str, list[dict]] = {
        "bottom_rebound": [],
        "confirmed_uptrend": [],
        "new_rebound": [],
        "new_uptrend": [],
        "new_downtrend": [],
        "uptrend_broken": [],
        "other_change": [],
    }

    for f in funds:
        code = f["f_code"]
        curr_cat = f["category"]

        # Count consecutive weeks ending at latest_snap with the same category.
        streak = 0
        for snap in reversed(snapshots):
            rec = snap["funds"].get(code)
            if rec and rec.get("category") == curr_cat:
                streak += 1
            else:
                break

        f["week_id"] = week_id
        f["prev_week_id"] = prev_week_id
        f["streak_weeks"] = max(1, streak)

        if prev_snap is None:
            f["prev_category"] = None
            f["prev_category_zh"] = None
            f["transition_type"] = "baseline"
            f["transition_zh"] = "基準週建檔"
            f["wow_nav_pct"] = None
            continue

        prev_rec = prev_snap["funds"].get(code)
        prev_cat = prev_rec["category"] if prev_rec else None
        prev_nav = prev_rec.get("nav") if prev_rec else None

        t_type, t_zh = classify_transition(prev_cat, curr_cat)
        f["prev_category"] = prev_cat
        f["prev_category_zh"] = CATEGORY_LABELS[prev_cat] if prev_cat else None
        f["transition_type"] = t_type
        f["transition_zh"] = t_zh

        if prev_nav is not None and prev_nav > 0 and f["nav"] is not None:
            f["wow_nav_pct"] = round((f["nav"] - prev_nav) / prev_nav * 100.0, 2)
        else:
            f["wow_nav_pct"] = None

        if t_type in transitions_by_type:
            transitions_by_type[t_type].append(
                {
                    "f_code": code,
                    "name": f["name"],
                    "type": f["type"],
                    "ccy": f["ccy"],
                    "from": f["prev_category_zh"],
                    "to": f["category_zh"],
                    "wow_nav_pct": f["wow_nav_pct"],
                    "m1": f["m1"],
                    "y1": f["y1"],
                    "rr": f["rr"],
                }
            )

    # Sort each transition bucket by 1M return descending (except downtrend ascending).
    for key, items in transitions_by_type.items():
        reverse = key != "new_downtrend"
        items.sort(key=lambda x: (x["m1"] is None, -(x["m1"] or 0) if reverse else (x["m1"] or 0)))

    # Build weekly history series with WoW count deltas.
    weekly_history: list[dict] = []
    for idx, snap in enumerate(snapshots):
        prev_counts = snapshots[idx - 1]["counts"] if idx > 0 else None
        deltas = (
            {k: snap["counts"][k] - prev_counts.get(k, 0) for k in CATEGORY_LABELS}
            if prev_counts
            else {k: 0 for k in CATEGORY_LABELS}
        )
        weekly_history.append(
            {
                "week_id": snap["week_id"],
                "as_of_date": snap["as_of_date"],
                "total_funds": snap["total_funds"],
                "counts": snap["counts"],
                "deltas": deltas,
            }
        )

    transitions_summary = {
        "week_id": week_id,
        "as_of_date": latest_snap["as_of_date"],
        "prev_week_id": prev_week_id,
        "prev_as_of_date": prev_snap["as_of_date"] if prev_snap else None,
        "is_baseline": prev_snap is None,
        "total_changed": sum(len(v) for v in transitions_by_type.values()),
        "counts": {k: len(v) for k, v in transitions_by_type.items()},
        "groups": transitions_by_type,
    }
    return weekly_history, transitions_summary


def write_outputs(
    funds: list[dict], weekly_history: list[dict], transitions_summary: dict
) -> None:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(funds, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_WEEKLY_HISTORY.write_text(
        json.dumps(weekly_history, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    OUT_WEEKLY_TRANSITIONS.write_text(
        json.dumps(transitions_summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = [
        "week_id",
        "category_zh",
        "streak_weeks",
        "transition_zh",
        "wow_nav_pct",
        "f_code",
        "a_code",
        "name",
        "type",
        "ccy",
        "date",
        "nav",
        "m1",
        "m3",
        "m6",
        "ytd",
        "y1",
        "y2",
        "y3",
        "y5",
        "rr",
        "std_dev",
        "sharpe",
        "beta",
        "flags",
    ]
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for f in funds:
            row = {k: f.get(k) for k in fieldnames}
            row["flags"] = ";".join(f["flags"])
            writer.writerow(row)


def main() -> None:
    funds = load_and_classify()
    week_id, as_of_date = infer_week_metadata(funds)
    save_weekly_snapshot(funds, week_id, as_of_date)
    snapshots = load_all_snapshots()
    weekly_history, transitions_summary = compute_weekly_enrichment(funds, snapshots)
    write_outputs(funds, weekly_history, transitions_summary)

    counts = Counter(f["category_zh"] for f in funds)
    print(f"[{week_id} | as of {as_of_date}] Processed {len(funds)} funds ({len(snapshots)} weekly snapshot(s))")
    for label in CATEGORY_LABELS.values():
        cnt = counts[label]
        print(f"  {label}: {cnt} ({cnt / len(funds) * 100:.1f}%)")
    if not transitions_summary["is_baseline"]:
        print(
            f"  Weekly transitions vs {transitions_summary['prev_week_id']}: "
            f"{transitions_summary['total_changed']} changed "
            f"({transitions_summary['counts']})"
        )


if __name__ == "__main__":
    main()
