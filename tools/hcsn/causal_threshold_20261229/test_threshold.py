"""Standalone arithmetic tests plus optional archive verification."""
import unittest
from itertools import product
from pathlib import Path
import json

import numpy as np

from guard import (Q,GAP,NO,UNSURE,nominal,certify,certify_activation,
                   score_box,activation_box,guarded,gated_hidden,nearest_even_bound,fixed_head_bound,residual_ceil,trunc)


def reference(words,mask,verify):
    """Independent implementation: candidate must beat all others and zero by >=1/25."""
    allowed=np.broadcast_to(mask,words[:,:4].shape)
    if verify:
        allowed=allowed & (words[:,:4]>0)
    choice=np.full(len(words),NO,np.int64)
    for i in range(4):
        valid=allowed[:,i] & (25*words[:,4+i]>=Q)
        for j in range(4):
            if j!=i:
                valid&=~allowed[:,j] | (25*(words[:,4+i]-words[:,4+j])>=Q)
        choice[valid]=i
    return choice


class Threshold(unittest.TestCase):
    def test_boundaries(self):
        v=np.array([[1,1,1,1,GAP,0,-1,-1],[1,1,1,1,GAP-1,-1,0,-1],
                    [0,1,-1,1,2*Q,Q,3*Q,0],[1,1,1,1,Q+GAP,Q,0,0],
                    [1,1,1,1,Q+GAP-1,Q,0,0],[1,1,1,1,Q,Q,GAP,-1]],np.int64)
        masks=np.ones((6,4),bool)
        self.assertEqual(nominal(v,masks,True).tolist(),[0,4,1,0,4,4])
        self.assertEqual(nominal(v,masks,False)[2],2)
        masks[:]=False
        self.assertTrue((certify(*score_box(v,64),masks,True)==NO).all())
        masks[:,2:]=True
        self.assertEqual(nominal(v,masks,True)[-1],2)

    def test_exhaustive_independent(self):
        # 4 templates x 2 switches x 16 masks x 3^8 integer perturbations.
        offsets=np.asarray(list(product(range(-1,2),repeat=8)),dtype=np.int64)
        templates=[[0,1,2,-1,GAP,0,-1,2*Q],[1,0,-1,1,Q,Q+GAP,Q+GAP-1,0],
                   [1,1,1,1,Q+GAP,Q,0,-1],[0,0,1,1,2*Q,Q,GAP,-1]]
        for verify,mask,t in product((True,False),product((False,True),repeat=4),templates):
            x=np.array([t],np.int64)
            m=np.array([mask],bool)
            oracle=np.unique(reference(x+offsets,m,verify))
            expect=int(oracle[0]) if len(oracle)==1 else UNSURE
            self.assertEqual(certify(*score_box(x,1),m,verify)[0],expect)
            self.assertEqual(guarded(x,m,use_verify=verify,radius=1)[0],min(NO,expect))

    def test_joint_rows(self):
        # Shared columns cancel exactly between the two legal actions.
        w=np.zeros((8,1),np.int64)
        w[4:6,0]=Q
        acc=np.array([[1,1,1,1,2*Q+GAP,2*Q,0,0]],np.int64)*Q
        m=np.array([[True,True,False,False]])
        lo,hi,_=activation_box(acc,w,64)
        self.assertEqual(certify(lo,hi,m,False)[0],UNSURE)
        self.assertEqual(certify_activation(acc,w,m,False,64)[0],0)
        head=np.column_stack((w,acc[0]//Q))
        self.assertEqual(gated_hidden(np.zeros((1,1),np.int64),head,m,use_verify=False,radius=64)[0],0)

    def test_exhaustive_shared(self):
        rng=np.random.default_rng(20261229)
        offsets=np.asarray(list(product(range(-2,3),repeat=3)),np.int64)
        n=128
        m=rng.integers(0,2,(n,4)).astype(bool)
        for _ in range(10):
            w=rng.integers(-2*Q,2*Q,(8,3),dtype=np.int64)
            # Accumulators can straddle either side of zero and signed division boundaries.
            acc=rng.integers(-6*Q,6*Q,(n,8),dtype=np.int64)
            acc[:,4]+=GAP*Q
            acc[:,5]+=2*GAP*Q
            for verify in (True,False):
                cert=certify_activation(acc,w,m,verify,2)
                take=cert!=UNSURE
                for shift in offsets@w.T:
                    v=acc+shift
                    words=np.where(v>=0,v//Q,-((-v)//Q))
                    oracle=reference(words,m,verify)
                    self.assertTrue((cert[take]==oracle[take]).all())

    def test_nearest_even_bound(self):
        # Half-word perturbations on all inputs with arbitrary signs, kept as twice-word integers.
        rng=np.random.default_rng(7)
        hidden=rng.integers(-Q,Q,size=(40,12),dtype=np.int64)*2
        head=rng.integers(-Q,Q,size=(8,13),dtype=np.int64)*2
        w=head[:,:-1]
        acc=hidden@w.T+head[:,-1]*Q
        budget=nearest_even_bound(np.abs(hidden).sum(1),w)
        for _ in range(30):
            ur=2*hidden+rng.choice([-1,1],size=hidden.shape)
            wr=2*head+rng.choice([-1,1],size=head.shape)
            exact=ur@wr[:,:-1].T+2*Q*wr[:,-1]
            self.assertTrue((abs(exact-trunc(acc)*4*Q)<=budget*4*Q).all())

    def test_fixed_head_tightening(self):
        rng=np.random.default_rng(9)
        hidden=rng.integers(-Q,Q,size=(40,12),dtype=np.int64)*2
        weight=(rng.integers(-Q,Q,size=(8,13),dtype=np.int64)/(4*Q)).astype(np.float32)
        wr=np.rint(weight.astype(float)*(4*Q)).astype(np.int64)
        quant=np.rint(wr/4).astype(np.int64)
        l1=abs(hidden).sum(1)
        weighted=abs(hidden)@residual_ceil(weight)[:,:-1].T
        budget=fixed_head_bound(l1,weighted,weight)
        got=trunc(hidden@quant[:,:-1].T+Q*quant[:,-1])
        for _ in range(50):
            ur=2*hidden+rng.choice([-1,1],size=hidden.shape)
            exact=ur@wr[:,:-1].T+2*Q*wr[:,-1]
            self.assertTrue((abs(exact-got*8*Q)<=budget*8*Q).all())
        with self.assertRaises(ValueError): fixed_head_bound(l1,weighted-2**60,weight)
        with self.assertRaises(ValueError): residual_ceil(weight.astype(float))

    def test_invalid_and_signed(self):
        x=np.zeros((1,8),np.int64)
        w=np.zeros((8,31),np.int64)
        m=np.ones((1,4),bool)
        self.assertEqual(trunc(np.array([-Q-1,-Q,-Q+1,-1,0,1,Q-1,Q,Q+1])).tolist(),
                         [-1,-1,0,0,0,0,0,1,1])
        with self.assertRaises(ValueError): certify(x+1,x,m,True)
        with self.assertRaises(ValueError): certify(x,x,m.astype(int),False)
        with self.assertRaises(ValueError): certify(x,x,m,1)
        with self.assertRaises(ValueError): score_box(x,True)
        with self.assertRaises(ValueError): activation_box(x,w,-1)
        with self.assertRaises(ValueError): activation_box(x+2**62,w,0)
        with self.assertRaises(ValueError): nearest_even_bound(np.array([-1]),w)
        with self.assertRaises(ValueError): gated_hidden(x,np.full((8,9),8*Q+1),m,use_verify=True,radius=1)
        with self.assertRaises(ValueError): gated_hidden(x+8*Q,np.zeros((8,9),np.int64),m,use_verify=True,radius=1)
        with self.assertRaises(ValueError): gated_hidden(np.zeros((1,4096),np.int64),
                                 np.full((8,4097),8*Q),m,use_verify=True,radius=1)


class Published(unittest.TestCase):
    @unittest.skipUnless((Path(__file__).parent.parent/'causal_stem_20261229'/'RELEASE.json').is_file(),
                         'sibling data absent')
    def test_archive(self):
        from evaluate import run,HERE
        src=HERE/'results'
        expected=json.loads((src/'summary.json').read_bytes())
        self.assertEqual(json.loads(json.dumps(run(src))),expected)
        for model in expected['models'].values():
            for bound in model['archived_synthetic']['exploratory_boundary'].values():
                self.assertIsNotNone(bound['witness'])
                self.assertEqual(bound['first_uncertain'],bound['all_stable_through']+1)


if __name__=='__main__':
    unittest.main()
