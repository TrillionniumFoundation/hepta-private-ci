"""Mechanical ordering and replay tests; all program dispatches are replaced."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .continual_software_policy import ARMS, new_model
from .continual_software_session import checkpoint, process_task, read_stage, restore, run_stage
from .event_scoped_memory import EventScopedMemory
from .model_protocol import digest
from .source_memory_service_artifact import runtime_identity, source_manifest
from .test_continual_software_policy import receipts, task


class ContinuedSessionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.task = dict(task_id="mechanical", phase="mechanical", public=task(47))
        self.memory = EventScopedMemory("identity", "a"*64)
        self.models, self.history = {arm: new_model(arm) for arm in ARMS}, []
        self.plan = dict(sources=source_manifest(), runtime=runtime_identity(), protocol=dict(tasks=[self.task],
            learning=dict(event_memory_mode="identity", legacy_checkpoint_sha256="a"*64),
            limits=dict(per_arm_task_cpu_budget_ns=100000000, per_arm_task_wall_budget_ns=1000000000)))
        self.plan_sha, self.calls = digest(self.plan), []
        self.stages = {}
        for stage in ("probe", "full"):
            rows = receipts(self.task["public"])
            for row in rows:
                operation = digest([stage, row["operation_id"]])
                row["operation_id"] = row["origin"]["attempt_sha256"] = operation
                if stage == "probe":
                    row["checks"] = row["checks"][:2]
                    protocol = row["event"]["test_protocol"]
                    protocol["planned_check_count"] = 2
                    protocol["joint_sampling"].update(law="iid_with_replacement", replacement="with_replacement")
            admission = dict(admitted_complete_child=True, reported_solve_attempts=4 if stage == "probe" else 16,
                observations=[dict(candidate_id=digest(row["public"]), receipt=row, receipt_content_sha256=digest(row),
                                   admitted_complete_child=True) for row in rows])
            self.stages[stage] = dict(admission=admission, reference=dict(mechanical=stage),
                waited_child_cpu_ns=0, acquisition_wall_ns=0, acquisition_self_cpu_ns=0)

    def fake_stage(self, root, plan, plan_sha, task_id, stage, choices_sha=None):
        self.calls.append(stage)
        if stage == "full":
            value = json.loads((root/(task_id+"-CHOICES.json")).read_bytes())
            self.assertEqual(set(value["choices"]), set(ARMS))
            self.assertIsNotNone(choices_sha)
            self.assertEqual(len(self.memory.snapshot()["journal"]), 2)
        return deepcopy(self.stages[stage])

    def fake_choice(self, model, public, probes, journal):
        self.assertEqual(len(journal), 2)
        return dict(candidate_id=public["candidates"][0]["candidate_id"],
                    parameter_sha256=digest(model["trained_operations"]),
                    static_candidate_domain_evaluations=0, static_scalar_operations=0)

    def test_four_choices_precede_full_feedback_and_checkpoint_replays_originals(self):
        with patch("experiments.verification_cell_verify1.continual_software_session.run_stage", side_effect=self.fake_stage), \
             patch("experiments.verification_cell_verify1.continual_software_session.choose", side_effect=self.fake_choice):
            report, _ = process_task(self.root, self.plan, self.plan_sha, self.task, self.memory, self.models, self.history)
        self.assertEqual(self.calls, ["probe", "full"])
        self.assertEqual(report["known_solve_invocations"], 20)
        self.assertEqual(len(self.memory.snapshot()["journal"]), 4)
        self.assertEqual({arm: len(model["trained_operations"]) for arm, model in self.models.items()},
                         dict(adaptive_memory=2, frozen_memory=2, no_history=0, public_analysis=0))
        saved = checkpoint(self.plan, self.plan_sha, self.memory, self.models, self.history)
        def read_original(root, plan, plan_sha, task_id, stage, reference):
            return deepcopy(self.stages[stage]["admission"])
        with patch("experiments.verification_cell_verify1.continual_software_session.read_stage", side_effect=read_original):
            memory, models, history = restore(self.root, self.plan, self.plan_sha, saved, ["mechanical"])
            self.assertEqual(checkpoint(self.plan, self.plan_sha, memory, models, history), saved)
            changed = deepcopy(saved)
            changed["models"]["adaptive_memory"]["trained_operations"] = []
            with self.assertRaises(ValueError):
                restore(self.root, self.plan, self.plan_sha, changed, ["mechanical"])

    def test_input_mutation_stops_before_full_reference_can_be_obtained(self):
        def mutate(model, public, probes, journal):
            result = self.fake_choice(model, public, probes, journal)
            next(iter(probes.values()))[0]["actual"]["value"] = 999
            return result
        with patch("experiments.verification_cell_verify1.continual_software_session.run_stage", side_effect=self.fake_stage), \
             patch("experiments.verification_cell_verify1.continual_software_session.choose", side_effect=mutate):
            with self.assertRaises(ValueError):
                process_task(self.root, self.plan, self.plan_sha, self.task, self.memory, self.models, self.history)
        self.assertEqual(self.calls, ["probe"])
        self.assertFalse((self.root/"mechanical-CHOICES.json").exists())

    def test_full_stage_requires_sealed_all_arm_choices_before_draw(self):
        with patch("experiments.verification_cell_verify1.continual_software_session.draw_stage") as draw:
            with self.assertRaises(ValueError):
                run_stage(self.root, self.plan, self.plan_sha, "mechanical", "full")
            draw.assert_not_called()

    def test_stored_admission_cannot_self_declare_other_original_outputs(self):
        reference = dict(candidate_attempt_sha256=["a"*64, "b"*64], attempt_sha256="c"*64,
                         execution_sha256="d"*64, admission_sha256="e"*64)
        with patch("experiments.verification_cell_verify1.continual_software_session.admit", return_value=dict(original=1)), \
             patch("experiments.verification_cell_verify1.continual_software_session.read_exact", return_value=dict(original=2)):
            with self.assertRaises(ValueError):
                read_stage(self.root, self.plan, self.plan_sha, "mechanical", "full", reference)


if __name__ == "__main__":
    unittest.main()
