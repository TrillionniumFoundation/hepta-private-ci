import unittest
from datetime import datetime,timedelta

import numpy as np

if __package__:
    from . import independent_frequency as q
else:
    import independent_frequency as q


def make_record(uid,wid,t,status='success'):
    stamp = datetime(2025,1,1)+timedelta(seconds=t)
    return [uid,wid,stamp.strftime('%Y-%m-%dT%H:%M:%SZ'),status]


class FrequencyTests(unittest.TestCase):
    def test_first_seen_ties_and_order(self):
        rows = [make_record(99,1,450,'other')]
        rows += [make_record(100*w+t,w,t) for w in (3,2,1) for t in range(48)]
        rows += [make_record(99,1,450,'failure'),make_record(600,2,49),
                 make_record(601,2,49),make_record(602,2,49)]
        pages = [rows[:100],rows[100:]]
        panel,stats = q.derive({'r':pages},('r',))
        self.assertEqual([v['workflow'] for v in panel],[1,2])
        self.assertEqual(stats['total']['removed_ties'],3)
        self.assertEqual(stats['total']['duplicate_conflicts'],1)
        self.assertNotIn(99,panel[0]['run_ids'])
        self.assertEqual(stats['total']['scored'],80)

    def test_rank_before_truncating(self):
        rows = sorted([make_record(500*w+t,w,t) for w in (1,2,3)
                      for t in range(128+w)],reverse=True)
        pages = [rows[i:i+100] for i in range(0,len(rows),100)]
        p,_ = q.derive({'r':pages},('r',))
        self.assertEqual([x['workflow'] for x in p],[3,2])
        self.assertEqual(p[0]['run_ids'],list(range(1503,1631)))
        with self.assertRaises(ValueError):
            q.derive({'r':pages[:2]},('r',))

    def test_gate_strict_and_shadow(self):
        y = np.array([1,1,1,1,0])
        c = np.array([.75,.75,.9,.9,.1])
        p = np.array([.75,.75,.2,.2,.8])
        chosen,used = q.choose(c,p,y)
        self.assertEqual(used.tolist(),[True,False,True])
        self.assertEqual(chosen.tolist(),[.75,.75,.2,.2,.1])

    def test_clock_symmetry(self):
        y = np.array([1,0,1,1,1,0,0,0,1,1,0])
        np.testing.assert_allclose(q.clocks(y)+q.clocks(1-y),1.,rtol=0.,atol=1.e-14)
        np.testing.assert_allclose(q.nongated(y)+q.nongated(1-y),1.,rtol=0.,atol=1.e-14)

    def test_equal_repo_weights(self):
        truths = [np.ones(1),np.ones(2)]+[np.ones(5)]*5
        names = ['x','x','a','b','c','d','e']
        predicted = {'gated':[np.ones_like(x) for x in truths],
                     'live':[np.ones_like(x)*.5 for x in truths]}
        predicted['live'][0][:] = 0.
        s = q.gate_summary(predicted,truths,names,('gated','live'))
        self.assertAlmostEqual(s['scores']['live']['repository_mean'],(.625+1.25)/6)
        self.assertTrue(s['passed'])
        s = q.gate_summary({k:v[:-1] for k,v in predicted.items()},truths[:-1],
                           names[:-1],('gated','live'))
        self.assertFalse(s['passed'])


if __name__ == '__main__':
    unittest.main()
