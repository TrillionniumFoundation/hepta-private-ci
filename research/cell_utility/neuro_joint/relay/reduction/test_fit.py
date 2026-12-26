from unittest import TestCase

import numpy as np

from ..corpus import Corpus
from ..fit import fit
from .fit import refit
from .scoring import OUTAGES
from .tree import LEVELS


class Training(TestCase):
    def test_minibatch(self):
        rng = np.random.default_rng(331)
        ids = np.arange(553)
        x = rng.normal(size=(len(ids),320)).astype(np.float32)
        y = rng.integers(0,2,len(ids)).astype(np.float32)
        data = Corpus(x,y,ids,np.ones(len(ids)),np.array([]),{})
        _,_,old = fit(data,ids,123,None)
        p,meta = refit(data,ids,123,old)
        self.assertEqual(sum(v.size for v in p.values()),1634)
        self.assertEqual(meta["steps"],20)
        self.assertEqual(meta["sent"],meta["reply"])
        self.assertLess(meta["initial_errors"]["logit"],1e-5)
        self.assertLess(max(meta["final_errors"]["gradients"].values()),1e-5)
        with self.assertRaises(ValueError):
            refit(data,ids,124,old)

    def test_outages(self):
        descendants = [{i} for i in range(8)]
        for level in LEVELS:
            for i,j in level:
                descendants[j].update(descendants[i])
        for i in range(1,8):
            key = f"subtree{i}" if i%2==0 else f"drop{i}"
            self.assertEqual(descendants[i],set(OUTAGES[key]))
