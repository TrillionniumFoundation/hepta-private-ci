from itertools import combinations_with_replacement
from unittest import TestCase

from ..student_teacher_compact.test_intervals import brute
from . import count as c


def parameters(row):
    return (*row[:4],-row[4]),row[5]


def direct(limit,w,t):
    known = {}
    for length in range(limit+1):
        for seq in combinations_with_replacement(range(5),length):
            h = tuple(seq.count(k) for k in range(5))
            known[h] = {i for i in range(length+1) if c.c.i.feasible(h,w,t,i)}
    return known


def oracle(data,limit):
    bins = [[0,0] for _ in range(limit+1)]
    for h,f in data.items():
        n = sum(h[1:4])
        bins[n][0] += int(0 in f)
        bins[n][1] += len(f)-int(0 in f)
    return bins


class Exact(TestCase):
    def test_permutations(self):
        for params in (((7,5,4,3,13,4),(9,8,7,6,10,0)),((11,8,5,1,41,100),(10,9,5,2,11,20))):
            bins,_,_ = c.compile_and_run(7,params)
            for result,row in zip(bins,params,strict=True):
                w,t = parameters(row)
                self.assertEqual([z[:2] for z in result],oracle(brute(w,t,7),7))

    def test_all_histograms(self):
        params = ((11,7,5,4,14,50),(51,47,43,37,464,70))
        bins,_,_ = c.compile_and_run(17,params)
        for result,row in zip(bins,params,strict=True):
            w,t = parameters(row)
            self.assertEqual([z[:2] for z in result],oracle(direct(17,w,t),17))

    def test_degenerate(self):
        for inputs in ((4,4,3,1,9,0),(8,7,6,5,3,1),(7,6,4,1,8,-7)):
            self.assertRaises(ArithmeticError,c.compile_and_run,4,(inputs,inputs))

    def test_medium(self):
        cap = 96
        params = c.real()
        records,_,_ = c.basis(cap,params)
        for report,row in zip(records,params,strict=True):
            w,t = parameters(row)
            in_full = c.c.i.count_lower(w,t,cap,1)
            self.assertEqual((report["uncrossed"],report["crossed"]),(in_full["zero"],in_full["positive"]))
