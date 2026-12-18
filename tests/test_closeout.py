import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from closeout import inspect, read_json

ROOT = Path(__file__).resolve().parents[1]


class EvidenceTests(unittest.TestCase):
    def test_missing(self):
        r = inspect(read_json(ROOT / "fixtures/blocked.json"))
        self.assertFalse(r["ready"])
        self.assertEqual(r["findings"]["discharge_pressure"]["status"], "missing")

    def test_conflict_keeps_citations(self):
        refs = inspect(read_json(ROOT / "fixtures/conflict.json"))["findings"]["discharge_pressure"]
        self.assertEqual(refs["status"], "conflict")
        self.assertEqual([(e["note"], e["line"]) for e in refs["evidence"]],
                         [("followup", 1), ("repeat", 1)])

    def test_invalid_cannot_hide_behind_valid(self):
        j = read_json(ROOT / "fixtures/ready.json")
        j["notes"].append({"id":"other","text":"discharge_pressure = 5 kPa"})
        self.assertEqual(inspect(j)["findings"]["discharge_pressure"]["status"], "invalid")

    def test_agreement_keeps_all_evidence(self):
        j = read_json(ROOT / "fixtures/ready.json")
        j["notes"].append({"id":"second-check","text":"discharge_pressure = 212.0 psi"})
        r = inspect(j)
        self.assertTrue(r["ready"])
        self.assertEqual(len(r["findings"]["discharge_pressure"]["evidence"]), 2)

    def test_note_revision_binds_text(self):
        j = read_json(ROOT / "fixtures/ready.json")
        changed = copy.deepcopy(j)
        changed["notes"][0]["text"] += "\nAnother observation."
        self.assertNotEqual(inspect(j)["revision"], inspect(changed)["revision"])
        self.assertEqual(inspect(j)["revision"], inspect({"notes":j["notes"],"job_id":j["job_id"]})["revision"])

    def test_duplicate_note_id(self):
        j = read_json(ROOT / "fixtures/ready.json")
        j["notes"].append(j["notes"][0])
        with self.assertRaisesRegex(ValueError, "duplicate note"):
            inspect(j)

    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "job.json"
            p.write_text('{"job_id":"a","job_id":"b","notes":[]}')
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                read_json(p)


class CLITests(unittest.TestCase):
    def cli(self, command, fixture, *options):
        return subprocess.run([sys.executable, str(ROOT / "closeout.py"), command,
                               str(ROOT / "fixtures" / fixture), *options],
                              capture_output=True, text=True, check=False)

    def test_blocked_approval(self):
        revision = json.loads(self.cli("inspect", "blocked.json").stdout)["revision"]
        result = self.cli("approve", "blocked.json", "--reviewed-revision", revision, "--reviewer", "Demo")
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot approve", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_full_flow_and_stale_receipt(self):
        report = json.loads(self.cli("inspect", "ready.json").stdout)
        result = self.cli("approve", "ready.json", "--reviewed-revision", report["revision"], "--reviewer", "Demo")
        self.assertEqual(result.returncode, 0, result.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "approval.json"
            p.write_text(result.stdout)
            exported = self.cli("export", "ready.json", "--receipt", str(p))
            self.assertEqual(exported.returncode, 0, exported.stderr)
            self.assertEqual(json.loads(exported.stdout)["findings"]["discharge_pressure"]["value"], 212)
            stale = self.cli("export", "conflict.json", "--receipt", str(p))
            self.assertEqual(stale.returncode, 2)
            self.assertIn("changed after review", stale.stderr)
            self.assertEqual(stale.stdout, "")

    def test_approve_requires_explicit_revision(self):
        result = self.cli("approve", "ready.json", "--reviewer", "Demo")
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
