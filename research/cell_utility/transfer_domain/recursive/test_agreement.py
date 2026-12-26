import itertools
import json
from pathlib import Path
import unittest

import numpy as np
from .agreement import point,groups,stats,ranges,scores
from .consensus import Index,make_context,predict,rates
from .support import Model


class Agreement(unittest.TestCase):
    def test_intersection(self):
        x = np.eye(65,dtype=np.int64)[[2,3,4,5,6,7]]
        x[1:5,23] = 1
        parent = np.zeros((65,2),dtype=np.int64)
        # rows 0 and 1 are protected, 2 lacks first support, 3 lacks expert support,
        # row 4 can switch, row 5 can switch without first support.
        prior = parent+9
        ctx = make_context(x,x[:2],parent,[(x[3:5],None)],prior)
        b = np.eye(65,dtype=np.int64)
        arms = [Model(b[:,1:2],parent+2,parent,3),Model(b[:,5:6],parent+7,parent,2)]
        extra = [[b[:,1:2],b[:,6:7]]]*2
        out = predict(x,ctx,arms,extra)
        self.assertEqual(out["primary"][0][:,0].tolist(),[0,0,0,0,14,2])
        self.assertEqual(out["previous"][0][:,0].tolist(),[0,0,14,0,14,2])
        self.assertEqual(out["first"][0][:,0].tolist(),[0,0,0,0,18,2])
        self.assertEqual(out["independent"][0][:,0].tolist(),[0,0,0,0,0,2])
        self.assertTrue(np.array_equal(predict(x,ctx,arms)[0],out["primary"][0]))
        arms[0] = Model(b[:,1:2],parent+2,parent,0)
        self.assertFalse(predict(x,ctx,arms)[1][-1])

    def test_random_expected(self):
        eligible = np.array([1,1,0,1,0,0],dtype=bool)
        chosen = np.array([0,1,0,1,0,0],dtype=bool)
        out = dict(previous=(None,eligible),primary=(None,chosen))
        p = rates(out,[np.arange(4),np.arange(4,6)])
        y = np.array([1,1,0,1,0,1])
        z = np.tile([0,2**24],(6,1))
        draws = [scores(np.where(np.isin(np.arange(6),t)[:,None],z,z[:,::-1]),y)
                 for t in itertools.combinations([0,1,3],2)]
        expected = p[:,None]*scores(z,y)+(1-p[:,None])*scores(z[:,::-1],y)
        self.assertTrue(np.allclose(expected,np.mean(draws,axis=0)))
        self.assertFalse(np.allclose(expected,scores(p[:,None]*z+(1-p[:,None])*z[:,::-1],y)))
        chosen[-1] = True
        with self.assertRaises(ValueError):
            rates(out,[np.arange(6)])

    def test_tasks(self):
        labels,idx,mean = groups(np.array(["b","a","b","b"]))
        self.assertEqual(labels.tolist(),["a","b"])
        self.assertEqual(idx.tolist(),[1,0,1,1])
        d = mean(np.c_[[3,1,6,0],np.zeros(4)])
        self.assertEqual(d[:,0].tolist(),[1,3])
        self.assertTrue(point("airline",.005,-.005))
        self.assertFalse(point("telecom",0,0))
        self.assertTrue(point("telecom",-1e-10,0))
        self.assertEqual(ranges("airline",np.array([[0,0],[.006,0]]))["fail"],1)
        self.assertFalse(stats("telecom",d,np.zeros((2,2),dtype=int))["pass16"])
        a = Index(d,d,idx[:2],idx[:2]>0,idx[:2]==0)
        self.assertEqual(a.keep(a.valid).x.shape,(1,2))

    def test_results(self):
        r = json.loads(Path(__file__).with_name("agreement_results.json").read_bytes())
        self.assertEqual([r[k] for k in ("anchor_rows","unique","rows")],[7725,3103,32727])
        self.assertEqual(len(r["panels"]),16)
        self.assertEqual(r["deletion"]["tested"],76)
        for row in r["panels"].values():
            p = row["models"]["primary"]
            prior = row["models"]["previous"]
            self.assertLessEqual(sum(p["routes"]),sum(prior["routes"]))
            self.assertLessEqual(p["action_changes"],sum(p["routes"]))
            self.assertLessEqual(p["delete_training"]["fail"],76)
            self.assertLessEqual(p["delete_evaluation"]["fail"],row["tasks"])
        for method,summary in r["counts"].items():
            for key,count in summary.items():
                self.assertEqual(count,sum(row["models"][method][key] for row in r["panels"].values()))
