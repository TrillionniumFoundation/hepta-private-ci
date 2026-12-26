from itertools import permutations
from pathlib import Path
import json
import unittest

from arrival import best_subset,table,plan,POLICIES


class Admission(unittest.TestCase):
    def test_monotone(self):
        values = [m.bit_count() for m in range(16)]
        weights = [21,32,43,54]
        for k in ("expect","guard"):
            v,m = table(values,weights,k)
            scale = 24 if k=="expect" else 1
            self.assertEqual(v[0,0],(10*scale,-sum(weights)*scale))
            for (s,o,i),t in m.items():
                self.assertEqual(t,o|1<<i)
            v,m = table([0]*16,weights,k)
            self.assertTrue(all(o==t for (s,o,i),t in m.items()))

    def test_wait_or_invest(self):
        # An isolated role hurts immediately, terms become valuable only together.
        score = [10 if not i else 100 if i==15 else 0 for i in range(16)]
        for k in ("expect","guard"):
            v,m = table(score,[1]*4,k)
            self.assertTrue(all(m[0,0,i]==1<<i for i in range(4)))
            self.assertEqual(v[0,0][0],100*(24 if k=="expect" else 1))
        self.assertEqual(best_subset(15,[2]*16,[0]*16),0)

    def test_rebuild(self):
        record = json.loads(Path(__file__).with_name("arrival.json").read_text())
        obs = {int(i):a for i,a in record["observations"].items()}
        doc = plan(obs)
        record.pop("code")
        self.assertEqual(json.loads(json.dumps(doc)),record)
        for k in POLICIES:
            for perm,route in zip(permutations(range(4)),doc["visits"][k],strict=True):
                s = 0
                for j,q in zip(perm,route,strict=True):
                    s |= 1<<j
                    self.assertEqual(s&q,q)


if __name__=="__main__":
    unittest.main()
