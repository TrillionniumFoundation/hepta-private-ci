from itertools import product
from fractions import Fraction as F
from unittest import TestCase
from .trees import TREE,STAR,decode,shape,describe,census,rank


def legal(p):
    for j in range(1,len(p)+1):
        seen = set()
        while j and j not in seen:
            seen.add(j)
            j = p[j-1]
        if j:
            return False
    return True


class Test(TestCase):
    def test_small(self):
        for n in range(2,6):
            brute = {p for p in product(range(n),repeat=n-1) if legal(p)}
            decoded = [decode(w)[0] for w in product(range(n),repeat=n-2)]
            self.assertEqual(len(decoded),len(brute))
            self.assertEqual(set(decoded),brute)
            for p in brute:
                key,cuts,degrees = shape(p)
                masks = [0]*n
                heights = []
                for j in range(1,n):
                    i,h = j,0
                    while i:
                        masks[i] |= 1<<(j-1)
                        i,h = p[i-1],h+1
                    heights.append(h)
                self.assertEqual(cuts,masks[1:])
                self.assertEqual(max(heights),key[2])
                self.assertEqual(sum(degrees),2*(n-1))

    def test_bounds(self):
        self.assertEqual(describe(TREE)["cuts"],[77,50,68,8,16,32,64])
        self.assertEqual(describe(TREE)["slots"],16)
        self.assertEqual(describe(STAR)["slots"],7)
        self.assertEqual(describe(STAR)["failure_peaks"],[602]*7)
        self.assertEqual(describe(TREE)["failure_peaks"],[276]*7)
        with self.assertRaises(ValueError):
            shape((2,1))

    def test_rank_before_rounding(self):
        v = [F(i%7-3,10**17) for i in range(16)]
        self.assertEqual(len(set(rank(v))),7)
        self.assertEqual(len(set(round(x*10**12) for x in v)),1)
        all_p = [p for p in product(range(5),repeat=4) if legal(p)]
        result = census([rank(v)],5,((3,2),(4,4)))
        for k,item in result.items():
            d,h = map(int,k.split("/"))
            profiles = [(key,cuts) for key,cuts,degree in map(shape,all_p)
                        if key[2]<=h and key[3]<=d]
            self.assertEqual(item["count"],len(profiles))
            best = min((-min(v[i] for i in cuts),key) for key,cuts in profiles)
            self.assertEqual(item["winners"],[best[1][-1]])