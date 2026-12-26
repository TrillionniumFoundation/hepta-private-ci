from copy import deepcopy
import itertools
import json
import random
import unittest

from native_life import Ledger, as_counts, exact, packet, stats, Z, Q
from native_life_check import HERE, recompute, verify_domain


class Life(unittest.TestCase):
    def test_blocked_is_never_a_negative(self):
        state = Ledger()
        for i, flags in enumerate(((False,True),(True,False),(False,False)), 1):
            self.assertFalse(state.after(i, *flags, [(1, 1), (5, 0)]))
        self.assertEqual(state.rows(), [])
        self.assertEqual(state.totals, stats([]))
        with self.assertRaises(ValueError):
            state.after(4, True, None, [(1, 0)])
        with self.assertRaises(ValueError):
            state.after(4, 1, True, [(1, 0)])
        self.assertEqual(state.high, 3)

    def test_retraction_interleaving(self):
        inputs = [[(1,0)],[(3,0),(5,1)],[(17,1)],[(2**64-1,1),(3,1)]]
        for order in itertools.permutations(range(1, 5)):
            s = Ledger()
            for i, block in enumerate(inputs, 1):
                self.assertTrue(s.after(i, True, True, block))
            for k in order:
                s.revoke(k)
                self.assertEqual(exact(s.rows()), recompute(s.active)[2])
                with self.assertRaises(ValueError):
                    s.revoke(k)
                with self.assertRaises(ValueError):
                    s.after(k, True, True, inputs[k-1])
            self.assertEqual(exact(s.rows()), Z)

    def test_truncation_and_range(self):
        rng = random.Random(5291)
        for n in [0, 1, 2, 3, 8, 31, 100, 507]:
            data = [(rng.getrandbits(64)|1, rng.randrange(2)) for _ in range(n)]
            w = exact(data)
            self.assertEqual(w, recompute({1:data})[2])
            self.assertEqual(w, [-z for z in exact([(x,1-y) for x,y in data])])
            self.assertLessEqual(sum(map(abs, w[:-1])), Q//4)
            self.assertLessEqual(abs(w[-1]), Q//4)
            for x, _ in data:
                self.assertLessEqual(abs(w[-1]+sum(w[j] for j in range(64) if x >> j & 1)), Q//4+1)
        self.assertEqual(stats([(1,1)])[0:3], [1,1,1])

    def test_projection_and_order(self):
        s = Ledger()
        for row in [(0,1),(2,1),(-1,0),(1<<64,1),(True,0),(3,True),(1,2)]:
            with self.assertRaises(ValueError):
                s.after(1, True, True, [row])
        self.assertEqual(s.high, 0)
        self.assertEqual(list(as_counts(stats([]))), ["n","y","x","xy"])
        self.assertTrue(packet(as_counts(stats([]))).startswith(b'{"n":0,"y":0'))

    def test_score_trace_mismatch(self):
        # Five or more windows are not required for this one-block failure case.
        fake = {"decisions":"0"*64,"panels":[dict(n=1,trials=1,confusion=[1,0,0,0],
                accepted=1,credited=1,retained=0,revoked=1,dataset=recompute({})[1],change=0,
                trace="0"*64,head="0"*64,bytes=dict(journal=1,witness=1,control=1))]}
        for k in ("retained","credited","n","revoked",None):
            m = deepcopy(fake)
            if k:
                m["panels"][0][k] += 1
            with self.assertRaises(ValueError):
                verify_domain([(True,True,[(1,0)])], m)

    def test_frozen_digests(self):
        from hashlib import sha256
        published = json.loads((HERE/"native_life.json").read_bytes())
        for k,v in published["code"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(), v)
        for d,n,accepted,labels in [("airline",1361,41,401),("retail",3378,113,1383)]:
            v = published[d]
            self.assertEqual((sum(v["confusion"]),v["accepted"],v["credited"]),(n,accepted,labels))
            self.assertEqual(v["panels"][-1]["retained"],0)
            self.assertEqual(v["revoked"],accepted)


if __name__ == "__main__":
    unittest.main()
