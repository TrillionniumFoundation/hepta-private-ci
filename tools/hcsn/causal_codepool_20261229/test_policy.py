"""Checks using only synthetic events, source labels and target metadata."""
import unittest
import numpy as np
from cohort import ROOT, load, check
from policy import Engine, local_update, Q, train
from codepool import replay, summary, IDX


class TestPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = Engine(None)

    def test_selection(self):
        manifest = load(ROOT/'sources.json')
        chosen = manifest['files']
        self.assertEqual(len(chosen),64)
        self.assertEqual(len({r[1] for r in chosen}),64)
        self.assertTrue(all(r[2]>65536 for r in chosen))
        eligible = sorted({r[1] for r in manifest['candidates'] if r[-1]!='prior'})
        self.assertEqual(sorted(r[1] for r in chosen),eligible[:64])

    def test_source_only(self):
        d = load(ROOT/'policy.json')
        self.assertEqual(train(),d)
        self.assertEqual(d['feedback'],9615)
        self.assertEqual(sum(r['count'] for r in d['key_fit']),9615)
        self.assertLessEqual(max(r['gap'] for r in d['key_fit']),1e-9)

    def test_causal_and_absent(self):
        self.e.reset()
        a,flags = self.e.predict(1)
        self.assertFalse(flags['supported'])
        np.testing.assert_array_equal(a[IDX['guarded']],a[IDX['full_borrow']])
        with self.assertRaises(ValueError):
            self.e.predict(2)
        self.e.reveal(1)
        with self.assertRaises(ValueError):
            self.e.reveal(5)
        self.e.reset()
        b,_ = self.e.predict(1)
        self.e.reveal(5)
        np.testing.assert_array_equal(a,b)

    def test_local_intervention(self):
        e = self.e
        e.reset()
        before = e.stack.w.copy()
        for j,y in [(9,1),(9,5),(9,5),(9,0),(9,4)]:
            e.predict(j)
            e.reveal(y)
        delta = e.stack.w.astype(float)-before
        self.assertGreater(np.linalg.norm(delta),0.)
        np.testing.assert_array_equal(e.stack.w[:14],before[:14])
        np.testing.assert_allclose(delta @ np.delete(e.stack.H,9,axis=0).T,0.,atol=2e-5)
        self.assertLess(e.stack.report()['direct'],2e-5)

    def test_line_metadata_and_reset(self):
        first = [[i,i%6,(i*3)%6] for i in range(16)]
        second = [[i+500,j,y] for i,j,y in first]
        one,values = replay(self.e,first)
        two,_ = replay(self.e,second)
        self.assertEqual(one,two)
        self.assertFalse(summary([values])['sufficient'])

    def test_no_evidence_fixed_point(self):
        z=np.full(7,Q//2,dtype=np.int64)
        b,a=local_update(z,z,np.zeros(7),None,0)
        np.testing.assert_array_equal(a,z)
        np.testing.assert_array_equal(b,z)


if __name__=='__main__':
    unittest.main()
