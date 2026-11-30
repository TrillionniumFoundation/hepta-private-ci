"""Original loss body and genuine bounded Torch optimizer controls on fixtures."""
import copy
from pathlib import Path
import unittest
import numpy as np
import torch
import torch.nn.functional as F
import model_source
import controlled_head_training as C


def original():
    raw = Path("OBJECTIVE_EXCERPT.py").read_bytes()
    pin = dict(bytes=193, sha256="abe692a93884740bd56018b3dd3371c173c43b402a41ef6b7e5c3b017f754566")
    namespace = dict(torch=torch, F=F, dev=torch.device("meta"))
    record = model_source.execute_definitions(raw, pin, namespace, names=("objective",))
    return namespace["objective"], record["definitions"][0]


def fixture():
    rng = np.random.default_rng(43)
    latent = rng.standard_normal((2048, 16))
    features = [(latent@rng.standard_normal((16, 64))).astype("<f4") for _ in range(3)]
    return features, np.zeros((3, 64), dtype="<f4"), rng.standard_normal((3, 16, 64)).astype("<f4")*.1


class Controls(unittest.TestCase):
    def test_complete512_uses_original_loss_and_keeps_inputs_unchanged(self):
        features, c, a = fixture()
        objective, definition = original()
        rng = torch.get_rng_state().clone()
        before = [C.digest(x) for x in [*features, c, a]]
        prefix, work = [], {}
        C.run_trial(features, c, a, objective=objective, objective_definition=definition,
            group="centers_and_heads", seed=0, budget=lambda: None,
            emit=lambda row: self.assertFalse(torch.is_grad_enabled()), prefix=prefix, work=work)
        self.assertEqual([x["step"] for x in prefix], [0, 32, 128, 512])
        self.assertEqual(work["optimizer_updates"], 512)
        self.assertEqual(work["gradient_calls_completed"], 512)
        self.assertEqual(work["head_rows_completed"], 98304)
        self.assertEqual(work["score_matrix_entries_completed"], 6291456)
        self.assertTrue(work["complete"])
        self.assertTrue(work["global_cpu_rng_restored"])
        self.assertTrue(torch.equal(rng, torch.get_rng_state()))
        self.assertEqual([C.digest(x) for x in [*features, c, a]], before)
        self.assertEqual(objective.__globals__["dev"], torch.device("meta"))
        self.assertTrue(np.any(prefix[-1]["candidate"]["heads"].view("<u4") != a.view("<u4")))
        self.assertFalse(work["original_full_training_trajectory_reproduced"])

    def test_center_and_head_factorial_protect_frozen_coordinates_at32(self):
        for group, protected, changed in (("centers_only", "heads", "centers"),
                                          ("heads_only", "centers", "heads")):
            features, c, a = fixture()
            objective, definition = original()
            prefix, work = [], {}
            def stop(row):
                if row["step"] == 32:
                    raise RuntimeError("stop after complete snapshot32")
            with torch.no_grad():
                with self.assertRaisesRegex(RuntimeError, "snapshot32"):
                    C.run_trial(features, c, a, objective=objective, objective_definition=definition,
                        group=group, seed=1, budget=lambda: None, emit=stop, prefix=prefix, work=work)
                self.assertFalse(torch.is_grad_enabled())
            self.assertEqual(work["optimizer_updates"], 32)
            self.assertFalse(work["complete"])
            expected = {"centers": c, "heads": a}
            self.assertEqual(prefix[-1]["candidate"][protected].tobytes(), expected[protected].tobytes())
            self.assertNotEqual(prefix[-1]["candidate"][changed].tobytes(), expected[changed].tobytes())
            self.assertTrue(work["global_cpu_rng_restored"])

    def test_bad_definition_and_mid_forward_failure_preserve_cost_prefix(self):
        features, c, a = fixture()
        objective, definition = original()
        bad = copy.deepcopy(definition)
        bad["definition_segment"]["sha256"] = "0"*64
        with self.assertRaises(ValueError):
            C.cpu_objective(objective, bad)
        prefix, work = [], {}
        def stop():
            if work.get("head_forward_calls_completed", 0) >= 1:
                raise TimeoutError("after first real head")
        with self.assertRaises(TimeoutError):
            C.run_trial(features, c, a, objective=objective, objective_definition=definition,
                group="centers_and_heads", seed=2, budget=stop, emit=lambda row: None,
                prefix=prefix, work=work)
        self.assertEqual(work["head_rows_completed"], 64)
        self.assertEqual(work["head_forward_calls_attempted"], 1)
        self.assertEqual(work["optimizer_updates"], 0)
        self.assertEqual([x["step"] for x in prefix], [0])
        self.assertFalse(work["complete"])
        self.assertGreater(work["body_wall_seconds"], 0)


if __name__ == "__main__":
    torch.set_num_threads(1)
    unittest.main()
