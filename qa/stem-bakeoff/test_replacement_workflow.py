"""Exercise the real workflow's download gates without acquiring any assets."""

import ast
from pathlib import Path
import unittest

import yaml


WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/hepta-neuron-five-model-physical-shadow.yml"


def condition_allows(job, *, event, accepted, upstream_success=True):
    condition = job.get("if")
    if condition is None:
        return upstream_success
    condition = condition.removeprefix("${{").removesuffix("}}").strip()
    if "always()" not in condition and not upstream_success:
        return False
    expression = (
        condition.replace("github.event_name", "event")
        .replace("inputs.operator_accepted_terms", "accepted")
        .replace("always()", "True")
        .replace("&&", " and ")
        .replace("||", " or ")
    )
    tree = ast.parse(expression, mode="eval")
    allowed = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.Compare,
               ast.Eq, ast.NotEq, ast.Name, ast.Load, ast.Constant)
    if any(not isinstance(node, allowed) for node in ast.walk(tree)):
        raise AssertionError("unsupported job condition in the acceptance regression")
    if any(node.id not in {"event", "accepted"} for node in ast.walk(tree)
           if isinstance(node, ast.Name)):
        raise AssertionError("unknown context in the acceptance regression")
    return bool(eval(compile(tree, str(WORKFLOW), "eval"),
                     {"__builtins__": {}}, {"event": event, "accepted": accepted}))


class PhysicalDispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        cls.jobs = cls.workflow["jobs"]
        cls.download_jobs = {
            name: job for name, job in cls.jobs.items()
            if any("snapshot_download(" in step.get("run", "") or
                   "https://archive.ics.uci.edu/" in step.get("run", "")
                   for step in job.get("steps", []))
        }

    def test_pull_requests_cannot_download_models_or_the_archive(self):
        self.assertTrue(self.download_jobs)
        for accepted in (False, True):
            with self.subTest(accepted=accepted):
                runnable = [name for name, job in self.download_jobs.items()
                            if condition_allows(job, event="pull_request",
                                                accepted=accepted)]
                self.assertEqual(runnable, [])

    def test_dispatch_defaults_cannot_accept_terms(self):
        dispatch = self.workflow["on"].get("workflow_dispatch") or {}
        specification = dispatch.get("inputs", {}).get("operator_accepted_terms", {})
        accepted = specification.get("default", "false") == "true"
        runnable = [name for name, job in self.download_jobs.items()
                    if condition_allows(job, event="workflow_dispatch",
                                        accepted=accepted)]
        self.assertEqual(runnable, [])

    def test_explicit_acceptance_keeps_original_probe_and_replay_available(self):
        runnable = [name for name, job in self.download_jobs.items()
                    if condition_allows(job, event="workflow_dispatch", accepted=True)]
        self.assertEqual(runnable,
                         ["five-checkpoint-probes", "cross-arm-original-output-audit"])

    def test_contract_tests_remain_available_without_acceptance(self):
        self.assertTrue(condition_allows(self.jobs["physical-contracts"],
                                         event="pull_request", accepted=False))

    def test_failed_manual_probe_still_runs_the_independent_audit(self):
        self.assertTrue(condition_allows(self.jobs["cross-arm-original-output-audit"],
                                         event="workflow_dispatch", accepted=True,
                                         upstream_success=False))


if __name__ == "__main__":
    unittest.main()
