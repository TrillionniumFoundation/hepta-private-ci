import json
import unittest

import numpy as np

from kernel_fifth import evaluate
from massive_panel import body
from kernel_review import PIN,ROOT,analyze,run,supported


class Replay(unittest.TestCase):
    def test_same_frozen_decision(self):
        ref=json.loads((ROOT/"kernel_g.json").read_bytes())
        self.assertEqual(body(evaluate(ROOT,PIN))+b"\n",(ROOT/"kernel_g.json").read_bytes())
        self.assertEqual([ref["decision"][k] for k in ("primary","timing","speed_at_quality")],
                         [False,True,False])

    def test_replay_all_source_and_cell_masks(self):
        self.assertEqual(run(),json.loads((ROOT/"kernel_review.json").read_bytes()))

    def test_paired_partition_and_unequal_vote_size(self):
        y=np.zeros((4,3),int)
        prior=np.array([[1]*3,[1]*3,[0]*3,[1]*3])
        kernel=np.array([[0,1,1],[1,0,1],[1]*3,[0,0,0]])
        bp=np.array([[2,1,1],[1,1,1],[0]*3,[1]*3])
        eligible=np.ones_like(y,dtype=bool)
        eligible[3]=False
        out=analyze(y,prior,kernel,bp,np.array([2,1,1]),eligible)
        self.assertEqual(out["source_hist"],{"1":2,"-3":1,"0":1})
        self.assertEqual(out["only_bp"],[3,0,0,0])
        self.assertEqual(out["only_kernel"],[0,0,1,1])
        self.assertEqual(out["by_support"]["two"],[9,2,3,0])
        counts=np.array([1,0,1])
        self.assertEqual(supported(np.array([0,1,2]),np.array([1,2,0]),counts).tolist(),[0,1,0])


if __name__=="__main__":
    unittest.main()
