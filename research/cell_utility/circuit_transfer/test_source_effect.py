from collections import Counter
from fractions import Fraction as Q
import json
import os
from pathlib import Path
import unittest

import numpy as np
import source_effect_fit as f
import source_effect as s


def sample(name,i):
    return f.t.prefix.Step(str(i%2),name+"/"+str(i),name,True,(i%2,1)+(0,)*62,1+i%2,False)


class Matched(unittest.TestCase):
    def test_unequal(self):
        data = {name:[sample(name,j) for j in range(9+k)] for k,name in enumerate(f.NAMES)}
        singles,mixes,joined = f.match(data)
        self.assertEqual(len(joined),36)
        self.assertTrue(all(len(p)==9 for p in mixes+list(singles.values())))
        self.assertEqual(Counter(x.teacher for rows in mixes for x in rows),dict.fromkeys(f.NAMES,9))
        self.assertEqual(set(s.sample for s in joined),set(s.sample for rows in mixes for s in rows))

    def test_synthetic_penalty(self):
        data = [sample("gpt",i) for i in range(9)]
        w = f.fit(data,3,True,4)
        self.assertEqual(w.shape,(2,65,3))
        for role in range(2):
            x,y = f.t.moments.matrix([r for r in data if r.x[0]==role]*4,3)
            expected = np.rint(f.t.moments.solve(x.T@x,x.T@y)*f.t.prefix.Q).astype(np.int64)
            self.assertTrue(np.array_equal(w[role],expected))

    def test_crossing_refused(self):
        with self.assertRaises(ValueError):
            f.match({name:[sample("gpt",i) for i in range(4)] for name in f.NAMES})


class Score(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(Path(__file__).with_name("source_effect.json").read_bytes())

    def test_training_lock(self):
        models = json.loads(Path(__file__).with_name("source_effect_lock.json").read_bytes())
        for name,rows in models.items():
            self.assertEqual(len(rows),37)
            size = 115 if name=="airline" else 723
            self.assertEqual(rows["joint"]["teachers"],[size]*4)
            for k in range(4):
                self.assertEqual(sum(rows["mix"+str(j)]["teachers"][k] for j in range(4)),size)
                self.assertEqual(rows["mix"+str(k)]["rows"],size)
                self.assertEqual(rows[f.NAMES[k]+"/match4"]["scale"],4)

    def test_directions(self):
        self.assertTrue(self.report["both"])
        self.assertFalse(self.report["across_domains"])
        for mode in ("equal","full"):
            for field in ("balanced","tools"):
                effect = self.report["contrasts"][mode][field]
                self.assertEqual(effect["wins"],5)
                self.assertTrue(Q(effect["by_domain"]["retail"])<0<Q(effect["mean"]))
        for item in self.report["summary"].values():
            self.assertEqual(Q(item["flipped"]),0)
            self.assertEqual(Q(item["false_tool"]),306)
            self.assertEqual(Q(item["missed"]),793)
            self.assertEqual(Q(item["hits"]),2553+Q(item["corrected"])-Q(item["lost"]))

    @unittest.skipUnless(os.getenv("TAU"),"requires public archives")
    def test_rebuild(self):
        self.assertEqual(s.run(Path(os.environ["TAU"])),self.report)


if __name__=="__main__":
    unittest.main()
