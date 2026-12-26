"""Independent combinatorial checks, all correction directions, all 16 dry fixtures."""
from collections import Counter
from itertools import permutations
from pathlib import Path
import os
import unittest

from . import public as p

y,g,l=p.y,p.g,p.l


class TestFinite(unittest.TestCase):
    def test_evidence(self):
        _,law=l.certify()
        expected={"prefix":((132,672),(220,972),(264,1140)),
                  "scope":((132,648),(244,996),(288,1164))}
        for mode,rows in expected.items():
            for n,(hits,reads) in enumerate(rows,1):
                for fee in (0,1):
                    row=law[f"{mode}/{n}/{fee}"]
                    self.assertEqual((row["hits"],row["reads"]),(hits,reads))
        self.assertEqual(len(set(l.worlds())),384)

    def test_information_boundary(self):
        for slots in permutations("ABCD"):
            for kind in (*l.AMBIGUOUS,"correction"):
                left,right=[l.World(kind,"".join(slots),b) for b in (0,1)]
                self.assertNotEqual(left.target(),right.target())
                for n in range(5):
                    self.assertEqual(l.observe(left,"prefix",n),l.observe(right,"prefix",n))
                    self.assertEqual(l.observe(left,"scope",n)==l.observe(right,"scope",n),
                                     kind in l.AMBIGUOUS)

    def test_pack(self):
        for n in p.a.BUDGET:
            for size in range(n+1):
                for value in range(1<<size):
                    b=(1<<6)|(size<<4)|value
                    self.assertEqual(p.pack(p.unpack(b,n),n),b)
            self.assertEqual(p.pack(p.unpack(0,n),n),0)
            for v in (1,127,128,255):
                with self.assertRaises(ArithmeticError):
                    p.unpack(v,n)

    def test_dry(self):
        repo=Path(os.environ["TAU_REPO"])
        env=g.environment(repo)
        routes=y.schedule(env)
        self.assertEqual(len(routes),108)
        count=Counter()
        for index in range(16):
            q,m=y.generate(y.DRY,index,env,routes)
            prior=y.trace(q)
            y.verify_projection(q,m)
            self.assertEqual(prior,y.trace(q))
            count[m.kind]+=1
            if m.kind=="correction":
                options=[]
                for direction in (0,1):
                    text=y.utterance(m.kind,m.ids,q.env[1].reservations,direction)
                    s=g.Session(*q.env,q.owner,text)
                    options.append((s.handles,s.mentions,y.extra(text,s.handles)))
                self.assertEqual(options[0][:2],options[1][:2])
                self.assertEqual({v[2] for v in options},{0,1})
        self.assertEqual(set(count),set(l.KINDS))
