import json
import os
from pathlib import Path
import unittest
import numpy as np
from scipy.sparse import csr_matrix

from talk_data import HERE
from talk_dyadic import audit,exact,inputs
from talk_fallback import decide
from talk_recheck import compare


class Ties(unittest.TestCase):
    def test_close(self):
        rng = np.random.default_rng(512)
        x = csr_matrix(rng.integers(-3,4,(120,30)))
        w = rng.integers(-3000,3001,(30,8))*2.**-20
        w[:,1] = w[:,2]
        table = rng.integers(0,2,(8,35),dtype=np.int64)
        ref,_,_ = exact(x,w,table)
        for bits in (8,12,16,20,24):
            q = np.rint(w*2**bits).astype(np.int64)
            scores = x@q
            for j,t in enumerate((np.eye(8,dtype=np.int64),table)):
                answer,_ = decide(x,w,q,t,bits,scores)
                np.testing.assert_array_equal(answer,ref[j])

    def test_leader(self):
        x = csr_matrix([[1]])
        w = np.array([[.5,.5+2.**-40,.5+2.**-40]])
        q = np.rint(w*2**24).astype(np.int64)
        y,info = decide(x,w,q,np.eye(3,dtype=np.int64),24,x@q)
        self.assertEqual(y.tolist(),[1])
        self.assertEqual([info[k] for k in ("changed","ties","contenders")],[1,1,3])

    def test_record(self):
        full = json.loads((HERE/"talk_dyadic.json").read_bytes())
        short = json.loads((HERE/"talk_recheck.json").read_bytes())
        hia = json.loads((HERE/"talk_native.json").read_bytes())
        self.assertEqual(full["exact"]["digest"],hia["summary"]["native"]["digest"])
        for bits,rows in short.items():
            for j,v in enumerate(rows):
                self.assertEqual(v["fallback"]+full["levels"][bits][j]["accepted"],4700)
                self.assertEqual(v["changed"],full["levels"][bits][j]["different"])
                self.assertEqual(v["ties"],full["ties"][j])
        self.assertEqual(sum(r["terms"] for r in short["24"]),446)

    @unittest.skipUnless(os.getenv("TALK_CACHE"),"TALK_CACHE")
    def test_public(self):
        p = Path(os.environ["TALK_CACHE"])
        args = inputs(p,p.parent/"words")
        for fn,file in ((compare,"talk_recheck.json"),(audit,"talk_dyadic.json")):
            self.assertEqual(fn(*args),json.loads((HERE/file).read_bytes()))
