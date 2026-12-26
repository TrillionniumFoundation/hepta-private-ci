from itertools import product
from random import Random
from unittest import TestCase

from .ceiling import ORDERS,optimize
from .flow import flow,verify


def brute(dataset):
    keys = sorted({k for _,rows in dataset for k,_,_,_ in rows if k is not None})
    best = 0
    for flags in product((0,1),repeat=len(keys)):
        policy = dict(zip(keys,flags,strict=True))
        positions = []
        for weight,block in dataset:
            selected = [j for j,(k,_,_,_) in enumerate(block) if policy.get(k,0)]
            positions.append([weight*sum(10*(block[o[j]][2]-block[j][1])-1 for j in selected) for o in ORDERS])
        worst = min(map(sum,product(*positions)))
        best = max(best,worst)
    return best


class CutTests(TestCase):
    def test_exhaustive(self):
        rng = Random(801)
        for _ in range(35):
            sample = [(rng.randrange(1,4),[(rng.choice((None,0,1,2,3,4)),rng.randrange(2),rng.randrange(2),
                                           bool(rng.randrange(2))) for _ in range(4)]) for _ in range(2)]
            best = brute(sample)
            record,_ = optimize(sample)
            self.assertEqual(best,record["certificate"]["units"])

    def test_merging(self):
        rows = [(0,0,1,True)]+[(1,1,1,False)]*3
        distinct,_ = optimize([(1,rows)])
        merged,_ = optimize([(1,[(0,y,z,b) for _,y,z,b in rows])])
        self.assertGreater(distinct["robust"],merged["robust"])
        self.assertEqual(distinct["certificate"]["units"],9)
        self.assertEqual(merged["certificate"]["units"],6)

    def test_adversarial(self):
        # A single alternate success can always be assigned away from the only original failure.
        rows = [(0,0,1,True)]+[(1,1,0,False)]*3
        v,_ = optimize([(1,rows)])
        self.assertEqual(v["robust"],0)
        self.assertGreater(v["other"]["same"],0)
        self.assertGreater(v["other"]["uniform"],0)

    def test_absence(self):
        data,_ = optimize([(1,[(None,0,1,False)]*4)])
        self.assertEqual(data["robust"],0)
        self.assertEqual(data["switches"],0)
        self.assertEqual(data["classes"],0)

    def test_flow(self):
        edges = {(0,2):4,(2,1):1,(2,3):5,(3,1):4}
        x,s = flow(4,edges)
        self.assertEqual(verify(4,edges,x,s)["cut"],4)
        altered = x.copy()
        altered[2,3] -= 1
        with self.assertRaises(ValueError):
            verify(4,edges,altered,s)
        with self.assertRaises(ValueError):
            verify(4,edges,x,{0,2})

    def test_context(self):
        from .run import key,suite
        bits = bytes(3)
        for mode in ("global","global_constant"):
            self.assertEqual(key(mode,"d","a",bits,1),key(mode,"s","b",bits,2))
        for mode in ("domain","teacher","panel","global"):
            self.assertEqual(key(mode,"d","a",bits,1),key(mode,"d","a",bits,2))
            self.assertIsNone(key(mode,"d","a",None,1))
        panels = {("d","a"):dict(rows=[[(bits,0,1,True)]*4],original=0),
                  ("d","b"):dict(rows=[[(bits,1,0,True)]*4]*2,original=0)}
        result,_ = suite(panels,"balanced")
        self.assertEqual(result["classes"]["domain"]["robust"],0)
        self.assertEqual(result["classes"]["teacher"]["robust"],.45)
