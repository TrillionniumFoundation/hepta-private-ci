"""Operator identities, degeneracies, comparator checks, frozen report integrity."""
import json
from pathlib import Path
import unittest

import operators as op
from operators import np
import experiment as ex
import fisher as f
import paired


class Formulas(unittest.TestCase):
    def test_two_matrix_impossibility(self):
        base = {k:np.ones((8, 9)) for k in ['w1','w2']}
        for order in ('w1','w2'):
            for mag in [32., 1e4, 1e10, 1e20]:
                w = {k:v.copy() for k,v in base.items()}
                w[order][2,3] = mag
                self.assertLessEqual(op.locate(w,'mid')[1].max(), 2.)
                key, scores = op.locate(w,'lower')
                self.assertEqual(key, order)
                self.assertGreater(scores.max(), 4.)

    def test_clip_order(self):
        x = np.ones((7,9))
        x[0] *= 30
        x[2,3] = -20
        updated = op.clip({'w1':x}, 'w1')['w1']
        self.assertLessEqual(abs(updated).max(), 10.)
        self.assertAlmostEqual(np.linalg.norm(updated[0]), 7.5)
        self.assertEqual(x[2,3], -20)
        sparse = np.zeros((4,4))
        sparse[2,2] = 1e8
        np.testing.assert_array_equal(op.clip({'w1':sparse},'w1')['w1'],sparse)

    def test_affine_fold_and_moment_identification(self):
        rng=np.random.default_rng(2)
        x = rng.normal(size=(51,5))
        z = x*.3+np.arange(5)
        w = {'w2':rng.normal(size=(3,5)), 'b2':rng.normal(size=3)}
        y = op.align(w, z, (x.mean(0),x.std(0)))
        target = (z-z.mean(0)) * (x.std(0)/(z.std(0)+op.EPS)) + x.mean(0)
        np.testing.assert_allclose(ex.raw(y,z), ex.raw(w,target), atol=5e-14)
        b = (x.mean(0),x.std(0))
        self.assertAlmostEqual(op.shift_score(x+2,b), op.shift_score(-x,b))

    def test_gating_and_retention(self):
        old = np.array([True,True,False,False]*25)
        target = np.ones(100,dtype=bool)
        new = np.array([True,False,True,False]*25)
        self.assertTrue(op.admit((old,old),(target,new),.01)[0])
        self.assertFalse(op.admit((old,old),(target,new),.01,True,(old,old))[0])

    def test_normal_equations(self):
        rng=np.random.default_rng(4)
        w = rng.normal(size=(4,7))
        x, y, p = (rng.normal(size=shape) for shape in ((101,7),(101,4),(92,7)))
        p[:,3:] = 0
        a, info = op.solve(x,y,p,w,'hard')
        self.assertEqual(info['cut_rank'], 3)
        self.assertLess(np.linalg.norm(a[:,:3]),1e-12)
        self.assertLess(info['eq10'], 1e-12)
        lam = np.trace(x.T @ x / len(x))*.02 / x.shape[1]
        rhs = (y - x @ w.T).T @ x/len(x)
        for solver,gradient in [('o4','nag'), ('soft','nagsoft')]:
            d, info = op.solve(x,y,p,w,solver)
            g, _ = op.solve(x,y,p,w,gradient)
            h = x.T @ x/len(x) + lam*np.eye(7)
            if solver == 'soft':
                h += p.T @ p/len(p)
            np.testing.assert_allclose(d @ h, rhs, atol=1e-12)
            np.testing.assert_allclose(d, g, atol=1e-12)
            self.assertLess(info['vs_reverse'], 1e-12)

    def test_nonlinear_bp_finite_difference(self):
        rng=np.random.default_rng(4)
        a,b,d = rng.normal(size=(3,64,4))
        mask = rng.integers(0,2,(64,6)).astype(bool)
        h = 1e-5
        val,g = op.score_term(a,b,mask)
        diff=(op.score_term(a+h*d,b,mask)[0]-op.score_term(a-h*d,b,mask)[0])/(2*h)
        self.assertAlmostEqual(float(np.sum(d*g)), float(diff), places=8)


class PFG(unittest.TestCase):
    def test_shift_identity(self):
        rng=np.random.default_rng(5)
        x, p = rng.normal(size=(2,81,20))
        w={'w2':rng.normal(size=(4,20)),'b2':rng.normal(size=4)}
        z=x+rng.normal(size=20)
        new, info = f.propose('pfg', w, x, z, p)
        delta = new['w2']-w['w2']
        q,_ = f.subspace(p,8)
        self.assertLess(np.max(abs(delta @ q)),1e-12)
        self.assertEqual(np.linalg.matrix_rank(delta),1)
        np.testing.assert_allclose(ex.raw(new,z), ex.raw(new,x), atol=1.e-12)
        self.assertGreater(info['retention_rms'],0)

    def test_kkt_gradient_and_null(self):
        rng=np.random.default_rng(44)
        x=rng.normal(size=(100,12))
        a=x.T @ x
        q,v=f.subspace(x,4)
        self.assertIsNone(f.solve_pfg(a,q[:,2],q,v)[0])
        s=rng.normal(size=12)
        d,i=f.solve_pfg(a,s,q,v,True)
        self.assertLess(i['vs_direct'],1e-11)
        self.assertAlmostEqual(d @ s, 1.)
        self.assertLess(i['kkt_vs_reduced'], 1e-11)
        self.assertLess(i['protected_leak'],1e-11)


class Archive(unittest.TestCase):
    def test_pairs(self):
        doc=json.loads(Path('paired.json').read_bytes())
        self.assertEqual(paired.summary(),doc)
        self.assertEqual(doc['Sol']['all']['wins'],5)
        self.assertEqual(doc['AlphaEdit']['all']['wins'],10)
        self.assertEqual(doc['ridge']['all']['wins'],14)

    def test_first(self):
        seal=json.loads(ex.SEAL.read_bytes())
        log=json.loads(ex.LOG.read_bytes())
        fits=json.loads(ex.FITS.read_bytes())
        stats=json.loads(ex.RESULTS.read_bytes())
        self.assertEqual(seal['routes'],ex.e.sha(ex.e.pack(log)))
        self.assertEqual(seal['fits'],ex.e.sha(ex.e.pack(fits)))
        self.assertEqual(stats['seal'],ex.e.sha(ex.SEAL.read_bytes()))
        self.assertEqual(len(stats['rows']),len(ex.TAGS)*len(op.METHODS)*2)
        for name,data in fits.items():
            for k in ('leak','vs_joint','vs_closed','vs_reverse','eq10','stationarity'):
                self.assertLess(data.get(k,0),1.e-10)
        for tag in ex.TAGS:
            self.assertLess(max(log[tag+'/mid']['scores']),2.)
            self.assertEqual(log[tag+'/strict']['lost_total'],0)
            self.assertEqual(seal['edits'][tag+'/lower'],seal['edits'][tag+'/anchor'])
            if tag in ('both1','both2'):
                self.assertEqual(log[tag+'/lower']['accepted'],['13'])
        for k,row in stats['rows'].items():
            tag, name, mode=k.split('/')
            self.assertEqual(row.get('vs_direct',0),0)
            if tag=='healthy' or name=='raw':
                self.assertEqual(row['worst'],[0,0])
            base = stats['rows'][tag+'/raw/'+mode]
            self.assertEqual(row['clean_diff'],base['clean_diff']+row['newly_broken']-row['restored'])

    def test_second(self):
        seal=json.loads(f.SEAL.read_bytes())
        stats=json.loads(f.OUT.read_bytes())
        self.assertEqual(stats['seal'],ex.e.sha(f.SEAL.read_bytes()))
        self.assertEqual(seal['rows']['aligned/pfg']['op'],'abstain')
        for k,doc in seal['rows'].items():
            for field in ('kkt_vs_reduced','vs_direct','span_leak','mean_error','vs_closed'):
                self.assertLess(doc.get(field,0.),1.e-9)
        for k,row in stats['rows'].items():
            self.assertEqual(row.get('vs_direct',0),0)
            if '/zero_loss/' in k or k.startswith('healthy/'):
                self.assertEqual(row['raw_changed'],0)


if __name__ == '__main__':
    unittest.main()
