import unittest
import numpy as np
from .test_complete import mock_data,item
from .expand import predict_file,design,unique_winner,ridge,paired


class Expanded(unittest.TestCase):
    def test_provenance(self):
        parts,v,s,c = mock_data()
        data = [item("edit","hint"),item("other","key")]
        p,_,_ = predict_file(data,parts,v,s,c)
        args = (np.array([0.,1.]),np.array([1.,0.]),np.array([1.,0.]),(parts,v,s,set(),c))
        rows = [design(h,out,*args) for h,out in p]
        self.assertEqual(len(rows[0]),0)
        # Complete proposals only after availability of the required field.
        v[0]["z"] = {("add",):5}
        p,_,_ = predict_file(data,parts,v,s,c)
        a,b = [design(h,out,*args) for h,out in p]
        self.assertTrue(len(a))
        self.assertLess(len(a),16)
        self.assertEqual(sum(int(x[2]) for x in a),1)
        for x,y in zip(a,b,strict=True):
            self.assertEqual(x[:3],y[:3])
            np.testing.assert_array_equal(x[3],y[3])

    def test_ties(self):
        steps = np.array([1,1,2,4,4,4])
        s = np.array([1.,1.,-2.,1.,1.,2.])
        self.assertEqual(unique_winner(s,steps).tolist(),[False,False,True,False,False,True])

    def test_weighting(self):
        x = np.arange(8.).reshape(4,2)
        y = np.array([[1],[0],[1],[0]])
        train = np.array([1,1,1,0],dtype=bool)
        steps = np.array([0,0,3,9])
        s,w = ridge(x,y,train,steps,False)
        a = np.c_[x,np.ones(4)]
        d = np.diag([.5,.5,1.,0.])
        expected = np.linalg.solve(a.T@d@a+4*np.eye(w),a.T@d@y)
        np.testing.assert_allclose(s,(a@expected).ravel())
        y[3,0] = 1
        np.testing.assert_array_equal(s,ridge(x,y,train,steps,False)[0])
        self.assertEqual(paired(np.ones(3),np.ones(3))["interval"],[0.,0.])
