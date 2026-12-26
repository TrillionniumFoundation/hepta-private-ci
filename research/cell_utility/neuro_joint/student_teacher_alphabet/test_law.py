from itertools import combinations_with_replacement
from math import comb
from unittest import TestCase

from . import law as a

np=a.np


class Exact(TestCase):
    def test_rank(self):
        for d in (2,3,4):
            for n in (0,1,16,47,48):
                indices = []
                for ids in combinations_with_replacement(range(n+1),d-1):
                    h = (0,)+ids+(n,)
                    counts = tuple(y-x for x,y in zip(h,h[1:]))
                    indices.append(a.rank(counts))
                self.assertEqual(sorted(indices),list(range(comb(n+d-1,d-1))))
            letters = np.random.default_rng(12).integers(0,d,size=(40,48))
            rates = a.indices(letters,d)
            for row,data in zip(letters,rates,strict=True):
                for j in range(48):
                    counts = np.bincount(np.delete(row,j),minlength=d)
                    self.assertEqual(data[j],a.rank(counts))

    def test_exact_3_people(self):
        # One person per band. Integrate both other users by enumerating ordered letters.
        with a.compiled() as (fn,info):
            for d in (2,3,4):
                weights = [a.a.quantize([(1+z*(j+1)) for j in range(d)],
                                       sum(1+z*(j+1) for j in range(d)))[0] for z in range(96)]
                bands = a.a.a.BANDS
                groups = [[sum(v[t] for v in weights[lo:hi]) for t in range(d)] for lo,hi in bands]
                iid = [sum(w*row[t] for w,row in zip(a.BASE,weights,strict=True)) for t in range(d)]
                hi,shift,projected = a.evaluate(fn,weights,1,per=1)
                for z,row in enumerate(weights):
                    i,j = [k for k,(lo,high) in enumerate(bands) if not lo<=z<high]
                    den = (bands[i][1]-bands[i][0])*(bands[j][1]-bands[j][0])
                    check = [0]*len(hi)
                    flags = [0,0,0]
                    for x in range(d):
                        for y in range(d):
                            v = (row[x]*row[y]*a.D**2+groups[i][x]*groups[j][y]*(a.D**2//den)+iid[x]*iid[y])
                            flags[int(x>0)+int(y>0)] += v
                            check[a.rank([int(x==k)+int(y==k) for k in range(d)])]+=v
                    self.assertEqual(flags,projected[z])
                    for k,value in enumerate(check):
                        self.assertEqual(int(hi[k,z]),value>>int(shift[k,z]))
                        self.assertEqual(int(shift[k,z]),max(0,value.bit_length()-64))
                self.assertTrue((a.restore(hi,shift).max(axis=1)==1).all())

    def test_conditional(self):
        prior=np.random.default_rng(59).random((48,96)).astype(a.F)
        anchors=np.random.default_rng(92).random((48,96)).astype(a.F)
        self.assertTrue(np.array_equal(a.refine(prior,prior,anchors,2,1),anchors[::-1]))
        for d in (3,4):
            for split in range(1,d):
                flags=a.groups(d,split)
                tags=np.random.default_rng(7+d).integers(0,d,size=(6,48),dtype=np.uint8)
                seen=tags>=split
                expected=seen.sum(axis=1,keepdims=True)-seen
                self.assertTrue(np.array_equal(flags[a.indices(tags,d)],expected))
