"""Offline safety, reconstruction, derivative and aggregate checks."""
from itertools import product
import ast
import json
import unittest
import replicate
import numpy as np
from scipy.stats import wilcoxon
from sklearn.metrics import roc_auc_score

import circuit
import data
import fit
import statistics_audit as stats
import sensitivity

def fixture():
    return [dict(name='x',kind='numeric',mean=3.,std=2.)]

def example():
    src="""import lib
import numpy as np
net=lib.Net([2],act='relu')
for i,val in enumerate([1.,3.]):
    lib.hinge(net,0,i,'x',val,scale=lib.per_raw('x',2.),above=i==0)
w=np.array([3.,-1.])
net.W[1][1]=w
net.b[1][1]=0.5
net.save()
"""
    return circuit.Declarations(fixture()).reconstruct(src)

def get(name):
    return json.loads((data.HERE/(name+'.json')).read_bytes())

class Arithmetic(unittest.TestCase):
    def test_reconstruction(self):
        m=example()
        x=np.array([-1.,3.,4.,8.])
        expected=6*np.maximum(0,x-1)-2*np.maximum(0,3-x)+.5
        self.assertTrue(np.array_equal(m.logits((x[:,None]-3)/2)[:,1],expected))
        self.assertEqual(m.shape,(1,2,2))

    def test_decline_foreign_code(self):
        for statement in ('import pathlib','open("placeholder")','from lib import Net',
                          'np.load("array")','while True: pass','v=lib.__dict__',
                          'x=np.zeros((123456,12))','print(getattr(lib, "anything"))',
                          'x=net.W.any()','lib.load_train()','x=range(200000)'):
            with self.subTest(statement=statement),self.assertRaises((ValueError,KeyError)):
                circuit.Declarations(fixture()).reconstruct(statement)
        root=ast.parse((data.HERE/'circuit.py').read_text())
        self.assertFalse(any(isinstance(n,ast.Name) and n.id in
                             ('eval','exec','compile','__import__') for n in ast.walk(root)))

    def test_bad_dimensions(self):
        for bad in ('[65]','[1,2,3]','[0]','[-1]'):
            with self.assertRaises(ValueError):
                circuit.Declarations(fixture()).reconstruct(
                    "net=lib.Net("+bad+",act='relu')\nnet.save()")
        with self.assertRaises(ValueError):
            circuit.Declarations(fixture()).reconstruct(
                "net=lib.Net([2],act='tanh')\nnet.W[0][0,0]=1e500\nnet.save()")

    def test_bp_gradient(self):
        rng=np.random.default_rng(1234)
        x=rng.normal(size=(32,3))
        y=rng.integers(0,2,32)
        for act in ('relu','tanh','sigmoid'):
            m=circuit.Declarations(fixture()*3).create([4,3],act)
            m=fit.random_like(m,17)
            def loss():
                return -np.log(fit.prob(m.logits(x))[np.arange(32),y]).mean()
            grad=fit.backward(m,x,y)
            for param,g in zip([v for pair in zip(m.W,m.b) for v in pair],grad,strict=True):
                for idx in np.ndindex(g.shape):
                    value=param[idx]
                    param[idx]=value+1.e-5
                    a=loss()
                    param[idx]=value-1.e-5
                    b=loss()
                    param[idx]=value
                    self.assertAlmostEqual((a-b)/2.e-5,g[idx],places=7)
            self.assertRaises(ValueError,fit.bp,m,x[:30],y[:30])

    def test_head_stationarity(self):
        for seed in range(6):
            rng=np.random.default_rng(seed)
            x=rng.normal(size=(32,1))
            y=rng.integers(0,2,32)
            m=example()
            a,b,errors=fit.head(m,x,y)
            self.assertLessEqual(errors['condition'],2.+1.e-12)
            self.assertLess(errors['gradient_residual'],1.e-12)
            h=np.column_stack((m.states(x)[-2],np.ones(32)))
            s=np.sqrt((h*h).sum()/32)
            old=np.r_[m.W[-1][1]-m.W[-1][0],np.diff(m.b[-1])]
            for q in (a,b):
                target=np.r_[q.W[-1][1]-q.W[-1][0],np.diff(q.b[-1])]
                g=h.T@(h@target-np.log(3.)*(2*y-1))/32+s*s*(target-old)
                self.assertLess(np.linalg.norm(g),1.e-11)
                self.assertTrue(np.array_equal(m.W[0],q.W[0]))
                self.assertTrue(np.allclose(m.W[-1].sum(0),q.W[-1].sum(0)))

    def test_equivariance(self):
        m=fit.random_like(circuit.Declarations(fixture()*9).create([6,3],'sigmoid'),4)
        x=np.random.default_rng(118).normal(size=(100,9))
        n,p,s=fit.transport(m,9,823)
        self.assertFalse(np.array_equal(m.W[0],n.W[0]))
        self.assertTrue(np.allclose(m.logits(x),n.logits(x[:,p]*s),rtol=0,atol=1.e-13))

    def test_signed_rank(self):
        for v in ([1,2,3,-4,5],[1,2,3,4,5,6,7,8,9],[-1,2,3,4,5,6]):
            self.assertEqual(stats.signed_rank(v),wilcoxon(v,method='exact').pvalue)
        self.assertTrue(np.allclose(stats.holm([.01,.0001,.04,.9]),[.03,.0004,.08,.9]))

    def test_box_sharp(self):
        y=np.array([0,1,1,1,0])
        z=np.array([.375,.5,.5,.75,1.])
        eps=.125
        values=[roc_auc_score(y,z+np.array(r)) for r in product((-eps,eps),repeat=len(z))]
        self.assertTrue(np.allclose(sensitivity.box(z,y,eps),[min(values),max(values)]))
        p=np.full(5,.5)
        a=roc_auc_score(y,p)
        b=roc_auc_score(y,p+1.e-15*y)
        self.assertEqual((a,b),(.5,1.))

class Receipts(unittest.TestCase):
    def test_sources(self):
        s=get('sources')
        self.assertEqual(len(s['files']),120)
        self.assertEqual(s['commit'],data.COMMIT)
        self.assertEqual(sum('build.py' in k for k in s['files']),100)
        self.assertEqual(sum(k.endswith('.csv') for k in s['files']),10)
        self.assertFalse(any('raw_' in k or 'transcript' in k for k in s['files']))
        r=get('outcomes')
        self.assertEqual(r['release'],data.COMMIT)
        self.assertEqual(r['source_manifest'],data.sha((data.HERE/'sources.json').read_bytes()))
        for name,pin in r['files'].items():
            self.assertEqual(pin,data.sha((data.HERE/name).read_bytes()))
        for code in ('pairing','sensitivity'):
            name='data' if code=='pairing' else code
            self.assertEqual(get(code)['code'],data.sha((data.HERE/(name+'.py')).read_bytes()))
        self.assertEqual(get('sensitivity')['replay'],data.sha((data.HERE/'outcomes.json').read_bytes()))

    def test_split_identity(self):
        r=get('pairing')['tasks']
        self.assertEqual({k for k,v in r.items() if v['flip']},
                         {'ozone_tomorrow','river_tomorrow','waves_tomorrow','fx_control'})
        a=[v for k,v in r.items() if k in data.STUDY and v['flip']]
        self.assertEqual(sum(sum(v['train_intersection']) for v in a),11)
        self.assertEqual(sum(sum(v['subset_intersection']) for v in a),113)
        for t,v in r.items():
            for i,n in enumerate(v['train_intersection']):
                self.assertEqual(v['test_intersection'][i],v['rows']-64+n)
            self.assertEqual(all(v['same_order']),not v['flip'])

    def test_all_point_estimates(self):
        r=get('outcomes')
        self.assertEqual(r['counts']['replayed'],100)
        self.assertEqual(r['counts']['test_rows'],382960)
        self.assertEqual(r['counts']['stored_records'],1540)
        self.assertEqual(len(r['stored_comparisons']),14)
        self.assertEqual(r['stored_comparisons'][0]['holm'],.0859375)
        for name in ('wsp_sub','wsp_rest','wsp_acc','lr_acc','lr_auc','permutation_argmax'):
            self.assertEqual(r['checks'][name]['maximum'],0)
        self.assertEqual(r['checks']['wsp_auc']['above_1e_10'],2)
        self.assertLess(r['checks']['wsp_auc']['maximum'],4.e-7)
        self.assertLess(r['checks']['prediction_gap']['maximum'],2.e-15)
        for key,g in r['groups'].items():
            for side in ('named','blind'):
                for k,v in g['versions'][side].items():
                    expected=np.mean([r['tasks'][t][side]['full'][k] for t in g['tasks']],axis=0)
                    self.assertTrue(np.allclose(expected,v,atol=1.e-13,rtol=0))
            self.assertAlmostEqual(g['full_gap'],g['versions']['named']['wsp'][0]-
                                   g['versions']['blind']['wsp'][0])
        self.assertEqual(r['groups']['matched']['wins'],5)
        self.assertGreater(min(r['groups']['matched']['drop_one']),.029)

    def test_numerical_sensitivity(self):
        s=get('sensitivity')
        self.assertEqual(len(s['anomalies']),2)
        self.assertTrue(all(v['published_inside'] for v in s['anomalies']))
        for v in s['heads'].values():
            self.assertEqual(v['rounded_max'],0)
            self.assertGreater(v['raw_max'],1.e-4)
        lo,hi=s['missing_blind_counterfactual']
        self.assertLess(lo,0.)
        self.assertAlmostEqual(hi-lo,1/3)
        self.assertEqual(s['warm_numpy32']['above_1e_10'],3)

@unittest.skipUnless((data.ROOT/'bench/results/results.jsonl').is_file(),'supply pinned public inputs')
class Full(unittest.TestCase):
    def test_rescore_originals(self):
        data.chain()
        self.assertEqual(get('pairing'),data.audit())
        r=stats.receipt()
        self.assertEqual(stats.summary(r),get('outcomes')['stored_comparisons'])
        n=0
        for task in data.TARGET:
            for blind in range(2):
                d,y,_=data.rows(task,blind)
                for i in range(5):
                    m,z,tr,te=replicate.reconstruct(task,blind,i,d,y)
                    p=fit.prob(m.logits(z))
                    v=replicate.measure(p[te],y[te])
                    ref=r[data.name(task,blind),i,'wsp']
                    self.assertEqual(v[1],ref['accuracy'])
                    self.assertLess(abs(v[0]-ref['roc_auc']),4.e-7)
                    self.assertEqual(len(tr),32)
                    n+=1
        self.assertEqual(n,100)

if __name__=='__main__':
    unittest.main()
