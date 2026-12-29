"""Offline numerical checks. No inference service or production writes."""
import json
import os
from pathlib import Path
import unittest

from assets import np,read,reference,held,original,SIZES,U,ROOT,TOOLS,MAIN,MERGE,DIRECT,digest,module
from readout import (center,pair,probability_map,tag,leaves,assemble,negatives,fit,
                     quantized,qr,direct,BALANCED,words)
from codebook import dictionary,identify
from study import summary
from pinned_leaf import fingerprint,check


REPORT=Path(__file__).resolve().parents[3]/'research/hcsn_merge_pred_20261228'


class Numerical(unittest.TestCase):
    def setUp(self):
        self.a=np.arange(12,dtype=float)
        self.x=np.column_stack([self.a-5.5,np.ones(12)])
        self.theta=np.array([.25,.75])
        self.d=pair(self.x@self.theta)
        self.key=tag(['parent','row','test'])

    def test_partition(self):
        a=negatives(self.x,self.d,self.key,tag('other'))
        self.assertTrue(all(a.values()))
        self.assertRaises(ValueError,leaves,self.x[:11],self.d[:11],self.key)
        self.assertRaises(ValueError,leaves,self.x,self.d,self.key,(3,3,3,2))

    def test_corruption(self):
        items=leaves(self.x,self.d,self.key)
        self.assertRaises(ValueError,assemble,items[::-1],self.key,BALANCED,True)
        self.assertRaises(ValueError,assemble,items,self.key,(1,2,4,5),True)
        self.assertFalse(items[0].r.flags.writeable)

    def test_separated_leaf_digest(self):
        honest=leaves(self.x,self.d,self.key)
        wanted=fingerprint(honest[1])
        self.assertIs(check(honest[1],wanted),honest[1])
        wrong=qr.leaf(self.x[:3],self.d[:3],[4,5,6],self.key)
        accepted=assemble([honest[0],wrong,*honest[2:]],self.key,BALANCED,True)
        self.assertEqual(accepted.row_ids,tuple(range(1,13)))
        self.assertRaises(ValueError,check,wrong,wanted)

    def test_centred_shift(self):
        shift=self.x@np.array([2.,1.])
        self.assertTrue(np.allclose(center(self.d+shift[:,None]),self.d,atol=1e-14))
        self.assertRaises(ValueError,direct.solve_observable_readout,self.x,self.d+shift[:,None])
        prior=np.array([[.25,.5],[.75,.5]])
        w,_=fit(self.x,self.d,prior,self.key)
        np.testing.assert_allclose(w.mean(axis=0),prior.mean(axis=0),atol=1e-14)
        np.testing.assert_allclose(w[0]-w[1],self.theta,atol=1e-14)

    def test_unknown_basis(self):
        # A permutation changes the physical coordinates but preserves all affine observations.
        swap=np.array([[0.,1.],[1.,0.]])
        a=pair(self.theta).T
        self.assertFalse(np.array_equal(a@swap,a))
        np.testing.assert_allclose(self.x@a.T,(self.x@swap)@(a@swap).T,atol=1e-14)

    def test_unseen_feature(self):
        x=np.column_stack([self.x,np.zeros(12)])
        prior=np.array([[0.,0.,2.],[0.,0.,-2.]])
        w,r=fit(x,self.d,prior,self.key)
        self.assertEqual(r['rank'],2)
        np.testing.assert_array_equal(w[:,2],prior[:,2])

    def test_residual_and_cutoff(self):
        d=self.d.copy()
        d[2]+=[.125,-.125]
        w,diag=fit(self.x,d,np.zeros((2,2)),self.key,True)
        self.assertFalse(diag['within_default_consistency'])
        self.assertEqual(diag['truncated']['rank'],1)
        self.assertGreater(diag['root_residual_squared'],0)
        self.assertAlmostEqual(((self.x@w.T-d)**2).sum(),diag['squared_objective'],places=13)
        self.assertRaises(direct.ObservationMismatchError,direct.solve_observable_readout,self.x,probability_map(d))

    def test_q24_towards_zero(self):
        h=np.array([[-7],[7]],'<i8')
        w=np.array([[.5,0.],[-.5,0.]],'<f4')
        np.testing.assert_array_equal(quantized(h,w),[[-3,3],[3,-3]])
        self.assertRaises(ValueError,quantized,h*U*10,w)


class Reports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads((REPORT/'CASES.json').read_bytes())

    def test_origin(self):
        r=self.report
        self.assertEqual((r['upstream'],r['merge'],r['direct']),(MAIN,MERGE,DIRECT))
        self.assertFalse(r['benefit_claim'] or r['permission'] or r['physical_tensors_changed'])
        for p,t,b in zip(r['panels'],original()['results'],held()['profiles'],strict=True):
            self.assertEqual(p['stream'],t['base'])
            self.assertEqual(p['protected_bytes'],b['protected_bytes'])
            self.assertEqual(p['hidden'],reference(p['size'])['hidden_q24'])
            for z,y in zip(p['cases'],t['rows'],strict=True):
                self.assertEqual(z['full_parameter_stream'],y['weight_sha256'])
                self.assertEqual(z['two_coordinates']['linear']['row']['row_digest'],y['patch'])

    def test_summary(self):
        s=summary(self.report)
        self.assertEqual(s,json.loads((REPORT/'SUMMARY.json').read_bytes()))
        self.assertEqual([x['raw_rank'] for x in s],[12,12,12])
        self.assertEqual([x['q24']['exact'] for x in s],[0,0,0])
        self.assertEqual([x['f32']['exact'] for x in s],[0,5,0])
        self.assertEqual([x['qr_first_id_matches'] for x in s],[5,5,5])
        for x in s:
            self.assertLess(x['blended_max'],1e-12)
            self.assertLess(x['objective_gap_max'],1e-12)
            self.assertLess(x['prefix_centered_max'],1e-12)
            self.assertGreater(x['later_centered_max'],.03)
            self.assertGreater(x['anchored_later_max'],.04)
            self.assertEqual(x['linear']['rank_when_truncated'],[1])

    def test_leaf_scope(self):
        ids=[]
        for p in self.report['panels']:
            for r in p['cases']:
                self.assertTrue(all(r['leaf_controls'].values()))
                ids.extend(x['coordinate'] for x in [r['open'],r['protected'],*r['two_coordinates'].values()])
                self.assertNotEqual(r['q24_collision']['distinct_payload'],r['patch'])
        self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(len(ids),75)


@unittest.skipUnless(all(os.environ.get(k) for k in ('QUANT_MODELS','QUANT_SUPPLEMENT','QUANT_PATCHES')),
                     'physical PRED assets absent')
class Physical(unittest.TestCase):
    def test_all_inputs_bound(self):
        stem=module(TOOLS/'standalone_20261228/hcsn.py',
                    '796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c')
        accepted=json.loads((REPORT/'SUMMARY.json').read_bytes())
        for p,rec in zip(accepted,original()['results'],strict=True):
            size=rec['size']
            model=stem.Model(os.environ['QUANT_MODELS'],os.environ['QUANT_SUPPLEMENT'],size,'first')
            w=np.column_stack([model.tensor('heads.PRED.weight'),model.tensor('heads.PRED.bias')])
            folder=Path(os.environ['QUANT_PATCHES'])
            rows=np.stack([np.frombuffer(read(folder/f"{size}.s{a['successes']}.f32",a['patch']),'<f4')
                           for a in rec['rows']])
            observed=dictionary(w,rows)
            self.assertEqual(observed,p['dictionary'])
            self.assertLess(observed['q24_first_score_bound']['value'],observed['min_bias_gap']/2)
            # Saturate aligned integer corners; do not read any workflow output for this check.
            sign=np.sign(np.rint(rows[0,:-1].astype(float)*U)/U-rows[0,:-1].astype(float))
            h=np.tile(sign.astype('<i8')*8*U,(12,1))
            h[1::2]*=-1
            for i,z in enumerate(rows):
                result=identify(h,w,rows,quantized(h,z[None,:])[:,0]/U,tag(['corners',size]))
                self.assertEqual(result['first_id'],i)
                self.assertEqual(result['qr_id'],i)
                self.assertLess(result['first_error'],observed['q24_first_score_bound']['value'])


if __name__=='__main__':
    unittest.main()
