import unittest

from evaluate import evaluate


class EvaluationTests(unittest.TestCase):
    def test_presence_only_approves_some_bad_jobs_that_gate_rejects(self):
        report = evaluate()
        self.assertEqual(report["synthetic_cases"], 12)
        self.assertEqual(report["summary"]["presence_only"]["false_approvals"], 5)
        self.assertEqual(report["summary"]["evidence_gate"],
                         {"matches": 12, "false_approvals": 0, "false_blocks": 0})
