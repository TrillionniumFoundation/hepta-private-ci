"""Synthetic regression without the HIA compiler. Persisted artifacts are checked offline."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from contexts import HERE,N,TOL,RADIUS,ARTIFACTS,cases,offsets,split
from fields import Linear,Local,direction,orthogonal,distances
from constrained import Region
from audit import audit,direct


def small():
    rows={'edits':np.array([[1.,0.],[1.,.01]],'f'),
          'keep':np.array([[0.,1.]],'f'),'background':np.array([[1.,.1]],'f'),
          'near':np.array([[1.,.03]],'f')}
    return rows,np.zeros((8,2),'f'),offsets()[:2]


class TestSequential(unittest.TestCase):
    def test_opposed_pairs_and_fresh_histories(self):
        x=split(cases())['edits']
        self.assertEqual(len({v.tobytes() for v in x}),N)
        np.testing.assert_array_equal(x[:80,-1],x[80:,-1])
        np.testing.assert_array_equal(offsets()[:80],-offsets()[80:])
        self.assertTrue((np.count_nonzero(offsets(),axis=1)==2).all())

    def test_radius_rejection_preserves_exact_parent(self):
        h,w,y=small()
        h['edits'][0]*=.01
        m=Linear(h,w,y,True)
        snapshot=m.identity()
        event=m.attempt(0)
        self.assertEqual(event['reason'],'norm')
        self.assertGreater(event['minimum'],RADIUS)
        self.assertEqual(m.identity(),snapshot)

    def test_exhausted_span(self):
        h,w,y=small()
        m=Linear(h,w,y,False)
        self.assertTrue(m.attempt(0)['admitted'])
        before=m.identity()
        self.assertEqual(m.attempt(1)['reason'],'span')
        self.assertEqual(before,m.identity())
        np.testing.assert_allclose(m.predict('edits')[0],y[0],atol=TOL)

    def test_against_original_four_output_constrained_solver(self):
        a=np.array([[1.,0.,0.]],'f')
        k=np.array([[0.,0.,1.]],'f')
        x=np.array([[1.,.1,0.]],'f')
        delta=np.array([[.5,0.,0.,0.]])
        old=np.zeros((4,3),'f')
        ref,stats=Region(a,k,x,delta).solve(old,1000.)
        self.assertTrue(stats['admitted'])
        u=orthogonal(a[0].astype(float),k.astype(float))
        v,g,norm=direction(u,x.astype(float),.5,1000.)
        self.assertGreater(norm,1.)
        self.assertLess(g,1000.)
        self.assertAlmostEqual(g,stats['effective'],places=7)
        np.testing.assert_allclose(ref,delta.T*v,atol=1e-7)

    def test_new_center_can_shrink_old_region_but_not_overwrite(self):
        h,w,y=small()
        field=Local(h,w,y,h)
        self.assertTrue(field.attempt(0)['admitted'])
        self.assertGreater(abs(field.predict('near')).max(),0.)
        first=field.predict('edits')[0].copy()
        self.assertTrue(field.attempt(1)['admitted'])
        self.assertEqual(field.shrinks,1)
        np.testing.assert_array_equal(first,field.predict('edits')[0])
        self.assertEqual(abs(field.predict('near')).max(),0.)
        self.assertLess(np.sum(field.support),.01)
        self.assertEqual(abs(field.predict('keep')).max(),0.)

    def test_identity_collision(self):
        for hard in (True,False):
            h,w,y=small()
            h['edits'][1]=h['edits'][0]
            m=Local(h,w,y,h,lookup=hard)
            self.assertTrue(m.attempt(0)['admitted'])
            snapshot=m.identity()
            self.assertEqual(m.attempt(1)['reason'],'identical_features')
            self.assertEqual(snapshot,m.identity())

    def test_duplicate_distance_and_one_ulp(self):
        a=np.random.default_rng(79).normal(size=(1,2561)).astype('f')
        b=np.repeat(a,2,axis=0)
        b[1,0]=np.nextafter(b[1,0],np.float32(10.))
        actual=distances(a,b)
        self.assertEqual(actual[0,0],0.)
        self.assertGreater(actual[0,1],0.)
        self.assertEqual(actual[0,1],(float(a[0,0])-float(b[1,0]))**2)

    def test_future_keys_do_not_select_a_patch(self):
        rng=np.random.default_rng(352)
        a={k:rng.normal(size=(n,64)).astype('f') for k,n in
           [('edits',32),('keep',8),('background',16),('far',8)]}
        b={k:v.copy() for k,v in a.items()}
        b['edits'][16:]=b['edits'][:16]
        b['far'][:]=b['edits'][:8]
        w=np.zeros((8,64),'f')
        for build in (lambda h:Linear(h,w,offsets()[:32],True),
                      lambda h:Local(h,w,offsets()[:32],h)):
            first,second=build(a),build(b)
            for i in range(16):
                self.assertEqual(first.attempt(i),second.attempt(i))
                self.assertEqual(first.identity(),second.identity())

    def test_direct_reader_rejects_overlap(self):
        h,w,y=small()
        with self.assertRaisesRegex(ValueError,'overlapping'):
            direct(h['edits'],[.3,.3],y,h['edits'])

    def test_recorded_guards_and_tables(self):
        for size in ARTIFACTS:
            result=audit(size,HERE/'results',None)
            for name in ('hidden_field','raw_field','history_table'):
                self.assertEqual(result['methods'][name]['admissions'],160)
            self.assertEqual(result['methods']['frame_table']['admissions'],80)

    def test_reject_changed_artifact(self):
        size='0.1B'
        with TemporaryDirectory(dir=HERE) as tmp:
            for ext in ('json','npz'):
                filename=size+'.'+ext
                (Path(tmp)/filename).write_bytes((HERE/'results'/filename).read_bytes())
            with (Path(tmp)/(size+'.npz')).open('ab') as f:
                f.write(b'!')
            with self.assertRaisesRegex(ValueError,'weights mismatch'):
                audit(size,Path(tmp),None)


if __name__=='__main__':
    unittest.main()
