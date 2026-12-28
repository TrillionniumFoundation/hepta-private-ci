"""Regression: prevent redundant expensive five-arm model jobs on PR events.

GitHub event/ref controls are orthogonal to the model science result.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
PHYSICAL = ROOT / ".github/workflows/hepta-e3-five-arm-original-physical.yml"
CONTRACT = ROOT / ".github/workflows/hepta-e3-five-arm-historical-contract.yml"

def physical_job(name, text):
    # Match job-level two-space headings, never nested four-space steps.
    marker = re.compile(
        r"(?ms)^  " + re.escape(name) + r":\n(.*?)(?=^  [a-z][a-z0-9-]*:|\Z)"
    )
    matches = marker.findall(text)
    if len(matches) != 1:
        raise ValueError("missing or duplicate workflow job")
    return matches[0]

class ExpensiveWorkGuard(unittest.TestCase):
    def test_physical_model_jobs_run_only_on_explicit_dispatch(self):
        raw = PHYSICAL.read_text(encoding="utf-8")
        for job in ("physical-ocr-granite", "physical-native-gemma2", "independent-five-arm-review"):
            part = physical_job(job, raw)
            self.assertTrue(part.startswith("    if: github.event_name == 'workflow_dispatch'\n"), part[:140])

    def test_pr_continues_to_run_security_contract(self):
        raw = PHYSICAL.read_text(encoding="utf-8")
        self.assertIn("  pull_request:\n", raw)
        part = physical_job("schema-and-security-contract", raw)
        self.assertIn("github.event_name == 'pull_request'", part)
        self.assertIn("test_e3_source_target_partition.py", raw)

    def test_same_branch_cancels_superseded_sha(self):
        for path, group in ((PHYSICAL, "hepta-e3-five-real"), (CONTRACT, "hepta-e3-five-arm-contract")):
            with self.subTest(path=path):
                raw = path.read_text(encoding="utf-8")
                header = raw.split("\njobs:\n", 1)[0]
                self.assertIn(
                    f"  group: {group}-${{{{ github.event_name }}}}-"
                    "${{ github.event.pull_request.head.ref || github.ref_name }}",
                    header,
                )
                self.assertIn("  cancel-in-progress: true", header)
                self.assertNotIn("github.sha", header)
                self.assertIn("  pull_request:\n", header)
                self.assertIn(
                    'branches: ["research/e3-five-arm-byte-mutation-audit-20261016"]',
                    header,
                )

    def test_independent_held_target_boundary_not_weakened(self):
        raw = PHYSICAL.read_text(encoding="utf-8")
        header, jobs = raw.split("\njobs:\n", 1)
        self.assertNotIn("HELD_SHA:", header)
        producers = (
            "schema-and-security-contract",
            "physical-ocr-granite",
            "physical-native-gemma2",
        )
        reviewers = ("independent-original-ocr-heldout", "independent-five-arm-review")
        self.assertEqual(
            set(re.findall(r"(?m)^  ([a-z][a-z0-9-]*):\n", jobs)),
            set(producers + reviewers),
        )
        for name in producers:
            self.assertNotIn("HELD_SHA:", physical_job(name, raw), name)
        for name in reviewers:
            self.assertIn("HELD_SHA:", physical_job(name, raw), name)
        ocr_review = physical_job("independent-original-ocr-heldout", raw)
        self.assertLess(
            ocr_review.index("Fetch original completed byte-pinned source predictions before targets"),
            ocr_review.index("Only now re-stage original heldout labels in separate reviewer"),
        )
        self.assertIn("e3-ocr-source-sealed-before-labels.sha256", ocr_review)
        self.assertEqual(raw.count("--predictor-source-only"), 2)
        self.assertEqual(raw.count('rm -rf -- "$RUNNER_TEMP/e3-source-cache"'), 2)

if __name__ == "__main__":
    unittest.main()
