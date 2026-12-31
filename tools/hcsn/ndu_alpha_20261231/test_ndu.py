"""Independent belief-space stopping oracle and serialized direct-weight head."""
from fractions import Fraction as F
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import numpy as np

from ..numeric_belief_20261231.compiler import compile_bank
from ..numeric_belief_20261231.model import Belief, State, RUNTIME_ID as BELIEF_RUNTIME
from .compiler import compile_head, exact, outward, rounded
from .model import NDUHead, unpack


def objective(cost=1/64, discount=1., asymmetric=False):
    utility = np.array([[1., -.5], [-.25, .75]] if asymmetric else [[1., 0.], [0., 1.]], dtype="<f4")
    return utility, np.zeros(2, dtype="<f4"), np.array([cost], dtype="<f4"), np.array([discount], dtype="<f4")


def oracle(model, mass, cursor, depth, arrays):
    """Forward observation-tree recursion on unnormalized rational beliefs."""
    utility, action_cost, observation_cost, discount = arrays
    values = [sum((exact(utility[a, s])-exact(action_cost[a]))*mass[2*k+s]
                  for k in range(len(model.prior)) for s in (0, 1)) for a in range(len(utility))]
    if depth:
        expectation = F(0)
        for y in (0, 1):
            updated = []
            for k in range(len(model.prior)):
                for s in (0, 1):
                    prior = sum(exact(model.transition[k, s, old])*mass[2*k+old] for old in (0, 1)) if cursor else mass[2*k+s]
                    updated.append(prior*exact(model.emission[k, y, s]))
            expectation += oracle(model, tuple(updated), cursor+1, depth-1, arrays)[0]
        values.append(-exact(observation_cost[0])*sum(mass)+exact(discount[0])*expectation)
    best = max(values)
    return best, {i for i, value in enumerate(values) if value == best}


class NDUTests(unittest.TestCase):
    def test_exact_tree_oracle_and_stored_rounding_intervals(self):
        model, _ = compile_bank((.625, .875), (.125,))
        arrays = objective(discount=.96875, asymmetric=True)
        raw, _ = compile_head(model, *arrays, horizon=3)
        head = NDUHead(raw, model)
        state = model.initial()
        for observation in (None, 1, -1, 1):
            if observation is not None:
                state, _ = model.step(observation, state)
            mass = tuple(exact(value) for value in state.joint.ravel())
            for horizon in range(4):
                expected, actions = oracle(model, mass, state.cursor, horizon, arrays)
                result = head.select(state, horizon)
                low, high = result["optimal_value_interval"]
                self.assertLessEqual(exact(low), expected)
                self.assertLessEqual(expected, exact(high))
                if result["action_stable_to_weight_rounding"]:
                    self.assertIn(result["action"], actions)
                self.assertFalse(result["external_action_executed"])

    def test_equal_binary_posterior_can_require_different_continuation(self):
        model, _ = compile_bank((.625, .875), (0.,))
        raw, _ = compile_head(model, *objective(), horizon=1)
        head = NDUHead(raw, model)
        distributions = (np.array([[189, 63], [3, 1]])/256,
                         np.array([[3, 1], [189, 63]])/256)
        states = [State(model.identity, BELIEF_RUNTIME, 1, np.log(q).astype("<f8")) for q in distributions]
        for state in states:
            self.assertAlmostEqual(model.outputs(state)[0], .75, places=14)
        decisions = [head.select(state) for state in states]
        self.assertEqual([d["kind"] for d in decisions], ["terminal", "observe"])
        self.assertTrue(all(d["action_stable_to_weight_rounding"] for d in decisions))

    def test_first_observation_and_cost_are_part_of_policy_semantics(self):
        model, _ = compile_bank((.75,), (.25,))
        costly, _ = compile_head(model, *objective(cost=1.), horizon=2)
        cheap, _ = compile_head(model, *objective(cost=0.), horizon=2)
        before = model.checkpoint(model.initial())
        self.assertEqual(NDUHead(costly, model).select(model.initial())["kind"], "terminal")
        self.assertEqual(NDUHead(cheap, model).select(model.initial())["kind"], "observe")
        self.assertEqual(model.checkpoint(model.initial()), before)
        high, _ = unpack(costly);low, _ = unpack(cheap)
        self.assertNotEqual(high["identity"], low["identity"])

    def test_modified_alpha_error_policy_and_model_rejected(self):
        model, _ = compile_bank((.75,), (.125,))
        raw, _ = compile_head(model, *objective(), horizon=2)
        head = NDUHead(raw, model)
        with self.assertRaises(ValueError):
            head.weights["ordinary_1"][0, 0] = 42
        with self.assertRaises(AttributeError):
            head.identity = "renamed"
        other, _ = compile_bank((.625,), (.125,))
        with self.assertRaises(ValueError):
            NDUHead(raw, other)
        with self.assertRaises(ValueError):
            head.select(other.initial())
        for name in ("ordinary_1", "ordinary_1_rounding", "ordinary_1_policy"):
            metadata, arrays = unpack(raw)
            arrays[name].flat[0] += 1
            stream = io.BytesIO()
            np.savez(stream, metadata=np.frombuffer(json.dumps(metadata).encode(), dtype="u1"), **arrays)
            with self.assertRaisesRegex(ValueError, "semantic pullback"):
                NDUHead(stream.getvalue(), model)

    def test_explicit_budget_and_f32_objective_required(self):
        model, _ = compile_bank((.75,), (.125,))
        bad = list(objective());bad[0] = bad[0].astype("<f8")
        with self.assertRaisesRegex(ValueError, "F32"):
            compile_head(model, *bad)
        arrays = (np.zeros((8, 2), dtype="<f4"), np.zeros(8, dtype="<f4"),
                  np.array([0.], dtype="<f4"), np.array([1.], dtype="<f4"))
        with self.assertRaisesRegex(ValueError, "budget exceeded"):
            compile_head(model, *arrays, horizon=3)

    def test_subnormal_products_have_exact_value_interval_and_regret(self):
        model, _ = compile_bank((.75,), tuple(i/128 for i in range(64)))
        tiny = np.nextafter(0., 1.)
        logs = np.full((64, 2), np.log(tiny), dtype="<f8")
        logs[0, 0] = 0.
        state = State(model.identity, BELIEF_RUNTIME, 1, logs)
        arrays = (np.array([[0., 0.], [0., .5]], dtype="<f4"), np.zeros(2, dtype="<f4"),
                  np.array([0.], dtype="<f4"), np.array([1.], dtype="<f4"))
        raw, _ = compile_head(model, *arrays, horizon=0)
        result = NDUHead(raw, model).select(state)
        expected, actions = oracle(model, tuple(exact(v) for v in state.joint.ravel()), 1, 0, arrays)
        self.assertEqual(expected, 32*exact(tiny))
        self.assertIn(result["action"], actions)
        self.assertLessEqual(exact(result["optimal_value_interval"][0]), expected)
        self.assertLessEqual(expected, exact(result["optimal_value_interval"][1]))
        self.assertEqual(result["selected_policy_regret_bound"], 0.)

    def test_outward_endpoints_and_subnormal_f32_weight_error(self):
        for value in (F(1, 1 << 1200), -F(1, 1 << 1200), 1+F(1, 1 << 100), -1-F(1, 1 << 100)):
            self.assertLessEqual(exact(outward(value, False)), value)
            self.assertGreaterEqual(exact(outward(value, True)), value)
        vectors = [(F(1, 1 << 150), F(3, 1 << 150))]
        weights, bounds = rounded(vectors)
        for actual, stored in zip(vectors[0], weights[0]):
            self.assertLessEqual(abs(actual-exact(stored)), exact(bounds[0]))

    def test_npy_declared_extent_rejected_before_large_allocation(self):
        metadata, forged, raw = io.BytesIO(), io.BytesIO(), io.BytesIO()
        np.save(metadata, np.frombuffer(b"{}", dtype="u1"))
        np.lib.format.write_array_header_1_0(forged,
            dict(descr="<f4", fortran_order=False, shape=(1000000000,)))
        with zipfile.ZipFile(raw, "w") as archive:
            archive.writestr("metadata.npy", metadata.getvalue())
            archive.writestr("utility.npy", forged.getvalue())
        original, attempted = np.ndarray, []

        def guarded(shape, *args, **kwargs):
            count = int(np.prod(shape)) if isinstance(shape, tuple) else int(shape)
            if count > 100000:
                attempted.append(count)
                raise RuntimeError("blocked before an oversized allocation")
            return original(shape, *args, **kwargs)

        np.ndarray = guarded
        try:
            with self.assertRaisesRegex(ValueError, "declared array extent"):
                unpack(raw.getvalue())
        finally:
            np.ndarray = original
        self.assertEqual(attempted, [])

    def test_exact_probability_contract_rejects_tolerance_only_columns(self):
        model, _ = compile_bank((.75,), (.125,))
        tiny = np.float32(2**-45)
        altered = Belief(model.prior, np.array([[[1., tiny], [tiny, 1.]]], dtype="<f4"),
                        model.emission, model.readout)
        with self.assertRaisesRegex(ValueError, "exact stored conditional"):
            compile_head(altered, *objective(), horizon=1)

    def test_cold_process_consumes_actual_serialized_weights(self):
        model, _ = compile_bank((.625, .875), (.125,))
        raw, _ = compile_head(model, *objective(), horizon=2)
        head = NDUHead(raw, model)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path/"head.npz").write_bytes(raw)
            (path/"belief.npz").write_bytes(model.dumps())
            code = """import json,sys
from pathlib import Path
from tools.hcsn.numeric_belief_20261231.model import Belief
from tools.hcsn.ndu_alpha_20261231.model import NDUHead
p=Path(sys.argv[1]);b=Belief.loads((p/'belief.npz').read_bytes())
h=NDUHead((p/'head.npz').read_bytes(),b)
print(json.dumps(h.select(b.initial()),sort_keys=True))
"""
            process = subprocess.run([sys.executable, "-B", "-c", code, directory],
                cwd=Path(__file__).resolve().parents[3], text=True, capture_output=True, check=True)
            self.assertEqual(json.loads(process.stdout), head.select(model.initial()))


if __name__ == "__main__":
    unittest.main()
