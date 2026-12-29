"""Offline causal edge cases. No compiler or analytic fixture required."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import unittest

import numpy as np

from timeline import COLD,HERE,ids,make_stream,paired,panels,score,stamp
from verify import activation_check,direct,verify


def time_at(i):
    return datetime.fromtimestamp(1796000000+i,tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def events():
    return dict(repo='example',workflow=11,events=[
        dict(run_id=i,created_at=time_at(a),updated_at=time_at(b),y=v)
        for i,a,b,v in [(1,0,15,1),(2,1,5,0),(3,5,9,1),(4,6,9,0),(5,10,10,1)]])


class TestDecay(TestCase):
    def test_parallel_equal_and_reordered(self):
        s=make_stream(events(),True)
        self.assertEqual(s.run,(2,3,4,5,1))
        self.assertEqual([q.k for q in s.queries],[0,0,0,1,3])
        self.assertTrue(all(q.target not in s.run[:q.k] for q in s.queries))

    def test_held_target_invisible_until_update(self):
        a=events()
        b=deepcopy(a)
        b['events'][0]['y']=0
        b['events'][3]['y']=1
        first=make_stream(a,True)
        changed=make_stream(b,True)
        for u,v in zip(first.queries[:4],changed.queries[:4]):
            self.assertEqual(first.y[:u.k],changed.y[:v.k])
            self.assertEqual(first.t[:u.k],changed.t[:v.k])
            if u.k:
                args=(np.array([.5,1.]),np.array([.2,.8]),.7)
                self.assertEqual(direct(first.y[:u.k],first.t,u.now,*args),
                                 direct(changed.y[:v.k],changed.t,v.now,*args))

    def test_legacy_origin_has_no_unknown_elapsed(self):
        row=dict(repo='example',workflow=3,t=list(map(time_at,range(10))),
                 y=[1]*7+[0,0,1],run_ids=list(range(10)))
        a=make_stream(row,False)
        row['t'][8:]=[time_at(400000),time_at(500000)]
        row['y'][8]=1
        b=make_stream(row,False)
        q=a.queries[0]
        self.assertEqual(q.now,b.queries[0].now)
        args=(np.array([1.]),np.array([1.]),1.)
        x=direct(a.y[:8],a.t,q.now,*args)
        y=direct(b.y[:8],b.t,q.now,*args)
        self.assertEqual(x,y)
        self.assertAlmostEqual(x['spectrum_seconds'],COLD*np.exp(-7))
        self.assertAlmostEqual(x['spectrum_ticks'],1-np.exp(-1)+COLD*np.exp(-8))

    def test_invalid_time_or_label(self):
        for key,value in [('updated_at',time_at(-1)),('y',2),('run_id',2)]:
            r=events()
            r['events'][0][key]=value
            with self.assertRaises(ValueError):
                make_stream(r,True)
        for s in ('2026-12-29T08:00:00Z','2026-12-29T08:00:01Z','2026-12-28T12:30:00'):
            with self.assertRaises(ValueError):
                stamp(s)

    def test_weighting_and_omissions(self):
        d=paired(np.array([.001,.002,-.05]))
        self.assertEqual((d['wins'],d['ties'],d['losses']),(1,0,2))
        self.assertGreater(d['drop_one_range'][1],0)
        self.assertLess(d['drop_one_range'][0],0)

    def test_saved_history_and_comparators(self):
        actual=verify(HERE/'results',None)
        self.assertEqual(actual['creation']['rows'],530)
        self.assertEqual(actual['legacy']['rows'],2918)
        self.assertEqual(actual['creation']['earlier_created_not_yet_visible'],179)
        a,b=panels()
        self.assertEqual(int((ids(a)['k']==0).sum()),45)
        self.assertEqual(min(ids(b)['k']),8)
        self.assertEqual(actual['legacy']['old_predictions_max_absolute']['modes4'],0.)

    def test_tampered_forecast_rejected(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            for name in ('results.json','creation.npz'):
                (Path(tmp)/name).write_bytes((HERE/'results'/name).read_bytes())
            with (Path(tmp)/'creation.npz').open('ab') as f:
                f.write(b'!')
            with self.assertRaisesRegex(ValueError,'artifact'):
                verify(Path(tmp),None)


if __name__=='__main__':
    unittest.main()
