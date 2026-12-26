import unittest
import numpy as np
from workflow_fit import act, GATES, head
from teachers import prefix


class WorkflowFit(unittest.TestCase):
    def test_gate_invariance(self):
        x,raw = np.ones((2,24),np.int64),np.ones((2,65),np.int64)
        model = {k:np.zeros(65 if k=="raw" else 24,np.int64) for k in GATES}
        model.update(flat=np.zeros((65,14),np.int64),tool=np.zeros((65,13),np.int64))
        y = act(x,raw,model)
        self.assertEqual(y["flat"].tolist(),[0,0])
        self.assertEqual(y["tool"].tolist(),[1,1])
        self.assertTrue(all(not y[k].any() for k in GATES))
        model["soft"][0] = 1
        model["tool"][0,12] = 1
        y = act(x,raw,model)
        self.assertEqual(y["soft"].tolist(),[13,13])
        self.assertEqual(y["local"].tolist(),[0,0])

    def test_conditional_rows(self):
        def row(y):
            return prefix.Step("x",str(y),"a",True,(0,)*64,y,False)
        model,n = head([row(0),row(11),row(2)],14)
        self.assertEqual(n,2)
        np.testing.assert_array_equal(head([row(11),row(2)],14)[0],model)
        self.assertEqual(np.flatnonzero(model[-1]).tolist(),[1,10])
        for ids in ([0],[14]):
            with self.assertRaises(ValueError):
                head(list(map(row,ids)),14)
