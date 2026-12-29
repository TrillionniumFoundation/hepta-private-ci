"""Isolation, readout, uncertainty and accounting checks using synthetic inputs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from sensors import METHODS, OUT, candidates, np, offsets, options, prefix_line, samples, sha
from judge import ISSUED, compare, frozen, loss_by_person, overlap
from attribution import shapley


class SensorTests(unittest.TestCase):
    def test_suffix_is_not_converted(self):
        line=b' '.join(str(j).encode() for j in range(96))
        self.assertEqual(prefix_line(line+b' hidden 9 7'),list(range(96)))
        self.assertEqual(prefix_line(line+b' 0 1 2'),prefix_line(line+b' invalid 9 7'))
        with self.assertRaises(ValueError):
            prefix_line(line)

    def test_constant_prefix(self):
        p=np.full((2,96,2,3),.25)
        guesses,experts,w,m=samples(p)
        np.testing.assert_allclose(guesses[:,:,:,1:],.25,rtol=0,atol=1e-12)
        np.testing.assert_allclose(guesses[:,:,:,0],0.,rtol=0,atol=0)
        np.testing.assert_allclose(w,.2,atol=1e-13)
        np.testing.assert_allclose(experts,.25,atol=1e-12)

    def test_own_and_reverse(self):
        p=np.random.default_rng(93).normal(size=(2,96,2,3))
        perturbed=p.copy()
        perturbed[:,:,1]=p[:,::-1,1]
        for h in (1,8,32):
            original,v,_=options(p,h)
            altered,v2,_=options(perturbed,h)
            np.testing.assert_allclose(original[2,:,0],altered[0,:,0],atol=1e-12)
            x=candidates(p,h)[0]
            y=candidates(perturbed,h)[0]
            np.testing.assert_allclose(x[:,0,9],y[:,0,9],atol=1e-12)

    def test_batch_order(self):
        p=np.random.default_rng(94).normal(size=(5,96,2,3))
        x=samples(p)[0]
        other=samples(p[[4,1]])[0]
        np.testing.assert_allclose(x[[4,1]],other,atol=1e-13)

    def test_overlap(self):
        win=np.random.default_rng(95).normal(size=(4,128,2,3))
        self.assertTrue(overlap([win[:2],win[2:]])['passed'])
        win[1,:64]=win[0,-64:]
        self.assertFalse(overlap([win[:2],win[2:]])['passed'])
        win[3]=win[0]
        self.assertEqual(overlap([win[:2],win[2:]])['cross_split_duplicates'],1)

    def test_group_weight(self):
        err=np.ones((10,3,2,len(METHODS),3))
        err[:,0,:,0]=2
        err[9,0,:,0]=1
        risk=loss_by_person(err,np.array([2]*9+[3]))
        self.assertAlmostEqual(float(risk[:,0,:,0].mean()),2.5)
        self.assertAlmostEqual(float(risk[:,0,:,3].mean()),1.)

    def test_leave_one_requirement(self):
        sample=np.arange(30)[None,:]
        a=np.ones(30)
        b=a.copy()
        b[:16]+=1.
        b[-1]-=15.5
        info=compare(a,b,sample)
        self.assertEqual(info['wins'],16)
        self.assertGreater(info['mean_improvement'],0)
        self.assertFalse(info['passes'])
        self.assertTrue(compare(a,a+1.,sample)['passes'])

    def test_shapley_interaction(self):
        raw=np.zeros((1,1,1,8))
        for m in range(8):
            raw[...,m]=2.*bool(m&1)+6.*(m==7)
        np.testing.assert_allclose(shapley(raw).ravel(),[4.,2.,2.])

    def test_bad_prediction_digest(self):
        with TemporaryDirectory() as td:
            path=Path(td)
            (path/'train.f64').write_bytes(b'short')
            with self.assertRaisesRegex(ValueError,'prediction seal'):
                frozen(path)

    def test_bindings(self):
        record=(OUT/'ISSUED.json').read_bytes()
        self.assertEqual(sha(record),ISSUED)
        receipt=json.loads(record)
        self.assertEqual(receipt['base_passes'],73)
        self.assertTrue(receipt['child']['unchanged_hidden'])
        for x in receipt['parts'].values():
            self.assertEqual(x['physical_bytes'],x['windows']*6*3*1025*4)
        self.assertFalse(receipt['activity_labels'])
        self.assertFalse(receipt['target_read'])


if __name__=='__main__':
    unittest.main()
