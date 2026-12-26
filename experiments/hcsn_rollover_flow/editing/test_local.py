"""Run from this directory with python -m unittest test_local.py."""
import unittest
import os
import numpy as np
from local import ridge, ridge_dual, rls, append, correct, null_edit, gate
from replay import replay, locate, load, checked
from inverse import recover
from repair import pack, score, secants
from study import normalize, add_bias, HX, table


class TestEditing(unittest.TestCase):
    def test_primal_dual_incremental_and_corrections(self):
        rng=np.random.default_rng(336)
        for n,d in [(19,14),(14,19)]:
            z=rng.normal(size=(n,d))
            t=rng.normal(size=(n,4))
            z[:,2]=z[:,1]
            p=.1
            w,cov=rls(z[:-3],t[:-3],p)
            before=w.copy(),cov.copy()
            pred,newcov=append(w,cov,z[-3:],t[-3:])
            np.testing.assert_array_equal(w,before[0])
            np.testing.assert_array_equal(cov,before[1])
            ref=ridge(z,t,p)
            np.testing.assert_allclose(pred,ref,atol=1.e-10)
            np.testing.assert_allclose(ridge_dual(z,t,p),ref,atol=1.e-10)
            changed=correct(pred,newcov,z[-3:],t[-3:],t[-3:]+.5)
            t[-3:]+=.5
            np.testing.assert_allclose(changed,ridge(z,t,p),atol=1.e-10)

    def test_nullity_and_guard(self):
        w=np.eye(3)
        anchors=w[:2]
        k=w[2:]
        t=np.array([[1.,0.,0.]])
        proposal,dim=null_edit(w,anchors,k,t)
        self.assertEqual(dim,1)
        np.testing.assert_allclose(anchors@proposal,anchors)
        np.testing.assert_allclose(k@proposal,t)
        locked,dim=null_edit(w,w,k,t)
        self.assertEqual(dim,0)
        np.testing.assert_array_equal(locked,w)
        chosen,ok=gate(w,proposal,w,np.arange(3),k,[0])
        self.assertFalse(ok)
        np.testing.assert_array_equal(chosen,w)
        chosen,ok=gate(w,proposal,anchors,np.arange(2),k,[0])
        self.assertTrue(ok)

    def test_table(self):
        hx=HX()
        u=np.linspace(-.31,.74,2603)
        exact=np.column_stack(hx.channels(u)[:2])
        np.testing.assert_allclose(table(hx)(u.clip(0)),exact,atol=1.e-10)

    def test_pinned_native_packet_and_recovery(self):
        base=locate(os.environ.get('HCSN_FIXTURES'))
        tag="trained_anchored_folded"
        x,y,r,w,ref=load(base,tag)
        packet=checked(base,tag+".hcsnq")
        top,h,logits,_=replay(x[:40],w,r)
        self.assertLess(np.abs(logits-ref[:40]).max(),2e-4)
        restored,_,_=recover(top,w,r)
        np.testing.assert_allclose(restored,x[:40,:,:4],atol=2.e-6)
        tr=np.arange(30)
        z=add_bias(normalize(h,tr))
        fit=ridge(z[tr],np.eye(10)[y[tr]],.1)
        proposal=pack(packet,h,tr,fit)
        self.assertEqual(packet[:806],proposal[:806])
        np.testing.assert_allclose(score(h,proposal),z@fit,atol=1.e-10)
        w2=np.frombuffer(proposal,"<f8",166,198)
        new,_,projected,_=replay(x[:40],w2,r)
        np.testing.assert_array_equal(new,top)
        np.testing.assert_allclose(projected,z@fit,atol=1.e-10)
        self.assertEqual(secants(new)[2].shape,(40,32))


if __name__=="__main__":
    unittest.main()
