"""CPU verification. Only the native-product test requires the HIA compiler."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import find_spec
from residual import (HERE,CAP,FROZEN,sha,frozen,digest,verified_model,make,challenges,check,
                      Q,TOL,SIZES,apply,linear,initial_decoder,terminal_decoder,raw_weights,
                      packed,low_rank,measure)
from native_ops import NativeProduct,Compensated
from tree import Tree,bound
import json
import numpy as np

ROOT=Path(os.environ.get('RESULT_DIR',HERE/'results'))


class Residual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old,yo,_=make()
        cls.new,cls.yn,cls.spans=challenges()
        cls.x,cls.y=np.concatenate((old,cls.new)),np.concatenate((yo,cls.yn))
        cls.runinfo=json.loads((ROOT/'run.json').read_bytes())
        cls.cases={s:json.loads((ROOT/(s+'-residual.json')).read_bytes()) for s in SIZES}

    def test_frozen(self):
        frozen()
        self.assertEqual(sha(HERE/'FREEZE.sha256'),FROZEN)
        self.assertEqual(self.runinfo['frozen'],FROZEN)
        self.assertEqual(sha(HERE/'residual.py'),self.runinfo['source'])
        self.assertEqual(sha(HERE/'native_ops.py'),self.runinfo['host'])
        self.assertEqual(sha(HERE/'compensated.c'),self.runinfo['compensated']['source'])
        self.assertEqual(sha(HERE/'product.hepta'),self.runinfo['product']['source'])
        self.assertEqual(sha(ROOT/'challenge.json'),self.runinfo['challenge'])
        for rec in self.runinfo['models']:
            s=rec['size']
            self.assertEqual(sha(ROOT/(s+'-residual.json')),rec['report'])
            self.assertEqual(sha(ROOT/(s+'-products.npz')),self.cases[s]['products']['weights'])

    def test_data(self):
        self.assertEqual(len(set(z.tobytes() for z in self.x)),2677)
        self.assertEqual(len(self.new),192)
        self.assertEqual(np.count_nonzero(self.yn==0),352)
        np.testing.assert_array_equal(self.yn[:32],self.yn[32:64])
        self.assertTrue(np.all(self.yn[64:96]==0))
        self.assertTrue(np.all(self.yn[128:160]==0))
        self.assertTrue(np.all(np.count_nonzero(self.yn[96:128],axis=1)==1))
        batch=json.loads((ROOT/'challenge.json').read_bytes())
        self.assertEqual(batch['inputs'],digest(self.new))
        self.assertEqual(batch['gains'],digest(self.yn))
        for rec in batch['models']:
            self.assertEqual(rec['prefix'],[96,128,192])
            self.assertLess(rec['regular_max'],1e-4)
            self.assertEqual(rec['regular_n'],28)
            self.assertLess(self.cases[rec['size']]['peak_KiB']*1024,10**9)

    def test_rank(self):
        a=raw_weights()
        self.assertEqual(np.count_nonzero(a),16)
        factors=packed(self.x).astype('d')@a.astype('d')
        np.testing.assert_array_equal(factors[:,:4]*factors[:,4:],self.y)
        self.assertEqual(np.linalg.matrix_rank(self.y[85:93]),4)
        for s,r in self.cases.items():
            m=verified_model(s)
            with np.load(ROOT/(s+'-products.npz'),allow_pickle=False) as archive:
                self.assertEqual(set(archive.files),{'initial','terminal','raw'})
                np.testing.assert_array_equal(archive['raw'],a)
                np.testing.assert_array_equal(archive['initial'],initial_decoder(m))
                for key in archive.files:
                    self.assertEqual(archive[key].nbytes,r['products']['factor_bytes'][key])
                    self.assertEqual(np.linalg.matrix_rank(archive[key]),8)

    def test_route_gates(self):
        admitted=[]
        for s,r in self.cases.items():
            for row in r['linear']:
                for key in ('merged','split','compensated'):
                    a=row[key]
                    self.assertTrue(a['off_equal'])
                    ok=max(a[route]['constrained'] for route in ('batch','single'))<=TOL
                    self.assertEqual(a['joint'],ok)
                    self.assertFalse(a['joint_all'])
                    if ok and row['update_norm']<=160:
                        admitted.append((s,row['m'],key))
            for name in ('raw','formula','initial','off','sparse','terminal'):
                rec=r['products'][name]
                self.assertTrue(rec['off_equal'])
                self.assertEqual(rec['joint_all'],name in ('initial','formula','raw'))
            self.assertTrue(r['products']['hia']['off_equal'])
            self.assertEqual(r['products']['hia']['summary']['zero_peak'],0.)
            self.assertLess(r['products']['hia']['summary']['fresh_peak'],1.141/Q)
            self.assertEqual(r['products']['terminal']['single']['fresh_rows_over'],192)
        self.assertEqual(admitted,[(s,m,'compensated') for s,ns in
                         [('0.5B',[64,128]),('1B',[64,128,896,960])] for m in ns])

    def test_fp32_compensation(self):
        with TemporaryDirectory() as tmp:
            cc=Compensated(tmp)
            x=np.ones((2,3),'f')
            a=np.tile(np.array([2**24,1,-2**24],'f'),(4,1))
            w=np.zeros_like(a)
            p=np.arange(8,dtype='f').reshape(2,4)
            for vector in (False,True):
                np.testing.assert_array_equal(cc.apply(x,a,w,p,vector,True),p+1)
                self.assertEqual(cc.apply(x,a,w,p,vector,False).tobytes(),p.tobytes())
            with self.assertRaises(ValueError):
                cc.apply(x,a[:2],w,p,True)

    def test_certificate(self):
        obj=json.loads((ROOT/'tree.json').read_bytes())
        self.assertEqual(sha(HERE/'tree.c'),obj['build']['source'])
        self.assertEqual(sha(HERE/'tree.py'),obj['source'])
        for rec in obj['models']:
            m=verified_model(rec['size'])
            b=initial_decoder(m)
            cert=bound(m.input,b)
            self.assertEqual(cert,rec['cert'])
            self.assertLess(rec['observed'],cert['observed_error'])
            self.assertLess(cert['observed_error'],TOL)
            self.assertTrue(rec['scores']['off_equal'] and rec['scores']['joint_all'])
            mat=b.astype('d').T@m.input.astype('d')
            selector=np.eye(32)[[4,5,6,7,24,25,26,27]]
            self.assertAlmostEqual(cert['defect'],abs(mat-selector).sum(axis=1).max(),places=11)

    def test_tree_extremes(self):
        # Signed observations and parent scores at the stated domain boundary.
        edge=np.ones((8,3,32),'f')
        edge[::2,:,:4]=-1
        edge[1::2,0,4:8]=0
        edge[2::4,1,4:8]=0
        edge[::3,2,24:28]=0
        parent=np.full((8,4),8,'f')
        parent[::2]*=-1
        with TemporaryDirectory() as tmp:
            op=Tree(tmp)
            for size in SIZES:
                m=verified_model(size)
                decoder=initial_decoder(m)
                z=packed(edge)@raw_weights()
                expect=z[:,:4]*z[:,4:]
                for single in (True,False):
                    result=op.project(edge,m.input,decoder,parent,single,True)
                    self.assertLess(abs(result-parent-expect).max(),TOL)
                    off=op.project(edge,m.input,decoder,parent,single,False)
                    self.assertEqual(off.tobytes(),parent.tobytes())
            with self.assertRaises(ValueError):
                op.project(edge,m.input,decoder,parent*2,False,True)

    @unittest.skipUnless(find_spec('hepta') is not None,'requires HIA compiler')
    def test_native(self):
        with TemporaryDirectory() as tmp:
            op=NativeProduct(tmp)
            old=np.arange(len(self.x)*4,dtype=np.int64).reshape(-1,4)-100
            actual=op.run(self.x,old,True)
            self.assertLess(abs((actual-old)/Q-self.y).max(),1.141/Q)
            np.testing.assert_array_equal(op.run(self.x,old,False),old)
            for column,value in [(0,2),(1,-1),(2,Q+1),(3,-1),(4,8*Q+1)]:
                bad=np.zeros((1,4,5),np.int64)
                bad[:,:,column]=value
                with self.assertRaisesRegex(ValueError,'Q24 rejection'):
                    op.invoke(bad)
            bad=np.zeros((1,4,5),np.int64)
            bad[:,0,0]=1
            with self.assertRaisesRegex(ValueError,'mixed'):
                op.invoke(bad)
            bad[:,:,0]=1
            bad[:,:,1:4]=Q
            bad[:,:,4]=8*Q
            with self.assertRaisesRegex(ValueError,'Q24 rejection'):
                op.invoke(bad)
            bad[:,:,0]=0
            np.testing.assert_array_equal(op.invoke(bad),bad[:,:,4])

    @unittest.skipUnless('OLD_KEYS' in os.environ and 'NEW_KEYS' in os.environ,
                         'requires regenerated old and new keys')
    def test_replay(self):
        with TemporaryDirectory() as tmp:
            cc=Compensated(tmp)
            for size in SIZES:
                with np.load(Path(os.environ['OLD_KEYS'])/(size+'.npz'),allow_pickle=False) as f:
                    old=f['h']
                new=np.load(Path(os.environ['NEW_KEYS'])/(size+'.npy'),allow_pickle=False)
                h=np.concatenate((old,new))
                m=verified_model(size)
                w=m.head[24:28]
                prior=linear(h,w.T,False)
                info=self.cases[size]
                with np.load(ROOT/(size+'-products.npz'),allow_pickle=False) as products:
                    for name in ('raw','initial','terminal'):
                        gain=low_rank(name,self.x,h,m,products[name],False)
                        metrics=measure(self.y,(prior+gain)-prior,self.spans,2352)
                        self.assertEqual(metrics,info['products'][name]['batch'])
                    np.testing.assert_array_equal(products['terminal'],terminal_decoder(h,self.x,raw_weights()))
                with np.load(CAP/'results'/(size+'-diagnostics.npz'),allow_pickle=False) as f:
                    for row in info['linear']:
                        a=f['diagnostic_'+str(row['m'])]
                        actual=cc.apply(h,a,w,prior,False,True)
                        summary=measure(self.y,actual-prior,self.spans,row['m'])
                        self.assertEqual(summary,row['compensated']['batch'])


if __name__=='__main__':
    unittest.main()
