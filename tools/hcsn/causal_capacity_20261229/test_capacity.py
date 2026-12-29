"""Check probes, dual witnesses, measured ranks, stored candidates and fixed arithmetic."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
import json
from pathlib import Path
import unittest
import numpy as np
from capacity import geometry,sparse,formula,fixed,errors
from probes import (verify,make,SIZES,HERE,ANCHORS,AXES,LADDER,N,pairs,active,Q,TOL,
                    digest,sha,verified_model)
from forward import FROZEN,prefix_graph
from dual import exact,witness

ROOT=Path(os.environ.get('RESULT_DIR',HERE/'results'))


class TestCapacity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x,cls.y,cls.groups=make()

    def test_identity(self):
        verify()
        self.assertEqual(sha(HERE/'FREEZE.sha256'),FROZEN)
        for size in SIZES:
            path=ROOT/(size+'-forward.json')
            f=json.loads(path.read_bytes())
            a=json.loads((ROOT/(size+'-capacity.json')).read_bytes())
            self.assertEqual(sha(path),a['forward_sha256'])
            self.assertEqual(a['script'],sha(HERE/'capacity.py'))
            self.assertEqual(f['forward'],sha(HERE/'forward.py'))
            self.assertEqual(f['input'],digest(self.x))
            self.assertEqual(f['target'],digest(self.y))
            self.assertEqual(f['frozen'],FROZEN)
            self.assertEqual(f['size'],size)
            self.assertEqual(a['size'],size)
            self.assertLess(max(f['peak_KiB'],a['peak_KiB'])*1024,10**9)

    def test_enumeration(self):
        self.assertEqual(len(set(pairs)),N)
        self.assertEqual(set(pairs),{(p,q) for p in AXES for q in AXES if p[0]<q[0]})
        self.assertEqual(pairs[:8],active)
        self.assertTrue((self.x[:,:,16:20]==1).all())
        self.assertEqual(len(self.x),2485)
        self.assertEqual(np.count_nonzero(self.x[:85]-self.x[0]),84)
        self.assertTrue(np.all(np.count_nonzero(self.x[85:2437]-self.x[0],axis=(1,2))==2))
        expected=np.zeros((2437,4))
        expected[85:89]=np.eye(4)/32
        expected[89:93]=np.eye(4)/16
        np.testing.assert_array_equal(self.y[:2437],expected)
        np.testing.assert_array_equal(formula(self.x),self.y)
        table=sparse(self.x)
        np.testing.assert_array_equal(table[:2437],expected)
        self.assertTrue((table[2437:]==0).all())
        self.assertGreater(abs(table[2437:]-self.y[2437:]).max(),0)

    def test_shared_prefix(self):
        levels,i=prefix_graph(self.x)
        count=sum(len(z) for z,p in levels)
        for k in (2,1,0):
            z,p=levels[k]
            np.testing.assert_array_equal(z[i],self.x[:,k])
            if k:
                i=p[i]
        for size in SIZES:
            f=json.loads((ROOT/(size+'-forward.json')).read_bytes())
            self.assertEqual(count*f['layers']*f['width'],f['hia']['pairs'])
            self.assertLess(f['regular_key_max_abs'],1e-4)

    def test_toy_solve(self):
        # With the first 85 coordinates pinned, scale each free column.
        for width in (6,8,12):
            k=ANCHORS
            dim=width+k
            eye=np.eye(dim)
            inputs=np.zeros((k+8,dim))
            inputs[:k]=eye[:k]
            inputs[k:,:8]=np.eye(8)
            inputs[k:,k:]=np.eye(8,width)*2
            y=np.vstack((np.eye(4),np.eye(4)))
            d,res=geometry(inputs,y,eye[:,k:],eye[:,:k],np.eye(k))
            np.testing.assert_allclose(d[:,:k],0,atol=1e-15)
            self.assertEqual(res['rank'],min(width,8))
            self.assertEqual(res['independent_new_8'],min(width,8))
            if width>=8:
                np.testing.assert_allclose(inputs[k:]@d.T,y,atol=1e-15)
                self.assertAlmostEqual(res['radius_new_8_norm1'],2)
                self.assertAlmostEqual(res['norm_f64'],np.sqrt(8)/2)
            else:
                self.assertGreater(res['dual']['max_error_lb_budget160'],TOL)

    def test_signed_q24(self):
        x=np.array([[.1,-.25,1],[.5,.5,1]],'f')
        w=np.array([[.333,1,.125],[-.1,.25,.005]],'f')
        data,reason=fixed(x,w)
        self.assertIsNone(reason)
        for i,row in enumerate(x):
            for j,col in enumerate(w):
                v=sum(round(float(a)*Q)*round(float(b)*Q) for a,b in zip(row,col,strict=True))
                self.assertEqual(data[i,j],(-1 if v<0 else 1)*(abs(v)//Q))
        self.assertEqual(fixed(x,w*9)[1],'field_range')
        self.assertEqual(fixed(np.full((1,1024),8.),np.full((1,1024),8.))[1],'accumulator_bound')
        self.assertEqual(fixed(np.full((1,2),8.),np.full((1,2),2.))[1],'score_range')

    def test_rank_and_budgets(self):
        for size in SIZES:
            r=json.loads((ROOT/(size+'-capacity.json')).read_bytes())
            self.assertEqual(r['anchor_rank'],85)
            self.assertEqual([v['pair_constraints'] for v in r['rows']],list(LADDER))
            for row in r['rows']:
                g=row['geometry']
                m=row['pair_constraints']
                self.assertEqual(g['rank'],min(r['remaining'],m))
                self.assertEqual(g['full'],m<=r['remaining'])
                self.assertLessEqual(g['rank_at_gain_1_32'],g['rank_at_gain_1_1024'])
                self.assertLessEqual(g['rank_at_gain_1_1024'],g['rank'])
                self.assertGreaterEqual(g['participation']+1e-9,g['stable_rank'])
                self.assertLessEqual(g['participation'],g['rank']+1e-9)
                if g['full']:
                    self.assertLess(g['max_error_f64'],1e-8)
                    self.assertGreater(g['worst_radius_norm1'],0)
                    self.assertGreaterEqual(g['radius_new_8_norm1']+1e-13,g['worst_radius_norm1'])
                    self.assertLessEqual(g['dual']['tolerance_norm_lb'],g['norm_f64']+1e-6)
                else:
                    self.assertGreater(g['dual']['max_error_lb_budget160'],TOL)
                good=max(row[b]['constrained']['max'] for b in ('fp32','fp32_vector'))<=TOL
                self.assertEqual(row['fp32_pass'],good)
                self.assertEqual(row['pass_norm1'],good and row['norm_f32']<=1)
                self.assertEqual(row['pass_norm160'],good and row['norm_f32']<=160)
                self.assertEqual(row['both_pass_norm160'],row['pass_norm160'] and row['q24_pass'])

    def test_stored_diagnostics(self):
        for size in SIZES:
            r=json.loads((ROOT/(size+'-capacity.json')).read_bytes())
            w=verified_model(size).head[24:28]
            self.assertEqual(r['parent'],digest(w))
            blob=ROOT/(size+'-diagnostics.npz')
            self.assertEqual(r['diagnostics_sha256'],sha(blob))
            with np.load(blob,allow_pickle=False) as handle:
                self.assertEqual(len(handle.files),len(LADDER))
                for row in r['rows']:
                    a=handle['diagnostic_'+str(row['pair_constraints'])]
                    self.assertEqual(a.shape,w.shape)
                    self.assertEqual(a.dtype,np.float32)
                    self.assertEqual(digest(a),row['candidate'])
                    self.assertEqual(int(np.count_nonzero(a!=w)),row['changed_coefficients'])
                    self.assertAlmostEqual(np.linalg.norm(a.astype('d')-w),row['norm_f32'])

    def test_dual_negative_limbs(self):
        h=np.array([[.125,-1.1,1],[-.75,.75,1],[np.float32(2**-25),.0625,1]],'f')
        y=np.vstack((np.eye(2)/32,np.zeros((1,2))))
        z=np.array([[2**36,-8],[-5,4],[-2**35,17]],np.int64)
        rec=exact(h,y,z)
        d=1<<rec['binary_shift']
        direct=sum(sum(int(float(h[i,j])*d)*int(z[i,c]) for i in range(3))**2
                   for j in range(3) for c in range(2))
        self.assertEqual(int(rec['adjoint_squared_integer']),direct)
        self.assertEqual(rec['pairing32'],2**36+4)

    def test_certificates_and_hia(self):
        reports=[]
        for name in ('precision','dual'):
            report=json.loads((ROOT/(name+'.json')).read_bytes())
            self.assertEqual(report['script'],sha(HERE/(name+'.py')))
            self.assertLess(report['peak_KiB']*1024,10**9)
            for rec in report['models']:
                self.assertEqual(rec['primary_sha256'],sha(ROOT/(rec['size']+'-capacity.json')))
            reports.append(report)
        precision,dual=reports
        calls=0
        for p,d in zip(precision['models'],dual['models'],strict=True):
            self.assertEqual(p['size'],d['size'])
            calls+=p['parent']['calls']
            for check,cert in zip(p['rows'],d['rows'],strict=True):
                self.assertEqual(check['m'],cert['m'])
                calls+=check['native'].get('calls',0)
                t=50000*cert['pairing32']-32*cert['l1']
                for limit in (1,160):
                    lhs=(t<<cert['binary_shift'])**2
                    rhs=(limit*32*50000)**2*int(cert['adjoint_squared_integer'])
                    self.assertEqual(cert['excludes_'+str(limit)],t>0 and lhs>rhs)
                self.assertTrue(cert['excludes_1'])
                self.assertEqual(check['native_and_f64_norm160'],not cert['excludes_160'])
        self.assertEqual(calls,precision['native_calls'])
        self.assertEqual(calls*4,precision['native_scores'])

    @unittest.skipUnless('KEYS_DIR' in os.environ,'requires regenerated intermediate keys')
    def test_regenerate_integer_witness(self):
        proof=json.loads((ROOT/'dual.json').read_bytes())
        for rec in proof['models']:
            size=rec['size']
            w=verified_model(size).head[24:28]
            with np.load(Path(os.environ['KEYS_DIR'])/(size+'.npz'),allow_pickle=False) as key:
                h=key['h']
            with np.load(ROOT/(size+'-diagnostics.npz'),allow_pickle=False) as handle:
                for cert in rec['rows']:
                    m=cert['m']
                    stop=ANCHORS+m
                    a=handle['diagnostic_'+str(m)]
                    z=witness(h[:stop],self.y[:stop],a.astype('d')-w)
                    self.assertEqual(dict(m=m,**exact(h[:stop],self.y[:stop],z)),cert)

    @unittest.skipUnless('KEYS_DIR' in os.environ,'requires regenerated intermediate keys')
    def test_key_recheck(self):
        for size in SIZES:
            r=json.loads((ROOT/(size+'-capacity.json')).read_bytes())
            f=json.loads((ROOT/(size+'-forward.json')).read_bytes())
            w=verified_model(size).head[24:28]
            with np.load(Path(os.environ['KEYS_DIR'])/(size+'.npz'),allow_pickle=False) as key:
                h=key['h']
            self.assertEqual(digest(h),f['keys'])
            base=h@w.T
            old,_=fixed(h,w)
            with np.load(ROOT/(size+'-diagnostics.npz'),allow_pickle=False) as handle:
                for row in r['rows']:
                    n=row['pair_constraints']
                    a=handle['diagnostic_'+str(n)]
                    change=h@a.T-base
                    self.assertEqual(errors(change,self.y,self.groups,ANCHORS+n),row['fp32'])
                    q,why=fixed(h,a)
                    self.assertEqual(why,row['q24_reject'])
                    if why is None:
                        self.assertEqual(errors((q-old)/Q,self.y,self.groups,ANCHORS+n),row['q24'])


if __name__=='__main__':
    unittest.main()
