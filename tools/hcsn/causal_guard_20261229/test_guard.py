"""Readout fidelity, scope and profile tests."""
import json
import unittest
import numpy as np
import guard
import verify_native as native
from guard import h
import run_history as runner


class Sidecar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.local = h.assemble()

    def test_bind(self):
        raw, output = runner.inputs()
        self.assertEqual(output, self.local)
        self.assertEqual(bytes.fromhex(raw["history.hex"].decode()), self.data)
        for bad in (self.data[:-1], self.data+b"\0", bytes([self.data[0]^1])+self.data[1:],
                    self.data[:-4]+bytes([self.data[-4]^1])+self.data[-3:]):
            with self.assertRaises(ValueError):
                list(guard.decode(bad))

    def test_sidecar(self):
        report = guard.evaluate()
        self.assertEqual(report, json.loads((guard.ROOT/"GUARD.json").read_text()))
        self.assertEqual(report["scores"]["risk"]["0.1B"]["half"]["alerts"]["5"]["newly_missed"], 5)
        self.assertFalse(report["scores"]["risk"]["0.1B"]["five_sixths"]["improved_brier"])
        for value in (np.nan, -1., 1.1, np.inf):
            with self.assertRaises(ValueError):
                guard.readout(guard.assign(1), np.array([value], dtype="f"))
        with self.assertRaises(ValueError):
            guard.verify_f32(guard.assign(1), 5)


    def test_bound(self):
        for cost in (1, 5):
            wrong = 6-cost
            x = np.array([0., .5, 5/6, 1.], "f")
            with self.assertRaises(ValueError):
                guard.bound_readout(cost, guard.assign(wrong), x)
            for mode, blob in ((cost, guard.assign(wrong)), (100+wrong, guard.assign(cost))):
                with self.assertRaises(ValueError):
                    native.bound_native(None, cost, blob, mode, x.view("u4"))
        for x in [np.array([-.0], "f"), np.array([0.0], "d"), np.array([], "f")]:
            with self.assertRaises(ValueError):
                guard.bound_readout(1, guard.assign(1), x)

    def test_integer_boundaries(self):
        from fractions import Fraction as F
        q = native.Q
        for cost in (1, 5):
            t = F(cost, 1+cost)
            m = (t+F(9, 10))/2
            chosen = sorted({int(v*q)+offset for v in (t, m, F(9, 10)) for offset in range(-4, 5)} | {0,q})
            expected = []
            for a in chosen:
                p = F(a, q)
                v = p+max(0,p-t)/4-max(0,p-m)/2
                expected.append(int(v*q+F(1,2)))
            self.assertEqual(native.independent(np.array(chosen), cost).tolist(), expected)

    def test_archived_native(self):
        data = json.loads((guard.ROOT/"NATIVE.json").read_bytes())
        self.assertEqual(data["compiler"]["source_sha256"], h.sha((guard.ROOT/"guarded.hepta").read_bytes()))
        self.assertEqual(data["exhaustive_lanes"], 2*(native.Q+1) + 2*(native.Q//2+1))
        self.assertEqual(data["historical_lanes"], 4*self.local["paired_scores"])
        self.assertEqual(data["success_lanes"], sum(data[k] for k in
                         ("exhaustive_lanes", "low_identity_lanes", "historical_lanes")))
        self.assertEqual(len(data["controls"]), data["rejected"])
        rows = list(guard.decode(self.data))
        for panel, size, policy, spans, y, old in rows:
            for method, cost in guard.MODES.items():
                r = data["replay"][panel][size][method]
                q = np.floor(old.astype("d")*native.Q+.5)
                exact = (native.independent(q, cost)/native.Q).astype("f")
                exact[old < .5] = old[old < .5]
                result = guard.statistics(spans, y, old, exact)
                self.assertEqual(result, {k:r[k] for k in result})
                self.assertEqual(r["alerts"][str(cost)]["flips"], 0)


if __name__ == "__main__":
    unittest.main()
