from unittest import TestCase
import json
from .run import HERE,lock
from .observer import CELLS,SEEDS,NAMES,LIMIT
from .replay import GROUPS,PRICE


class Test(TestCase):
    def test_counts(self):
        r = json.loads((HERE/"fit.json").read_bytes())
        self.assertEqual(r["source"],lock())
        training = r["training"]
        dist = training["meta"]["observers"]
        self.assertEqual(sum(dist),2553)
        multiplicity = lambda counts:sum((k+1)*v for k,v in enumerate(counts))
        total = multiplicity(dist)
        self.assertLessEqual(total,LIMIT)
        for n in CELLS:
            for seed in SEEDS:
                prof = [training["profiles"][f"{n}/{g}"][str(seed)] for g in ("full","0","1")]
                self.assertEqual(multiplicity(prof[0]),total)
                self.assertEqual(multiplicity(prof[1])+multiplicity(prof[2]),total)
                rows = training["reports"][f"{n}/full"]
                dense = rows[f"{seed}/dense"]
                self.assertEqual(dense[1],sum(prof[0])-2553)
                self.assertEqual(dense[1],dense[2])
                for mode in NAMES:
                    x = rows[f"{seed}/{mode}"]
                    self.assertGreaterEqual(x[1],x[2])
                    self.assertGreaterEqual(x[1],abs(x[3]))
                    self.assertGreaterEqual(x[2],abs(x[4]))
                    self.assertGreaterEqual(x[0],92*(n-1))
                    self.assertEqual(x[0]==92*(n-1),x[7]==3)

    def test_parity(self):
        selection = json.loads((HERE/"selection.json").read_bytes())
        old = json.loads((HERE.parent/"direct_cancel_bitmap/results.json").read_bytes())
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(result["choice"],selection["choice"])
        self.assertEqual(result["training"],selection["training"])
        self.assertEqual(result["evaluation"]["audit"],old["evaluation"]["audit"])
        for n in CELLS:
            for g,names in GROUPS.items():
                k = f"{n}/{g}"
                rows = result["evaluation"]["scores"][k]
                before = old["evaluation"]["scores"][k]
                self.assertEqual(rows["central"][0],before["central"][0])
                self.assertEqual(rows["0/dense"][0],before["dense"][0])
                for seed in SEEDS:
                    base = rows[f"{seed}/dense"]
                    for mode in NAMES:
                        x = rows[f"{seed}/{mode}"]
                        self.assertLessEqual(abs(x[0]+x[1]-base[0]),1)
                        self.assertLessEqual(abs(x[1]-x[3]-round((x[2]-base[2])*PRICE*10**12)),1)
