"""The collapsed sufficient statistics match all 4,224 expanded rows."""
import json
import unittest
import numpy as np

from . import compare as c
from . import verify as v

s=c.s


class TestOptimization(unittest.TestCase):
    def test_independent(self):
        _,rows,_=s.build()
        self.assertEqual(v.constraints(),list(rows))
        # An inconsistent pair must be rejected even after a single coordinate collapse.
        from collections import Counter
        v.exclude([((1,),7),((-1,),-6)],[-20],[20],Counter())
        with self.assertRaises(ArithmeticError):
            v.exclude([((1,),7),((-1,),-7)],[-20],[20],Counter())

    def test_full_labels(self):
        examples,system,_=s.build()
        x,count,y,_,_=c.data(examples,system)
        full=[]
        labels=[]
        for world in s.l.worlds():
            verb,hints,_,rows=world.projection()
            for n in (1,2,3):
                state=s.r.State(verb,hints,rows[:n])
                for group in state.groups():
                    full.append(s.r.features(state,group))
                    labels.append(int(group==world.target()))
        all_rows=np.array(full,np.int64)
        self.assertEqual(all_rows.shape,(4224,85))
        np.testing.assert_array_equal(all_rows.T@all_rows,x.T@(count[:,None]*x))
        np.testing.assert_array_equal(all_rows.T@np.array(labels),x.T@y)

    def test_outputs(self):
        examples,rows,_=s.build()
        zero=(0,)*85
        expected=json.loads((c.f.HERE/"selection.json").read_bytes())["edits"]["air_0"]
        fns=c.methods(rows,c.data(examples,rows),zero,expected)
        with c.threadpool_limits(1):
            for method,fn in fns.items():
                model,note,_=c.benchmark(fn,2)
                stats=c.evaluate(model,zero,examples,rows)
                self.assertEqual(stats["failed"]>0,method=="before")
                self.assertLessEqual(stats["radius"],s.BOUND)
