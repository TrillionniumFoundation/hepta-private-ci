import json
import unittest
import numpy as np

from hard_score import HERE,check,verify_equations


class Native(unittest.TestCase):
    def test_binding(self):
        lock=json.loads((HERE/"hard_lock.json").read_bytes())
        data=[]
        for file in ("hard_arm.json","hard_native.json"):
            row,=json.loads((HERE/file).read_bytes())
            r=check(row,lock)
            self.assertEqual(r["active"],lock["active"])
            data.append([r[k] for k in ("changes","wide","codes")])
            row["worker"]["result"]["packet"]="invalid"
            with self.assertRaisesRegex(ValueError,"packet"):
                check(row,lock)
        self.assertEqual(*data)

    def test_rounding_exactness(self):
        w=np.zeros(24,np.int64)
        q=w.copy()
        q[0]=1<<24
        x=w.copy()
        x[23]=1
        y=x.copy()
        y[0]=1
        self.assertTrue(verify_equations(q,[x],[(y,1)],w))
        self.assertFalse(verify_equations(q,[y],[(y,1)],w))
        q[0]-=1
        self.assertFalse(verify_equations(q,[x],[(y,1)],w))
