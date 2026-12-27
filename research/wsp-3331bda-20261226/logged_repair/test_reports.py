"""Cross-check frozen output claims without running the full heldout experiment."""
import ast
from itertools import product
import json
from pathlib import Path
import unittest
from unittest import mock

import numpy as np
import sim
import editor
import run
import direct_only
import confirm
import algebra

def get(name):
    return json.loads((run.HERE/(name+'.json')).read_bytes())

class Reports(unittest.TestCase):
    def test_seal(self):
        rec=get('results')
        self.assertEqual(get('seal'),rec['sealed'])
        r=rec['sealed']
        self.assertEqual(r['policy'],sim.PIN)
        self.assertEqual(r['visible'],sim.sha(sim.pack(sim.VISIBLE)))
        self.assertEqual(r['sources'],sim.sha(sim.PINS.read_bytes()))
        for k,pin in r['programs'].items():
            self.assertEqual(pin,sim.sha((run.HERE/k).read_bytes()))
        self.assertEqual(rec['scored'],8*r['blocks'])
        self.assertEqual(rec['episodes'],rec['scored']*r['holdout'])
        self.assertEqual(set(rec['means']),set(run.METHODS)|{'clean_reference'})
        self.assertEqual(rec['unsubmitted_logs'],0)
        self.assertTrue(max(r['max_bp_residual'])<1.e-10)
        self.assertEqual(rec['source_rejections'],3)
        self.assertEqual(rec['mismatches'],dict(direct=0,recognized=0,safe=0))

    def test_pooled_counts(self):
        rec=get('results')
        self.assertEqual(rec['changes']['direct']['nonzero'],30)
        n=rec['sealed']['blocks']
        exact=alter=correct_change=0
        for c,group in enumerate(run.NAMES):
            estimates=rec['shifts'][group]['recognitions']
            for k,bins in estimates.items():
                self.assertEqual(sum(bins),n)
            count=estimates['direct']
            exact+=count[c%4]
            alter+=sum(count[1:])
            if c%4:
                correct_change+=count[c%4]
        self.assertEqual((exact,alter,correct_change),(55,30,24))
        self.assertEqual(exact*500,rec['checks']['recognized'])
        self.assertEqual(rec['checks']['direct'],64000)
        self.assertEqual(rec['off_policy']['positive_low'],28)
        self.assertEqual(rec['off_policy']['positive_low_holdout_loss'],5)
        self.assertEqual(rec['off_policy']['multiple'],33)
        lo,hi,v=rec['off_policy']['mean_gain_lo_hi_actual']
        self.assertTrue(lo<=v<=hi)
        for name,m in rec['means'].items():
            j,r,risk,n,hit,cover,fees=m
            self.assertAlmostEqual(j,r-.25*risk-.01*n,places=12)
            self.assertAlmostEqual(r,2*hit-cover-fees,places=12)
            self.assertEqual(cover,1.)
            self.assertAlmostEqual(np.mean([v['J'][name] for v in rec['shifts'].values()]),j)
            self.assertAlmostEqual(rec['paired'][name]['delta'],rec['means']['direct'][0]-j)
        self.assertEqual(rec['means']['direct'],rec['means']['adapter'])
        self.assertEqual(rec['means']['safe'],rec['means']['safe_decoder'])
        self.assertEqual((rec['paired']['original']['wins'],rec['paired']['original']['losses']),(25,5))
        self.assertGreater(rec['paired']['original']['interval'][0],0)
        for arm in ('bp_sign','bp_raw','bp_warm'):
            self.assertLess(rec['paired'][arm]['interval'][1],0)
        for arm,words in rec['changes'].items():
            self.assertLessEqual(sum(words['max'][:2]),101)

    def test_counterexamples(self):
        a=get('algebra')
        w=get('witness')
        self.assertEqual(w['code'],sim.sha((run.HERE/'witness.py').read_bytes()))
        self.assertEqual(a['code'],sim.sha((run.HERE/'algebra.py').read_bytes()))
        self.assertEqual(a['seal'],get('seal')['proposals'])
        self.assertEqual(a['orientation_checks'],256)
        self.assertEqual(a['zero_contrasts'],0)
        self.assertGreater(a['absolute_contrast_min'],.019)
        self.assertEqual(a['scoring_episodes_read'],0)
        self.assertLess(w['safe_error'][0],.05)
        self.assertGreater(w['minimum_gap'],.28)

class Added(unittest.TestCase):
    def test_direct_has_no_gradient(self):
        packet=json.loads(run.anonymous_packet(run.DEV,5,1))
        with mock.patch.object(editor,'bp',side_effect=AssertionError), \
             mock.patch.object(editor,'logistic',side_effect=AssertionError):
            direct=direct_only.solve(packet)
        reference=editor.plan(packet)
        self.assertEqual(direct['primary'],reference['primary'])
        self.assertEqual(editor.wire(direct['analytic']),reference['plans']['bp_sign'])
        tree=ast.parse((run.HERE/'direct_only.py').read_text())
        for node in ast.walk(tree):
            if isinstance(node,ast.ImportFrom):
                self.assertTrue(node.module in ('editor','fractions','pathlib'))
                self.assertFalse({'bp','logistic','plan'}&{a.name for a in node.names})
            if isinstance(node,ast.Import):
                self.assertTrue({a.name for a in node.names}<={'sys','json','numpy'})

    def test_sign_identity(self):
        rng=np.random.default_rng(100)
        for _ in range(100):
            z=rng.normal(size=20)
            y=rng.integers(0,2,size=20)
            score=algebra.exact_margin(z,y)
            self.assertEqual(score,direct_only.contrast(z[:,None],np.ones(1),y))
            a=editor.logistic(z[:,None],y,np.array([-1.]),np.zeros(1),0.)[0]
            b=editor.logistic(z[:,None],y,np.array([1.]),np.zeros(1),0.)[0]
            self.assertAlmostEqual(a-b,float(score)/20,places=13)
        self.assertEqual(algebra.exact_margin([2.,-2.],[1,1]),0)

    def test_drift_against_expanded_measure(self):
        rng=np.random.default_rng(903)
        rows=[]
        for _ in range(500):
            fee=float(rng.uniform(0,.7))
            ok,submit=rng.integers(0,2,size=2)
            ok*=submit
            rows.append([2*ok-submit-fee,int(rng.integers(1,8)),ok,submit,fee])
        alt=[[-r-2*fee,n,submit-ok,submit,fee] for r,n,ok,submit,fee in rows]
        u,v=confirm.drift(rows),confirm.drift(alt)
        for j,k in enumerate(confirm.RATES):
            ref=sim.metric(rows*(20-k)+alt*k)
            self.assertTrue(np.allclose(u[j],ref,atol=1.e-12,rtol=0))
        self.assertTrue(np.allclose(u[-2],v[-2],atol=1.e-12))
        self.assertAlmostEqual(u[-1,0]-v[-1,0],v[0,0]-u[0,0])

    def test_empirical_orientation(self):
        rows=run.logs(run.DEV,5,2,1,20)
        for reverse in (False,True):
            mutated=[]
            for row in rows:
                r=dict(row)
                if reverse and row['success'] is not None:
                    r['success']=1-r['success']
                    r['return']+=2*(2*r['success']-1)
                mutated.append(sim.returns(r))
            self.assertAlmostEqual(float(direct_only.empirical(rows,reverse)),sim.metric(mutated)[0])

    def test_confirmation_receipt(self):
        seal=get('confirm_seal')
        rec=get('confirmation')
        self.assertEqual(rec['seal'],seal)
        self.assertEqual(seal['policy'],sim.PIN)
        self.assertEqual(seal['seed'],confirm.SEED)
        self.assertNotIn(seal['seed'],(run.SEED,run.DEV))
        self.assertEqual(seal['blocks'],confirm.BLOCKS)
        self.assertGreater(seal['min_contrast'],.08)
        self.assertLess(seal['max_bp_residual'],1.e-10)
        self.assertEqual(seal['proposals'],
                         'b916177a88418a6a4d41c62242daa886933211b58076bcdd040dfeed06dae280')
        for k,pin in seal['programs'].items():
            self.assertEqual(pin,sim.sha((run.HERE/k).read_bytes()))
        self.assertEqual(rec['evaluation_episodes'],confirm.BLOCKS*8*500)
        self.assertEqual(rec['identical_reloaded'],confirm.BLOCKS*8)
        self.assertEqual(rec['adapter_mismatches'],0)
        m=rec['metrics']
        self.assertEqual(set(m),set(confirm.ARMS))
        for k in ('bp_one','bp_long','adapter'):
            self.assertEqual(m[k],m['analytic'])

    def test_observed_drift(self):
        rec=get('confirmation')
        self.assertEqual(rec['drift_rates'],[0,.1,.25,.5,1])
        self.assertEqual(rec['strata'],list(run.NAMES))
        m=rec['metrics']
        for k,v in m.items():
            j,r,risk,n,hit,cover,fees=v['no_drift']
            self.assertAlmostEqual(j,r-.25*risk-.01*n,places=12)
            self.assertAlmostEqual(r,2*hit-cover-fees,places=12)
            self.assertAlmostEqual(j-m['original']['no_drift'][0],v['drift_gain'][0])
            self.assertAlmostEqual(v['drift_gain'][0],np.mean(v['stratum_gain']))
            for ref in ('analytic','original'):
                d,lo,hi,win,loss=v['vs_'+ref]
                self.assertAlmostEqual(j-m[ref]['no_drift'][0],d)
                self.assertLessEqual(lo,d)
                self.assertGreaterEqual(hi,d)
                self.assertLessEqual(win+loss,64)
        for k in ('only','empirical'):
            initial,_,_,mid,reverse=m[k]['drift_gain']
            self.assertGreater(initial,0)
            self.assertAlmostEqual(mid,0,places=12)
            self.assertAlmostEqual(initial,-reverse,places=12)

    def test_timing_receipt(self):
        rec=get('timing')
        self.assertEqual(rec['code'],sim.sha((run.HERE/'timing.py').read_bytes()))
        self.assertEqual(rec['seed'],run.DEV)
        self.assertEqual(rec['direction_agreement'],8)
        self.assertEqual(rec['blocks'],40)
        for k,pin in rec['programs'].items():
            self.assertEqual(pin,sim.sha((run.HERE/k).read_bytes()))
        for q in rec['cpu_us'].values():
            self.assertEqual(sorted(q),q)
            self.assertGreater(q[0],0)

if __name__=='__main__':
    unittest.main()
