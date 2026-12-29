"""No cohort data required. Test the freeze, temporal features and aggregate results."""
from hashlib import sha256
import json
import unittest
import numpy as np
if __package__:
    from . import motion2 as m
    from .witness import analytic
    from .replay2 import PIN
    from .temporal import structural
else:
    import motion2 as m
    from witness import analytic
    from replay2 import PIN
    from temporal import structural


def read(name):
    return (m.HERE/name).read_bytes()


class Motion2(unittest.TestCase):
    def test_stamp(self):
        self.assertEqual(sha256(read('frozen.json')).hexdigest(),PIN)
        for name,pin in json.loads(read('frozen.json'))['inputs'].items():
            self.assertEqual(sha256(read(name)).hexdigest(),pin)

    def test_input_domains(self):
        x = analytic()
        self.assertRaises(ValueError,m.codes,x[:,:126])
        self.assertRaises(ValueError,m.codes,x[:,:,:5])
        self.assertRaises(ValueError,m.codes,x,'unregistered')
        x[0,0,0] = np.inf
        self.assertRaises(ValueError,m.codes,x)
        x = analytic()
        y = x.copy()
        y[:,:,3:] *= -4
        self.assertTrue(np.array_equal(m.codes(x,'acc_only'),m.codes(y,'acc_only')))
        y = x.copy()
        y[:,:,:3] *= -4
        self.assertTrue(np.array_equal(m.codes(x,'gyro_only'),m.codes(y,'gyro_only')))
        for variant in m.VARIANTS:
            v = m.codes(x,variant)
            self.assertEqual(v.shape,(6,23))
            self.assertTrue(np.array_equal(v[::-1],m.codes(x[::-1],variant)))
            self.assertTrue(np.array_equal(v,np.vstack([m.codes(f[None],variant) for f in x])))
            self.assertTrue(np.allclose(np.sum(m.feature(v)**2,axis=1),24))
            a,b = m.ideal(v,variant)
            snaps = m.snap(a,b)
            self.assertTrue(np.array_equal(a,snaps[0]) and np.array_equal(b,snaps[1]))
            self.assertRaises(ValueError,m.snap,a+0.0002,b)
            self.assertRaises(ValueError,m.snap,a,b+0.0002)

    def test_mechanism(self):
        summary = structural()
        self.assertGreater(summary['least_order_step'],0)
        self.assertGreater(summary['synthetic']['phase_pairs_changed'],0)
        self.assertGreater(summary['synthetic']['phase_settings_with_axis_effect'],0)
        self.assertGreater(summary['synthetic']['reversals_changed'],0)

    def test_aggregate(self):
        commitment = sha256(read('predictions.json')).hexdigest()
        for key in ['temporal','results','native']:
            report = json.loads(read(key+'.json'))
            self.assertEqual(report['predictions'],commitment)
            self.assertEqual(report['protocol'],PIN)
        root = json.loads(read('results.json'))
        self.assertEqual(root['overlap']['cross_subjects'],0)
        self.assertEqual(root['overlap']['cross_windows'],0)
        for group,n in [('train',7352),('test',2947)]:
            results = root['cohorts'][group]
            self.assertEqual(len(results),17)
            for key,data in results.items():
                cm = np.array(data['confusion'])
                self.assertEqual(int(cm.sum()),n)
                self.assertEqual(int(cm.trace()),data['correct'])
                self.assertAlmostEqual(float(np.mean(np.diag(cm)/cm.sum(axis=1))),data['macro'])
                self.assertEqual(data['new_hits']-data['lost_hits'],data['correct']-results['v1']['correct'])
                self.assertEqual(data['gained_over_main']-data['lost_from_main'],data['correct']-results['both']['correct'])
                self.assertEqual(data['motion_correct'],int(cm[:3,:3].sum()+cm[3:,3:].sum()))


if __name__=='__main__':
    unittest.main()
