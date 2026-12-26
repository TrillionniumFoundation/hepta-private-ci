"""Deterministic checks, including independent exhaustive low-bit toy models."""
import unittest
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import inverse
from storage import store, encode, decode, np, weights, replace, forward, TYPES
from stress import json, digest, PROFILES, s, case_input, quantized
from challenge import detectability


def scalar_forward(p, x, kind):
    rows = []
    for row in store(x, kind):
        for layer in ("1", "2"):
            outputs = []
            for ws, b in zip(p["w"+layer], p["b"+layer]):
                acc = np.float32(0)
                for a, w in zip(row, ws):
                    acc = np.float32(acc + np.float32(a*w))
                pre = np.float32(acc+b)
                if layer == "1":
                    pre = store(np.tanh(float(pre)), kind)
                outputs.append(pre)
            row = np.array(outputs, dtype=np.float32)
        rows.append(row)
    return np.array(rows)


def brute_words(q, x, target, kind, obs):
    """Exhaust all words; no residual sign, inverse bounds, or hidden-row caching."""
    reach = int(encode(1.25, kind))
    words = decode(np.arange(-reach, reach+1), kind)
    answers = []
    x = store(x, kind)
    for key in q:
        for ix in np.ndindex(q[key].shape):
            y = q[key][ix]
            diff = (float(y)-words.astype(float))*inverse.S
            admissible = np.zeros(len(diff), dtype=bool)
            for sign in [-1, 1]:
                # The nearest grid points to the bin center bracket every
                # nonempty interval containing that center, after clipping.
                for fn in (np.floor, np.ceil):
                    dose = sign*np.clip(fn(diff*sign), inverse.A, inverse.B)
                    admissible |= store(words.astype(float)+dose/inverse.S, kind) == y
            w = words[admissible]
            if not len(w):
                continue
            pp = {k: np.broadcast_to(v, (len(w), *v.shape)).copy() for k, v in q.items()}
            pp[key][(slice(None), *ix)] = w
            activ = np.broadcast_to(x, (len(w), *x.shape))
            for depth in ("1", "2"):
                layer = pp["w"+depth]
                raw = np.zeros((len(w), len(x), layer.shape[1]), dtype=np.float32)
                for j in range(layer.shape[2]):
                    raw += activ[:, :, j, None]*layer[:, None, :, j]
                raw += pp["b"+depth][:, None, :]
                activ = store(np.tanh(raw.astype(float)), kind) if depth == "1" else raw
            fits = (store(activ, obs) == target).all((1, 2))
            answers.extend((key, ix, float(z)) for z in w[fits])
    return answers


class NumericTests(unittest.TestCase):
    def test_ordered_words_and_rounding(self):
        for kind in TYPES:
            n = int(encode(1.25, kind))
            codes = (np.arange(-n, n+1) if kind != "f32" else
                     np.linspace(-n, n, 10001, dtype=np.int64))
            w = decode(codes, kind)
            self.assertTrue((w[1:] > w[:-1]).all())
            np.testing.assert_array_equal(encode(w, kind), codes)
            i = int(encode(1., kind))
            words = decode(np.arange(i, i+3), kind).astype(float)
            mid = (words[1:]+words[:-1])/2
            np.testing.assert_array_equal(store(mid, kind), words[::2])
            np.testing.assert_array_equal(store(-mid, kind), -words[::2])
        with self.assertRaises(ValueError):
            encode(np.nan, "bf16")

    def test_degree_and_dose(self):
        for kind in TYPES:
            for sign in (-1, 1):
                for d in (inverse.A, inverse.B):
                    zero = int(encode(0, kind))
                    q = inverse.corrupt(0., sign*d, kind)
                    hits = inverse.valid_words(zero, zero, q, sign, kind)
                    self.assertEqual(len(hits), 1)
                    self.assertFalse(inverse.valid_words(zero, zero, q, -sign, kind))
                    self.assertEqual(inverse.corrupt(0., hits[0][1], kind), q)
            q = store(.0625, kind)
            hits = inverse.valid_words(int(encode(-.125, kind)), int(encode(.125, kind)),
                                       q, 1, kind)
            self.assertEqual(len(hits), 2)
            self.assertNotEqual(hits[0][0], hits[1][0])
            for r, d in hits:
                self.assertEqual(inverse.corrupt(decode(r, kind), d, kind), q)

    def test_scalar_serial_agreement(self):
        p, _, _, _, x, _ = case_input(9487123, "w2")
        for kind in TYPES:
            q = weights(p, kind)
            np.testing.assert_array_equal(forward(q, x[:5], kind)[0],
                                          scalar_forward(q, x[:5], kind))

    def test_exhaustive_tiny(self):
        rng = np.random.default_rng(4366)
        x = rng.uniform(-1, 1, (5, 2))
        for kind, obs in PROFILES[1:]:
            p = weights({k: rng.uniform(-.5, .5, (2, 2) if k.startswith("w") else 2)
                         for k in inverse.KEYS}, kind)
            target = store(forward(p, x, kind)[0], obs)
            for k in inverse.KEYS:
                ix = (1, 1) if k.startswith("w") else (1,)
                q = replace(p, (k, ix, float(p[k][ix])-.0625), kind)
                status, hits = inverse.solve(q, x, target, kind, obs)
                true = brute_words(q, x, target, kind, obs)
                self.assertTrue(true)
                self.assertEqual(status, "unique" if len(true) == 1 else "ambiguous")
                self.assertEqual(len(hits), min(2, len(true)))
                self.assertTrue(all(sol in true for sol, dose in hits))

    def test_silent_and_malformed(self):
        p = weights(s.BASE.network, "f16")
        x = np.zeros((2, 85))
        goal = forward(p, x, "f16")[0]
        self.assertEqual(inverse.solve(p, x, goal, "f16", "f32"), ("silent", []))
        self.assertEqual(detectability(p, x, "f16", "f32", "b2"), "zero_feature")
        with self.assertRaises(ValueError):
            inverse.solve(p, x, goal + np.nan, "f16", "f32")
        with self.assertRaises(ValueError):
            inverse.solve(p, x, goal, "f16", "int8")
        with self.assertRaises(ValueError):
            inverse.solve(p, x+2, goal, "f16", "f32")

    def test_alias_and_noninjectivity(self):
        x = np.ones((5, 2), dtype="f")
        p = weights(dict(w1=[[.125, .125]], b1=[0.], w2=[[1.], [-1.]], b2=[0., 0.]), "f16")
        goal = forward(p, x, "f16")[0]
        q = replace(p, ("w1", (0, 0), .1875), "f16")
        status, hits = inverse.solve(q, x, goal, "f16", "f32")
        self.assertEqual(status, "ambiguous")
        self.assertEqual(len(hits), 2)
        self.assertNotEqual(hits[0][0], hits[1][0])
        self.assertGreater(len(brute_words(q, x, goal, "f16", "f32")), 1)

    def test_pins_and_evidence(self):
        read = lambda filename: json.loads((HERE / filename).read_text())
        study = read("results.json")
        controls = read("challenge.json")
        audit = read("audit.json")
        self.assertEqual(audit["sha256"], digest(HERE / "audit.py"))
        for pins in (study["pins"], controls["sha256"], read("diagnose.json")["hashes"]):
            for rel, sha in pins.items():
                self.assertEqual(sha, digest(HERE / rel))
        for key, edits in study["compact"].items():
            self.assertEqual(len(edits["word"]), 96)
            self.assertNotIn("F", edits["edits"]["word"])
            self.assertEqual(controls["challenge"][key+"_double"]["incorrect"], 16)
            self.assertEqual(controls["challenge"][key+"_double"]["guard_pass"], 0)
            self.assertEqual(controls["challenge"][key+"_double"]["drift_rows"],
                             controls["unseen"])
        self.assertEqual(audit["monotonicity"]["results"]["wide"]["decreases"], 0)


if __name__ == "__main__":
    unittest.main()
