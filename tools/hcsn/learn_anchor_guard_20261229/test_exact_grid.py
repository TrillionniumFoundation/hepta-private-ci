"""Synthetic branch and budget checks. No model, source data or native compiler."""
from anchor_guard import np,Guarded,solve,encode_rows,worst,S,CAP,POLICIES
import unittest


class ConversionFixture:
    def write(self,desired):
        return desired.astype('<f4'),None


class Test(unittest.TestCase):
    def test_grid(self):
        rng=np.random.default_rng(1002)
        p,q=rng.uniform(-.2,1.2,(2,45)).astype('<f4')
        a=np.clip(p.astype(float),1/16,15/16)
        b=np.clip(q.astype(float),1/16,15/16)
        from fractions import Fraction
        # The two squares can individually require 54 significant bits.
        expected=[]
        for x,y in zip(a,b,strict=True):
            X,Y=map(Fraction.from_float,(float(x),float(y)))
            exact=max((Y-X)*(Y+X),(X-Y)*(2-X-Y))*S*S
            self.assertEqual(exact.denominator,1)
            expected.append(int(exact))
        np.testing.assert_array_equal(worst(p,q),expected)
        self.assertEqual(CAP/(S*S),2.**-20)

    def test_residual(self):
        B=np.eye(1024,36)
        H=np.zeros((2,4,3,1024),'<f4')
        H[0,:,:,12]=4
        H[1,:,:,13]=4
        C=np.zeros((4,3,36))
        C[:,:,:12]=1/24
        active=np.ones((4,3),bool)
        revised,ok=solve(B,C,active,H,np.full((2,4,3),.5625))
        self.assertTrue(ok.all())
        np.testing.assert_array_equal(revised[:,:,12:14],.0625)
        np.testing.assert_array_equal(revised[:,:,:12],C[:,:,:12])
        _,ok=solve(B,C,active,H,np.full((2,4,3),.75))
        self.assertFalse(ok.any())

    def test_acceptance(self):
        writer=ConversionFixture()
        B=np.eye(1024,36)
        H=np.zeros((4,3,1024),'<f4')
        H[:,:,12]=4
        C=np.zeros((4,3,36))
        C[:,:,:12]=1/24
        for key in POLICIES:
            policy=Guarded(key)
            initial=encode_rows(C,B).astype('<f4')
            policy.propose(31,H,initial,B,C,None,writer)
            changed=C.copy()
            changed[:,:,12]=.01
            changed[:,:,13]=.05
            proposal=encode_rows(changed,B).astype('<f4')
            policy.propose(32,H,proposal,B,changed,H[None],writer)
            self.assertTrue(np.array_equal(policy.reports[0],policy.reports[1]))
            if key=='incumbent':
                self.assertEqual(policy.counts['returned'].sum(),12)
            else:
                self.assertEqual(policy.counts['repair_admitted'].sum(),12)
                self.assertEqual(policy.counts['changed'].sum(),12)

    def test_inconsistent(self):
        writer=ConversionFixture()
        B=np.eye(1024,36)
        H=np.zeros((4,3,1024),'<f4')
        H[:,:,0]=4
        C=np.zeros((4,3,36))
        C[:,:,:12]=1/24
        policy=Guarded('project_exact')
        policy.propose(31,H,encode_rows(C,B).astype('<f4'),B,C,None,writer)
        C[:,:,0]+=.01
        C[:,:,1]-=.01
        policy.propose(32,H,encode_rows(C,B).astype('<f4'),B,C,H[None],writer)
        self.assertEqual(policy.counts['repair_rejected'].sum(),12)
        self.assertEqual(policy.counts['returned'].sum(),12)


if __name__=='__main__':unittest.main()
