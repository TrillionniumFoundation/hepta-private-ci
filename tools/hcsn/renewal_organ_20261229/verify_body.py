"""Independent affine flow and readout validation, including a near-equal rate."""
import unittest
import numpy as np
from scipy.linalg import expm
from scipy.special import expit
from scipy.optimize import brentq
import forward
from tools.hcsn.renewal_organ_20261229 import ink, forge


def channel_reference(x):
    y = max(0., x)
    z = np.exp(-y)
    c = (1-z)**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z)) + (640/3711)*(y*z**4+z-1)
    p = (1+3*y)*z**3
    h = (.625+.5*y)*z**2 if x >= 0 else 1-.375*np.exp(2*x)
    return np.clip([c,p,h],0,1)


class BodyTests(unittest.TestCase):
    def test_flow_semigroup(self):
        cfg = forge.program.config_for('smoke')
        equal = brentq(lambda x: channel_reference(x)[2]-.25,0,5)
        for x in [equal, equal-1e-10, equal+1e-10, -21, -1, 0, .85, 2, 20]:
            c,p,h = channel_reference(x)
            A = np.array([[-.75, .1875*h, .75*(3*c+9*p)/16],
                          [0.,-.5-h,.5],[0.,0.,0.]])
            for t in [-9., -1., 2., 15.]:
                dt = cfg.dt_min + (cfg.dt_max-cfg.dt_min)*expit(t)
                db,g,r,da,u = forward.coefficients(.825-x,t,cfg)
                M = np.array([[db,g,r],[0.,da,u],[0.,0.,1.]])
                np.testing.assert_allclose(M,expm(A*dt/2)@expm(A*dt/2),atol=2e-14,rtol=0)
                self.assertGreaterEqual(M.min(),-2e-15)
                self.assertLessEqual(M[:2].sum(axis=1).max(),1+2e-15)

    def test_all_basis_vectors(self):
        W = dict(forge.Body('smoke').tensors())
        T, _ = ink.bank()
        C = W['ink.weight'].astype(float) @ W['input_projection.weight'].astype(float)
        np.testing.assert_allclose(C,T.transpose(1,0,2),atol=4e-8,rtol=0)
        self.assertNotIn('heads.ACT.weight',W)

    def test_invalid(self):
        for value in [0, float('nan'), float('inf')]:
            with self.assertRaises(ValueError):
                ink.features(np.full((1,8,8),value))

    def test_history_counterfactual(self):
        b = forge.Body('smoke')
        tensors = dict(b.tensors())
        x = ink.bank()[0][[0, 1]] @ tensors['input_projection.weight'].T
        x[1,1] = x[0,1]
        x[1,0] = -x[0,0]
        block = {k[9:]:v for k,v in tensors.items() if k.startswith('blocks.0.')}
        result = forward.step_pair(x,block,b.config)
        self.assertGreater(np.max(abs(result[0,1]-result[1,1])),1e-7)


if __name__ == '__main__':
    unittest.main()
