from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import os
import unittest
import order_rank as q


DATA = json.loads(Path(__file__).with_name("order_rank.json").read_bytes())
ARGS = [os.getenv(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


def edges(weights):
    def lookup(prefix,cue,arm):
        counts = Counter(dict(weights(prefix)))
        return counts,sum(counts.values())
    return lookup


class Ranked(unittest.TestCase):
    def test_finite(self):
        # All 31 strings of length at most four including the empty string.
        for a,b,stop in product((1,2,3),repeat=3):
            lookup = edges(lambda p:[("a",a),("b",b),("",stop)] if len(p)<4 else [("",1)])
            full = []
            for j in range(5):
                for y in product("ab",repeat=j):
                    mass = F(a**y.count("a")*b**y.count("b"),(a+b+stop)**j)
                    if j<4:
                        mass *= F(stop,a+b+stop)
                    full.append((y,mass))
            full.sort(key=lambda r:(-r[1],len(r[0]),r[0]))
            # Here termination is a function of the four-symbol state, without a clock.
            self.assertEqual(q.top(lookup,0)[0],full[:16])

    def test_infinite(self):
        lookup = edges(lambda p:[("x",1),("",1)])
        a = [(("x",)*i,F(1,2**(i+1))) for i in range(16)]
        self.assertEqual(q.top(lookup,0)[0],a)
        path,visits,_ = q.top(edges(lambda p:[("x",1)]),0)
        self.assertEqual((path,visits),([],20))
        cyc = edges(lambda p:[("b",1),("a",1),("",1)])
        paths = [(y,F(1,3**(n+1))) for n in range(5) for y in product("ab",repeat=n)]
        self.assertEqual(q.top(cyc,0)[0],paths[:16])

    def test_support(self):
        lookup = edges(lambda p:[("x",1)] if len(p)<2 else [("",1)])
        for word,j in (("z",0),("y",1),("xy",2),("x",3),("xx",4)):
            self.assertEqual(q.inspect(lookup,0,tuple(word),set("xy")),j)

    def test_tables(self):
        self.assertEqual(q.combine(DATA["folds"].values()),DATA["summary"])
        for panel in [DATA["summary"],*DATA["folds"].values()]:
            for result in panel.values():
                for k in ("local","shared"):
                    self.assertEqual(result[k][6:13],result[k+"_plus"][6:13])
                d = result["diff"]
                for j in range(5):
                    for prefix,x in (("_plus",0),("",10)):
                        a,b = (result[k+prefix][j+1] for k in ("local","shared"))
                        self.assertEqual(a+d[x+j]-d[x+j+5],b)
        self.assertEqual(DATA["summary"]["unseen"]["shared_plus"][:11],
                         [213,2,6,14,21,32,41,1,118,10,43])

    @unittest.skipUnless(all(ARGS),"original simulated trajectories")
    def test_archives(self):
        self.assertEqual(q.report(*map(Path,ARGS)),DATA)


if __name__=="__main__":
    unittest.main()
