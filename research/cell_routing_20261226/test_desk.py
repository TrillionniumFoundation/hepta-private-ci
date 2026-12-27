"""Controls for branching, observation counts and independent receipt checks."""
from collections import Counter,defaultdict
from itertools import product
import unittest

from desk_panel import ACTION,CARDS,LOOKUP,PANELS,VISIBLE,episodes,stamp
from desk_sdk import advance,replay
from desk_trace import BASE,masks,sources,summary,trace


class Desk(unittest.TestCase):
    def test_suffix(self):
        self.assertEqual(stamp(),"7ab1b65279004ed2936392dc272faa03599c64f4791ef30a1ed4f64672061ab5")
        for name in PANELS[1:]:
            starts = defaultdict(set)
            for path in episodes(name):
                starts[VISIBLE[path[0]]].add(tuple(ACTION[j] for j in path))
            self.assertEqual(Counter(map(len,starts.values())),{12:48})

    def test_invalid(self):
        path = next(episodes("length"))
        r = trace(ACTION,path)
        self.assertTrue(r[3])
        self.assertEqual(r[4],sum(row[3] for row in r[2]))
        self.assertEqual(r[2][0][2],r[2][1][1])
        for early in ([4],[(ACTION[path[0]]+1)%4]):
            self.assertFalse(replay(path,early)[1])
            with self.assertRaises(ValueError):
                replay(path,early+[4])
        with self.assertRaises(ValueError):
            advance(True,2)
        with self.assertRaises(ValueError):
            replay(path,r[1][:-1])

    def test_four_cards(self):
        # Arbitrary scores for the two row orders, plus one additive offset per color.
        for a,b,x,y in product(range(-2,3),repeat=4):
            ok = [a+x>=0,a+y<0,b+x<0,b+y>=0]
            self.assertLessEqual(sum(ok),3)
        for j,(style,color,a,b) in enumerate(CARDS):
            other = CARDS.index((style,1-color,a,b))
            self.assertEqual(LOOKUP[VISIBLE[j]],j)
            self.assertNotEqual(ACTION[j],ACTION[other])

    def test_sources(self):
        tables,_ = sources(BASE)
        reports = {k:{p:summary(v,p) for p in PANELS} for k,v in tables.items()}
        flags,row = masks(reports,"train")
        self.assertEqual(row["patterns"],[740,1,2,0,25,0,0,0])
        self.assertEqual(sum(bool(n) for n in flags),28)
        for p in PANELS[1:]:
            self.assertEqual(masks(reports,p)[1]["union"][-1],0)
        accepted = [p for p,t in zip(episodes("train"),flags,strict=True) if t]
        self.assertEqual(Counter(ACTION[j] for p in accepted for j in p),{0:2,1:23,2:7,4:28})


if __name__=="__main__":
    unittest.main()
