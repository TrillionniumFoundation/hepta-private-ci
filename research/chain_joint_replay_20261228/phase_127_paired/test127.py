"""Finite arithmetic and consistency checks, no task execution or sampling."""
import importlib.util
import itertools
import json
from pathlib import Path
import subprocess
import sys
import unittest
from fractions import Fraction as Q


ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('v127',ROOT/'verify127.py')
v=importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class Check(unittest.TestCase):
    def test_marginal_bounds(self):
        for n in range(1,8):
            by_margin={}
            for c,x,y in itertools.product(range(n+1),repeat=3):
                d=n-c-x-y
                if d>=0:
                    by_margin.setdefault((c+x,c+y),[]).append([c,x,y,d,x+y,c+x+y])
            for (a,b),values in by_margin.items():
                self.assertEqual(list(v.bounds(n,a,b).values()),[[min(t),max(t)] for t in zip(*values)])

    def test_group_weight_bounds(self):
        for sizes in [(1,1),(1,2,3),(3,1,1,2)]:
            w=[Q(1,k*len(sizes)) for k in sizes for _ in range(k)]
            observed={}
            for signs in itertools.product((-1,0,1), repeat=len(w)):
                xy=signs.count(1),signs.count(-1)
                observed.setdefault(xy,[]).append(sum(a*b for a,b in zip(w,signs)))
            for (x,y),possible in observed.items():
                self.assertEqual(v.grouped_bounds(sizes,x,y),(min(possible),max(possible)))

    def test_bad_input_fails(self):
        with self.assertRaises(ValueError):
            v.bounds(190,191,120)
        with self.assertRaises(ValueError):
            v.grouped_bounds([1,2],2,2)
        with self.assertRaises(ValueError):
            v.read('projection127.json','0'*64)

    def test_orientation(self):
        z=v.read('projection127.json',v.PIN)
        a=v.paired(z['consumer'],'original','expert1')
        b=v.paired(z['consumer'],'expert1','original')
        self.assertEqual(a['both_left_right_neither'],[118,1,7,64])
        self.assertEqual(b['both_left_right_neither'],[118,7,1,64])
        self.assertEqual(a['equal_pp'],-b['equal_pp'])
        self.assertEqual(len(z['later']['rows']),546)

    def test_replay(self):
        expected=(ROOT/'verified127.json').read_bytes()
        self.assertEqual(json.loads(expected)['review']['decision'],'HOLD')
        for flag in ('-IB','-IBO'):
            self.assertEqual(subprocess.check_output([sys.executable,flag,str(ROOT/'verify127.py')]),expected)


if __name__=='__main__':
    unittest.main()
