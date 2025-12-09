#!/usr/bin/env python3
"""Single-use CSV multiplier for the project's single dataset.

This script is intentionally minimal and hard-coded to the one CSV
in this repository. It creates a backup of the original file at
`<file>.bak` and overwrites the original CSV with every numeric
cell multiplied by 1000. The header row is left unchanged.

Run this by invoking the script directly from the project root:
  python scripts/usda-ers/process_csv.py
or by calling the venv python directly:
  ./.venv/bin/python scripts/usda-ers/process_csv.py
"""
import csv
import shutil
import tempfile
from pathlib import Path


CSV_PATH = Path("input-data/usda-ers-data/inflation-adj-mt-farm-income-wealth-stats-08-24.csv")
BACKUP_SUFFIX = ".bak"
FACTOR = 1000


def _try_parse(s: str):
    if s is None:
        return None
    s = s.strip()
    if s == "":
        return None
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1]
    s2 = s.replace(",", "")
    try:
        if "." in s2:
            v = float(s2)
        else:
            v = int(s2)
        if neg:
            v = -v
        return float(v)
    except Exception:
        return None


def _format(orig: str, val: float) -> str:
    # simple formatting: if original had a decimal point, keep decimals
    # otherwise output integer if possible
    if orig is None:
        return ""
    s = orig.strip()
    if s == "":
        return ""
    if "." in s:
        dec = len(s.split(".")[-1])
        return f"{val:.{dec}f}"
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    return str(val)


def main():
    path = CSV_PATH
    if not path.exists():
        raise SystemExit(f"CSV not found: {path}")

    bak = path.with_suffix(path.suffix + BACKUP_SUFFIX)
    shutil.copy2(path, bak)

    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    Path(tmp).write_text("")

    with path.open(newline="", encoding="utf-8") as inf, open(tmp, "w", newline="", encoding="utf-8") as outf:
        reader = csv.reader(inf)
        writer = csv.writer(outf)
        all_rows = []
        for i, row in enumerate(reader):
            if i == 0:
                writer.writerow(row)
                all_rows.append(row)
                continue
            new = []
            for cell in row:
                parsed = _try_parse(cell)
                if parsed is None:
                    new.append(cell)
                else:
                    newval = parsed * FACTOR
                    new.append(_format(cell, newval))
            writer.writerow(new)
            all_rows.append(new)

    shutil.move(tmp, path)

    # --- generate split CSVs: aggregated vs individual categories ---
    aggregated_names = {
        "all commodities",
        "aquaculture",
        "poultry and eggs"
        "Animals and products",
        "meat animals",
        "miscellaneous animals and products",
        "other animals and products",
        "all other animals and products",
        "crops",
        "floriculture"
        "food grains",
        "feed crops",
        "oil crops",
        "miscellaneous oil crops",
        "fruits and nuts",
        "all other crops",
        "miscellaneous crops",
    }

    indiv_path = path.parent / "individual_categories.csv"
    aggr_path = path.parent / "aggregated_categories.csv"

    # Write the two files; keep the same header
    header = all_rows[0] if all_rows else []
    with indiv_path.open("w", newline="", encoding="utf-8") as f_ind, aggr_path.open("w", newline="", encoding="utf-8") as f_ag:
        w_ind = csv.writer(f_ind)
        w_ag = csv.writer(f_ag)
        if header:
            w_ind.writerow(header)
            w_ag.writerow(header)

        for row in all_rows[1:]:
            # row[0] = commodity name
            if not row:
                continue
            name = (row[0] or "").strip().lower()
            # normalize whitespace and trailing punctuation
            name = name.rstrip(". ")
            if name in aggregated_names:
                w_ag.writerow(row)
            else:
                w_ind.writerow(row)

    return


if __name__ == "__main__":
    main()
