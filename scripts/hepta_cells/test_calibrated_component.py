"""Finite functional fixtures for the scalar-readout composition contract."""

import unittest

import numpy as np

from .bundle import Bundle
from .calibrated_component import CalibratedCombiner
from .component_types import Budget, CellError, Partition, StepContext, digest
from .joint_continual_support import initial_pair
from .semantic import FrozenDomainAdapter, LocalHead, SemanticCell
from .semantic_component import SemanticComponent, semantic_bundle


def source_pair(seed=8261201):
    mem, pred = initial_pair({"hidden_dim": 6}, seed)
    weights = np.zeros((11, 2))
    weights[0, 1] = 4.0
    cell = SemanticCell(
        "mem", mem._cell.binding, LocalHead(weights, np.zeros(2)), mem._cell.objective
    )
    return SemanticComponent(
        mem._pool, cell, semantic_bundle(cell, "calibration-fixture:mem")
    ), pred


def episodes(seed=8261202):
    values = np.random.default_rng(seed).normal(size=(4, 6, 2))
    context = np.broadcast_to(np.eye(3)[[0, 1, 0, 1], None], (4, 6, 3))
    return np.concatenate((values, context), axis=2)


def step(model, values):
    context = StepContext(
        Partition("principal:cal-test", "agent:cal-test", "calibration", "test"),
        "infer",
        model.identity,
        None,
        Budget(),
    )
    return model.step({"inputs": values.tolist()}, model.initial_state(), context)


class CalibratedComponentTests(unittest.TestCase):
    def test_actual_pair_forward_and_head_scaling_with_original_identity(self):
        pair, values = source_pair(), episodes()
        factory = CalibratedCombiner(pair)
        source = factory.model(1.0, "calibration:raw")
        source_identity = source.identity
        candidate = factory.candidate(
            source,
            0.25,
            artifact_id="calibration:candidate",
            dataset=digest("new-inputs"),
            update_rule=digest("new-rule"),
            evaluation_profile=digest("independent-admission"),
        )
        context, first = values[:, 0, 2:], values[:, 0, :2]
        features = np.column_stack(
            (first, context, (context[:, :, None] * first[:, None]).reshape(4, 6))
        )
        m = pair[0]._cell.head.predict(features)
        q = pair[1].kernel._model.forward(values, np.zeros((4, 1)))
        expected = m[:, 1] - m[:, 0] + q[:, 1] - q[:, 0]
        raw, scaled = step(source, values), step(candidate, values)
        np.testing.assert_allclose(
            np.array(raw.output["logits"])[:, 1], expected, rtol=1e-14, atol=1e-14
        )
        np.testing.assert_allclose(
            np.array(scaled.output["logits"])[:, 1],
            expected * 0.25,
            rtol=1e-14,
            atol=1e-14,
        )
        self.assertEqual(source.identity, source_identity)
        self.assertEqual(
            {
                k
                for k in source.bundle.components
                if source.bundle.components[k] != candidate.bundle.components[k]
            },
            {"heads"},
        )
        self.assertEqual(factory.costs["source_forward_calls"], 4)
        self.assertEqual(factory.costs["source_dense_mac"], 8 * 1264)
        self.assertEqual(scaled.state["observations"], 4)
        restored = factory.model(
            0.25, "ignored", bundle=Bundle(**candidate.bundle.record())
        )
        self.assertEqual(restored.identity, candidate.identity)
        np.testing.assert_array_equal(
            step(restored, values).output["logits"], scaled.output["logits"]
        )

    def test_another_semantic_provider_or_domain_is_not_silently_bypassed(self):
        mem, pred = source_pair()
        adapter = FrozenDomainAdapter(mem._cell.binding, 2.0 * np.eye(11))
        binding = mem._pool.register_domain(adapter)
        cell = SemanticCell("mem", binding, mem._cell.head, mem._cell.objective)
        adapted = SemanticComponent(
            mem._pool, cell, semantic_bundle(cell, "adapted:mem")
        )
        with self.assertRaises(CellError):
            CalibratedCombiner((adapted, pred))

    def test_source_pair_changes_are_not_local_calibration_updates(self):
        pair = source_pair()
        first, other = (
            CalibratedCombiner(pair),
            CalibratedCombiner(source_pair(8261203)),
        )
        source = first.model(1.0, "calibration:raw")
        with self.assertRaises(CellError):
            other.candidate(
                source,
                0.25,
                artifact_id="bad",
                dataset=digest("data"),
                update_rule=digest("rule"),
                evaluation_profile=digest("eval"),
            )
        pair[1].kernel._model.params["Wy"][0, 0] += 1.0
        with self.assertRaises(ValueError):
            step(source, episodes())

    def test_zero_uniform_invalid_alpha_and_wrong_restoration(self):
        factory = CalibratedCombiner(source_pair())
        model = factory.model(0.0, "calibration:uniform")
        np.testing.assert_array_equal(
            step(model, episodes()).output["logits"], np.zeros((4, 2))
        )
        for alpha in (-0.1, 1.1, float("nan"), float("inf"), True, 1):
            with self.subTest(alpha=alpha), self.assertRaises(CellError):
                factory.model(alpha, "bad")
        with self.assertRaises(CellError):
            factory.model(0.25, "bad", bundle=model.bundle)

    def test_changed_context_is_rejected_before_source_forward(self):
        factory, values = CalibratedCombiner(source_pair()), episodes()
        values[0, -1, 2:] = [0, 1, 0]
        with self.assertRaises(CellError):
            step(factory.model(0.25, "calibration:probe"), values)
        self.assertEqual(factory.costs["source_forward_calls"], 0)


if __name__ == "__main__":
    unittest.main()
