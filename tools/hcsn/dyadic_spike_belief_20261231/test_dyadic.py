"""Mechanical qualification and exact finite mathematical examples, not task scores."""
from fractions import Fraction
import inspect
import itertools
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

from ..numeric_belief_20261231.compiler import compile_bank, flat_weights
from ..numeric_belief_20261231.model import ARRAYS, Belief
from .compiler import ORIGINAL_PARENT, compile_profile


def exact_joint(observations):
    """Enumerate hidden paths independently, using rational semantic parameters."""
    terminal = {1: Fraction(0), -1: Fraction(0)}
    next_plus = Fraction(0)
    for j in range(8):
        p = Fraction(17+2*j, 32)
        for i in range(8):
            h = Fraction(i, 16)
            hypothesis = Fraction(1, 16 if i == 0 else 112)
            for hidden in itertools.product((1, -1), repeat=len(observations)):
                value = hypothesis/2
                for t, (z, x) in enumerate(zip(hidden, observations)):
                    if t:value *= h if z != hidden[t-1] else 1-h
                    value *= p if z == x else 1-p
                terminal[hidden[-1]] += value
                next_plus += value*((1-h)*p+h*(1-p) if hidden[-1] == 1 else h*p+(1-h)*(1-p))
    evidence = sum(terminal.values())
    return evidence, terminal[1]/evidence, next_plus/evidence


class DyadicTests(unittest.TestCase):
    def test_exact_stored_schema_and_prior_mass(self):
        model, spec = compile_profile()
        self.assertEqual(model.parent, ORIGINAL_PARENT)
        self.assertEqual(model.prior.shape, (64, 2))
        self.assertEqual(flat_weights(model).dtype, np.dtype("<f4"))
        self.assertEqual(flat_weights(model).size, 896)
        self.assertEqual(spec["f32_parameter_count"], 896)
        self.assertEqual(float(model.prior.sum()), 224.)
        self.assertEqual(sum(Fraction(int(v), 224) for v in model.prior[::8].ravel()), Fraction(1, 2))
        self.assertEqual(sum(Fraction(int(v), 224) for v in model.prior[:, 0]), Fraction(1, 2))
        for k in range(64):
            j, i = divmod(k, 8)
            self.assertTrue(np.array_equal(model.prior[k], [7,7] if i == 0 else [1,1]))
            self.assertEqual(Fraction(float(model.emission[k, 1, 0])), Fraction(17+2*j,32))
            self.assertEqual(Fraction(float(model.transition[k, 0, 1])), Fraction(i,16))
        for name in ("transition", "emission"):
            self.assertTrue(np.array_equal(getattr(model, name).astype(np.float64).sum(axis=1), np.ones((64,2))))

    def test_global_initial_normalization_and_immutable_arrays(self):
        model, _ = compile_profile()
        state = model.initial()
        model.validate(state)
        self.assertEqual(state.log_joint.shape, (64, 2))
        self.assertAlmostEqual(float(state.joint.sum()), 1., places=14)
        self.assertAlmostEqual(float(state.joint[::8].sum()), .5, places=14)
        self.assertAlmostEqual(model.forecast_plus(state), .5, places=14)
        for name in ARRAYS:
            with self.assertRaises(ValueError):getattr(model, name).flat[0] = 0.

    def test_independent_exact_path_enumeration(self):
        observations = (1,-1,-1,1)
        evidence, posterior, forecast = exact_joint(observations)
        model, _ = compile_profile()
        state, numeric_evidence = model.initial(), 1.
        for x in observations:
            state, likelihood = model.step(x, state)
            numeric_evidence *= likelihood
        self.assertAlmostEqual(numeric_evidence, float(evidence), places=14)
        self.assertAlmostEqual(float(model.outputs(state)[0]), float(posterior), places=14)
        self.assertAlmostEqual(model.forecast_plus(state), float(forecast), places=14)

    def test_exact_bytes_and_import(self):
        a, _ = compile_profile()
        b, _ = compile_profile()
        self.assertEqual(a.identity, b.identity)
        self.assertEqual(a.dumps(), b.dumps())
        self.assertEqual(flat_weights(a).tobytes(), flat_weights(b).tobytes())
        loaded = Belief.loads(a.dumps())
        self.assertEqual(loaded.identity, a.identity)
        self.assertEqual(loaded.parent, ORIGINAL_PARENT)
        self.assertEqual(loaded.dumps(), a.dumps())
        for name in ARRAYS:
            self.assertEqual(getattr(loaded,name).tobytes(), getattr(a,name).tobytes())

    def test_compiler_accepts_no_task_inputs_and_reads_no_task_files(self):
        expected, _ = compile_profile()
        self.assertEqual(len(inspect.signature(compile_profile).parameters), 0)
        for key in ("observations", "family", "seed", "label", "horizon"):
            with self.assertRaises(TypeError):compile_profile(**{key:123})
        with patch.object(Path, "read_bytes", side_effect=AssertionError("file read")), \
             patch.object(Path, "read_text", side_effect=AssertionError("file read")), \
             patch.object(np.random, "default_rng", side_effect=AssertionError("randomness")), \
             patch.object(np.random, "RandomState", side_effect=AssertionError("randomness")), \
             patch.dict(os.environ, {"HCSN_TEST_FAMILY":"other", "HCSN_TEST_SEED":"-1"}):
            actual, _ = compile_profile()
        self.assertEqual(flat_weights(actual).tobytes(), flat_weights(expected).tobytes())
        self.assertEqual(actual.identity, expected.identity)

    def test_old_state_is_not_relabelled_and_new_state_round_trips(self):
        original, _ = compile_bank()
        candidate, _ = compile_profile()
        old, _ = original.step(1)
        with self.assertRaises(ValueError):candidate.step(-1, old)
        with self.assertRaises(ValueError):candidate.restore(original.checkpoint(old))
        state = candidate.initial()
        for observation in (1,-1,1):state, _ = candidate.step(observation, state)
        restored = candidate.restore(candidate.checkpoint(state))
        self.assertEqual(restored.model_id, candidate.identity)
        self.assertEqual(restored.cursor, 3)
        self.assertEqual(restored.log_joint.tobytes(), state.log_joint.tobytes())


if __name__ == "__main__":
    unittest.main()
