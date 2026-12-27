"""Audit acceptance, exact abstention sets and conditional probe usage."""
from short import *
import unittest


def saved(key):return read(AREA/(key+'.json'))


class PanelTests(unittest.TestCase):
    def test_freeze(self):
        self.assertEqual(canonical(protocol()),canonical(saved('sealed')))
        self.assertEqual(canonical(manifest_short()),canonical(saved('short_seal')))
        self.assertNotEqual(saved('short')['panel'],saved('new')['hold'])

    def test_disputed_sets(self):
        covered=0
        for name in NAMES:
            prev=saved('fixed_'+name)['rows']
            curr=saved('revised_'+name)
            self.assertEqual(len(prev),len(curr))
            unclear=set()
            for old,new in zip(prev,curr,strict=True):
                world,position,act,rival,b0=old
                _,real,_,b1,_,b2=new
                self.assertGreater(real,0)
                self.assertLessEqual(max(b0,b1,b2),real+1.e-12)
                if b2<=1.e-10:unclear.add(world)
            if name=='abs_occ':
                self.assertEqual(len(unclear),1)
                self.assertEqual(saved('judge')[name]['after']['worlds'],96)
                unclear=set()
            if name in ('abs_uni','anchor_occ'):
                witness=saved('divergent'if name=='abs_uni'else'border')
                self.assertEqual(sorted(unclear),witness['changed'])
                self.assertEqual(len(unclear),witness['scores']['twin']['plans'])
                self.assertEqual(witness['coarse'],[[p]for p in witness.get('alternative',witness['source'])])
            else:self.assertFalse(unclear)
            covered+=96-len(unclear)
        self.assertEqual(covered,645)

    def test_selective_repeat(self):
        opts=saved('judge')['abs_uni']['query']
        code=opts['reading']
        for delta in (-1,0,1):
            # Actual reader and the pristine value may differ by one code.
            # Even distance two from the recorded value cannot match branch 2.
            estimate=(code+2*delta)*2.**-24
            self.assertGreater(estimate-opts['intervals'][1][1],2.e-6)
        self.assertEqual(opts['chosen'],34)
        self.assertTrue(all(t[1]>0 for t in saved('follow')['observed']))

    def test_opposite_examples(self):
        r=saved('limits')
        self.assertGreater(r['safe']['front'],.12)
        self.assertEqual(r['safe']['scores']['twin']['plans'],0)
        self.assertLess(r['critical']['peak'],6.e-8)
        self.assertEqual(r['critical']['scores']['twin']['plans'],96)
        self.assertGreater(r['critical']['difference_codes'][0],0)
        self.assertLess(r['critical']['difference_codes'][1],0)

    def test_joint_residual(self):
        ref=make_parent(0)[0]
        q=all_designs(ref)['early128']
        x=columns(ref,q)[1]
        _,info=old_front(ref,0,q,x)
        sensor=Projection(*info)
        _,X,y,_,j,bits=info
        e=(y-X@joined(ref['network']).T)/sensor.R[:,None]
        e[j,np.arange(48)]=0.
        self.assertLessEqual(abs(e).max(),1.)
        obs=output(ref,0,probes(SEEDS[0],52))
        frames=output_frames(sensor,obs)
        true=design(ref['network'],obs.x)
        for h,g in zip(true,frames,strict=True):
            linear=np.einsum('ijk,kj->ij',g.S,e)
            self.assertTrue(np.all(abs(h[:,:48]-g.H[:,:48]+linear)<=g.E))
        rng=np.random.default_rng(73091)
        lam=rng.normal(size=(51,51))
        actual=(true[1]-frames[1].H)-lam@(true[0]-frames[0].H)
        self.assertTrue(np.all(abs(actual[:,:48])<=uncertainty(lam,frames[0],frames[1])))

    def test_compact_bound(self):
        ref=make_parent(0)[0]
        q=controls(ref,TAKE,86,82)
        front,info,rank=initial(ref,SHIFT,q,24,82)
        self.assertIn(rank,(82,76,72,68))
        self.assertIsNotNone(front)
        sensor=Compact(*info)
        X=columns(ref,panel(TAKE+50,64))[1]
        gap=verify_projection(sensor,ref,X)
        self.assertGreater(gap[1],0.)
        m=assemble(front,q,TAKE)
        self.assertEqual(len({canonical(x)for row in m for x in row}),156)
        for k in range(1,4):
            self.assertTrue(all(code(a)==k for a in m[k]))

    def test_second_ambiguity(self):
        assert saved('short')['results']['small86']['passed']==671
        witness=saved('cold')
        self.assertLess(witness['before']*witness['after'],0)
        self.assertEqual(witness['alternate']['changed'],[54])
        self.assertEqual(witness['alternate']['coarse'],[[i]for i in witness['source']])
        self.assertEqual(witness['alternate']['scores']['twin']['plans'],1)

    def test_bit_tiers(self):
        row=saved('tier')
        cells=saved('cells')
        self.assertEqual(row['world'],saved('cold')['world'])
        for treatment in cells.values():
            sequence=treatment['steps']
            self.assertTrue(all(t[2]<=1.e-10 for t in sequence[:-1]))
            self.assertGreater(sequence[-1][2],1.e-10)
        self.assertLess(cells['directional']['steps'][-1][1],cells['random']['steps'][-1][1])
        self.assertLess(cells['directional']['steps'][-1][1],86*48*4)

    def test_directed_refinement(self):
        from cells import PerCell
        idx=NAMES.index('adam')
        ref=make_parent(idx)[0]
        q=controls(ref,TAKE,86,82)
        _,info,_=initial(ref,idx+SHIFT,q,24,82)
        guard,x,y,theta,j,bits=info
        X=columns(ref,q)[1]
        high,_,bad=log_front(ref,q,X,idx+SHIFT,28)
        tags=np.random.default_rng(87).random(y.shape)<.5
        tags[bad,np.arange(48)]=False
        mixed=np.where(tags,high,y)
        sensor=PerCell(guard,x,mixed,theta,j,bits)
        sensor.apply(tags)
        e=(mixed-x@joined(ref['network']).T)/sensor.grid
        e[bad,np.arange(48)]=0.
        self.assertLessEqual(np.max(abs(e)),1.)
        P=columns(ref,panel(120451,64))[1]
        g=sensor.image(P)
        true=design(ref['network'],[P[:,:85]])[0]
        linear=np.einsum('ijk,kj->ij',g.S,e)
        self.assertTrue(np.all(abs(true[:,:48]-g.H[:,:48]+linear)<=g.E))

    def test_aggregate(self):
        for prefix,methods,flag in [('new',GRID,'passed'),('short',OPTIONS,'accepted')]:
            records=[saved(prefix+'_'+name)for name in NAMES]
            summary=saved(prefix)
            for r in records:
                scores=r['metrics']
                for t in scores.values():
                    self.assertAlmostEqual(t['J'],t['mean']-.25*t['CVaR95']-.01*t['calls'])
                    self.assertAlmostEqual(t['mean'],2*t['correct']+t['fail']-1-t['fee'])
                for k in methods:
                    row=r['detail'][k]
                    m=scores[k+'/guarded']
                    if row[flag]:
                        self.assertEqual(m['plans'],0)
                        self.assertAlmostEqual(m['J'],scores['healthy']['J'])
                    else:self.assertEqual(m,scores['retained'])
            for k,entry in summary['metrics'].items():
                self.assertEqual(entry['plans'],sum(r['metrics'][k]['plans']for r in records))
                self.assertAlmostEqual(entry['J'],np.mean([r['metrics'][k]['J']for r in records]))


if __name__=='__main__':unittest.main(verbosity=2)
