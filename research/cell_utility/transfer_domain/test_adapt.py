import json
import unittest
from pathlib import Path

import numpy as np

from prefix import Q
from .adapt import LEVELS, blocks, update
from .freeze import HERE
from .workflow import restrict


class LocalEdit(unittest.TestCase):
    def test_prior_identity(self):
        w = np.zeros((2,65), dtype=np.int64)
        w[0,3] = Q
        w = w.tolist()
        prior = dict(pooled=[w],routed=[w,w])
        one = blocks([((1,)*64,1)])
        out = update(one,prior)
        self.assertEqual(update(one-one,prior)['centered'],[w])
        self.assertEqual(out['centered_split'][0],w)
        self.assertNotEqual(out['centered'],out['local'])
        self.assertEqual(out['intercept'][0][0][:-1],w[0][:-1])
        self.assertEqual(out['intercept'][0][0][-1],-round(Q/5))

    def test_task_exclusion(self):
        y = np.ones(3,dtype=int)
        out = restrict(dict(local=y, cand=1-y),y,y,["overlap","overlap","new"],{"overlap"})
        self.assertEqual((out["tasks"],out["results"]["cand"]["steps"]), (1,1))

    def test_registered_counts_and_panel(self):
        for k in ("o4","gpt"):
            v = json.loads((HERE/f"workflow_{k}.json").read_bytes())
            self.assertEqual(v["overlap"],114)
            for n in LEVELS:
                a = v["levels"][str(n)]
                self.assertEqual((a["common"]["tasks"],a["remaining"]["tasks"]),(38,114-n))
                s = a["remaining"]["results"]["centered"]
                self.assertEqual(s["win"]+s["loss"]+s["tie"],114-n)


if __name__ == "__main__":
    import sys
    raw = json.loads(Path(sys.argv[1]).read_bytes())
    for name in ("o4","gpt","airline","retail"):
        if json.loads((HERE/f"workflow_{name}.json").read_bytes()) != raw.pop(name):
            raise ValueError(name)
    if raw:
        raise ValueError("unexpected panel")
