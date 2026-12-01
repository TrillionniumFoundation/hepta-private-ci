"""Two public interface controls; no original inputs or projected parameters.

The clone fixture mocks only recognition of its two declared input hashes. It
does not qualify the original input hashes. Serialization, whole-head equality,
nonhead protection, R0 rejection and the injected readback fault are real.
"""
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import numpy as np
import attainment as body
import data_contract as dc
import value_graph as vg
from attainment_io import encoded, pin

RECORDS = []


class Interfaces(unittest.TestCase):
    def test_public_clone_and_nonhead_readback_fault(self):
        parent = np.ones((4, 49), dtype="<f8")
        parent[3] = np.arange(49, dtype="<f8") / 64
        parent[3, 0] = -0.0
        base = dict(network=dict(w1=[[0.0]], b1=[0.0],
                    w2=parent[:, :48].tolist(), b2=parent[:, 48].tolist()),
                    protected=dict(tag=[True, None, "public manufactured fixture"]))
        q = parent[:3].copy()
        q[0, 0] += 8
        qraw, anchor = body.words(q), body.words(parent[:3])
        original_digest = body.digest
        def recognize_fixture(raw):
            if raw == anchor:
                return "2388d8ebe9f44da07f7896efb7ba7bb75b8cfcf72222f2b0e856c02ff55ace5b"
            if raw == qraw:
                return "f1150eae665868a885cd262678d5aebb98b27da4f92537ad4e512c41376572bc"
            return original_digest(raw)
        prior = dict(status="COMPLETE", component=dict(accepted=True,
                     represented_Q_sha256=recognize_fixture(qraw)),
                     artifacts={"REPRESENTED_Q.f64": pin(qraw)})
        work, faults = {}, {}
        original_read = dc.read
        def corrupted_read(path):
            observed = original_read(path)
            observed["protected"]["tag"][2] = "injected nonhead readback change"
            return observed
        with tempfile.TemporaryDirectory() as temp, patch.object(body, "digest", recognize_fixture), \
             patch.object(dc, "model_with_head", side_effect=AssertionError("old builder must stay unused")):
            good, bad = Path(temp) / "good", Path(temp) / "bad"
            good.mkdir(); bad.mkdir()
            saved, seal = body.write_clone(base, qraw, prior, good, work, lambda: None)
            self.assertEqual(body.words(saved[:3]), qraw)
            self.assertEqual(body.words(saved[3]), body.words(parent[3]))
            self.assertTrue(seal["within_B0_coordinate"])
            self.assertFalse(seal["original_R0"]["within_shared_ball"])
            self.assertFalse(seal["production_adoption"])
            self.assertEqual(work["preexisting_Q_words_copied"], 147)
            self.assertEqual(work["full_research_checkpoint_writes_completed"], 1)
            with patch.object(dc, "read", corrupted_read):
                with self.assertRaisesRegex(ArithmeticError, "nonhead"):
                    body.write_clone(base, qraw, prior, bad, faults, lambda: None)
            self.assertTrue((bad / "RESEARCH_B0_CANDIDATE.model.json.gz").is_file())
            self.assertFalse((bad / "CANDIDATE_SEAL.json").exists())
            self.assertEqual(faults["full_research_checkpoint_writes_completed"], 1)
        RECORDS.append(dict(control="clone_nonhead_fault", status="PASS",
            input_hash_recognition="mocked for public fixture only",
            full_checkpoint_writes=2, actual_R0_rejections=1, injected_nonhead_change_rejected=True,
            original_inputs=0, original_builder_calls=0, model_or_DP_calls=0))

    def test_actual_negative_policy_prefix_cannot_pass_complete_coverage(self):
        graph = dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
            states=[dict(tick=0), dict(tick=1)], order=[0, 1], initial=0,
            masks=[[True, True, False, False, True, True], [True, False, False, False, True, True]],
            terminal=[[0.0] * 6, [0.0, 0.0, 0.0, 0.0, 1.0, -1.0]],
            edges=[[[[1.0, 1, 0.0]], [], []], [[], [], []]])
        h = np.zeros((2, 49), dtype="<f8"); h[:, 48] = 1.0
        candidate = np.zeros((4, 49), dtype="<f8"); candidate[0, 48] = -1.0
        world = dict(index=7, graph=graph, H=h, scores=np.zeros((2, 6), dtype="<f8"),
                     desired=[1, 4], support=[0, 1], source_record=dict(graph_pin=pin(encoded(graph))))
        work, stages = {}, []
        before = dict(vg.WORK)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            with self.assertRaisesRegex(ValueError, "complete32/251"):
                body.evaluate_worlds(candidate, [world], output, work, lambda: None, stages.append)
            report = json.loads((output / "ATTAINMENT_7.json").read_bytes())
            self.assertFalse(report["selected_support_matches"])
            self.assertFalse(report["exact_initial_value_equals_selected_target"])
            self.assertEqual(report["exact"]["initial_delta"], dict(numerator="-1", denominator="1"))
            self.assertEqual(report["exact"]["exact_PDI_residual"], dict(numerator="0", denominator="1"))
            with np.load(output / "CANDIDATE_7.npz", allow_pickle=False) as data:
                self.assertEqual(data["actions"].tolist(), [0, 0])
                self.assertEqual(data["selected_target"].tolist(), [1, 4])
            self.assertFalse((output / "RESULT.json").exists())
        self.assertEqual(work["candidate_score_calls_completed"], 1)
        self.assertEqual(work["independent_exact_policy_DPs_completed"], 2)
        self.assertEqual(work["independent_exact_candidate_occupancy_completed"], 1)
        self.assertEqual(stages, ["CANDIDATE_WORLD_COMPLETE"])
        self.assertEqual(vg.WORK["readout_forward_calls"] - before["readout_forward_calls"], 1)
        self.assertEqual(vg.WORK["readout_forward_rows"] - before["readout_forward_rows"], 2)
        RECORDS.append(dict(control="negative_policy_incomplete_prefix", status="PASS",
            manufactured_readouts=1, manufactured_readout_rows=2, manufactured_exact_policy_DPs=2,
            manufactured_occupancy_passes=1, original_inputs=0, original_numeric_controls_repeated=0,
            incomplete_coverage_rejected=True, negative_quality_prefix_retained=True))


if __name__ == "__main__":
    started, wall = time.process_time(), time.monotonic()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Interfaces)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps(dict(schema="hepta-fixed48-attainment-public-controls-v1", controls=RECORDS,
        tests_run=result.testsRun, successful=result.wasSuccessful(), source_sha256={
            name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
            for name in ("attainment.py", "attainment_io.py", "data_contract.py", "value_graph.py",
                         "exact_dag_certificate.py", "policy_cell.py", "test_attainment.py")},
        after_imports_cpu_seconds=time.process_time() - started,
        after_imports_wall_seconds=time.monotonic() - wall,
        outer_wait_required_for_imports_and_interpreter=True), sort_keys=True), flush=True)
    raise SystemExit(0 if result.wasSuccessful() else 1)
