from copy import deepcopy
import json
import unittest

from fp_bootstrap import OPS
from fp_compile import arithmetic,replaced
from fp_trial import ORDERS
from fp_unroll import helper
from fp_vectors import reference,signed,TINY
from fp_verify import HERE,images,validate


class SourceTests(unittest.TestCase):
    def test_opcodes(self):
        for op in OPS:
            self.assertEqual(arithmetic().count(op+"("),1)
        before = (HERE/"sequence.hepta").read_text()
        lowered = replaced(before)
        self.assertEqual([lowered.count(op+"(") for op in OPS],[27,0,17,7])
        with self.assertRaises(ValueError):
            replaced(before.replace("signed_sum","nothing",1))

    def test_ordered_byte_access(self):
        for name in ["fp64_read","read_work","fp64_put"]:
            h = helper(name)
            self.assertNotIn("jump",h)
            self.assertEqual(h.count("buffer.store" if name=="fp64_put" else "buffer.load"),8)
            self.assertEqual(h.count("int.add.wrap"),7)
            self.assertEqual(h.count(".checked"),7)
            self.assertEqual(h.count(":usize"),8)
        with self.assertRaises(ValueError):
            helper("other")

    def test_ties_and_zeros(self):
        self.assertEqual(reference(1.,2.**-53)[0],1.)
        self.assertTrue(signed(reference(-TINY,.5)[2]))
        self.assertEqual(reference(-TINY,.5)[2],0.)
        self.assertTrue(signed(reference(-0.,1.)[3]))
        self.assertFalse(signed(reference(1.,1.)[1]))
        with self.assertRaises(ValueError):
            reference(1.,0.)

    def test_schedules(self):
        self.assertEqual(len(set(ORDERS)),6)
        for s in ORDERS:
            self.assertEqual(s,s[::-1])
            self.assertEqual(sorted(s[:3]),list("ABC"))
        for column in zip(*ORDERS,strict=True):
            self.assertEqual(sorted(column),list("AABBCC"))


class TrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = images()
        cls.r = json.loads((HERE/"fp_trial.json").read_bytes())

    def test_summary(self):
        ref = json.loads((HERE/"fp_summary.json").read_bytes())
        self.assertEqual(validate(self.r,self.profile),ref)

    def test_invalid(self):
        for field,which in [("active",True),("stock",True),("settlement",True),
                            ("unroll",None),("unroll_probes",""),("initial",[])]:
            with self.assertRaises(ValueError):
                validate(dict(self.r,**{field:which}),self.profile)
        for field,which in [("observed",""),("ns",[]),("order","BAAB"),("config",[])]:
            changed = deepcopy(self.r)
            changed["rows"][-1][field] = which
            with self.assertRaises(ValueError):
                validate(changed,self.profile)
        for z in [0,-1,True,1.4]:
            changed = deepcopy(self.r)
            changed["rows"][2]["ns"][3][-1] = z
            with self.assertRaises(ValueError):
                validate(changed,self.profile)
        changed = deepcopy(self.r)
        changed["short"]["modes"][0]["errors"] = {}
        with self.assertRaises(ValueError):
            validate(changed,self.profile)


if __name__=="__main__":
    unittest.main()
