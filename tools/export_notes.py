#!/usr/bin/env python3
"""Export railway.db note columns into notes/ as UTF-8 Markdown sources.

Existing files are never overwritten: hand-curated pilot notes stay intact.
Use --dry-run to preview without writing.
"""
import argparse
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT.parent / "Train_Name" / "database" / "railway.db"
NOTES = ROOT / "notes"

STATION_FIELDS = [
    "station_id", "name", "telecode", "pinyin_abbr", "station_grade", "status",
    "build_year", "address", "admin_org", "platform_scale", "lat", "lng",
]
LINE_FIELDS = [
    "line_id", "name", "category", "technical", "design_speed_kmh", "main_tracks",
    "electrified", "grade", "status", "passenger", "freight", "passenger_train",
    "hemu_train", "memu_train", "emu_net", "km", "km_price", "build_year",
]


def split_paras(note):
    text = re.sub(r"[ \t]*\r?\n[ \t]*", " ", note.strip())
    return [p.strip() for p in re.split(r"(?<=。)\s+", text) if p.strip()]


def fm_value(value):
    if value is None:
        return "NULL"
    return re.sub(r"\s+", " ", str(value)).strip().strip('"')


def render(table, row, fields):
    is_station = table == "stations"
    key = "station_id" if is_station else "line_id"
    id_ = int(row[key])
    out = ["---", f"type: {'station' if is_station else 'line'}", f"id: {id_}"]
    for field in fields:
        if field == key:
            continue
        out.append(f"{field}: {fm_value(row[field])}")
    out += [f"source_table: {table}", "source_db: railway.db", "links: ", "---", "",
            f"# {row['name']}{'站' if is_station else ''}", "", "## 笔记", ""]
    out += split_paras(row["note"])
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    written = skipped = 0
    for table, fields, key in (("stations", STATION_FIELDS, "station_id"),
                               ("lines", LINE_FIELDS, "line_id")):
        rows = con.execute(
            f"SELECT * FROM {table} WHERE note IS NOT NULL AND length(note)>0 ORDER BY {key}"
        ).fetchall()
        for row in rows:
            id_ = int(row[key])
            path = NOTES / table / str(id_ // 1000) / f"{id_}.md"
            if path.exists():
                skipped += 1
                continue
            paras = split_paras(row["note"])
            if args.dry_run:
                if written < 4:
                    print(f"DRY {path.relative_to(ROOT)} | note={len(row['note'])} chars, {len(paras)} paras")
                    print("    head: " + paras[0][:60])
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("w", encoding="utf-8", newline="\n") as handle:
                    handle.write(render(table, row, fields))
            written += 1
            if args.limit and written >= args.limit:
                break
        if args.limit and written >= args.limit:
            break
    con.close()
    action = "would write" if args.dry_run else "wrote"
    print(f"\n{action} {written} files; skipped {skipped} existing sources")


if __name__ == "__main__":
    main()
