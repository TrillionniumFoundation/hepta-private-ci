"""Algebra and no-lookahead checks on artificial records before evaluation."""
from fractions import Fraction as F
import math
import random
import unittest

from transfer_input import Counts, bucket, blob, donors, project, SOURCES, TARGET
from transfer_forecast import forecast, step, run, MASKS, START, normalize
from transfer_score import stats


class Transfer(unittest.TestCase):
    def test_manifest(self):
        objects = [blob(domain,i) for i in range(4) for domain in (*SOURCES,TARGET)]
        self.assertEqual(len({x["git_blob"] for x in objects}),12)
        self.assertEqual(sum(x["bytes"] for x in objects),295933742)

    def test_visibility(self):
        rows = [{"role":"user","content":"question"},
                {"role":"assistant","tool_calls":[{},{}]},
                {"role":"tool","requestor":"assistant","content":"{}"},
                {"role":"assistant","content":"text"},
                {"role":"tool","requestor":"user"},
                {"role":"assistant","content":"text"},
                {"role":"user","tool_calls":[{}]},
                {"role":"assistant","tool_calls":[{}]}]
        data,dropped = project(rows)
        self.assertEqual(dropped,2)
        self.assertEqual(data,[((0,0,0,0,(1,0,0)),1),((1,3,1,1,(1,1,0)),0)])
        last = project(rows[:3]+[{"role":"assistant","content":"x"*8000,"tool_calls":[{}]}])[0]
        self.assertEqual(data[0],last[0])
        self.assertEqual(data[1][0],last[1][0])
        self.assertNotEqual(data[1][1],last[1][1])
        self.assertEqual([bucket(n) for n in (0,1,2,3,4,8,16,80)],[0,1,2,2,3,4,5,5])

    def test_leave_source_out(self):
        c = {domain:[Counts() for _ in range(4)] for domain in SOURCES}
        for d in c.values():
            for i,p in enumerate(d):
                p.add([((0,i,0,0,(0,0,0)),i%2)]*(i+1))
        for t in range(4):
            g = donors(c,t)
            self.assertEqual(g[3].total[()],2*(10-t-1))
            self.assertEqual(g[3].total[(0,t)],0)

    def test_exact_prior(self):
        y = (0,1,2,1,(2,0,1))
        a,b = Counts(),Counts()
        a.add([(y,1)]*3)
        b.add([(y,0)]*100)
        x = F(1,2)
        for _ in range(6):
            x = (3+8*x)/27
        self.assertAlmostEqual(forecast(a,b,y)[0],float(x),14)
        beyond = Counts()
        beyond.add([(y,0)]*320)
        self.assertEqual(forecast(a,b,y)[0],forecast(a,beyond,y)[0])

    def test_group_delay(self):
        y = (0,1,2,1,(2,0,1))
        a = Counts()
        w = [normalize([math.log(p) for p in START],m) for m in MASKS]
        records = [(y,0)]*99+[(y,1)]
        x = step(a,[a]*4,records,w)
        self.assertEqual(a.total[()],0)
        self.assertAlmostEqual(x[5][0],math.log(2))
        self.assertEqual(x[5][2],.99)

    def test_order_and_bounds(self):
        rng = random.Random(6457)
        seq = {i:[((i%2,0,j%4,0,(0,0,0)),rng.randrange(2))
                  for j in range(1+rng.randrange(20))] for i in range(600)}
        source = [Counts() for _ in range(4)]
        for m in range(1,4):
            source[m].add([((0,0,0,0,(0,0,0)),m%2)]*120)
        trace,info = run(seq,source)
        self.assertEqual(run({0:seq[0]},source)[0][0],trace[0])
        dims = dict(tasks=len(seq),trials=4*len(seq),empty=0,scored=sum(map(len,seq.values())))
        blocks,summary = stats(trace,dict(info=info,dims=dims))
        self.assertLessEqual(summary["max_regret_minus_limit"],1e-9)
        self.assertEqual(len(blocks),600)
        trace[-1][2][5][0] = 12.0
        with self.assertRaises(ValueError):
            stats(trace,dict(info=info,dims=dims))


if __name__ == "__main__":
    unittest.main()
