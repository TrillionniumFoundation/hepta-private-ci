import unittest
import zlib
from itertools import combinations
from random import Random

import numpy as np

from fourth_frame import HEAD, accumulate
from reselect_frame import (BASE,COLS,START,WIDTH,counts,dimension,index,pack,
                            project,unpack,unrank)


class FrameTests(unittest.TestCase):
    def test_positions(self):
        m = 16
        for i in [*range(START[3]),*Random(173).sample(range(dimension(m)),1500),
                  *(n-1 for n in START[1:]),dimension(m)-1]:
            self.assertEqual(index(unrank(i)),i)
        self.assertEqual(unrank(dimension(m)-1),(WIDTH-1,WIDTH,BASE+m-1))
        self.assertEqual([unrank(i) for i in range(START[2],START[3])],
                         list(combinations(COLS,2)))

    def test_roundtrip(self):
        rng = np.random.default_rng(394)
        x = (rng.random((12,WIDTH))<.08).astype(np.uint8)
        y = rng.integers(3,size=len(x))
        cols = Random(548).sample(COLS,64)
        hist = counts(zip(x,y,strict=True))
        fixed = x[:,np.asarray(cols)-1]
        self.assertEqual(project(hist,cols),accumulate(zip(fixed,y,strict=True)))
        raw,row = pack(hist,bytes(32),1,3)
        self.assertEqual(row["frame"],len(raw))
        self.assertEqual(unpack(raw,bytes(32),1,3),hist)
        for invalid in [raw[:-1],raw+b"x",b"test"+raw[4:],b""]:
            with self.assertRaises((ValueError,zlib.error)):
                unpack(invalid,bytes(32),1,3)
        for token,who,labels in [(bytes([1])*32,1,3),(bytes(32),0,3),(bytes(32),1,2)]:
            with self.assertRaises(ValueError):
                unpack(raw,token,who,labels)

    def test_bad_mass(self):
        h = counts([(np.zeros(WIDTH,dtype=np.uint8),0)])
        h[(BASE+1,)] = 1
        raw,_ = pack(h,bytes(32),1,2)
        self.assertGreater(len(raw),HEAD.size)
        with self.assertRaises(ValueError):
            unpack(raw,bytes(32),1,2)

    def test_incomplete_coordinates(self):
        for cols in (list(range(64)),[3]*64,COLS,COLS[1:64]):
            with self.assertRaises(ValueError):
                project({},cols)
