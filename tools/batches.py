"""Split untranslated units into batch files and merge translated batches back.

  python batches.py split [--words N]   -> work/batches/<table>_NNN.in.json  ({"key": "english"})
  python batches.py merge               -> reads work/batches/*.out.json ({"key": "vietnamese"}), validates, merges
  python batches.py status
"""
import argparse
import json
import re
import unicodedata

from common import TRANSLATIONS, WORK, load_json, save_json
import validate

BATCHES = WORK / "batches"
TABLES = ("metadata", "text", "ui")


def entries(table):
    data = load_json(TRANSLATIONS / f"{table}.json", {})
    if table == "metadata":
        return {k: v["en"] for k, v in data.items()}, {k: v.get("vi", "") for k, v in data.items()}, data
    keys = {str(i): en for i, en in enumerate(data)}
    return keys, {str(i): data[en] for i, en in enumerate(data)}, data


def split(words_per_batch):
    BATCHES.mkdir(parents=True, exist_ok=True)
    for table in TABLES:
        source, current, _ = entries(table)
        batch, count, number = {}, 0, 0
        pending = [(k, en) for k, en in source.items() if not current[k]]

        def flush():
            nonlocal batch, count, number
            if batch:
                path = BATCHES / f"{table}_{number:03d}.in.json"
                if not path.exists() and not path.with_name(path.name.replace(".in.", ".out.")).exists():
                    path.write_text(json.dumps(batch, ensure_ascii=False, indent=1), encoding="utf-8")
                number += 1
            batch, count = {}, 0

        for key, en in pending:
            batch[key] = en
            count += len(en.split())
            if count >= words_per_batch:
                flush()
        flush()
        print(table, len(pending), "pending")


def merge():
    report = []
    for table in TABLES:
        source, current, data = entries(table)
        merged = 0
        for path in sorted(BATCHES.glob(f"{table}_*.out.json")):
            try:
                result = json.loads(path.read_text(encoding="utf-8-sig"))
            except ValueError as error:
                report.append(f"{path.name}: invalid JSON {error}")
                continue
            for key, vi in result.items():
                if key not in source or not isinstance(vi, str) or not vi.strip():
                    continue
                vi = unicodedata.normalize("NFC", vi)
                issues = validate.problems(source[key], vi)
                if issues:
                    report.append(f"{path.name} [{key}] {issues}\n   EN {source[key][:150]!r}\n   VI {vi[:150]!r}")
                    continue
                current[key] = vi
                merged += 1
        if table == "metadata":
            for key, vi in current.items():
                data[key]["vi"] = vi
        else:
            data = {source[k]: current[k] for k in source}
        save_json(TRANSLATIONS / f"{table}.json", data)
        print(table, "merged", merged)
    (WORK / "merge_report.txt").write_text("\n".join(report), encoding="utf-8")
    print(len(report), "rejected; see work/merge_report.txt")


def status():
    for table in TABLES:
        source, current, _ = entries(table)
        done = sum(1 for v in current.values() if v)
        words = sum(len(source[k].split()) for k, v in current.items() if not v)
        print(f"{table}: {done}/{len(source)} translated, {words} words left")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["split", "merge", "status"])
    parser.add_argument("--words", type=int, default=4000)
    args = parser.parse_args()
    {"split": lambda: split(args.words), "merge": merge, "status": status}[args.action]()
