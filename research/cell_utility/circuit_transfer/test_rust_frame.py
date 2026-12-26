from copy import deepcopy
import itertools
import json
import unittest

import numpy as np

import rust_compare as check
from rust_frame import bounds, table


class RustFrame(unittest.TestCase):
    def test_all_extrema(self):
        for n in range(1,9):
            w=np.array([i*(-1)**i for i in range(n+1)],dtype=np.int64)
            values=[int(np.array((*x,1))@w) for x in itertools.product((0,1),repeat=n)]
            self.assertEqual(bounds(w),(min(values),max(values)))

    def test_bits_and_identity(self):
        x=np.zeros((128,24),np.int64)
        x[:,[0,7,8,22,23]]=1
        y=np.ones(128,np.int64)
        y[1]=-1
        ids=np.arange(1,129,dtype=np.int64)
        self.assertEqual(table(x)[4:7],bytes([129,1,192]))
        self.assertEqual(table(x,y,ids)[4:18],bytes([129,1,192,1,0,0,0,129,1,64,2,0,0,0]))
        with self.assertRaisesRegex(ValueError,"training"):
            table(x,y,ids*0+1)
        with self.assertRaisesRegex(ValueError,"absent"):
            table(x,indices=ids)
        x[0,-1]=0
        with self.assertRaisesRegex(ValueError,"features"):
            table(x)

    def test_report_and_replay(self):
        read=lambda s:(check.HERE/s).read_bytes()
        truth=json.loads(read("rust_expected.json"))
        rows=json.loads(read("rust_replay.json"))
        base=read("bridge_native.json")
        self.assertEqual(check.audit(rows,truth,base),json.loads(read("rust_comparison.json")))
        for key in ("statistics","scores","both","routes","heads","packet","evaluations","cube"):
            bad=deepcopy(rows)
            bad[0]["worker"]["result"][key]=0
            with self.assertRaisesRegex(ValueError,"numerics"):
                check.audit(bad,truth,base)
        with self.assertRaisesRegex(ValueError,"roles"):
            check.audit(rows[:2]+rows[:1],truth,base)
        rows[0]["worker"]["different"]=[["dep","1.0"]]
        with self.assertRaisesRegex(ValueError,"closure"):
            check.audit(rows,truth,base)
