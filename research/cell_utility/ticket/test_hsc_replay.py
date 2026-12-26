from unittest import TestCase
import json
from .hsc_replay import HERE,encode,decode
from scipy.sparse import csr_matrix
import numpy as np
import struct


class SparseReplay(TestCase):
    def test_frame(self):
        x = csr_matrix(([1,1,1],([0,0,1],[9,654,654])),shape=(2,655))
        y = np.array([7,0])
        expected = struct.pack("<4sI7H",b"HSC1",2,2,7,9,654,1,0,654)
        self.assertEqual(encode(x,y),expected)
        for labels in (np.array([10,0]),np.array([-1,0]),y.astype(float)):
            with self.assertRaises(ValueError):
                encode(x,labels)
        with self.assertRaises(ValueError):
            encode(x*2,y)
        with self.assertRaises(ValueError):
            decode(bytes(442780),2)

    def test_dimensions(self):
        r = json.loads((HERE/"hsc.json").read_bytes())
        lock = json.loads((HERE/"selection_lock.json").read_bytes())
        self.assertEqual(r["model"],lock["models"]["128"])
        self.assertEqual(len(r["cases"]),12)
        for k in (0,1):
            n = sum(r["cases"][f"{i}_{k}"]["rows"] for i in range(8,14))
            self.assertEqual(n,sum(lock["rebuild"]["observations"][k]))
        for f in r["cases"].values():
            self.assertEqual(f["bytes"],8+4*f["rows"]+2*f["nonzero"])
