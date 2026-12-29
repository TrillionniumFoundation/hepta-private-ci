"""Independent rational budget replay and temporal counterexamples."""
from pathlib import Path
from fractions import Fraction
import os
import unittest
import json
import numpy as np
from gate import (ROOT,PREVIOUS,sha,TransferGate,transition,confidence,load_model,forecast,
                  Q,LIMIT,clean)
from study import interval

DATA=Path(os.environ.get('TRANSFER_DATA',ROOT/'data'))
RESULTS=Path(os.environ.get('TRANSFER_RESULTS',ROOT/'results'))


def normalized(p):
    v=[Fraction.from_float(float(a)) for a in p]
    return [a/sum(v) for a in v]


def verify_log(test,folder,group,record):
    path=folder/(group+'.npz')
    test.assertEqual(sha(path),record['artifact'])
    with np.load(path,allow_pickle=False) as f:
        x,t,p,y,n,g=(f[k] for k in ('baseline','transfer','guarded','y','count','gate'))
    test.assertTrue(np.array_equal(p[n==0],x[n==0]))
    test.assertTrue(np.all(g[n==0,0]==0))
    if group=='previous':
        with np.load(PREVIOUS/'results'/'forecasts.npz',allow_pickle=False) as src:
            np.testing.assert_array_equal(y,src['answers'])
            np.testing.assert_array_equal(t,src['primary'])
    test.assertEqual(record['positions'],len(x))
    for start,end in record['ranges'].values():
        a=Q
        tail=[]
        for i in range(start,end):
            old=normalized(x[i])
            new=normalized(p[i])
            ratios=[q/b for b,q in zip(old,new,strict=True)]
            test.assertGreaterEqual(min(ratios),Fraction(3,4))
            test.assertEqual(int(g[i,1]),a)
            balances=[min(Q,int(a*r)) for r in ratios]
            test.assertGreaterEqual(min(balances),LIMIT)
            test.assertEqual(min(balances),g[i,2])
            a=balances[y[i]]
            tail.append(-np.log(float(ratios[y[i]])))
        test.assertLessEqual(interval(tail),np.log(2)+1e-12)
    scores=record['scores']
    loss=-np.log((p/p.sum(axis=1,keepdims=True))[np.arange(len(y)),y])
    for key,mask in [('all',n>=0),('supported',n>0),('unsupported',n==0)]:
        if mask.any():
            test.assertAlmostEqual(loss[mask].mean(),scores[key]['guarded']['nll'])
            test.assertAlmostEqual(loss[mask].max(),scores[key]['guarded']['worst_nll'])
        else:
            test.assertIsNone(scores[key])


class GateTests(unittest.TestCase):
    def test_frozen(self):
        for row in (ROOT/'FREEZE.sha256').read_text().splitlines():
            h,p=row.split('  ',1)
            self.assertEqual(h,sha(ROOT/p))
        for folder in (ROOT/'posthoc',RESULTS):
            rec=json.loads((folder/'report.json').read_bytes())
            self.assertEqual(rec['freeze'],sha(ROOT/'FREEZE.sha256'))
            self.assertEqual((rec['authority'],rec['operations']),('DENY_ALL',0))

    def test_full_rational_replay(self):
        for folder in (ROOT/'posthoc',RESULTS):
            info=json.loads((folder/'report.json').read_bytes())
            for key,rec in info['groups'].items():
                if rec['files']:
                    verify_log(self,folder,key,rec)

    def test_gate_sequence(self):
        g=TransferGate()
        b=np.array([.5,.1,.1,.1,.1,.1])
        p=np.array([.005,.199,.199,.199,.199,.199])
        with self.assertRaises(ValueError):
            g.reveal(0)
        first=g.forecast(b,p,1.)
        self.assertTrue(0<first[1]<1)
        with self.assertRaises(ValueError):
            g.forecast(b,p,.5)
        g.reveal(0)
        for _ in range(5):
            _,a,_=g.forecast(b,p,1.)
            g.reveal(0)
        self.assertEqual(g.account,LIMIT)
        self.assertEqual(a,0)
        self.assertIsNone(transition(b,p,Q))
        self.assertEqual(transition(b,b,LIMIT),(LIMIT,)*6)
        with self.assertRaises(ValueError):
            transition(b,b,LIMIT-1)
        with self.assertRaises(ValueError):
            transition(b,p*0,Q)
        with self.assertRaises(ValueError):
            confidence(p,-1)

    def test_equal_baseline(self):
        p=np.array([.1,.2,.3,.2,.1,.1])
        g=TransferGate()
        for i in range(6):
            out,_,_=g.forecast(p,p,1.)
            np.testing.assert_array_equal(out,p)
            g.reveal(i)
            self.assertEqual(g.account,Q)
        self.assertEqual(confidence(p,0),0)
        self.assertGreater(confidence(p,8),confidence(p,1))

    def test_dedup(self):
        old={k:tuple(v) for k,v in json.loads((ROOT/'masked.json').read_bytes()).items()}
        for group in ('runtime','small'):
            new=json.loads((DATA/(group+'-events.json')).read_bytes())
            again,audit=clean(new,old)
            self.assertEqual(new,again)
            saved=json.loads((DATA/(group+'-audit.json')).read_bytes())
            for k,rec in audit.items():
                self.assertEqual(rec,saved[k])
                self.assertLess(rec['score'],.8)

    def test_causal(self):
        samples=json.loads((DATA/'runtime-events.json').read_bytes())
        name,events=max(samples.items(),key=lambda z:len(z[1]))
        mid=len(events)//2
        changed=[(0,j,(y+1)%6 if i>=mid else y) for i,(_,j,y) in enumerate(events)]
        source,model=load_model(None)
        first,ledger=forecast(events,source,model,None)
        other,_=forecast(changed,source,model,None)
        self.assertEqual(ledger['writes'],len(events))
        for i in range(mid+1):
            np.testing.assert_array_equal(first[i][0],other[i][0])
            self.assertEqual(first[i][1],other[i][1])
        report=json.loads((RESULTS/'report.json').read_bytes())
        a,b=report['groups']['runtime']['ranges'][name]
        with np.load(RESULTS/'runtime.npz',allow_pickle=False) as data:
            np.testing.assert_array_equal(data['guarded'][a:b],np.stack([x[0][-1] for x in first]))
