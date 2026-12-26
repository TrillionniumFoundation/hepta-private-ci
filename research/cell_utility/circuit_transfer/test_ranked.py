from itertools import combinations,product
import json
import os
from pathlib import Path
import unittest

import numpy as np

import ranked as r
import ranked_eval as e


def stable(data):
    return {k:v for k,v in data.items() if k!="ns"}


class Ranking(unittest.TestCase):
    def test_exact_extreme(self):
        for values in product(range(3),repeat=5):
            for m in (2,3,4):
                worst = sum(sorted(values)[:m-1])/m
                best = sum(sorted(values)[-m:])/m
                lists = [k for n in range(m,6) for k in combinations(range(5),n)]
                self.assertEqual(best,max(sum(values[i] for i in k)/len(k) for k in lists))
                self.assertEqual(worst,min(sum(values[i] for i in k if i!=j)/len(k)
                                           for j in range(5) for k in lists))

    def test_separation(self):
        p = np.repeat([12,0],256).astype(np.int32)
        x = np.repeat([7243,0],256).astype(np.int32)
        keep = np.repeat([1,0],256).astype(np.int32)
        self.assertEqual(r.reference(p,None,keep),bytes([3,0,0,0]))
        self.assertEqual(r.reference(p,x,keep),bytes([3,0,1,0]))
        self.assertEqual(r.reference(p,x,1-keep),bytes([3,0,2,0]))
        for bad in (np.ones(512),keep*0,1+keep,keep[:-1]):
            with self.assertRaises(ValueError):
                r.packet(p,x,bad)

    def test_records(self):
        a,b = (json.loads((r.HERE/name).read_bytes()) for name in
               ("ranked_local.json","ranked_other.json"))
        self.assertEqual(stable(a),stable(b))
        c = a["simulation"]
        self.assertEqual(c["adverse"],4*1024)
        self.assertEqual(c["encoded_bits"],(1408*16+1024*8176)*512)
        self.assertEqual(c["frames"],1408+1024*6)
        self.assertEqual(sum(v["go"][0] for v in c["cases"]),384)
        self.assertEqual(a["rejected"],4356)

    @unittest.skipUnless(os.getenv("HIA") and os.getenv("CC_HIA"),"requires pinned HIA")
    def test_execute(self):
        got = e.verify(Path(os.environ["HIA"]),Path(os.environ["CC_HIA"]))
        self.assertEqual(stable(got),stable(json.loads((r.HERE/"ranked_local.json").read_bytes())))


if __name__=="__main__":
    unittest.main()
