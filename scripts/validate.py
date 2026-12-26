#!/usr/bin/env python3
"""Validate pipeline-run data. Read-only: never edits or fills in values."""
import csv, io, json, re, sys

FIELDS = ["run_id", "stage", "status", "duration_seconds", "version"]
STAGES = {"received", "processing", "shipped", "complete"}
STATUSES = {"open", "pending", "closed"}

def validate(text):
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    if not rows:
        return 0, ["input is empty"]
    if rows[0] != FIELDS:
        return 0, [f"header must be {','.join(FIELDS)}"]
    errors, seen = [], set()
    if len(rows) == 1:
        errors.append("input has a header but no records")
    for line, row in enumerate(rows[1:], start=2):
        if len(row) != len(FIELDS):
            errors.append(f"line {line}: expected 5 values, got {len(row)}")
            continue
        r = dict(zip(FIELDS, row))
        missing = [f for f in FIELDS if not r[f].strip()]
        errors += [f"line {line}: missing value for {f}" for f in missing]
        def bad(field, ok, rule):
            if field not in missing and not ok:
                errors.append(f"line {line}: {field} '{r[field]}' {rule}")
        bad("run_id", re.fullmatch(r"RUN-\d{4}", r["run_id"]), "must look like RUN-0001")
        bad("run_id", r["run_id"] not in seen, "is duplicated")
        bad("stage", r["stage"] in STAGES, "is not an allowed stage")
        bad("status", r["status"] in STATUSES, "is not an allowed status")
        bad("duration_seconds", re.fullmatch(r"[0-9]+", r["duration_seconds"]),
            "must be a whole number of seconds, 0 or more")
        bad("version", re.fullmatch(r"Version [1-9][0-9]*", r["version"]), "must look like 'Version 1'")
        seen.add(r["run_id"])
    return len(rows) - 1, errors

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "data/pipeline-runs.csv"
    try:
        with open(path, encoding="utf-8", newline="") as f:
            count, errors = validate(f.read())
    except (OSError, UnicodeDecodeError) as e:
        count, errors = 0, [f"cannot read input: {e}"]
    print(json.dumps({"file": path.replace("\\", "/"), "records": count,
                      "result": "FAIL" if errors else "PASS", "errors": errors}, indent=2))
    sys.exit(1 if errors else 0)
