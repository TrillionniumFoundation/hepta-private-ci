"""No training data, signal measurements or individual labels are needed by these tests."""
import json
import unittest
from hashlib import sha256
import numpy as np

if __package__:
    from . import motion as m
    from .replay import PIN
    from .structure import theorem
else:
    import motion as m
    from replay import PIN
    from structure import theorem


class TestMotion(unittest.TestCase):
    def test_freeze_and_publication(self):
        read = lambda name:(m.HERE/name).read_bytes()
        sha = lambda data:sha256(data).hexdigest()
        self.assertEqual(PIN,sha(read('frozen.json')))
        for name,pin in json.loads(read('frozen.json'))['inputs'].items():
            self.assertEqual(sha(read(name)),pin)
        commitment = sha(read('predictions.json'))
        self.assertEqual(commitment,'415b30828c80b3f27bd65ad21dbc6a4e3905cff7593811d95136702532fbaf0c')
        for name in ('results.json','native.json'):
            report = json.loads(read(name))
            self.assertEqual(PIN,report['protocol'])
            self.assertEqual(commitment,report['predictions'])

    def test_gravity(self):
        x = np.zeros((2,128,6))
        x[0,:,0] = 1
        x[1,:,2] = 1
        a,b = m.ideal(m.codes(x))
        self.assertTrue(np.array_equal(m.choose(m.score(a,b)),[4,5]))
        self.assertTrue(np.array_equal(m.codes(x),m.codes(x,'reverse')))
        self.assertTrue(np.array_equal(m.snap(a,b)[0],a))
        self.assertRaises(ValueError,m.snap,a+.0002,b)
        self.assertRaises(ValueError,m.snap,a,b+.0002)
        self.assertRaises(ValueError,m.codes,x[:,:127])
        self.assertRaises(ValueError,m.codes,x,'extra')
        x[0,0,0] = np.nan
        self.assertRaises(ValueError,m.codes,x)

    def test_independence(self):
        z = np.arange(4*128*6).reshape(4,128,6)
        x = np.sin(z*.107)
        for variant in m.VARIANTS:
            v = m.codes(x,variant)
            self.assertTrue(np.array_equal(v,np.vstack([m.codes(q[None],variant) for q in x])))
            self.assertTrue(np.array_equal(v[::-1],m.codes(x[::-1],variant)))
            self.assertTrue(np.allclose(np.sum(m.feature(v)**2,axis=1),m.WIDTH))
        g = x.copy()
        g[:,:,3:] *= -12.
        self.assertTrue(np.array_equal(m.codes(g,'acc_only'),m.codes(x,'acc_only')))
        g[:,:,:3] *= -3.
        g[:,:,3:] = x[:,:,3:]
        self.assertTrue(np.array_equal(m.codes(g,'gyro_only'),m.codes(x,'gyro_only')))

    def test_counts(self):
        report = json.loads((m.HERE/'results.json').read_bytes())
        for data in report['results'].values():
            cm = np.asarray(data['confusion'])
            self.assertEqual(cm.sum(),2947)
            self.assertEqual(int(cm.trace()),data['correct'])
            self.assertAlmostEqual((cm.diagonal()/cm.sum(axis=1)).mean(),data['macro'])
            self.assertEqual(int(cm[:3,:3].sum()+cm[3:,3:].sum()),data['mobility_correct'])
            self.assertEqual(data['subjects'],9)
        self.assertEqual(theorem(),json.loads((m.HERE/'structure.json').read_bytes())['nonlabel_proof'])


if __name__=='__main__':
    unittest.main()
