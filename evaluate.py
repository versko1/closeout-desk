"""Compare a presence-only checklist with the evidence gate on synthetic cases."""
import copy
import json

from closeout import FIELDS, inspect

BASE = {
    "job_id": "demo-evaluation",
    "notes": [{"id": "visit", "text": "suction_pressure = 62 psi\n"
              "discharge_pressure = 212 psi\nsupply_air_temperature = 54 F"}],
}

# Labels express reviewer expectations, not results from either implementation.
CASES = [
    ("clean", "", "", True),
    ("duplicate agrees", "", "discharge_pressure = 212.0 psi", True),
    ("valid negative demo temperature", "supply_air_temperature = 54 F", "supply_air_temperature = -4 F", True),
    ("comment ignored", "supply_air_temperature = 54 F", "supply_air_temperature = 54 F\nFilter checked.", True),
    ("boundary in range", "discharge_pressure = 212 psi", "discharge_pressure = 800 psi", True),
    ("missing reading", "discharge_pressure = 212 psi", "", False),
    ("wrong unit", "discharge_pressure = 212 psi", "discharge_pressure = 212 kPa", False),
    ("number absent", "discharge_pressure = 212 psi", "discharge_pressure = not measured", False),
    ("out of demo range", "discharge_pressure = 212 psi", "discharge_pressure = 801 psi", False),
    ("conflicting values", "", "discharge_pressure = 227 psi", False),
    ("invalid alongside valid", "", "discharge_pressure = 212 kPa", False),
    ("no notes", BASE["notes"][0]["text"], "", False),
]


def case_job(remove, add):
    job = copy.deepcopy(BASE)
    if remove:
        lines = job["notes"][0]["text"].splitlines()
        job["notes"][0]["text"] = "\n".join(line for line in lines if line not in remove.splitlines())
    if add:
        job["notes"].append({"id": "followup", "text": add})
    return job


def presence_check(job):
    """Mark ready when every field name occurs left of an equals sign."""
    present = set()
    for note in job["notes"]:
        for line in note["text"].splitlines():
            field, separator, _ = line.partition("=")
            if separator:
                present.add(field.strip())
    return set(FIELDS).issubset(present)


def evaluate():
    rows = []
    for name, remove, add, expected in CASES:
        job = case_job(remove, add)
        rows.append({"scenario": name, "expected_ready": expected,
                     "presence_only": presence_check(job), "evidence_gate": inspect(job)["ready"]})
    summary = {method: {"matches": sum(r[method] == r["expected_ready"] for r in rows),
                        "false_approvals": sum(r[method] and not r["expected_ready"] for r in rows),
                        "false_blocks": sum(r["expected_ready"] and not r[method] for r in rows)}
               for method in ("presence_only", "evidence_gate")}
    return {"synthetic_cases": len(rows), "summary": summary, "cases": rows}


if __name__ == "__main__":
    result = evaluate()
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result["summary"]["evidence_gate"]["matches"] != result["synthetic_cases"]))
