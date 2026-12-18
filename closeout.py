"""Offline evidence gate for synthetic service closeouts."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

FIELDS = {
    "suction_pressure": ("psi", 0, 300),
    "discharge_pressure": ("psi", 0, 800),
    "supply_air_temperature": ("F", -40, 180),
}
LINE = re.compile(r"\s*([a-z_]+)\s*=\s*(-?\d+(?:\.\d+)?)\s+([A-Za-z]+)\s*")
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def inspect(job):
    if not isinstance(job, dict) or set(job) != {"job_id", "notes"}:
        raise ValueError("expected an object with job_id and notes")
    job_id = job["job_id"]
    if not isinstance(job_id, str) or not NAME.fullmatch(job_id):
        raise ValueError("invalid job_id")
    if not isinstance(job["notes"], list) or len(job["notes"]) > 100:
        raise ValueError("notes must be a list of at most 100 entries")
    ids = set()
    by_field = {field: [] for field in FIELDS}
    for note in job["notes"]:
        if not isinstance(note, dict) or set(note) != {"id", "text"}:
            raise ValueError("each note must have id and text")
        ref, text = note["id"], note["text"]
        if not isinstance(ref, str) or not NAME.fullmatch(ref) or ref in ids:
            raise ValueError("invalid or duplicate note id")
        if not isinstance(text, str) or len(text) > 20000:
            raise ValueError("note text must contain at most 20000 characters")
        ids.add(ref)
        for number, raw in enumerate(text.splitlines(), 1):
            key, sep, _ = raw.strip().partition("=")
            field = key.strip()
            if not sep or field not in FIELDS:
                continue
            unit, lo, hi = FIELDS[field]
            match = LINE.fullmatch(raw)
            value = None
            if match and match[3] == unit:
                n = float(match[2])
                if lo <= n <= hi:
                    value = n
            by_field[field].append({"note": ref, "line": number, "value": value, "quote": raw.strip()})
    findings = {}
    for field, refs in by_field.items():
        vals = {r["value"] for r in refs}
        status = ("missing" if not refs else "invalid" if None in vals else
                  "conflict" if len(vals) > 1 else "verified")
        findings[field] = {"status": status, "unit": FIELDS[field][0],
                           "value": next(iter(vals)) if status == "verified" else None,
                           "evidence": refs}
    revision = hashlib.sha256(canonical({"gate_version": 1, "job": job}).encode()).hexdigest()
    return {"job_id": job_id, "revision": revision, "findings": findings,
            "ready": all(f["status"] == "verified" for f in findings.values())}


def approve(report, reviewed_revision, reviewer):
    if report["revision"] != reviewed_revision:
        raise ValueError("the job changed after review; inspect the current revision")
    if not report["ready"]:
        raise ValueError("cannot approve while readings are missing, invalid, or conflicting")
    if not isinstance(reviewer, str) or not reviewer.strip() or len(reviewer) > 100 or not reviewer.isprintable():
        raise ValueError("reviewer must be a printable name, up to 100 characters")
    return {"job_id": report["job_id"], "revision": reviewed_revision, "reviewer": reviewer.strip()}


def render(report, receipt):
    if not isinstance(receipt, dict) or set(receipt) != {"job_id", "revision", "reviewer"}:
        raise ValueError("invalid approval receipt")
    if receipt["job_id"] != report["job_id"]:
        raise ValueError("approval receipt belongs to another job")
    approve(report, receipt["revision"], receipt["reviewer"])
    return {"status": "approved", "reviewer": receipt["reviewer"], **report}


def unique_keys(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON key: {key}")
        out[key] = value
    return out


def read_json(filename):
    with Path(filename).open("rb") as stream:
        data = stream.read(2_500_001)
    if len(data) > 2_500_000:
        raise ValueError("JSON input exceeds 2.5 MB")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inspect", "approve", "export"))
    parser.add_argument("job", help="synthetic job JSON")
    parser.add_argument("--reviewed-revision", help="hash printed by inspect")
    parser.add_argument("--reviewer", help="local reviewer display name")
    parser.add_argument("--receipt", help="JSON output from approve, needed for export")
    args = parser.parse_args(argv)
    try:
        report = inspect(read_json(args.job))
        if args.command == "inspect":
            result = report
        elif args.command == "approve":
            result = approve(report, args.reviewed_revision, args.reviewer)
        else:
            if not args.receipt:
                raise ValueError("export needs an approval receipt")
            result = render(report, read_json(args.receipt))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RecursionError) as error:
        print(f"closeout: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
