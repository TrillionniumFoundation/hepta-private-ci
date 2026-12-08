"""Fixed-cohort accounting and no-retry failure tests; no program execution."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .continual_software_policy import ARMS
from .continual_software_run import metrics, run


def plan_fixture():
    return dict(protocol=dict(tasks=[dict(task_id=f"task_{i:02d}", phase=phase) for i, phase in enumerate(
        ["seed_old"]*4+["adapt_new"]*4+["transfer_new"]*4+["retain_old"]*4)],
        limits=dict(total_wall_seconds=300, state_worker_timeout_seconds=60)))


class ContinuedRunTests(unittest.TestCase):
    def test_missing_outcomes_remain_in_full_planned_denominator(self):
        plan = plan_fixture()
        report = dict(task_id="task_08", selected={arm: dict(result="pass") for arm in ARMS})
        result = metrics(plan, [report])
        self.assertEqual(result["phases"]["transfer_new"]["adaptive_memory"],
                         dict(planned_tasks=4, resolved_tasks=1, failures=0, passes=1, unknown=3, failure_count_interval=[0, 3]))
        self.assertEqual(result["paired_transfer_tasks"]["public_analysis"],
                         dict(adaptive_wins=0, adaptive_losses=0, ties=1, unknown=3))

    def test_paired_control_comparison_does_not_hide_stronger_ordinary_method(self):
        reports = []
        for i in range(8, 12):
            states = dict(adaptive_memory="pass", frozen_memory="failure", no_history="failure", public_analysis="pass")
            if i == 9:
                states["adaptive_memory"] = "failure"
            reports.append(dict(task_id=f"task_{i:02d}", selected={arm: dict(result=value) for arm, value in states.items()}))
        result = metrics(plan_fixture(), reports)
        self.assertEqual(result["paired_transfer_tasks"]["frozen_memory"],
                         dict(adaptive_wins=3, adaptive_losses=0, ties=1, unknown=0))
        self.assertEqual(result["paired_transfer_tasks"]["public_analysis"],
                         dict(adaptive_wins=0, adaptive_losses=1, ties=3, unknown=0))

    def test_duplicate_foreign_or_implicit_event_labels_are_rejected(self):
        plan = plan_fixture()
        report = dict(task_id="task_08", selected={arm: dict(result="pass") for arm in ARMS})
        with self.assertRaises(ValueError):
            metrics(plan, [report, report])
        with self.assertRaises(ValueError):
            metrics(plan, [dict(report, task_id="foreign")])
        wrong = deepcopy(report)
        wrong["selected"]["adaptive_memory"]["result"] = False
        with self.assertRaises(ValueError):
            metrics(plan, [wrong])

    def test_original_failed_worker_is_not_retried_or_reported_as_complete_budget(self):
        failure = dict(status="FAILED", returncode=None, actual_child_created=False, child_pid=None, waited_child_cpu_ns=0)
        with tempfile.TemporaryDirectory() as temporary, \
             patch("experiments.verification_cell_verify1.continual_software_run.make_plan", return_value=plan_fixture()), \
             patch("experiments.verification_cell_verify1.continual_software_run.dispatch", return_value=(failure, "a"*64)) as dispatch:
            output = Path(temporary)/"original-once"
            summary = run(output)
            result = json.loads((output/"RESULT.json").read_bytes())
            dispatch.assert_called_once()
            self.assertEqual((summary["status"], summary["primary"]), ("BOUNDARY_FAILURE", "UNRESOLVED"))
            self.assertEqual(result["not_declared_stages"], 32)
            self.assertIsNone(result["actual_solve_invocations"])
            self.assertTrue(all(c["counterfactual_total_cpu_ns"] is None for c in result["arm_costs"].values()))
            with self.assertRaises(FileExistsError):
                run(output)
            dispatch.assert_called_once()


if __name__ == "__main__":
    unittest.main()
