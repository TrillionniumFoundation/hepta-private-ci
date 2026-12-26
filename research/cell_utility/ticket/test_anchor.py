import unittest
import numpy as np
from .anchor import Edit,EDITS,audit,features,old_only,weighted_step,fresh,table,score


class TestAnchor(unittest.TestCase):
    def test_withheld(self):
        d = dict(x=np.zeros((5,257),dtype=np.int8),y=np.array([[7],[0],[0],[1],[8]]),
                 offset=np.array([0,2,4,5]))
        x,y,o = features(d)
        self.assertEqual(x[:,0].tolist(),[0,1,0,1,0])
        self.assertFalse(x[:,7:10].any())
        self.assertEqual(old_only(y,o).tolist(),[False,True,False])
        model = (np.zeros((257,48)),np.tile(np.arange(10),(49,1)))
        rows = score(table(model,[((x,y,o),np.array([True,True,False]))],False))
        self.assertEqual(rows["false"],[0,0,4])
        self.assertEqual(rows["legacy"]["rows"],1)
        self.assertEqual(rows["requested"],[1,0,0])

    def test_edit_and_gradient(self):
        rng = np.random.default_rng(41)
        p = rng.normal(size=(13,48)),rng.normal(size=(49,10))
        prior = [(rng.normal(size=(91,13)),rng.integers(7,size=91))]
        data = [(rng.normal(size=(701,13)),rng.integers(10,size=701)) for _ in range(3)]
        for k in EDITS:
            s = Edit(p,prior,k)
            for i,xy in enumerate(data):
                candidate = s.update(i,xy)
                audit(p,prior,data[:i+1],k,s,candidate)
                with self.assertRaises(ValueError):
                    s.update(i,xy)
        for a,b in zip(weighted_step(p,data[0],41,8,1),fresh(p,data[0],41,8,epochs=1),strict=True):
            np.testing.assert_array_equal(a,b)

    def test_roundtrip(self):
        import json
        from .anchor import run
        rng = np.random.default_rng(2)
        x = rng.normal(size=(40,257))
        y = np.arange(40)%10
        prior = [(x[y<7],y[y<7])]
        blocks = {i:(x,y) for i in range(8,16)}
        panels = {i:[((x,y,np.arange(41)),np.ones(40,bool))] for i in range(8,17)}
        record,cost = run(prior,blocks,panels,41)
        for part in (record,cost):
            json.loads(json.dumps(part,sort_keys=True))
        self.assertEqual(len(cost["parts"]["soft"]),9)
