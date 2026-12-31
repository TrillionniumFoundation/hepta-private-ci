"""Independent exact arithmetic and actual checkpoint checks, not task scores."""
from fractions import Fraction as F
import io
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from ..numeric_belief_20261231.compiler import compile_bank, flat_weights as base_flat
from ..numeric_belief_20261231.model import ARRAYS as BASE_ARRAYS, State, frozen, log_total
from .compiler import compile_profile, edit_reset, flat_weights
from .model import ARRAYS, RUNTIME_ID, RegimeBelief


class RegimeTests(unittest.TestCase):
    def test_all_short_histories_match_independent_fraction_transition(self):
        bank, _ = compile_bank((.75,), (0., .25))
        model = RegimeBelief(*(getattr(bank, name) for name in BASE_ARRAYS),
                            np.array([1., 3.]), np.array([.25]))
        for signs in itertools.product((-1, 1), repeat=5):
            state, weights = model.initial(), [F(1, 4)]*4
            for step, sign in enumerate(signs):
                if step:
                    redrawn = [sum(((F(3, 4) if k == j else F(0))
                                    +F(1, 4)*F((1, 3)[k], 4))*weights[2*j+z]
                                   for j in range(2)) for k in range(2) for z in range(2)]
                    predicted = [sum(F(float(bank.transition[k, z, old_z]))
                                     *redrawn[2*k+old_z] for old_z in range(2))
                                 for k in range(2) for z in range(2)]
                else:
                    predicted = weights
                plus = sum(F(float(bank.emission[i//2, 1, i%2]))*mass
                           for i, mass in enumerate(predicted))
                self.assertAlmostEqual(model.forecast_plus(state), float(plus), places=13)
                proposal = [F(float(bank.emission[i//2, (sign+1)//2, i%2]))*mass
                            for i, mass in enumerate(predicted)]
                evidence = sum(proposal)
                weights = [mass/evidence for mass in proposal]
                state, observed = model.step(sign, state)
                np.testing.assert_allclose(state.joint.ravel(), [float(v) for v in weights],
                                           rtol=0, atol=1e-13)
                self.assertAlmostEqual(observed, float(evidence), places=13)

    def test_zero_reset_reduces_bit_exactly_to_existing_filter(self):
        control, candidate, spec = compile_profile()
        bank, _ = compile_bank()
        np.testing.assert_array_equal(flat_weights(candidate)[:168], base_flat(bank))
        self.assertEqual(candidate.parent, bank.identity)
        self.assertEqual(spec["same_schema_control_delta"]["changed_f32_indices"], [180])
        self.assertEqual(spec["same_schema_control_delta"]["actual_stored_l2_norm"], 1/128)
        base_state, control_state = bank.initial(), control.initial()
        for sign in (1, 1, -1, 1, -1, -1, 1)*37:
            self.assertEqual(bank.forecast_plus(base_state), control.forecast_plus(control_state))
            base_state, base_evidence = bank.step(sign, base_state)
            control_state, control_evidence = control.step(sign, control_state)
            self.assertEqual(base_state.log_joint.tobytes(), control_state.log_joint.tobytes())
            self.assertEqual(base_evidence, control_evidence)
            self.assertEqual(bank.outputs(base_state).tobytes(),
                             control.outputs(control_state).tobytes())

    def test_first_observation_and_underflowed_hypothesis_recovery(self):
        control, candidate, _ = compile_profile()
        first, _ = control.step(1)
        other, _ = candidate.step(1)
        self.assertEqual(first.log_joint.tobytes(), other.log_joint.tobytes())
        values = candidate.initial().log_joint.copy()
        values[0] -= 1000
        values -= log_total(values)
        state = State(candidate.identity, RUNTIME_ID, 1200, frozen(values, "<f8"))
        self.assertEqual(float(state.joint[0].sum()), 0.)
        changed, _ = candidate.step(-1, state)
        lower = (float(candidate.reset[0])/12 *float(candidate.bank.emission.min())
                 /float(candidate.bank.emission.max()))
        self.assertGreaterEqual(float(changed.joint[0].sum()), lower*(1-1e-12))
        self.assertTrue(np.isfinite(changed.log_joint).all())

    def test_semantics_preserve_sign_symmetry_and_complete_state(self):
        _, candidate, _ = compile_profile()
        state, mirrored = candidate.initial(), candidate.initial()
        for sign in (1, 1, 1, -1, 1, -1, -1, 1)*17:
            state, evidence = candidate.step(sign, state)
            mirrored, reverse_evidence = candidate.step(-sign, mirrored)
            np.testing.assert_allclose(state.joint, mirrored.joint[:, ::-1], atol=1e-14, rtol=0)
            self.assertAlmostEqual(evidence, reverse_evidence, places=14)
        before = candidate.checkpoint(state)
        self.assertEqual(candidate.checkpoint(candidate.restore(before)), before)
        copied = state.log_joint.copy()
        detached = State(candidate.identity, RUNTIME_ID, state.cursor, copied)
        copied[:] = 0
        self.assertEqual(candidate.checkpoint(detached), before)
        for array in (candidate.regime_prior, candidate.reset, candidate.bank.transition,
                      state.log_joint):
            with self.assertRaises(ValueError):
                array.setflags(write=True)
        with self.assertRaises(AttributeError):
            candidate.reset = np.array([.5], dtype="<f4")

    def test_rejected_edit_event_and_state_leave_original_unchanged(self):
        _, candidate, _ = compile_profile()
        state, _ = candidate.step(1)
        before = (candidate.dumps(), candidate.checkpoint(state))
        for value in (-1., 1., 2., float("nan"), float("inf"), True, "0.1", 1e-100,
                      1-1e-10):
            with self.assertRaises(ValueError):
                edit_reset(candidate, value)
        for observation in (True, "1", 0, 1., 2):
            with self.assertRaises(ValueError):
                candidate.step(observation, state)
        edited, receipt = edit_reset(candidate, 1/64)
        self.assertEqual(receipt["changed_f32_indices"], [180])
        self.assertEqual(receipt["actual_stored_l2_norm"], 1/128)
        self.assertEqual(edited.parent, candidate.identity)
        with self.assertRaises(ValueError):
            edited.restore(candidate.checkpoint(state))
        raw = json.loads(candidate.checkpoint(state))
        for key, value in (("runtime_id", "0"*64), ("model_id", "0"*64),
                           ("cursor", True), ("cursor", 2**63)):
            changed = dict(raw, **{key: value})
            with self.assertRaises(ValueError):
                candidate.restore(json.dumps(changed).encode())
        self.assertEqual((candidate.dumps(), candidate.checkpoint(state)), before)

    def test_actual_f32_load_and_stored_identity_validation(self):
        _, candidate, _ = compile_profile()
        restored = RegimeBelief.loads(candidate.dumps())
        self.assertEqual(restored.identity, candidate.identity)
        self.assertEqual(restored.parent, candidate.parent)
        self.assertEqual(restored.dumps(), candidate.dumps())
        with np.load(io.BytesIO(candidate.dumps()), allow_pickle=False) as source:
            arrays = {name: source[name] for name in source.files}
        for dtype in ("<f8", ">f4", "<i4"):
            changed = dict(arrays, reset=arrays["reset"].astype(dtype))
            stream = io.BytesIO()
            np.savez(stream, **changed)
            with self.assertRaisesRegex(ValueError, "exact little-endian F32"):
                RegimeBelief.loads(stream.getvalue())
        for field, value in (("reset", np.array([.25], dtype="<f4")),
                             ("regime_prior", np.zeros(12, dtype="<f4"))):
            stream = io.BytesIO()
            np.savez(stream, **dict(arrays, **{field: value}))
            with self.assertRaises(ValueError):
                RegimeBelief.loads(stream.getvalue())

    def test_cold_process_continues_same_numeric_frontier(self):
        _, candidate, _ = compile_profile()
        state = candidate.initial()
        for sign in (1, -1, 1, 1, -1)*9:
            state, _ = candidate.step(sign, state)
        suffix = (-1, -1, -1, 1, -1, 1)*11
        with tempfile.TemporaryDirectory(prefix="regime-cold-") as directory:
            folder = Path(directory)
            (folder/"weights.npz").write_bytes(candidate.dumps())
            (folder/"state.json").write_bytes(candidate.checkpoint(state))
            (folder/"suffix.json").write_text(json.dumps(suffix))
            script = ("import json,sys;from pathlib import Path;"
                      "sys.path.insert(0,sys.argv[2]);"
                      "from tools.hcsn.regime_belief_20261231.model import RegimeBelief;"
                      "p=Path(sys.argv[1]);m=RegimeBelief.loads((p/'weights.npz').read_bytes());"
                      "s=m.restore((p/'state.json').read_bytes());"
                      "\nfor o in json.loads((p/'suffix.json').read_text()): s,_=m.step(o,s)\n"
                      "(p/'restored.json').write_bytes(m.checkpoint(s))")
            subprocess.run([sys.executable, "-B", "-c", script, directory,
                            str(Path(__file__).resolve().parents[3])], check=True)
            for sign in suffix:
                state, _ = candidate.step(sign, state)
            self.assertEqual((folder/"restored.json").read_bytes(), candidate.checkpoint(state))


if __name__ == "__main__":
    unittest.main()
