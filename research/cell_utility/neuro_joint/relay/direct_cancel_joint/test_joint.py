import unittest
from itertools import combinations,combinations_with_replacement,product
from random import Random
from fractions import Fraction as F
from .schedule import allocate,price,validate,lower,layers,lp,verifier
from .transport import exchange
from ..direct_cancel_match.wire import exchange as old


class Test(unittest.TestCase):
    def test_triangle(self):
        rows = [(1,2),(1,3),(2,3)]
        self.assertEqual(layers(rows,set())[0],{})
        self.assertEqual(lower(rows,set()),F(3,2))
        t,d = lp(rows,set())
        self.assertEqual(verifier(rows,set(),t,d),2)
        self.assertTrue(all(price(out,set())>=2 for out in product(*rows)))
        d[0][1] += 1
        with self.assertRaises(ValueError):
            verifier(rows,set(),t,d)
        self.assertEqual(lp(rows,set(),limit=7),({},()))
        forced = rows+[(2,)]
        c = allocate(dict(enumerate(forced)),Random(4))[2]
        self.assertEqual(c["expected_calls"],2)
        self.assertEqual(c["simple"],2)
        self.assertEqual(c["lp"],0)

    def test_small(self):
        types = [s for n in (1,2,3) for s in combinations((1,2,3),n)]
        for rows in combinations_with_replacement(types,3):
            keys = dict(enumerate(rows))
            t,d = lp(rows,set())
            best = verifier(rows,set(),t,d)
            selected,laws,c = allocate(keys,Random(3))
            self.assertEqual(best,c["lower"])
            self.assertEqual(best,c["expected_calls"])
            self.assertTrue(all(v in keys[i] for i,v in selected.items()))
            # Rejoin independent components and enumerate actual outcomes
            # including all keys forced by singletons.
            total = F(0)
            for atoms in product(*(table.items() for ids,table in laws)):
                prob = F(1)
                used = set()
                for atom,w in atoms:
                    prob *= w
                    used.update(atom)
                total += prob*len(used)
            self.assertEqual(total,best)

    def test_mixed(self):
        rows = [(1,2),(1,3,4),(1,5,6,7)]
        t,_ = layers(rows,set())
        self.assertEqual(validate(rows,set(),t),lower(rows,set()))
        self.assertEqual(layers(rows,set(),budget=0)[0],{})
        bad = dict(t)
        x = next(iter(bad))
        bad[x] += F(1,10)
        with self.assertRaises(ValueError):
            validate(rows,set(),bad)
        # One component, more than both search limits, must report a gap.
        case = {i:(0,i+1) for i in range(121)}
        found,laws,c = allocate(case,Random(1))
        self.assertEqual(c["unresolved"],1)
        self.assertLess(c["lower"],c["expected_calls"])
        self.assertEqual(len(found),121)

    def test_exchange(self):
        day = "2000-01-01"
        a,b,c = [(key,day) for key in ("A","BB","CCC")]
        rows = ((a,b),(a,c),(b,c))
        keys = dict(enumerate(rows))
        owners = {0:0,1:4,2:5}
        fn = (a,b,c).index
        g,laws,stats = exchange("global",keys,owners,4,5,fn)
        self.assertEqual(stats["calls"],2)
        self.assertTrue(all(fn(x)==v for x,v in g.values()))
        _,_,ref = old("pair",keys,owners,4,5,fn)
        for field in ("upload","reply","ack","bytes","packets"):
            self.assertEqual(ref[field],stats[field])
        out,_,s = exchange("local",keys,owners,4,5,fn)
        self.assertEqual(s["calls"],3)
        self.assertEqual(s["bytes"],0)
        self.assertEqual(exchange("local",{1:keys[1]},{1:4},4,5,fn)[0][1],out[1])
        for mode in ("local","global"):
            empty = exchange(mode,{},{},1,6,fn)[2]
            self.assertEqual(empty["calls"],0)
            self.assertEqual(empty["bytes"],98 if mode=="global" else 0)
