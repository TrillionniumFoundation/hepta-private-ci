import unittest
from final_trial import *
from editor import bias,project
from history import POOL


class FinalChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.field=Field('0.1B')

    def fresh(self):
        with np.load(HERE/'prior.npz',allow_pickle=False) as s:
            return Calibrator(self.field,s['actual'],s['expected'])

    def test_manifest(self):
        used=[r[1] for p in (POOL,PREV) for r in load(p/'sources.json')['files']]
        paths,ids,sizes=zip(*register()['files'])
        self.assertEqual(len(set(used+list(ids))),275)
        self.assertEqual(list(paths),sorted(paths))
        self.assertGreater(min(sizes),65536)

    def test_support_identity(self):
        known=support()
        self.assertEqual(len(known),128)
        self.assertEqual(sum(len(r) for _,r,x in known),44827)
        a=self.fresh()
        self.assertEqual(a.count.shape,(2,768,6))
        np.testing.assert_allclose(a.count.sum(2),a.expected.sum(2),rtol=1e-12,atol=1e-12)
        np.testing.assert_allclose(project(a.z[0]),a.W.astype(float)@self.field.H[:32].T,atol=2e-5)

    def test_no_early_update(self):
        c=self.fresh()
        p=np.full(6,1/6)
        c.begin()
        actual=c.count.copy()
        before=c.W.copy()
        first,_=c.predict(4,2,p,p)
        with self.assertRaises(ValueError):
            c.finish()
        with self.assertRaises(ValueError):
            c.predict(4,2,p,p)
        c.reveal(2)
        with self.assertRaises(ValueError):
            c.reveal(1)
        second,_=c.predict(4,2,p,p)
        c.reveal(2)
        np.testing.assert_array_equal(c.count,actual)
        np.testing.assert_array_equal(c.W,before)
        np.testing.assert_array_equal(first['edited'],second['edited'])
        receipt=c.finish()
        self.assertEqual(receipt['touched'],1)
        self.assertLess(receipt['protected'],2e-5)
        self.assertNotEqual(receipt['before'],receipt['after'])
        c.begin()
        third,_=c.predict(4,2,p,p)
        self.assertGreater(third['edited'][2],first['edited'][2])
        np.testing.assert_array_equal(first['frozen_correction'],third['frozen_correction'])

    def test_exact_calibration(self):
        x=np.arange(18).reshape(3,6)*1.
        np.testing.assert_array_equal(bias(x,x),0.)

    def test_increment_equals_rebuild(self):
        _,initial=train_data()
        a=Data(initial[:2])
        b=Data(initial[:3])
        commit(a,*initial[2])
        np.testing.assert_array_equal(a.raw.base,b.raw.base)
        for x,y in ((a.raw.history,b.raw.history),(a.raw.short,b.raw.short),(a.table,b.table)):
            self.assertEqual(set(x),set(y))
            self.assertTrue(all(np.array_equal(x[k],y[k]) for k in x))


if __name__=='__main__':
    unittest.main()
