import json
import os
from pathlib import Path
from statistics import median
import unittest

import numpy as np
from scipy.sparse import csr_matrix

from talk_data import HERE
from talk_lex import Package,design
from talk_words import blocks,choose,joint,residual,system
from talk_words_eval import study


class Words(unittest.TestCase):
    def test_signed_order(self):
        pack = Package(np.array([3]),np.array([0]),[[0,0,0,0,1<<31]],None,np.array([4]))
        self.assertEqual(design(pack,512,False)[0,0],2)
        self.assertEqual(design(pack,512,True)[0,0],4)
        self.assertEqual(design(pack,512,True)[0,-1],1)

    def test_identity(self):
        r = np.random.default_rng(14)
        x = r.integers(-1,2,size=(600,152)).astype(float)
        x[:,-1] = 1
        y = r.integers(0,24,len(x))
        g,b,seen = system(csr_matrix(x),y)
        np.testing.assert_array_equal(g,x.T@x)
        np.testing.assert_array_equal(b,x.T@np.eye(len(seen))[y])
        w = joint(g,b,64)
        local,s = blocks(g,b,64)
        self.assertLess(residual(g,b,64,w),1e-10)
        self.assertGreater(residual(g,b,64,local),1e-3)
        np.testing.assert_allclose((x@local).sum(axis=1),1)
        self.assertEqual(s["total"],s["discarded"]+s["kept"])

    def test_dev(self):
        meta = json.loads((HERE/"talk_words_lock.json").read_bytes())
        self.assertEqual(meta["pick"],{"direct":"2048_0_64","bp":"1024_0_0"})
        for m in ("direct","bp"):
            self.assertEqual(meta["pick"][m],choose(meta[m]))
        self.assertEqual(len(meta["direct"]),24)
        self.assertEqual(len(meta["bp"]),8)

    def test_observed(self):
        data = json.loads((HERE/"talk_words.json").read_bytes())
        cpu = json.loads((HERE/"talk_words_clock.json").read_bytes())
        self.assertEqual(data["eligible"],min(data["gap"].values())>=0)
        self.assertEqual(set(data["settings"]),{"144_0","2048_0","1024_0"})
        for k,v in cpu.items():
            for name,records in v["observations"].items():
                self.assertEqual(len(records),3)
                self.assertEqual(v["median"][name],list(map(median,zip(*records,strict=True))))
        a = data["settings"]["144_0"]["direct64"]
        self.assertEqual((a["exact"],a["cover"]),(1264,2621))

    @unittest.skipUnless(os.environ.get("TALK_CACHE"),"TALK_CACHE")
    def test_replay(self):
        folder = Path(os.environ["TALK_CACHE"])
        r,_ = study(folder,folder.parent/"words")
        self.assertEqual(r,json.loads((HERE/"talk_words.json").read_bytes()))
