"""Independent arithmetic and lifecycle checks for the recovered numeric cell."""
from fractions import Fraction as F
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from .compiler import compile_bank, flat_weights, from_flat, replace_component
from .model import ARRAYS, Belief, DividedBelief, State


class BeliefTests(unittest.TestCase):
    def test_all_short_histories_match_fraction_filter(self):
        model, _ = compile_bank((.625, .875), (0., .25))
        for signs in itertools.product((-1, 1), repeat=6):
            state = model.initial()
            weights = [F(1, 8)]*8
            for step, sign in enumerate(signs):
                if step:
                    weights = [sum(F(float(model.transition[k, z, j]))*weights[2*k+j]
                                   for j in range(2)) for k in range(4) for z in range(2)]
                weights = [v*F(float(model.emission[i//2, (sign+1)//2, i%2]))
                           for i, v in enumerate(weights)]
                total = sum(weights)
                weights = [v/total for v in weights]
                state, evidence = model.step(sign, state)
                np.testing.assert_allclose(state.joint.ravel(), [float(x) for x in weights],
                                           rtol=0, atol=1e-13)
                self.assertAlmostEqual(evidence, float(total), places=13)

    def test_log_state_retains_and_recovers_underflowed_hypothesis(self):
        model, _ = compile_bank((.75,), (0.,))
        state = model.initial()
        for _ in range(1200):
            state, _ = model.step(1, state)
        self.assertEqual(float(state.joint.min()), 0.)
        self.assertTrue(np.isfinite(state.log_joint).all())
        for _ in range(1200):
            state, _ = model.step(-1, state)
        np.testing.assert_allclose(state.joint, [[.5, .5]], atol=1e-10, rtol=0)

    def test_grouped_computation_and_immutability(self):
        model, _ = compile_bank()
        state = model.initial()
        groups = ((0, 3, 5), (1,), (2, 4, 6, 7, 8), (9, 10, 11))
        divided = DividedBelief(model, state, groups)
        for sign in (1, 1, -1, 1, -1, -1, -1, 1)*3:
            state, evidence = model.step(sign, state)
            other, value = divided.step(sign)
            self.assertEqual(model.checkpoint(state), model.checkpoint(other))
            self.assertEqual(evidence, value)
        self.assertAlmostEqual(sum(divided.child_masses()), 1., places=13)
        with self.assertRaises(AttributeError):
            divided.partitions = ((0,),)
        with self.assertRaises(AttributeError):
            divided.state = model.initial()
        with self.assertRaises(ValueError):
            model.transition.setflags(write=True)
        raw = state.log_joint.copy()
        detached = State(state.model_id, state.runtime_id, state.cursor, raw)
        raw[:] = 0
        self.assertEqual(model.checkpoint(detached), model.checkpoint(state))

    def test_partial_edit_preserves_unspecified_asymmetric_blocks(self):
        model, _ = compile_bank()
        arrays = {n: getattr(model, n).copy() for n in ARRAYS}
        arrays["emission"][0] = [[.25, .125], [.75, .875]]
        arrays["transition"][1] = [[.75, .125], [.25, .875]]
        model = Belief(*(arrays[n] for n in ARRAYS))
        edited, _ = replace_component(model, 0, hazard=.25)
        self.assertEqual(edited.emission.tobytes(), model.emission.tobytes())
        edited, _ = replace_component(model, 1, reliability=.75)
        self.assertEqual(edited.transition.tobytes(), model.transition.tobytes())
        with self.assertRaises(ValueError):
            replace_component(model, 0, reliability=.75)
        with self.assertRaises(ValueError):
            replace_component(model, 1, hazard=.25)

    def test_exact_archive_dtype_and_rejected_events(self):
        model, _ = compile_bank()
        with np.load(io.BytesIO(model.dumps()), allow_pickle=False) as z:
            arrays = {name: z[name] for name in z.files}
        for dtype in ("<f8", ">f4", "<i4"):
            buf = io.BytesIO()
            changed = dict(arrays, prior=arrays["prior"].astype(dtype))
            np.savez(buf, **changed)
            with self.assertRaisesRegex(ValueError, "exact little-endian F32"):
                Belief.loads(buf.getvalue())
        state = model.initial()
        before = model.checkpoint(state)
        for bad in (True, 0, 1., "1"):
            with self.assertRaises(ValueError):
                model.step(bad, state)
        for groups in (((0,),), (tuple(range(12)), (0,)), ((), tuple(range(12)))):
            with self.assertRaises(ValueError):
                DividedBelief(model, state, groups)
        self.assertEqual(model.checkpoint(state), before)

    def test_actual_recovered_weights_match_original_payloads(self):
        base, spec = compile_bank()
        candidate = base
        for index in (3, 7, 11):
            candidate, _ = replace_component(candidate, index, hazard=.25)
        self.assertEqual(spec["f32_parameter_count"], 168)
        for model, digest in ((base, "c323c8496a2c167d5f6cc291f3aa05520185323600b2a9c0608134d306a8c62a"),
                              (candidate, "2601235b83f7d7eb68218e3728b8098f04085eef1bd17199e6df5ca2c2913343")):
            self.assertEqual(hashlib.sha256(flat_weights(model).tobytes()).hexdigest(), digest)
            self.assertEqual(Belief.loads(model.dumps()).identity, model.identity)
        rebuilt = from_flat(base, flat_weights(candidate))
        self.assertEqual(rebuilt.identity, candidate.identity)
        self.assertEqual(np.count_nonzero(flat_weights(base) != flat_weights(candidate)), 12)
        with self.assertRaises(ValueError):
            candidate.restore(base.checkpoint(base.initial()))

    def test_complete_checkpoint_in_new_process(self):
        model, _ = compile_bank()
        prefix = (1, -1, 1, 1, -1, -1, 1, -1, 1)
        suffix = (-1, -1, 1, 1, 1, -1, 1, -1)
        state = model.initial()
        for sign in prefix:
            state, _ = model.step(sign, state)
        with tempfile.TemporaryDirectory(prefix="belief-cold-") as directory:
            folder = Path(directory)
            (folder/"weights.npz").write_bytes(model.dumps())
            (folder/"state.json").write_bytes(model.checkpoint(state))
            (folder/"suffix.json").write_text(json.dumps(suffix))
            script = ("import json,sys;from pathlib import Path;"
                      "sys.path.insert(0,sys.argv[2]);"
                      "from tools.hcsn.numeric_belief_20261231.model import Belief;"
                      "p=Path(sys.argv[1]);m=Belief.loads((p/'weights.npz').read_bytes());"
                      "s=m.restore((p/'state.json').read_bytes());"
                      "\nfor o in json.loads((p/'suffix.json').read_text()): s,_=m.step(o,s)\n"
                      "(p/'restored.json').write_bytes(m.checkpoint(s))")
            subprocess.run([sys.executable, "-B", "-c", script, directory,
                            str(Path(__file__).resolve().parents[3])], check=True)
            for sign in suffix:
                state, _ = model.step(sign, state)
            self.assertEqual((folder/"restored.json").read_bytes(), model.checkpoint(state))


if __name__ == "__main__":
    unittest.main()
