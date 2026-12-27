"""Distinguish score marginals from joint evidence and check stored replacement tables."""
from collections import Counter
from itertools import permutations
from pathlib import Path
import json
import unittest

from desk_fosd import OUT,encode,reference
from desk_fosd_small import exact
from desk_shift import K,summarize

ROOT = Path(__file__).resolve().parent


class Deploy(unittest.TestCase):
    def test_same_marginals(self):
        same = [(0,0),(0,7),(0,7),(7,7)]
        other = [(0,7),(0,7),(0,7),(7,0)]
        self.assertEqual(list(map(sorted,zip(*same))),list(map(sorted,zip(*other))))
        for rows in (same,other):
            for k,(ok,w) in enumerate(exact(rows)):
                result = OUT.unpack(reference(encode(Counter(rows),k),40,0)[1])
                self.assertEqual(result[0],int(ok and w>0))
        self.assertGreater(exact(same)[1][1],0)
        self.assertEqual(exact(other)[1][1],0)

    def test_no_negative_crossing(self):
        all_positive = encode(Counter({(0,7):5}),5)
        self.assertEqual(OUT.unpack(reference(all_positive,40,0)[1])[:2],(1,1))
        same = encode(Counter({(2,2):5}),5)
        self.assertEqual(OUT.unpack(reference(same,40,0)[1])[:2],(0,1))

    def test_published(self):
        summary = json.loads((ROOT/"desk_shift_summary.json").read_bytes())
        for name,n in (("primary",462),("s",531),("q",531),("m",531)):
            doc = json.loads((ROOT/("desk_shift_"+name+".json")).read_bytes())
            self.assertEqual(len(doc["rows"]),n)
            self.assertEqual(len(summary[name]["budget"]),len(K))
            for key,value in summarize(doc["rows"]).items():
                self.assertEqual(value,summary[name][key])
        self.assertEqual(summary["primary"]["budget"][0],[0,57,230,55])

    def test_bilateral(self):
        doc = json.loads((ROOT/"desk_shift_primary.json").read_bytes())
        rows = dict(zip(permutations(doc["indices"],2),doc["rows"],strict=True))
        for (i,j),(wins,losses,net,cdf,mean,r,flags) in rows.items():
            other = rows[j,i]
            self.assertEqual(other[:3],[losses,wins,-net])
            self.assertEqual(flags & other[-1],0)
            self.assertEqual(r,min(cdf,mean))
            self.assertTrue(r<0 or other[-2]<0)


if __name__=="__main__":
    unittest.main()
