"""Exhaust the valid ratio inputs and exercise the temporal adjudication boundary."""
from pathlib import Path
from itertools import product
import json
import unittest
import tempfile
from hashlib import sha256
import numpy as np
from .commit import ratio,windows,token,Native,encode,project,quant,clip,Q
from .judge import read,score,eligible,FORECAST,START,STOP,utc


class Holdout(unittest.TestCase):
    def test_calibration_domain(self):
        values={ratio(y) for y in product((0,1),repeat=16)}
        self.assertTrue(all(0<p<q<=342 for p,q in values))
        w=np.linspace(-.5,.5,1024,dtype='<f4')
        w[:2]=[0.,-0.]
        with tempfile.TemporaryDirectory() as d:
            writer=Native(d)
            for p,q in sorted(values):
                physical=writer.apply(w,.5,p,q)
                self.assertEqual(physical[:-1].tobytes(),(w/np.float32(4)).tobytes())
                self.assertEqual(physical[-1],np.float32((q+6*p)/(8*q)))
            for a,b in [(1,0),(-1,1),(1,343),(3,1),(True,1),(3,.5)]:
                with self.assertRaises(ValueError):writer.apply(w,.5,a,b)
            for x in (np.inf,np.nan,np.finfo(np.float32).tiny):
                w[0]=x
                with self.assertRaises(ValueError):writer.apply(w,.5,1,2)

    def test_enumeration(self):
        d=read()
        self.assertEqual(len({e['repo'] for e in d['panel']}),36)
        self.assertEqual(sum('history' in e for e in d['panel']),67)
        self.assertEqual(len(d['forecasts']),297)
        self.assertEqual(len({tuple(a[3:5]) for a in d["forecasts"].values()}),60)
        self.assertEqual(len({a[-2] for a in d["forecasts"].values()}),58)
        self.assertTrue(all(abs(a[5][0]-a[5][5])<1e-3 for a in d['forecasts'].values()))

    def test_negative_dot(self):
        x=np.array([-1/Q,0],dtype='<f4')
        self.assertEqual(project(x,np.array([Q-1],dtype='<i8')),0)
        self.assertEqual(project(x,np.array([Q+1],dtype='<i8')),-1)

    def test_collision(self):
        when='2026-12-29T05:54:19Z'
        end='2026-12-29T05:54:33Z'
        row=[4,99,START,end,'failure',1]
        data=[row,row,[2,99,START,when,'success',1],[3,99,START,when,'failure',1],
              [1,99,START,end,'failure',2],[6,99,START,end,'cancelled',1]]
        x=dict(start=START,end=end,total=6,pages=1,rows=data)
        self.assertEqual(eligible([x],{99},end),{99:[(end,4,0)]})
        for attack in [dict(start=when),dict(total=5),dict(pages=2),dict(end=when)]:
            with self.assertRaises(ValueError):eligible([{**x,**attack}],{99},end)

    def test_window(self):
        d=read()
        data=dict(start=START,end=START,forecast=FORECAST,
                  by_repo={r['repo']:None for r in d['panel'] if 'workflow' in r})
        result=score(d,data,utc(STOP))
        self.assertEqual(result['scorable'],0)
        self.assertTrue(result['descriptive_only'])
        self.assertFalse(result['final_window'])
        with self.assertRaises(ValueError):score(d,{**data,'end':STOP},utc(START))
        with self.assertRaises(ValueError):score(d,{**data,'forecast':'x'},utc(STOP))
        with self.assertRaises(ValueError):score(d,{**data,'by_repo':{}},utc(STOP))

    def test_features(self):
        y=(1,0)*8
        v=encode(y)
        self.assertEqual(v.shape,(16,32))
        self.assertTrue(np.array_equal(v[:,0],2*np.asarray(y)-1))
        self.assertTrue(np.max(abs(np.sum(v*v,axis=1)-16))<1e-5)
