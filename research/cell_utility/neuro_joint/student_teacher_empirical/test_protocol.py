from random import Random
from unittest import TestCase

from . import protocol as p

np,r = p.np,p.r


class Trial(TestCase):
    def test_unchanged(self):
        rng = Random(104)
        raw = bytes(rng.choices(p.x.ALPHABET,(6,1,1,1,1),k=p.N*p.P))
        order = list(range(p.P))
        rng.shuffle(order)
        old = r.simulate(raw,[k//16 for k in range(p.P)],order)
        new = p.simulate(raw,order)
        for method in p.STATIC:
            if method=="pooled_47":
                continue
            prior = old["records"][method]
            actual = new["records"][method]
            self.assertEqual(actual["first"],prior["first"])
            self.assertEqual(actual["model"],prior["choices"])
            self.assertEqual(actual["scores"],prior["scores"])
        self.assertEqual(new["payload"],p.P*47*6)

    def test_prefix(self):
        rng = Random(3)
        raw = bytes(rng.choices(p.x.ALPHABET,(6,1,1,1,1),k=p.N*p.P))
        indices = r.project(raw)
        altered = indices.copy()
        altered[:,p.B:] = (altered[:,p.B:]+1)%5
        changed = np.array(p.x.ALPHABET,dtype=np.uint8)[altered].tobytes()
        a = p.simulate(raw,list(range(p.P)))
        b = p.simulate(changed,list(range(p.P)))
        self.assertEqual(a["priors"],b["priors"])
        self.assertEqual(a["gate"],b["gate"])
        for key in p.MIX:
            self.assertEqual(a["records"][key]["model"],b["records"][key]["model"])

    def test_gate_and_floor(self):
        for code in (0,6):
            record = p.simulate(bytes([code])*p.N*p.P,list(range(p.P)))
            for name,row in record["records"].items():
                self.assertEqual(list(map(bool,row["first"])),[code==0]*p.P)
