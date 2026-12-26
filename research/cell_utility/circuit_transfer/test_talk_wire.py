import json
import os
from pathlib import Path
import unittest
import zlib

import numpy as np
from scipy.sparse import csr_matrix

from talk_codec import SCHEMA,frame,pack,unpack,inflate,same
from talk_data import HERE
from talk_relay import compare,deduct,merge
from talk_wire import run,inputs


class IntegerPayload(unittest.TestCase):
    def test_signed(self):
        rng = np.random.default_rng(701)
        for n in (0,1,127,128,32768,803901):
            x = rng.integers(-n,n+1,(18,27))
            x[2:11] = 0
            x[:,4] = 0
            a = csr_matrix(x)
            size,f = frame(a)
            self.assertEqual(size,4+len(pack(a)))
            same(a,inflate(f,a.shape))
            same(a,unpack(pack(a),a.shape))
            with self.assertRaises(ValueError):
                inflate(f[:-1],a.shape)
            with self.assertRaises(ValueError):
                inflate(f,a.shape[::-1])

    def test_invalid(self):
        for x in (1.5,np.inf,2**31,-2**31-1):
            with self.assertRaises(ValueError):
                pack(csr_matrix([[x]]))
        q = csr_matrix([[0,1],[0,0]])
        buf = bytearray(pack(q))
        buf[SCHEMA.size+4:SCHEMA.size+6] = bytes(2)
        with self.assertRaises(ValueError):
            unpack(buf,(2,2))
        q.data[:] = 0
        with self.assertRaises(ValueError):
            frame(q)

    def test_exact(self):
        rng = np.random.default_rng(633)
        a = [tuple(csr_matrix(rng.integers(-3,4,(8,n))) for n in (8,6)) for _ in range(8)]
        full = merge(a)
        for ix,r in enumerate(a):
            compare(merge(a[:ix]+a[ix+1:]),deduct(full,r))

    def test_charges(self):
        log = json.loads((HERE/"talk_wire.json").read_bytes())
        old = json.loads((HERE/"talk_hub.json").read_bytes())
        self.assertEqual(len(log["rows"]),41)
        for k,row in log["rows"].items():
            self.assertEqual(row["digest"],old["rows"][k]["digest"])
            self.assertEqual(row["raw"],old["rows"][k]["wire"])
            self.assertEqual(row["wire"],row["control"]+sum(row["payload"]))
        direct = log["baseline"]
        self.assertEqual(direct["raw"],old["full"])
        self.assertEqual(log["relay"]["16"]["upper"],direct["payload"])
        for k,row in log["relay"].items():
            self.assertEqual(len(row["upper"]),int(k))
            self.assertEqual(len(row["replace"]),16)
            self.assertEqual(row["wire"],row["local"]+sum(row["upper"]))
            self.assertEqual(row["removal_sum"],sum(row["replace"]))
            self.assertEqual(row["local"],sum(direct["payload"])-sum(direct["payload"][::16//int(k)]))

    @unittest.skipUnless(os.getenv("TALK_CACHE"),"TALK_CACHE")
    def test_public(self):
        p = Path(os.environ["TALK_CACHE"])
        example = json.loads((HERE/"talk_wire.json").read_bytes())
        self.assertEqual(zlib.ZLIB_RUNTIME_VERSION,example["zlib"])
        r,_ = run(*inputs(p,p.parent/"words"))
        self.assertEqual(r,example)
