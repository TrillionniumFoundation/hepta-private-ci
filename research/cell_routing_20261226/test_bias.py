"""Exercise the bias boundary and file-layout conventions without an accelerator."""
from copy import deepcopy
import json
import unittest

import numpy as np

from bias_device import SHAPE,host,sizes
from bias_model import PIN,inventory,schema
from open_decoder import BASE,Shape,distance,mock,reference
from open_source import file_digest


class Test(unittest.TestCase):
    def test_limit(self):
        self.assertEqual(file_digest(BASE/"bias_weights.json"),PIN)
        spec = json.loads((BASE/"bias_weights.json").read_bytes())
        header = {}
        count = 0
        for k,dim in inventory().items():
            end = count+2*int(np.prod(dim))
            header[k] = dict(shape=list(dim),dtype="BF16",data_offsets=[count,end])
            count = end
        self.assertEqual(schema(header,count),inventory())
        self.assertEqual(count,2*494032768)
        self.assertEqual(len(list(sizes(SHAPE))),72)
        self.assertLess(count,spec["files"]["model.safetensors"][0])
        bad = deepcopy(header)
        bad[next(sizes(SHAPE))[0]]["data_offsets"] = [0,2*896]
        with self.assertRaises(ValueError):
            schema(bad,count)
        with self.assertRaises(ValueError):
            schema(header,count+1)
        del bad[next(sizes(SHAPE))[0]]
        with self.assertRaises(ValueError):
            schema(bad,count)

    def test_cpu(self):
        rng = np.random.default_rng(108)
        s = Shape(17,4,2,16,35,2,False,1e-5,100000)
        weights = mock(s,rng)
        x = rng.normal(size=(23,17))
        base = reference(s,weights.__getitem__,x)
        for name,dim in sizes(s):
            weights[name] = np.zeros(dim)
        self.assertLess(distance(host(s,weights.__getitem__,x),base),1e-11)
        for name,dim in sizes(s):
            weights[name] = rng.normal(size=dim)
        v = host(s,weights.__getitem__,x)
        self.assertGreater(distance(v,base),.01)
        for n in (1,4,15):
            self.assertLess(distance(host(s,weights.__getitem__,x[:n]),v[:n]),1e-11)
        with self.assertRaises(ValueError):
            list(sizes(Shape(17,4,2,16,35,2,True,1e-5,100000)))

    def test_device_ledger(self):
        x = json.loads((BASE/"bias_probe.json").read_bytes())
        self.assertEqual([e["width"] for e in x],[83,896])
        self.assertEqual(sum(len(e["checks"]) for e in x),13)
        for entry in x:
            self.assertLess(entry["boundary"],1e-11)
            self.assertGreater(entry["effect"],.01)
            for n,a,b in entry["checks"]:
                self.assertTrue(1<=n<=512 and 0<=a<.0002 and 0<=b<.0002)
