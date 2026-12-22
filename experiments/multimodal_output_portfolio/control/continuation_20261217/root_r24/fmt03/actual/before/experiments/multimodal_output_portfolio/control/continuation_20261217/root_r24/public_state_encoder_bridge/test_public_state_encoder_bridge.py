"""Prepared native tests for the new bridge, not a scientific model run.

The outer native carrier must load the exact original neural_media_model and
codec source closure. Synthetic byte strings below test state representation
only; they are not claimed to decode as natural media or to be reachable trees.
"""
import struct
import unittest
from dataclasses import replace

import torch
import neural_media_model as original
import public_state_encoder_bridge as bridge


def unit_parameter():
    value = torch.zeros((4, 768), dtype=torch.float32)
    value[:, 4] = 1
    return torch.nn.Parameter(value)


def state_fixture(remaining=1, text=b"current text"):
    binding = bridge.PlantBinding("0" * 64, "1" * 64, "3" * 64, "5" * 64,
                                  "adaptive_vertex", (1, 64), (1, 1))
    h = struct.pack("<16f", *([0.0] * 16))
    feedback = struct.pack("<16f", *([0.0] * 15 + [1.0]))
    mask = struct.pack("<4f", 1.0, 1.0, 1.0, 1.0)
    initial = (b"initial text", b"initial image", b"initial audio", b"initial video")
    root = (h, mask) + initial
    current = initial if remaining == 2 else (text,) + initial[1:]
    history = root if remaining == 2 else root + (0,) + current
    return bridge.PublicState(binding, root, history, remaining, h, feedback, mask, current)


class PublicStateAndCreditTests(unittest.TestCase):
    def test_payload_is_retained_beyond_latent(self):
        left, right = state_fixture(text=b"A"), state_fixture(text=b"B")
        self.assertEqual((left.latent_words, left.feedback_words),
                         (right.latent_words, right.feedback_words))
        self.assertNotEqual(left.key(), right.key())
        self.assertNotEqual(left.current_payloads, right.current_payloads)

    def test_plant_context_and_budget_are_retained(self):
        root, child = state_fixture(remaining=2), state_fixture(text=b"initial text")
        self.assertEqual(root.current_payloads, child.current_payloads)
        self.assertEqual(root.latent_words, child.latent_words)
        self.assertNotEqual(root.key(), child.key())
        other = replace(child, binding=replace(child.binding, checkpoint_sha256="2" * 64))
        self.assertNotEqual(child.key(), other.key())
        backend = replace(child, binding=replace(child.binding, runtime_profile_sha256="4" * 64))
        self.assertNotEqual(child.key(), backend.key())
        closure = replace(child, binding=replace(child.binding, source_closure_sha256="6" * 64))
        self.assertNotEqual(child.key(), closure.key())

    def test_private_sign_is_not_a_state_coordinate(self):
        records = [(sign, state_fixture()) for sign in (-1, 1)]
        self.assertNotEqual(records[0][0], records[1][0])
        self.assertEqual(records[0][1].key(), records[1][1].key())
        self.assertNotIn("innovation", bridge.PublicState.__dataclass_fields__)
        self.assertNotIn("targets", bridge.PublicState.__dataclass_fields__)

    def test_cached_or_disconnected_tape_is_rejected(self):
        parameter = unit_parameter()
        cotangent = torch.ones_like(parameter)
        cached = parameter.detach().clone().requires_grad_(True)
        with self.subTest(reason="cache leaf"):
            with self.assertRaisesRegex(ValueError, "fresh differentiable unit graph required"):
                bridge.parameter_vjp_from_unit_graph(
                    torch, original, cached, original.tensor_words(cached),
                    cotangent, (parameter,), lambda: None,
                )
        with self.subTest(reason="wrong expansion bytes"):
            graph = parameter * 1
            with self.assertRaisesRegex(ValueError, "fresh forward must match"):
                bridge.parameter_vjp_from_unit_graph(
                    torch, original, graph, bytes(12288),
                    cotangent, (parameter,), lambda: None,
                )
        with self.subTest(reason="unused parameter"):
            graph = parameter * 1
            unused = torch.nn.Parameter(torch.zeros_like(parameter))
            with self.assertRaises(RuntimeError):
                bridge.parameter_vjp_from_unit_graph(
                    torch, original, graph, original.tensor_words(graph),
                    cotangent, (unused,), lambda: None,
                )
            self.assertIsNone(unused.grad)
        self.assertIsNone(parameter.grad)

    def test_actual_fusion_credit_composes_once(self):
        model = original.NeuralMedia(static=False)
        with torch.no_grad():
            for mode in range(4):
                for row in range(4):
                    model.weights["adapter_w"][mode, row, row] = 1
        before, layout = model.checkpoint()
        parameter = unit_parameter()
        unit_graph = parameter * 1
        cached = unit_graph.detach().clone().requires_grad_(True)
        mask = torch.tensor([1, 0, 1, 1], dtype=torch.float32)
        weight = torch.arange(1, 17, dtype=torch.float32) / 8
        latent = model.initial(cached, mask)
        self.assertTrue(torch.equal(latent, torch.zeros_like(latent)))
        credit, = torch.autograd.grad((latent * weight).sum(), (cached,))
        expected = torch.zeros_like(cached)
        for mode in (0, 2, 3):
            expected[mode, :4] = weight[4 * mode:4 * mode + 4]
        self.assertTrue(torch.equal(credit, expected))
        pulled, = bridge.parameter_vjp_from_unit_graph(
            torch, original, unit_graph, original.tensor_words(cached),
            credit, (parameter,), lambda: None,
        )
        direct_graph = parameter * 1
        direct, = torch.autograd.grad(
            (model.initial(direct_graph, mask) * weight).sum(), (parameter,),
        )
        self.assertTrue(torch.equal(pulled, direct))
        self.assertTrue(torch.equal(pulled, expected))
        self.assertFalse(torch.equal(pulled, expected / 8))
        self.assertIsNone(cached.grad)
        self.assertIsNone(parameter.grad)
        self.assertTrue(all(p.grad is None for p in model.parameters()))
        after, after_layout = model.checkpoint()
        self.assertEqual((after, after_layout), (before, layout))


if __name__ == "__main__":
    unittest.main()
