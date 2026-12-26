from unittest import TestCase

import numpy as np

from . import audit as a


class Analyze(TestCase):
    def test_progress(self):
        records=np.zeros(3,dtype=a.n.DT)
        records["code"][:]=-1
        records["code"][1,0]=0
        records["code"][2,:2]=(104,0)
        records["q"][2,0,0]=2
        active=np.array([1,2])
        labels=np.zeros((3,a.s.w.N),dtype=np.int32)
        report=a.assess({"cg":records},labels,active)
        self.assertEqual(report["cg/8"]["worst"],2)
        self.assertEqual(report["cg/8"]["accepted"],1)
        self.assertEqual(report["cg/32"]["exact"],2)
        self.assertEqual(report["cg/2048"]["exact"],2)
        records["code"][2,0]=0
        with self.assertRaises(ArithmeticError):
            a.assess({"cg":records},labels,active)
