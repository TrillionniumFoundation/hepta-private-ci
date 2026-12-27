from fractions import Fraction as F
from itertools import product
from pathlib import Path
from collections import Counter
import json
import os
import unittest

import order_reserve as q

DATA = Path(__file__).with_name("order_reserve.json")
ARGS = [os.getenv(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


class Reserve(unittest.TestCase):
    def test_oracle(self):
        # Finite tree. Every terminal path has at least two symbols.
        ys = [y for n in range(2,5) for y in product("ab",repeat=n)]
        for a,b in product((1,2,4),repeat=2):
            def oracle(y,_,arm):
                if len(y)==4:
                    return Counter({"":1}),1
                m = int(len(y)>1)
                return Counter({"a":a,"b":b},**({"":1} if m else {})),a+b+m
            def priority(y):
                mass = F(1)
                for j,z in enumerate(y+("",)):
                    votes,n = oracle(y[:j],0,None)
                    mass *= F(votes[z],n)
                return -mass,len(y),y
            order = sorted(ys,key=priority)
            for old in [ys,ys[::2],order[:20],order[2:16],[]]:
                known = q.r.b.Support(old)
                for n in (1,5,16):
                    main,new,_,_ = q.decode(oracle,1,known,n)
                    self.assertEqual(main,order[:n])
                    self.assertEqual(new,[v for v in order if v not in known.paths][:n])

    def test_long_collision(self):
        # All lengths >= 4 share the same suffix. Skipping visits without
        # accounting for the trie would lose the first admissible result.
        choices = [("a",)*j for j in range(2,26)]
        support = q.r.b.Support(choices)
        def lookup(y,q,arm):
            if len(y)<2:
                return Counter({"a":1}),1
            return Counter({"a":1,"":1}),2
        main,new,_,_ = q.decode(lookup,0,support,5)
        self.assertEqual(main,choices[:5])
        self.assertEqual(new,[("a",)*i for i in range(26,31)])
        self.assertEqual(q.decode(lambda *x:({"a":1},1),0,support,5)[:2],([],[]))

    def test_slots(self):
        self.assertEqual(q.select([],list(range(16)),list(range(1,8)),4),list(range(16)))
        self.assertEqual(q.select([1,2],[3],[2],4),[1,2,3])
        old = list(range(16))
        fresh = list(range(12))+list(range(20,24))
        self.assertEqual(q.select(old,old,fresh,4),fresh)
        self.assertEqual(q.select(old,old,[],4),old)

    def test_panels(self):
        data = json.loads(DATA.read_bytes())
        self.assertFalse(data["passed"] or data["live"])
        self.assertEqual(q.combine(data["folds"].values()),data["summary"])
        for key,v in data["summary"]["unseen"].items():
            self.assertEqual(v[1],16*v[0])
            self.assertEqual(v[15],0)
        self.assertEqual(data["summary"]["unseen"]["shared/quarter/4"][:10],
                         [213,3408,1077,2,29,0,0,3,0,0])

    @unittest.skipUnless(all(ARGS),"original simulated trajectories")
    def test_archives(self):
        self.assertEqual(q.report(*map(Path,ARGS)),json.loads(DATA.read_bytes()))


if __name__=="__main__":
    unittest.main()
