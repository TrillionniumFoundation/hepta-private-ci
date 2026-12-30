"""Public numerical and optional Torch transaction controls; no private inputs."""
from decimal import Decimal, localcontext
from fractions import Fraction
import importlib.util
import math
import struct
import unittest
from unittest.mock import patch

import edit_scalar_math as m
from scalar_arithmetic import exact_binary64


def word(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


class ExactMathControls(unittest.TestCase):
    def test_sample_equal_moment_excludes_padding(self):
        q = m.exact_train_m2([word(1/8), word(-1/4), word(1/16), word(float("nan"))], [2, 1], 2)
        self.assertEqual(q["M2"], Fraction(11, 512))
        self.assertEqual((q["valid_coordinates"], q["padding_words_excluded"]), (3, 1))

    def test_nonfinite_valid_coordinate_rejected(self):
        with self.assertRaises(ValueError):
            m.exact_train_m2([word(float("nan"))], [1], 1)

    def test_outside_original_domain_rejected(self):
        with self.assertRaises(ValueError):
            m.exact_train_m2([word(0.5)], [1], 1)

    def test_nearest_neighbors_bound_nonrepresentable_rational(self):
        target = Fraction(1, 10)
        lower = m.directed_positive_binary64(target, "floor")
        upper = m.directed_positive_binary64(target, "ceil")
        self.assertLessEqual(lower["exact"], target)
        self.assertLessEqual(target, upper["exact"])
        self.assertEqual(upper["word"], lower["word"] + 1)
        self.assertEqual(upper["word"], word(0.1))

    def test_halfway_rounding_is_directed(self):
        target = 1 + Fraction(1, 2**53)
        self.assertEqual(m.directed_positive_binary64(target, "floor")["word"], word(1.))
        self.assertEqual(m.directed_positive_binary64(target, "ceil")["word"], word(math.nextafter(1., math.inf)))

    def test_subnormal_and_overflow_boundaries(self):
        minimum = Fraction(1, 2**1074)
        self.assertEqual(m.directed_positive_binary64(minimum/2, "ceil")["word"], 1)
        with self.assertRaises(ValueError):
            m.directed_positive_binary64(minimum/2, "floor")
        with self.assertRaises(ValueError):
            m.directed_positive_binary64(2**1024, "floor")

    def test_step_never_exceeds_inverse_bound(self):
        for moment in (Fraction(1, 1024), Fraction(11, 512), Fraction(1, 10)):
            step = m.machine_step_from_m2(moment)
            self.assertGreater(step["eta_down"], 0)
            self.assertLessEqual(step["L_exact"], step["L_up"])
            self.assertLessEqual(step["eta_down"] * step["L_up"], 1)
            self.assertEqual(exact_binary64(step["eta_down_word"]), step["eta_down"])

    def test_zero_moment_is_not_silently_trained(self):
        with self.assertRaises(ValueError):
            m.machine_step_from_m2(Fraction(0))

    def test_quality_interval_contains_independent_decimal(self):
        q = m.rounded_y_value([word(-.25)]*64, [word(-.75)]*64)
        self.assertEqual(q["mean"], Fraction(-1, 2))
        self.assertEqual(q["variance"], Fraction(1, 16))
        with localcontext() as ctx:
            ctx.prec = 100
            d = lambda x: Decimal(x.numerator) / Decimal(x.denominator)
            value = -Decimal(1)/2 - d(m.BETA)*(Decimal(17/16).sqrt() - 1)
            self.assertLessEqual(d(q["interval"][0]), value)
            self.assertLessEqual(value, d(q["interval"][1]))

    def test_same_word_quality_is_exact_zero(self):
        q = m.rounded_y_value([word(-.25)]*64, [word(-.75)]*64)
        self.assertEqual(m.quality_difference(q, q), {"interval": (Fraction(0), Fraction(0)), "decision": "UNCHANGED"})

    def test_true_improvement_and_degradation_decisions(self):
        base = m.rounded_y_value([word(-.25)]*64, [word(-.75)]*64)
        better = m.rounded_y_value([word(-.25)]*64, [word(-.5)]*64)
        self.assertEqual(m.quality_difference(better, base)["decision"], "NONDEGRADING")
        self.assertEqual(m.quality_difference(base, better)["decision"], "DEGRADING")

    def test_terminal_support_rejected(self):
        with self.assertRaises(ValueError):
            m.rounded_y_value([word(-.25)]*64, [word(-3.)]*64)


@unittest.skipUnless(importlib.util.find_spec("torch"), "Torch absent; run synthetic model controls in original CPU environment")
class TorchTransactionControls(unittest.TestCase):
    def setUp(self):
        import torch
        import edit_model
        self.torch, self.model_tools = torch, edit_model
        torch.set_num_threads(1)
        class Predictor:
            def __init__(self):
                self.model = torch.nn.Module()
                self.model.register_buffer("fixed_upstream", torch.eye(64, dtype=torch.float64))
                self.model.decoder = torch.nn.Sequential(torch.nn.Identity(), torch.nn.Identity(),
                    torch.nn.Linear(64, 4096, dtype=torch.float64), torch.nn.Tanh())
                self.model.eval()
                with torch.no_grad():
                    self.model.decoder[2].weight.fill_(1/4096)
                    self.model.decoder[2].bias.fill_(1/64)
            def forward(self, x, lengths, generation):
                return self.model.decoder(x @ self.model.fixed_upstream)
            def modules(self):
                return self.model.modules()
        self.predictor = Predictor()
        self.refs = {"speech." + n: p for n,p in list(self.predictor.model.named_parameters()) + list(self.predictor.model.named_buffers())}
        self.saved = {n: self.refs[n].detach().clone() for n in edit_model.EDIT_NAMES}
        self.old_ids = edit_model.identities(torch, self.refs)
        self.old_state = {n:(id(p),p._version,p.requires_grad,p.dtype,p.device) for n,p in self.refs.items()}
        self.counts = {k:0 for k in ("parameter_edit_attempts", "parameter_edits_completed", "restore_attempts", "restores_completed",
                                   "predictor_attempts", "predictor_completed", "proxy_tanh")}
        self.data = {"source": torch.ones((64,64), dtype=torch.float64)/64,
                     "target": torch.zeros((64,4096), dtype=torch.float64), "lengths":torch.full((64,),4096,dtype=torch.int64)}
        class Output:
            def guard(self):
                pass
        class Terminal:
            @staticmethod
            def terminal(kind, x, target, lengths):
                loss=(x-target).square().mean(1)
                return -.25-.5*loss,loss
        self.output, self.modules = Output(), {"training_models": Terminal}

    def test_actual_edit_and_exact_complete_replay_restore(self):
        t,m=self.torch,self.model_tools
        base=m.replay(t,self.predictor,self.refs,self.data,"a"*64,self.data["source"],self.modules,self.counts,self.output)
        generation, ids=m.install(t,self.refs,self.saved,0.25,"a"*64,"public_control",self.counts)
        self.assertNotEqual(generation,"a"*64)
        changed=m.replay(t,self.predictor,self.refs,self.data,generation,self.data["source"],self.modules,self.counts,self.output)
        self.assertFalse(t.equal(base["y"],changed["y"]))
        m.restore(t,self.refs,self.saved,self.old_ids,self.old_state,self.counts)
        restored=m.replay(t,self.predictor,self.refs,self.data,"a"*64,self.data["source"],self.modules,self.counts,self.output)
        for key in ("h","z","y","mse","reconstruction"):
            self.assertEqual(base[key].view(t.uint8).numpy().tobytes(),restored[key].view(t.uint8).numpy().tobytes())

    def test_replay_rejects_changed_upstream_and_removes_hooks(self):
        with self.assertRaises(ValueError):
            self.model_tools.replay(self.torch,self.predictor,self.refs,self.data,"a"*64,
                self.data["source"]+1,self.modules,self.counts,self.output)
        self.assertFalse(self.predictor.model.decoder[2]._forward_hooks)
        self.assertFalse(self.predictor.model.decoder[3]._forward_hooks)

    def test_restore_detects_unselected_mutation(self):
        with self.torch.no_grad():
            self.refs["speech.fixed_upstream"][0,0]=2
        with self.assertRaises(ValueError):
            self.model_tools.restore(self.torch,self.refs,self.saved,self.old_ids,self.old_state,self.counts)


if __name__ == "__main__":
    unittest.main(verbosity=2)
