#!/usr/bin/env python3
"""Analyze USDA-ERS CSVs: sorting and growth calculations.

Reads these input files (generated previously by process_csv.py):
- `input-data/usda-ers-data/individual_categories.csv`
- `input-data/usda-ers-data/aggregated_categories.csv`

Produces outputs into `analysis/usda-ers/` (project root):
- `sorted_individual_categories.csv`
- `sorted_aggregated_categories.csv`
- `pct_growth_individual_categories.csv`
- `pct_growth_aggregated_categories.csv`
- `abs_growth_individual_categories.csv`
- `abs_growth_aggregated_categories.csv`

The script is dependency-free (only Python stdlib).
"""
from pathlib import Path
import csv
import math
from typing import List, Optional, Dict, Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_DIR = PROJECT_ROOT / "input-data" / "usda-ers-data"
OUT_DIR = PROJECT_ROOT / "analysis" / "usda-ers"
OUT_DIR.mkdir(parents=True, exist_ok=True)

FILES = {
    "individual": INPUT_DIR / "individual_categories.csv",
    "aggregated": INPUT_DIR / "aggregated_categories.csv",
}


def parse_val(s: str) -> Optional[float]:
    if s is None:
        return None
    s = s.strip()
    if s == "":
        return None
    try:
        # large integers possible, keep as float for pct calcs
        return float(s)
    except Exception:
        return None


def read_table(path: Path) -> (List[str], List[Dict[str, Any]]):
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)
    if not rows:
        return [], []
    header = rows[0]
    years = header[1:]
    data = []
    for r in rows[1:]:
        if not r:
            continue
        name = r[0]
        vals = {}
        for i, y in enumerate(years, start=1):
            vals[y] = parse_val(r[i]) if i < len(r) else None
        data.append({"commodity": name, "values": vals})
    return years, data


def write_rows(path: Path, header: List[str], rows: List[List[str]]):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow(r)


def sort_by_year(data: List[Dict[str, Any]], years: List[str], target_year: str) -> List[Dict[str, Any]]:
    def key_fn(item):
        v = item["values"].get(target_year)
        # missing values go last
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return -math.inf
        return float(v)

    return sorted(data, key=key_fn, reverse=True)


def compute_pct_growth_row(item: Dict[str, Any], years: List[str]) -> Dict[str, Any]:
    vals = item["values"]
    yoy = []
    for i in range(len(years) - 1):
        y1 = years[i]
        y2 = years[i + 1]
        v1 = vals.get(y1)
        v2 = vals.get(y2)
        if v1 is None or v2 is None or v1 == 0:
            yoy.append(None)
        else:
            yoy.append((v2 - v1) / v1 * 100.0)

    def pct_range(start_year: str, end_year: str) -> Optional[float]:
        v_start = vals.get(start_year)
        v_end = vals.get(end_year)
        if v_start is None or v_end is None or v_start == 0:
            return None
        return (v_end - v_start) / v_start * 100.0

    res = {
        "commodity": item["commodity"],
        "yoy_pct": yoy,
        "pct08_24": pct_range("2008", years[-1]),
        "pct15_24": pct_range("2015", years[-1]) if "2015" in years else None,
        "pct20_24": pct_range("2020", years[-1]) if "2020" in years else None,
    }
    return res


def compute_abs_growth_row(item: Dict[str, Any], years: List[str]) -> Dict[str, Any]:
    vals = item["values"]
    yoy = []
    for i in range(len(years) - 1):
        y1 = years[i]
        y2 = years[i + 1]
        v1 = vals.get(y1)
        v2 = vals.get(y2)
        if v1 is None or v2 is None:
            yoy.append(None)
        else:
            yoy.append(v2 - v1)

    def abs_range(start_year: str, end_year: str) -> Optional[float]:
        v_start = vals.get(start_year)
        v_end = vals.get(end_year)
        if v_start is None or v_end is None:
            return None
        return v_end - v_start

    res = {
        "commodity": item["commodity"],
        "yoy_abs": yoy,
        "abs08_24": abs_range("2008", years[-1]),
        "abs15_24": abs_range("2015", years[-1]) if "2015" in years else None,
        "abs20_24": abs_range("2020", years[-1]) if "2020" in years else None,
    }
    return res


def format_number(v: Optional[float]) -> str:
    if v is None:
        return ""
    # Use plain formatting; large numbers may be ints
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.6f}"


def process_file(kind: str, path: Path):
    years, data = read_table(path)
    if not years:
        print(f"No data in {path}")
        return

    # Determine target year (use 2025 if present, else last available)
    target_year = "2025" if "2025" in years else years[-1]

    # 1) Sorted by target year
    sorted_data = sort_by_year(data, years, target_year)
    out_sorted = OUT_DIR / f"sorted_{kind}_categories.csv"
    header = ["commodity"] + years
    sorted_rows = []
    for item in sorted_data:
        row = [item["commodity"]] + [format_number(item["values"].get(y)) for y in years]
        sorted_rows.append(row)
    write_rows(out_sorted, header, sorted_rows)

    # 2) Percent growth table
    pct_rows_all = []
    pct_header = ["commodity"] + [f"YoYpct{years[i]}-{years[i+1]}" for i in range(len(years)-1)] + [f"pctGrowth{years[0]}-{years[-1]}", f"pctGrowth2015-{years[-1]}", f"pctGrowth2020-{years[-1]}"]
    pct_entries = []
    for item in data:
        entry = compute_pct_growth_row(item, years)
        pct_entries.append(entry)

    # sort by pct15-24 descending (None => -inf)
    def pct_key(e):
        v = e.get("pct15_24")
        return float(v) if v is not None else -math.inf

    pct_entries_sorted = sorted(pct_entries, key=pct_key, reverse=True)
    for e in pct_entries_sorted:
        row = [e["commodity"]] + [format_number(x) if x is not None else "" for x in e["yoy_pct"]] + [format_number(e["pct08_24"]), format_number(e["pct15_24"]), format_number(e["pct20_24"])]
        pct_rows_all.append(row)

    out_pct = OUT_DIR / f"pct_growth_{kind}_categories.csv"
    write_rows(out_pct, pct_header, pct_rows_all)

    # 3) Absolute growth table
    abs_rows_all = []
    abs_header = ["commodity"] + [f"YoYabs{years[i]}-{years[i+1]}" for i in range(len(years)-1)] + [f"absGrowth{years[0]}-{years[-1]}", f"absGrowth2015-{years[-1]}", f"absGrowth2020-{years[-1]}"]
    abs_entries = []
    for item in data:
        abs_entries.append(compute_abs_growth_row(item, years))

    def abs_key(e):
        v = e.get("abs15_24")
        return float(v) if v is not None else -math.inf

    abs_entries_sorted = sorted(abs_entries, key=abs_key, reverse=True)
    for e in abs_entries_sorted:
        row = [e["commodity"]] + [format_number(x) if x is not None else "" for x in e["yoy_abs"]] + [format_number(e["abs08_24"]), format_number(e["abs15_24"]), format_number(e["abs20_24"])]
        abs_rows_all.append(row)

    out_abs = OUT_DIR / f"abs_growth_{kind}_categories.csv"
    write_rows(out_abs, abs_header, abs_rows_all)

    print(f"Wrote outputs for {kind} to {OUT_DIR}")


def main():
    for kind, path in FILES.items():
        if not path.exists():
            print(f"Input missing: {path}; skipping {kind}")
            continue
        process_file(kind, path)


if __name__ == "__main__":
    main()
