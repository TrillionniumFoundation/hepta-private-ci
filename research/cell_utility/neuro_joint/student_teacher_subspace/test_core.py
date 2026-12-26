from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from . import core as c
from ..student_teacher_onlinefit.test_native import synthetic


class TestReuse(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=TemporaryDirectory()
        cls.lib,_=c.build(Path(cls.temp.name))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_coverage(self):
        self.assertEqual(len(c.exercise(self.lib)),len(c.MODES))

    def test_reversal(self):
        edits,tables=synthetic()
        reference=np.array([np.rint(c.s.Q*np.linalg.solve(h,b)) for h,b in map(c.s.unpack,tables)])
        for j,mode in enumerate(c.MODES):
            state=self.lib.start_model(j)
            try:
                first,extra,_=c.section(self.lib,state,edits,tables,False)
                back,e2,_=c.section(self.lib,state,edits[1:],tables[1:],True)
                self.assertTrue(np.array_equal(first["q"][:,5],reference))
                self.assertTrue(np.array_equal(back["q"][:,5],reference[1:]))
                self.assertEqual(len(c.reduce_output(first)),len(edits)*c.SUFFIX.itemsize)
                self.assertTrue(np.all(np.diff(extra["rank"])>=0))
                if mode=="history":
                    self.assertEqual(sum(e2["hit"]),8)
                if mode=="freeze_after_one":
                    self.assertFalse(any(e2["gained"]))
            finally:
                self.lib.finish_model(state)

    def test_tie(self):
        edits=np.zeros((1,c.s.w.SIZE),dtype="<i2")
        edits[0,0]=2757
        edits[0,1]=1
        edits[0,c.s.w.N]=12149
        edits[0,-c.s.w.N]=1
        state=self.lib.start_model(3)
        try:
            result,_,_=c.section(self.lib,state,edits,edits.astype(np.int64),False)
            self.assertEqual(result[0]["fallback"],3)
            self.assertEqual(tuple(result[0]["q"][5,:2]),(6076,0))
        finally:
            self.lib.finish_model(state)
