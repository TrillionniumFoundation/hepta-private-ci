from collections import Counter
from itertools import product
import json
from pathlib import Path
import unittest
from .telecom_limit import points,subsets,curve,utility


class Information(unittest.TestCase):
    def test_every_possible_encoder(self):
        # Directly assign each target an outgoing symbol and optimize the decoder.
        outputs = list(subsets({"a","b"}))
        for counts in ((1,2,4,7),(1,1,1,1),(0,1,2,4)):
            group = Counter({k:n for k,n in zip(outputs,counts) if n})
            for n in (1,2,3):
                def best(words):
                    return sum(max(sum(group[t]*utility(points(t,z))[0] for t,v in zip(group,words) if v==i)
                                   for z in outputs) for i in range(n))
                score = max(best(words) for words in product(range(n),repeat=len(group)))
                self.assertEqual(curve([group],n)["objective"],score)

    def test_all_prices(self):
        r = json.loads(Path(__file__).with_name("telecom_limit.json").read_bytes())
        edges = {int(k):v for k,v in r["deterministic_frontier"].items()}
        self.assertEqual(edges,{19:249994,21:243330,22:233332})
        lo,hi = r["supporting_integer_prices"]
        for p in (0,lo-1,lo,hi,hi+1,20000):
            self.assertEqual(lo<=p<=hi,edges[21]+21*p==max(s+p*h for h,s in edges.items()))
        self.assertEqual([v["max_hits"] for v in r["additional_symbols"].values()],[22,32,36,40])
