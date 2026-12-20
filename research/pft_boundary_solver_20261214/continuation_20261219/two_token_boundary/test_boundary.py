"""Independent small NumPy/mock checks; no Torch model or private input is used."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from boundary_core import run_boundary
from boundary_io import Writer
from boundary_math import construct, token_margin
from run_boundary import validate_counts

HERE = Path(__file__).resolve().parent


def protocol():
    return json.loads((HERE / "PROTOCOL.json").read_text())


class MockIdentity:
    def __init__(self, large=False):
        self.head = np.full((300, 3), 2**24 if large else 0, dtype=np.float32)
        self.buffer = np.asarray([1.0], dtype=np.float32)
        self.saved = {"parameter": {"embed_out.weight": self.head.copy()}, "buffer": {"fixed": self.buffer.copy()}}
        self.flag, self.training, self.grad = False, False, None
        self.parent_sha = self.state_sha()
        self.restorations = []

    def state_sha(self):
        return hashlib.sha256(self.head.tobytes() + self.buffer.tobytes()).hexdigest()

    def check_parent(self):
        if self.state_sha() != self.parent_sha or self.flag or self.training or self.grad is not None:
            raise ValueError("mock parent not restored")
        return True

    def restore(self, reason):
        self.head[:] = self.saved["parameter"]["embed_out.weight"]
        self.buffer[:] = self.saved["buffer"]["fixed"]
        self.flag, self.training, self.grad = False, False, None
        self.restorations.append({"reason": reason, "verified": self.check_parent()})

    def metadata(self):
        return {"mock_only": True, "restorations": self.restorations, "full_parameter_buffer_sha256": self.parent_sha}


class MockRows:
    classes = np.asarray([0, 285], dtype=np.int64)

    def __init__(self, identity):
        self.identity = identity

    def check_parent(self):
        np.testing.assert_array_equal(self.identity.head, self.identity.saved["parameter"]["embed_out.weight"])

    @contextmanager
    def install(self, proposal):
        parent = self.identity.saved["parameter"]["embed_out.weight"][self.classes].copy()
        expected = (parent.astype(np.float64) + proposal.T).astype(np.float32)
        self.identity.head[self.classes] = expected
        record = {"mock_only": True}
        try:
            yield (expected.astype(np.float64) - parent.astype(np.float64)).T.copy(), record
        finally:
            self.identity.head[self.classes] = parent
            record["restored"] = True


class MockGuard:
    def __init__(self, identity):
        self.identity, self.records = identity, []

    def check(self, classes, expected_rows, stage):
        np.testing.assert_array_equal(self.identity.head[classes].view(np.uint32), expected_rows.view(np.uint32))
        np.testing.assert_array_equal(self.identity.buffer, self.identity.saved["buffer"]["fixed"])
        record = {"stage": stage, "verified": True, "full_parameter_buffer_sha256": self.identity.state_sha()}
        self.records.append(record)
        return record


class MockObserver:
    def __init__(self, identity, failure=None, singular=False, second_wrong=False):
        self.identity, self.failure = identity, failure
        self.singular, self.second_wrong = singular, second_wrong
        self.contexts = []
        self.counts = {"stages": [], "model_invocations_started": 0, "model_invocations_returned": 0}
        for name in ("calls", "prompts", "input_token_visits"):
            for suffix in ("started", "completed"):
                self.counts[name + "_" + suffix] = 0

    def observe(self, contexts, stage):
        record = {"stage": stage, "completed": False}
        self.counts["stages"].append(record)
        self.contexts.append((stage, contexts.copy()))
        self.counts["model_invocations_started"] += 1
        for name, amount in (("calls", 1), ("prompts", len(contexts)), ("input_token_visits", contexts.size)):
            self.counts[name + "_started"] += amount
        if stage == self.failure:
            self.identity.buffer[:] = -7
            self.identity.flag, self.identity.training, self.identity.grad = True, True, object()
            raise RuntimeError("injected observation failure")
        hidden = np.zeros((len(contexts), 3), dtype=np.float32)
        hidden[:, 0 if contexts.shape[1] == 128 or self.singular else 1] = 1
        logits = hidden @ self.identity.head.T
        if stage == "candidate_greedy_2" and self.second_wrong:
            logits[:, 7] = 50
        for name, amount in (("calls", 1), ("prompts", len(contexts)), ("input_token_visits", contexts.size)):
            self.counts[name + "_completed"] += amount
        record["completed"] = True
        self.counts["model_invocations_returned"] += 1
        return {"contexts": contexts.copy(), "hidden": hidden, "logits": logits}


class BoundaryTests(unittest.TestCase):
    def exercise(self, root, **kwargs):
        p = protocol()
        identity = MockIdentity(large=kwargs.pop("large", False))
        observer = MockObserver(identity, **kwargs)
        output = Path(root) / "boundary"
        output.mkdir()
        writer = Writer(output, Path(root), p["core_output_bytes"], p["maximum_file_bytes"])
        x, panel = np.zeros((1, 128), dtype=np.int64), np.zeros((16, 128), dtype=np.int64)
        labels = np.zeros(16, dtype=np.int64)
        result, artifact = run_boundary(identity, MockRows(identity), observer, MockGuard(identity),
                                        x, panel, labels, p, writer)
        return result, artifact, identity, observer

    def test_sorted_columns_cross_prefix_and_independent_minimum_energy_oracle(self):
        h = np.asarray([[1, 2, 0], [0, 1, 1]], dtype=np.float32)
        head = (np.arange(24).reshape(8, 3) / 11).astype(np.float32)
        result, arrays = construct(h, head, [5, 1], protocol()["construction"])
        self.assertTrue(result["accepted"])
        np.testing.assert_array_equal(arrays["classes"], [1, 5])
        oracle = np.linalg.lstsq(h.astype(np.float64), arrays["C"], rcond=None)[0]
        np.testing.assert_allclose(arrays["proposal_delta"], oracle, rtol=2e-14, atol=2e-14)
        updated = head.astype(np.float64).copy()
        updated[arrays["classes"]] += arrays["proposal_delta"].T
        logits = h.astype(np.float64) @ updated.T
        for row, token in enumerate([5, 1]):
            self.assertGreaterEqual(token_margin(logits[row], token)["target_margin"], 1 - 1e-13)
        changes = h.astype(np.float64) @ arrays["proposal_delta"]
        self.assertAlmostEqual(changes[0, 0], 0, places=13)
        self.assertAlmostEqual(changes[1, 1], 0, places=13)
        null = np.asarray([-2, 1, -1], dtype=np.float64)
        np.testing.assert_array_equal(h @ null, [0, 0])
        shifted = oracle + null[:, None] @ np.asarray([[0.5, -0.25]])
        self.assertGreater(np.linalg.norm(shifted), np.linalg.norm(oracle))

    def test_rank_and_condition_rejections_do_not_solve_or_change_targets(self):
        for h, reason in (([[1, 0], [1, 0]], "gram_not_numerically_positive_definite"),
                          ([[1, 0], [0, 1e-5]], "gram_condition_limit")):
            with self.subTest(reason=reason):
                result, arrays = construct(np.asarray(h, dtype=np.float32),
                                           np.zeros((4, 2), dtype=np.float32), [3, 0], protocol()["construction"])
                self.assertFalse(result["accepted"])
                self.assertEqual((result["reason"], result["linear_solves_started"]), (reason, 0))
                np.testing.assert_array_equal(arrays["targets"], [3, 0])

    def test_full_success_counts_are_independent_of_protection_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            result, artifact, identity, observer = self.exercise(directory)
            self.assertEqual([result[key] for key in ("complete", "protocol_completed", "target_boundary_solved",
                                                      "protected_top1_preserved", "parent_restored")],
                             [True, True, True, False, True])
            self.assertEqual(result["generated_tokens"], [285, 0])
            counts = validate_counts(result, protocol())
            self.assertEqual((counts["ordinary_forwards"], counts["ordinary_prompts"],
                              counts["ordinary_input_token_visits"]), (6, 36, 4610))
            self.assertEqual(int(dict(observer.contexts)["candidate_greedy_2"][0, -1]), 285)
            self.assertEqual(len(result["candidate_protection_metrics"]["rows"]), 16)
            self.assertEqual(result["candidate_protection_metrics"]["top1_changed_count"], 16)
            self.assertTrue(identity.check_parent())
            persisted = json.loads((Path(directory) / artifact["filename"]).read_text())
            self.assertTrue(persisted["parent_restored"])

    def test_RN32_lost_margin_stops_before_any_teacher_forced_second_step(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _, identity, observer = self.exercise(directory, large=True)
            self.assertTrue(result["construction_accepted"] and result["complete"])
            self.assertFalse(result["target_boundary_solved"])
            self.assertEqual(result["generated_tokens"], [0])
            self.assertNotIn("candidate_greedy_2", dict(observer.contexts))
            self.assertEqual(result["installation"]["changed_word_count"], 0)
            counts = validate_counts(result, protocol())
            self.assertEqual((counts["ordinary_forwards"], counts["ordinary_prompts"],
                              counts["ordinary_input_token_visits"]), (5, 35, 4481))
            self.assertTrue(identity.check_parent())

    def test_wrong_second_token_is_not_eos_completion(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _, _, _ = self.exercise(directory, second_wrong=True)
            self.assertTrue(result["complete"])
            self.assertFalse(result["target_boundary_solved"] or result["stopped_on_newly_emitted_eos"])
            self.assertEqual(result["generated_tokens"], [285, 7])
            self.assertEqual(validate_counts(result, protocol())["ordinary_forwards"], 6)

    def test_construction_rejection_is_unsolved_with_no_install_or_panel(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _, _, _ = self.exercise(directory, singular=True)
            self.assertEqual((result["status"], result["complete"], result["target_boundary_solved"],
                              result["protected_top1_preserved"]), ("construction_rejected", True, False, None))
            counts = validate_counts(result, protocol())
            self.assertEqual((counts["ordinary_forwards"], counts["ordinary_input_token_visits"],
                              counts["candidate_installations"]), (2, 257, 0))

    def test_candidate_forward_failure_preserves_partial_counts_and_restores_all_mock_state(self):
        with tempfile.TemporaryDirectory() as directory:
            result, artifact, identity, _ = self.exercise(directory, failure="candidate_greedy_1")
            self.assertFalse(result["complete"] or result["protocol_completed"] or result["target_boundary_solved"])
            self.assertTrue(result["parent_restored"] and identity.check_parent())
            self.assertEqual((result["forward_counts"]["calls_started"], result["forward_counts"]["calls_completed"]), (4, 3))
            self.assertIsNone(result["protected_top1_preserved"])
            self.assertEqual(result["failure"]["stage"], "candidate_greedy_1")
            self.assertTrue((Path(directory) / artifact["filename"]).is_file())

    def test_real_sized_full_vocabulary_panel_artifact_budget_and_create_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            writer = Writer(root, root, 5 * 1024**2, 4 * 1024**2)
            values = {"logits": np.zeros((16, 50304), dtype=np.float32),
                      "hidden": np.zeros((16, 128), dtype=np.float32),
                      "contexts": np.zeros((16, 128), dtype=np.int64)}
            record = writer.arrays("panel.npz", values)
            self.assertLess(record["file_bytes"], 4 * 1024**2)
            before = (root / "panel.npz").read_bytes()
            with self.assertRaises(ValueError):
                writer.arrays("second.npz", values)
            self.assertFalse((root / "second.npz").exists())
            with self.assertRaises(FileExistsError):
                writer.json("panel.npz", {"replacement": True})
            self.assertEqual((root / "panel.npz").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
