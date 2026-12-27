import json
from fractions import Fraction
from pathlib import Path
from unittest import TestCase

import numpy as np

from generation.teachers.fit import table
from .continuation import reference as point
from .cumulative import S,MAX,cases,wire,reference,gather,index,levels,ticket_checks,evaluate


class Cumulative(TestCase):
    def test_full_contexts(self):
        bank=index(levels(table([[b'hello',bytes(range(256))],[b'h',b'abc',b'he']])))
        heads=np.r_[0,bank[5][2][::13]]
        keys=heads[:,None]*512+np.arange(258)
        data=gather(bank,keys.ravel())
        cdf=reference(data).reshape(keys.shape)
        p=evaluate(bank,keys[:,:-1].ravel(),.75)[0]
        widths=ticket_checks(cdf)
        self.assertLessEqual(np.max(np.abs(widths.ravel()/S-p)),263/S+1e-15)
        for j,r in [(0,0),(0,257),(3,4),(5,9)]:
            fake=cdf.copy()
            fake[j,r]=fake[j,r-1]
            with self.assertRaises(ValueError):
                ticket_checks(fake)
        with self.assertRaises(ValueError):
            gather(bank,np.array([258]))
        with self.assertRaises(ValueError):
            wire(data[:0])

    def test_large_base_and_double_rounding(self):
        raw,_,_,y=cases()['valid']
        a=np.frombuffer(raw[8:],dtype='<u4').astype(np.int64).reshape(-1,23)
        self.assertEqual(y[0],S)
        self.assertGreater((256*int(a[0,1])+257)*S,2**64)
        for r,c,n in a[:2,:3].tolist():
            d=256*n+257
            m=(256*c+r)*(S//2)
            self.assertLess(m,2**64)
            q,u=divmod(m,d)
            self.assertEqual(q*2+(2*u+d//2)//d,(2*m+d//2)//d)
        for p in [0,1,S//2-1,S//2,S//2+1,S-1,S]:
            self.assertEqual(p-((257*p+S//2-1)>>40),((S-257)*p+S//2)//S)

    def test_rare_and_floor(self):
        a=np.array([[r,0,65792]+[0,MAX,0,1]*5 for r in (0,1)],np.int64)
        p=Fraction(1,256*65792+257)*Fraction(3,4*MAX)**5
        grid=int(np.diff(reference(a))[0])
        self.assertEqual(point(np.array([[0,65792]+[0,MAX,1]*5]))[0],0)
        self.assertEqual(grid,1)
        self.assertGreater(Fraction(grid,S)/p,10**25)

    def test_locked_native_results(self):
        def load(name):
            return json.loads(Path(__file__).with_name(name+'_results.json').read_text())
        a,b=load('cumulative'),load('continuation')
        self.assertEqual(a['identity']['compiler'],b['identity']['compiler'])
        self.assertFalse(a['identity']['build']['fallback_used'])
        self.assertFalse(a['identity']['build']['python_emitter_used'])
        self.assertEqual(a['smoke'],{k:x[2] for k,x in cases().items()})
        self.assertEqual(a['panels'].keys(),b['panels'].keys())
        for k,v in a['panels'].items():
            old=b['panels'][k]
            self.assertEqual([v['queries'],v['targets']],[old['rows'],old['targets']])
            self.assertLessEqual(max(v['max_abs'],v['max_all']),263/S+1e-15)
            self.assertGreater(min(v['min'],v['alphabet_min']),0)
            self.assertEqual(v['alphabet']['rows'],64*258)
            self.assertEqual(v['tickets'],64*257*2)
            for kind in ('alphabet','transmitted'):
                io=v[kind]
                self.assertEqual(io['bytes_in'],8*io['batches']+92*io['rows'])
                self.assertEqual(io['bytes_out'],io['rows']*8)
