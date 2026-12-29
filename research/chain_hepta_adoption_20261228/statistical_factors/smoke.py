"""Small synthetic tests. No participant files or model input."""
import importlib.util
from pathlib import Path
import unittest
import json
from fractions import Fraction as F

spec = importlib.util.spec_from_file_location('reconstruct',Path(__file__).with_name('reconstruct.py'))
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
np = a.np


def fixture(constant=False):
    # Dyadic moments, three different frequencies, duplicate and affine columns.
    X = np.array([(i, i*i%5, 2*i-3, 5) for i in range(12)],float)
    if constant:
        X[:] = 3
    Y = np.eye(2)[[1,1,1,1,0,1,0,1,0,0,0,0]]
    rows = []
    for x,y in zip(np.split(X,3),np.split(Y,3)):
        u,v = x.mean(0),y.mean(0)
        rows.append((len(x),u,v,(x-u).T@(x-u),(x-u).T@(y-v)))
    H = np.column_stack((X,np.ones(len(X))))
    return H,Y,rows


class Checks(unittest.TestCase):
    def test_construction(self):
        for const in (True,False):
            H,Y,rows = fixture(const)
            res, arr = a.analyze(rows,np.zeros((5,2)))
            self.assertEqual(res['spectrum']['retained'], 0 if const else 2)
            json.dumps(res,allow_nan=False)
            np.testing.assert_allclose(arr['K'], H.T@H, atol=1e-12)
            np.testing.assert_allclose(arr['B'], H.T@Y, atol=1e-12)
            for suffix in ('','_aug','_unit'):
                S,T = arr['S'+suffix],arr['T'+suffix]
                weight = len(H)/len(S) if suffix=='_unit' else 1
                np.testing.assert_allclose(weight*S.T@S, H.T@H, atol=1e-11)
                np.testing.assert_allclose(weight*S.T@T, H.T@Y, atol=1e-11)
                if suffix=='_unit':
                    np.testing.assert_array_equal(S[:,-1],1.)
                beta = np.arange(10).reshape(5,2)/11
                fix = float((Y**2).sum()-weight*(T**2).sum())
                self.assertAlmostEqual(float(((H@beta-Y)**2).sum()),
                                       weight*float(((S@beta-T)**2).sum())+fix,places=9)
            np.testing.assert_allclose(arr['T_aug'].T@arr['T_aug'],Y.T@Y)
            self.assertLess(res['augmented']['exact_packet_moments']['raw_gram_fro_upper'],1e-10)

    def test_truncated_and_perturbed(self):
        H,Y,rows = fixture()
        b = np.arange(10).reshape(5,2)/128
        res, arr = a.analyze(rows,b)
        D = np.diag(np.r_[arr['scale'],0.])
        A = H.T@H + len(H)/100*(D.T@D)
        optimum = np.linalg.solve(A,H.T@Y)
        np.testing.assert_allclose(arr['beta'],optimum,atol=1e-12)
        delta = b-optimum
        bounds = res['reference']['packet_model']
        self.assertLess(np.linalg.norm(arr['L']@delta),bounds['standardized_parameter_fro_upper'])
        self.assertLess(float((delta*(A@delta)).sum()),bounds['sum_ridge_gap_upper'])
        self.assertLess(np.linalg.norm(H@delta)/np.sqrt(len(H)),bounds['conditional_score_l2_rms_upper'])
        self.assertGreater(res['truncations'][0]['raw_rhs']['fro'],0.)
        self.assertLess(res['truncations'][-1]['raw_rhs']['fro'],1e-10)

    def test_integer_check(self):
        A = np.array([[0.2,3.25],[1/3,-8.]])
        x = a.Dy(A)
        y = (x.T@x).times(3)-x
        for i in range(2):
            for j in range(2):
                exact = 3*sum(F(float(row[i]))*F(float(row[j])) for row in A)-F(float(A[i,j]))
                self.assertEqual(F(y.a[i,j],1<<y.e),exact)
        r = F(1,37)
        self.assertGreaterEqual(F(a.sqrt_up(r))**2,r)
        self.assertLessEqual(F(a.outward(r,-1)),r)


if __name__=='__main__':
    unittest.main()
