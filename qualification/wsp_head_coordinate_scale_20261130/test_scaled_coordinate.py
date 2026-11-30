"""Independent coordinate-scale controls on the original public forward."""
import math
import sys
import unittest
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
sys.path.append(str(Path(__file__).resolve().parent.parent / "wsp_model_head_bp_20261130"))
import test_head_bp as fixture
import head_bp_scaled as scaled


class CoordinateScaleControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.HeadBPControls.setUpClass()
        cls.fixture_owner = fixture.HeadBPControls("test_fixed128_head_trial_keeps_complete_trunk_and_restores")
        cls.work_records = []
        cls.reference_updates = 0
        cls.coordinate_errors = []

    def make(self, factor):
        net, ns, sets, features = self.fixture_owner.fixture()
        with torch.no_grad():
            for h in net.head:
                h.weight.mul_(factor)
        return net, ns, sets, features

    def saved(self, net):
        return {k: v.detach().cpu().numpy().tobytes() for k, v in net.state_dict().items()}

    def invoke(self, net, ns, sets, features, *, emit=lambda *a: None, budget=lambda: None):
        self.work, self.prefix = {}, []
        try:
            return scaled.run_trial(net, ns, sets, features, 0, work=self.work,
                prefix=self.prefix, emit_snapshot=emit, budget=budget)
        finally:
            self.__class__.work_records.append(dict(self.work))

    def restored(self, net, old, ns, refs):
        self.assertEqual(self.saved(net), old)
        self.assertTrue(all(p.grad is None for p in net.parameters()))
        self.assertTrue(all(not m.training for m in net.modules()))
        self.assertTrue(all(ns[k] is v for k, v in refs.items()))
        self.assertEqual(net.encoder_attempts, 0)
        self.assertNotIn("feat", vars(net))
        for k in ("whole_model_words_restored", "training_modes_restored",
                  "gradient_slots_restored", "temporary_hooks_removed",
                  "namespace_restored", "rng_restored", "original_feature_method_restored"):
            self.assertTrue(self.work[k])

    def test_actual_first_update_matches_independent_V_coordinate_reference(self):
        for factor in (1.0, 512.0):
            with self.subTest(original_weight_scale=factor):
                net, ns, sets, features = self.make(factor)
                before = self.saved(net)
                refs = {k: ns[k] for k in ("cached", "objective", "chunks")}
                c = math.sqrt(math.fsum(float(v) * float(v)
                    for h in net.head for v in h.weight.detach().numpy().ravel()) / 3072.)
                # Independent V-coordinate training uses direct full-batch
                # contrastive differentiation, not original cached gradients.
                parameters = [nn.Parameter(h.weight.detach().clone() / c) for h in net.head]
                optimizer = torch.optim.AdamW(parameters, lr=.002, betas=(.9, .999),
                    eps=1e-8, weight_decay=.01, foreach=False)
                positions = torch.randperm(2048, generator=torch.Generator().manual_seed(0))[:24].numpy()
                embeddings = [F.normalize(F.linear(torch.from_numpy(features[j][positions]) -
                    net.center[j], parameters[j]), dim=1, eps=1e-7) for j in range(3)]
                loss = ns["objective"](embeddings)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(parameters, 1., error_if_nonfinite=True, foreach=False)
                optimizer.step()
                self.__class__.reference_updates += 1
                expected = [p.detach() * c for p in parameters]
                observed = []
                def stop():
                    if self.work.get("optimizer_updates_completed", 0) == 1:
                        observed.extend(h.weight.detach().clone() for h in net.head)
                        raise TimeoutError("after one scaled update")
                with self.assertRaisesRegex(TimeoutError, "one scaled update"):
                    self.invoke(net, ns, sets, features, budget=stop)
                self.assertEqual(len(observed), 3)
                error = max(float((a - b).abs().max()) for a, b in zip(observed, expected))
                for a, b in zip(observed, expected):
                    torch.testing.assert_close(a, b, atol=2e-6 * max(1., c), rtol=3e-5)
                self.assertEqual(self.work["coordinate_scale_binary64_hex"], c.hex())
                self.assertEqual(self.work["optimizer_updates_completed"], 1)
                self.__class__.coordinate_errors.append(dict(original_factor=factor,
                    c=c, max_abs_difference=error, exact_F32_equivalence_claimed=False))
                self.restored(net, before, ns, refs)

    def test_full128_scaled_trial_preserves_protected_trunk_and_all_snapshots(self):
        net, ns, sets, features = self.make(512.)
        before = self.saved(net)
        refs = {k: ns[k] for k in ("cached", "objective", "chunks")}
        seen = []
        def sink(step, state, _work):
            seen.append(step)
            self.assertEqual(len(state), 30)
            for k, a in state.items():
                if not k.startswith("head."):
                    self.assertEqual(a.tobytes(), before[k])
            if step == 128:
                self.assertTrue(any(a.tobytes() != before[k] for k, a in state.items() if k.startswith("head.")))
        result = self.invoke(net, ns, sets, features, emit=sink)
        self.assertTrue(result["work"]["complete"])
        self.assertEqual(seen, [0, 32, 128])
        self.assertEqual(self.work["optimizer_updates_completed"], 128)
        self.assertEqual(self.work["paired_rows_completed"], 3056)
        self.assertEqual(self.work["training_encoder_forward_calls"], 0)
        self.assertEqual(self.work["training_encoder_backward_calls"], 0)
        self.assertEqual(self.work["head_backward_entry_calls"], 1146)
        c = self.work["coordinate_scale"]
        self.assertGreater(c, 1.)
        self.assertAlmostEqual(self.work["optimizer_hyperparameters"]["lr"] *
            self.work["optimizer_hyperparameters"]["weight_decay"], .002 * .01)
        self.restored(net, before, ns, refs)

    def test_zero_head_scale_refuses_before_model_or_optimizer_work(self):
        net, ns, sets, features = self.make(0.)
        before = self.saved(net)
        refs = {k: ns[k] for k in ("cached", "objective", "chunks")}
        with self.assertRaisesRegex(ValueError, "positive global original-head RMS"):
            self.invoke(net, ns, sets, features)
        self.assertEqual(self.saved(net), before)
        self.assertEqual(self.prefix, [])
        self.assertEqual(self.work["optimizer_updates_attempted"], 0)
        self.assertEqual(self.work["no_grad_forward_calls_attempted"], 0)
        self.assertEqual(self.work["grad_forward_calls_attempted"], 0)
        self.assertEqual(net.encoder_attempts, 0)
        self.assertTrue(all(ns[k] is v for k, v in refs.items()))
        self.assertTrue(all(p.grad is None for p in net.parameters()))


if __name__ == "__main__":
    unittest.main()
