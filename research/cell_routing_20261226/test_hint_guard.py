from unittest import TestCase
import numpy as np
from hint_guard import cut,fit,proxy,serve
from hint_guard_trial import evaluate


class Guard(TestCase):
    def test_ties_do_not_buy_extra_calls(self):
        a=np.array([.9,.8,.8,.7])
        wrong=np.array([False,False,True,True])
        ref=np.array([[1.,0.],[1.,0.],[0.,0.],[0.,0.]])
        r=cut(a,a*.5,wrong,ref,.6)
        self.assertEqual((r["threshold"],r["correct"],r["errors"]),(.9,1,0))
        self.assertEqual(r["old"]["correct"],2)
        r=cut(a,np.ones_like(a),wrong,ref,.6)
        self.assertGreater(r["threshold"],1.)
        self.assertEqual(r["correct"],0)

    def test_proxy_and_fit_use_no_test_rows(self):
        g=np.random.default_rng(974)
        train=g.normal(size=(41,23))
        train[2]=train[1]
        y=np.arange(41)%5
        groups=np.arange(41)
        groups[2]=1
        p=g.normal(size=(5,23))
        x=g.normal(size=(5,23))
        a,b,wrong,ref=proxy(train,y,p,groups)
        self.assertTrue((a>=b).all())
        self.assertLess(ref[1,0],1.)
        self.assertEqual(ref[1,0],ref[2,0])
        r=fit(train,y,p,groups)
        for k in ["errors","false_calls"]:
            self.assertLessEqual(r[k],r["old"][k])
        z=serve(train,y,p,x,r["threshold"])
        self.assertTrue(np.array_equal(z,serve(train,y,p,np.vstack((x,x[::-1])),r["threshold"])[:5]))

    def test_simultaneous_budgets(self):
        y=np.array([1,0,-1])
        a=np.array([1,1,0])
        before=np.zeros(3,bool)
        for row in [[True,True,False],[True,False,True],[False]*3]:
            self.assertFalse(evaluate(y,a,before,np.array(row))["passes"])
        self.assertTrue(evaluate(y,a,before,np.array([True,False,False]))["passes"])
