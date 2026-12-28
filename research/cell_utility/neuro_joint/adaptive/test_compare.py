import json
import unittest

import numpy as np

from .compare import edge_map,recurrence,new_first,VARIANTS,HERE


class Adaptive(unittest.TestCase):
    def test_scope(self):
        x = np.eye(64,dtype=int)
        data = [dict(features=x[:2]),dict(features=x[2:4])]
        edges = edge_map(data)
        self.assertEqual(edges[:4],[None,0,None,2])
        for k in VARIANTS:
            a,_ = recurrence(data,edges,k)
            b,_ = recurrence(data[1:],edges,k)
            np.testing.assert_array_equal(a[2:],b)

    def test_priority(self):
        x = np.zeros((2,64),dtype=int)
        x[:,:12] = 1
        x[1,63] = 1
        z = new_first([dict(features=x)])
        self.assertEqual(z[1,63],1)
        self.assertEqual(z[1,11],0)

    def test_native_record(self):
        a = json.loads((HERE/"results.json").read_bytes())
        self.assertFalse(a["passes"])
        self.assertEqual(a["edges"],60)
        self.assertEqual(a["shared_edges"],2)
        cfg = a["training"]["receipt"]
        self.assertEqual(len({v["config"] for v in cfg.values()}),6)
        for p in a["panels"].values():
            for k in VARIANTS:
                self.assertEqual(p["audit"]["receipt"][k]["config"],cfg[k]["config"])
                self.assertLessEqual(p["audit"]["profile"][k]["active"],p["audit"]["rows"]*12)
