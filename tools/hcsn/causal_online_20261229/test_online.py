"""Audit a frozen historical split, strict causality, controls and physical writeback."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
from pathlib import Path
import json
import unittest
import numpy as np
from evaluate import verify
from online import (EXPERTS,Source,Candidates,read,sha,bank,direct,MatrixPosterior,
                    HERE,K,SIZES,select)
from corpus import META,COHORTS,old,clean,masked
from hierarchy import programs
from stem import digest

DATA=Path(os.environ.get('EVENT_DIR',HERE/'data'))
RESULTS=Path(os.environ.get('RESULT_DIR',HERE/'results'))


class Online(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train=read('train')
        cls.val=read('select')
        cls.test=read('test',DATA)
        cls.model=Source(cls.train)
        cls.selected=json.loads((HERE/'selected.json').read_bytes())
        cls.pi=np.array(cls.selected['winner']['prior'])
        cls.report=json.loads((RESULTS/'report.json').read_bytes())
        cls.ledger=json.loads((RESULTS/'physical.json').read_bytes())

    def test_identity(self):
        verify()
        self.assertEqual(self.ledger['freeze'],sha(HERE/'FREEZE.sha256'))
        self.assertEqual(self.ledger['events'],sha(DATA/'test-events.json'))
        self.assertEqual(self.ledger['selection'],sha(HERE/'selected.json'))
        self.assertEqual((self.ledger['authority'],self.ledger['actions']),('DENY_ALL',0))
        dates=[META['cohorts'][g]['committer_date'] for g in COHORTS]
        self.assertEqual(dates,sorted(set(dates)))
        prior=set('examples/hia_bootstrap/'+k+'.hepta' for k in old())
        objects=set()
        for k in COHORTS:
            paths=META['cohorts'][k]['files']
            self.assertTrue(all(p not in prior and h not in objects and 8192<=n<=147456
                                for p,h,n in paths))
            prior.update(p for p,h,n in paths)
            objects.update(h for p,h,n in paths)

    def test_separation(self):
        known={'previous/'+k:masked(r) for k,r in old().items()}
        for g,data in zip(COHORTS,(self.train,self.val,self.test),strict=True):
            kept,audit=clean(data,known)
            self.assertEqual(kept,data)
            saved=json.loads((DATA/(g+'-audit.json')).read_bytes())
            for name,r in audit.items():
                self.assertEqual(r,saved[name])
                self.assertLess(r['score'],.8)
        self.assertEqual(len(self.train),17)
        self.assertEqual(len(self.val),57)
        self.assertEqual(sum(map(len,self.test.values())),self.report['n'])

    def test_selection(self):
        rerun=select()
        self.assertEqual(rerun['best'],self.selected['best'])
        self.assertEqual(rerun['best_single'],self.selected['best_single'])
        np.testing.assert_allclose(rerun['winner']['prior'],self.pi,atol=1e-12,rtol=0)
        np.testing.assert_allclose([r['nll'] for r in rerun['grid']],
                                   [r['nll'] for r in self.selected['grid']],atol=1e-12,rtol=0)
        self.assertEqual(self.selected['winner']['eta'],1.)
        self.assertEqual(self.selected['winner']['share'],.05)

    def test_feedback(self):
        rows=max(self.test.values(),key=len)
        i=len(rows)//2
        changed=[(99999,k,(a+1)%6 if t>=i else a) for t,(_,k,a) in enumerate(rows)]
        reference=bank(rows,self.model)
        other=bank(changed,self.model)
        np.testing.assert_array_equal(reference[2][:i+1],other[2][:i+1])
        np.testing.assert_array_equal(direct(reference,self.pi,1.,.05)[:i+1],
                                      direct(other,self.pi,1.,.05)[:i+1])
        control=Candidates(self.model)
        with self.assertRaises(ValueError):
            control.reveal(0)
        control.predict(2)
        with self.assertRaises(ValueError):
            control.predict(1)

    def test_baselines_and_evidence(self):
        # Exact previous implementation for both essential baselines.
        # Verify the fixed-share posterior with an independent transition matrix.
        transition=.95*np.eye(K)+.05*np.tile(self.pi,(K,1))
        with np.load(RESULTS/'forecasts.npz',allow_pickle=False) as f:
            for name,seq in self.test.items():
                a,b=self.report['ranges'][name]
                j,y,ps=bank(seq,self.model)
                np.testing.assert_array_equal(j,f['keys'][a:b])
                np.testing.assert_array_equal(y,f['answers'][a:b])
                previous,_=programs(seq)
                np.testing.assert_array_equal(previous[:,0],ps[:,0])
                np.testing.assert_array_equal(previous[:,4],ps[:,1])
                posterior=np.tile(self.pi,(32,1))
                for t,(addr,expert,label) in enumerate(zip(j,ps,y,strict=True)):
                    prior=posterior[addr]
                    np.testing.assert_allclose(prior@expert,f['direct'][a+t],rtol=0,atol=1e-13)
                    z=(prior*expert[:,label])@transition
                    posterior[addr]=z/z.sum()
                loss=-np.log(f['primary'][a:b][np.arange(b-a),y]).mean()
                self.assertAlmostEqual(loss,self.report['scores']['0.1B']['sources'][name]['nll'])
                for key,idx in (('suffix',4),('prior_count',0)):
                    nll=-np.log(previous[np.arange(b-a),idx,y]).mean()
                    self.assertAlmostEqual(nll,self.report['scores'][key]['sources'][name]['nll'])

    def test_ledger(self):
        for size in SIZES:
            r=self.ledger['profiles'][size]
            self.assertEqual(sha(RESULTS/(size+'.npz')),r['initial_sha256'])
            for name,row in r['ledger'].items():
                self.assertEqual(row['writes'],len(self.test[name]))
                self.assertLess(max(row['read_error'],row['final_error'],row['silent_error']),2e-5)
            with np.load(RESULTS/(size+'.npz'),allow_pickle=False) as item:
                self.assertEqual(digest(item['terminal']),r['ledger'][str(item['source'])]['sha256'])

    def test_physical(self):
        component=MatrixPosterior('0.1B',None,self.pi,1.,.05)
        with np.load(RESULTS/'forecasts.npz',allow_pickle=False) as f:
            for name,seq in self.test.items():
                component.reset()
                ex=Candidates(self.model)
                i,j=self.report['ranges'][name]
                for t,(_,address,answer) in enumerate(seq,i):
                    p=component.predict(address,ex.predict(address))
                    np.testing.assert_array_equal(p,f['primary'][t])
                    component.reveal(answer)
                    ex.reveal(answer)
                self.assertEqual(component.report(),self.ledger['profiles']['0.1B']['ledger'][name])

    def test_state_intervention(self):
        component=MatrixPosterior('compact',None,self.pi,1.,.05)
        p=np.ones((K,6))/6
        p[0]=np.array([.95,.01,.01,.01,.01,.01])
        origin=component.predict(0,p)
        component.reveal(0)
        fixed=component.W.copy()
        masked=component.predict(7,p)
        self.assertLess(abs(masked-origin).max(),1e-6)
        component.reveal(0)
        actual=component.predict(0,p)
        component.reset()
        component.W=fixed
        repeated=component.predict(0,p)
        self.assertLess(abs(actual-repeated).max(),1e-6)
        self.assertGreater(actual[0]-origin[0],1e-4)
        component.reset()
        np.testing.assert_array_equal(origin,component.predict(0,p))


if __name__=='__main__':
    unittest.main()
