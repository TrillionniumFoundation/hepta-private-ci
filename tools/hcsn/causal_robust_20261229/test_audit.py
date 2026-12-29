import unittest
from types import SimpleNamespace
import numpy as np
from scipy.special import softmax
import audit
from controls import H, K, Q, History, NLL_BOUND, effective, mixture


class Analytic(unittest.TestCase):
    def test_kappa_identity_including_absence(self):
        sizes = np.array([0,1,5,10,128,2048])
        alpha = softmax(4*np.sin(np.arange(42).reshape(6,7)),axis=1)
        k = effective(sizes,alpha)
        self.assertTrue(np.all((K.min()<=k)&(k<=K.max())))
        base = np.linspace(.05,.95,len(k))
        count = sizes//3
        p = (count[:,None]+base[:,None]*K)/(sizes[:,None]+K)
        np.testing.assert_allclose((p*alpha).sum(1),(count+k*base)/(sizes+k),rtol=2e-15)
        np.testing.assert_allclose(effective(sizes,np.eye(7)[:6]),K[:6],rtol=2e-15)

    def test_fixed_impulse_and_missing_key(self):
        A = np.array([[.75,7/32],[0,.375]])
        b = np.array([0,5/16])
        c = np.array([3.2,9.6])
        np.testing.assert_allclose(H,[c@np.linalg.matrix_power(A,i)@b for i in range(3)])
        model = History(3)
        p = np.exp(-np.arange(1,8)[None,:])
        for i in [0,1,0]:
            model.update(p,np.array([i]))
        s = model.scores()
        z = np.tanh(np.arange(3,-4,-1)/4)
        np.testing.assert_allclose(s['fir'][0],(H[0]+H[1])*z)
        np.testing.assert_allclose(s['fir'][1],H[0]*z)
        np.testing.assert_allclose(s['local'][2],0)
        np.testing.assert_allclose(s['last'][1],0)
        self.assertLess(abs(s['local']-s['fir']).max(),NLL_BOUND/2)
        self.assertEqual(Q,16777216)

    def test_mixture_with_known_maximum(self):
        p = np.full((20,7),.05)
        p[:13,:2] = [.9,.1]
        p[13:,:2] = [.1,.9]
        optimum = (13/20-.1)/.8
        fit = mixture(p)
        np.testing.assert_allclose(fit['weights'],[optimum,1-optimum,0,0,0,0,0],atol=1e-8)
        self.assertLessEqual(fit['gap'],1e-9)
        self.assertLessEqual(mixture(np.full((10,7),.2))['gap'],1e-9)
        with self.assertRaises(ValueError):
            mixture(np.zeros((10,7)))

    def test_no_target_author_in_peer_prior(self):
        def fake(phase):
            angles = np.arange(21).reshape(3,1,7)+phase
            z = np.cos(angles).reshape(3,7)
            return audit.Prefix(.5+.4*np.sin(angles),dict(local=z,bayes=z),{},np.ones(3))
        a,fit1,e1 = audit.pooled([fake(0),None,fake(1)],1)
        b,fit2,e2 = audit.pooled([fake(0),fake(3),fake(1)],1)
        for k in a:
            np.testing.assert_array_equal(a[k],b[k])
        self.assertEqual(fit1,fit2)
        self.assertEqual(fit1['count'],6)
        np.testing.assert_array_equal(e1,e2)

    def test_no_fourth_query_allowed(self):
        f = SimpleNamespace(p0={'m':np.ones((3,4))*.25},kind=np.arange(3))
        c = np.eye(3,4)
        row = (c,(np.arange(3),np.arange(3)))
        a,snap = audit.train_prefix(f,'m',[row]*3)
        self.assertEqual(a.fit['count'],9)
        self.assertTrue(np.all(snap[0]['local']==0))
        self.assertTrue(np.any(a.scores['local']!=0))
        with self.assertRaises(ValueError):
            audit.train_prefix(f,'m',[row]*4)

    def test_cross_book_duplication_direction(self):
        fake = {'a':[b'Q'*65]*6+[b'S'*65,b'X'*65],
                'b':[b'X'*65]*6+[b'Z'*65,b'X'*65]}
        d = audit.duplication(fake)['64']
        self.assertEqual(d['a'],dict(own=0,peers=2,shared_test=2,grams=2))
        self.assertEqual(d['b'],dict(own=2,peers=0,shared_test=2,grams=2))


class Saved(unittest.TestCase):
    def test_reaggregate_and_compare_originals(self):
        d = audit.read(audit.ROOT/'results.json')
        self.assertEqual(d['manifest'],audit.sha(audit.source('books')/'SOURCES.json'))
        for g,p in d['panels'].items():
            base = audit.source(g)/'results'
            self.assertEqual(p['report'],audit.sha(base/'report.json'))
            order = d['authors']
            self.assertEqual(len(order),21)
            for name in order:
                self.assertEqual(p['receipts'][name],audit.sha(base/(name+'.json')))
            for m in audit.M:
                rows = [p[m]['rows'][k] for k in order]
                summary = p[m]['summary']
                self.assertEqual(audit.statistical(rows),summary['all'])
                self.assertLess(summary['max_gap']['direct'],1e-12)
                self.assertLess(summary['max_gap']['effective_token'],1e-12)
                self.assertLess(summary['max_gap']['fir_score'],NLL_BOUND/2)
                for name,row in zip(order,rows):
                    ref = audit.read(base/(name+'.json'))
                    for measured,saved in zip(row['prefix']+[row['test']],ref,strict=True):
                        self.assertAlmostEqual(measured['local'],saved[m]['direct'],places=12)
                        self.assertEqual(measured['physical'],saved[m]['methods']['local']['nll'])
                        self.assertLess(abs(measured['fir']-measured['local']),NLL_BOUND)
                    for key,n in [('mix_own',1),('peer_mix',20),('mix_global',21)]:
                        fit = row['receipt'][key]
                        self.assertEqual(fit['count'],n*6144)
                        self.assertAlmostEqual(sum(fit['weights']),1)
                        self.assertGreaterEqual(min(fit['weights']),0.)
                        self.assertLessEqual(fit['gap'],1e-9)


if __name__=='__main__':
    unittest.main()
