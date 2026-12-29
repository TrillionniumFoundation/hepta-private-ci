"""Small tests for the standalone consumer. No checkpoint download required."""
import copy
from pathlib import Path
import tempfile
import unittest

import numpy as np

if __package__:
    from . import hcsn
else:
    import hcsn


class OfflineTests(unittest.TestCase):
    def test_feature_width_and_mask(self):
        x = hcsn.event_features(hcsn.DEMO)
        self.assertEqual(x.shape,(1,4,32))
        np.testing.assert_array_equal(x[...,4:8],abs(x[...,:4]))
        np.testing.assert_allclose((x*x).sum(axis=-1),16.,atol=1.e-5)

    def test_invalid_data(self):
        for k,v in [('fee',np.nan),('fee',1.001),('legal',2),('legal',False),
                    ('outcome',.3),('outcome','1')]:
            rows = copy.deepcopy(hcsn.DEMO)
            rows[0][k][0] = v
            with self.assertRaises(ValueError):
                hcsn.event_features(rows)
        with self.assertRaises(ValueError):
            hcsn.event_features([])

    def test_gate(self):
        scores = np.array([[-.4,.2,.5,.1],[-.2,-.1,0.,-.7]])
        allow = np.array([[1,1,1,0],[1,1,1,1]])
        verify = np.array([[1,1,0,1],[1,1,1,1]])
        y = hcsn.proposals(dict(ACT=scores,VERIFY=verify),allow)
        self.assertEqual(y.tolist(),[2,0])

    def test_continuation(self):
        r = np.random.default_rng(716)
        x = r.normal(size=(2,11,32)).astype('<f4')
        clock = r.normal(size=x.shape).astype('<f4')
        batch,tail = hcsn.renewal(x,clock)
        a,anchor = hcsn.renewal(x[:,:4],clock[:,:4])
        b,other = hcsn.renewal(x[:,4:],clock[:,4:],anchor)
        np.testing.assert_array_equal(batch,np.concatenate([a,b],axis=1))
        np.testing.assert_array_equal(tail,other)

    def test_reject_wrong_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            k = Path(d)/'0.1B'
            k.mkdir()
            (k/'manifest.json').write_text('{}')
            with self.assertRaises(ValueError):
                hcsn.Model(d,d,'0.1B')

    def test_dct_and_code(self):
        vectors = hcsn.dct_modes(128,[32,39,40,41])
        np.testing.assert_allclose(vectors@vectors.T,np.eye(4),atol=1.e-13)
        levels = hcsn.levels()
        self.assertTrue(np.all(np.diff(levels)>0))
        self.assertEqual(levels[2],0.)


if __name__=='__main__':
    unittest.main()
