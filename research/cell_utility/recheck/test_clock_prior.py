from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest
from .clock_prior import load,check,threshold


class Prior(unittest.TestCase):
    def test_arithmetic(self):
        a,b = threshold((F(2),F(3)),(F(-4),F(-2)))
        self.assertEqual((a,b),(F(1,3),F(3,5)))
        self.assertRaises(ValueError,threshold,(F(0),F(1)),(F(-2),F(-1)))

    def test_bound(self):
        d = json.loads(Path(__file__).with_name("clock_prior.json").read_bytes())
        for p in d["shift"].values():
            lo,hi = map(F,p["fixed_ood_fraction"])
            x,y = [list(map(F,p[k])) for k in ("iid_uplift","ood_uplift")]
            self.assertEqual((1-lo)*x[0]+lo*y[0],0)
            self.assertEqual((1-hi)*x[1]+hi*y[1],0)
            self.assertTrue(0<lo<=hi<F(1,10))
            self.assertTrue(F(p["total_activation_cap"])<F(53,100))

    @unittest.skipUnless("CLOCK_TREES" in os.environ,"requires pinned archive")
    def test_archive(self):
        data = load(os.environ["CLOCK_TREES"],os.environ["CLOCK_OBJECTS"])
        saved = json.loads(Path(__file__).with_name("clock_prior.json").read_bytes())
        self.assertEqual(check(*data),saved)
        for idx,path,val in [
            (0,("summaries",1,"independent_observations"),1024),
            (0,("summaries",0,"finite_sample_inequalities_pass"),True),
            (1,("rows",0,"calls",1),"0"),
            (1,("differences",0,"improvement_intervals","risk",0),"0"),
            (2,("counts","gated_candidate_full_word_checks"),44),
            (2,("counts","native_clock_call_CPU_ns"),1),
            (2,("model_updates",),5),
            (4,("bytes",),1107),
        ]:
            d = deepcopy(data)
            x = d[idx]
            for part in path[:-1]:
                x = x[part]
            x[path[-1]] = val
            with self.subTest(path=path),self.assertRaises(ValueError):
                check(*d)
