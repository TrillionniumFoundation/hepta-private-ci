"""Host checks; the GPU fitting step is only needed to regenerate the export."""
import unittest,io,json,lzma
from fractions import Fraction as F
import run as runner
from verify import np,train,e,check,HERE,cert,prepare,pack,sha,actor,metrics,ALL
import serve

class Exact(unittest.TestCase):
    def test_scalar(self):
        x,c=np.array([[1.]]),np.array([[3.]])
        weights=np.array([[[.5]],[[.75]],[[.25]]])
        # H=1+18+1, B=1. Exact unnormalized gradient is 20*D-1.
        for triple,w in zip(cert.bounds(x,c,weights),weights,strict=True):
            lo,hi,bound=triple
            g=20*(F(w.item())-F(1,2))-1
            gap=g*g/40
            self.assertLessEqual(F(lo),gap)
            self.assertLessEqual(gap,F(hi))
            self.assertLessEqual(g*g/400,F(bound))

    def test_degenerate(self):
        z=np.zeros((3,2))
        with self.assertRaises(ValueError):
            cert.bounds(z,z,np.zeros((2,48,2)))

    def test_error_rounding(self):
        for x in [F(1,10),F(3173,123456),F(1,10**140),F(0)]:
            self.assertLessEqual(F(cert.outward(x,False)),x)
            self.assertGreaterEqual(F(cert.outward(x,True)),x)

    def test_parts(self):
        import base64
        raw=bytes(range(256))*700
        bits=list(runner.parts(raw))
        self.assertTrue(all(len(data)<75000 for name,data in bits))
        self.assertEqual(b''.join(base64.b85decode(json.loads(data)) for name,data in bits),raw)

class Protection(unittest.TestCase):
    def test_unit_response(self):
        import behavior
        net=dict(w1=np.zeros((1,1)),b1=np.zeros(1),w2=np.array([[1.],[0.],[0.],[0.]]),
                 b2=np.array([1.,0.,0.,0.]))
        subset=np.array([[3.]])
        legal=np.ones((1,6),dtype=bool)
        limit,gap,miss=behavior.radius(subset,legal,[1],net,[0])
        self.assertEqual((limit,gap,miss),(F(1,36),1,0))
        net['b2'][0]=0.
        self.assertEqual(behavior.radius(subset,legal,[0],net,[0]),(0,0,1))

    def test_invisible_coordinate(self):
        import behavior
        self.assertEqual(behavior.difference(np.array([[.25]]),np.array([[.125]])),F(1,64))

class Public(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=prepare.arrays()
        cls.full,cls.x,cls.w=train.batch(cls.d)

    def test_exact_rebuild(self):
        raw=prepare.raw_input(self.d)
        recovered=train.decode(raw)
        self.assertEqual(train.identity(recovered),train.PIN)
        for k,v in self.d.items():
            self.assertEqual(recovered[k].tobytes(),v.tobytes())
        with np.load(io.BytesIO(lzma.decompress(raw)),allow_pickle=False) as f:
            altered=dict(f)
        altered['correction'][0,0,0]+=1
        b=io.BytesIO()
        np.savez(b,**altered)
        with self.assertRaises(ValueError):
            train.decode(lzma.compress(b.getvalue()))

    def test_original_attempt(self):
        import base64
        first=json.loads((HERE/'attempt1.json').read_bytes())
        source=(HERE/'train.py').read_bytes()
        source=source.replace(b'.sort(dim=1).values[:,(N-1)//2]',b'.median(dim=1).values')
        self.assertEqual(sha(source),first['files']['e6_torch/train.py'])
        raw=prepare.raw_input(self.d)
        self.assertEqual(sha(raw),first['compressed_sha'])
        full=source.replace(b"EMBEDDED=''",b"EMBEDDED='"+base64.b85encode(raw)+b"'")
        self.assertEqual(sha(full),first['embedded_sha'])

    def test_arms_vs_source(self):
        old=e.collect()
        for j,k in enumerate(train.GROUPS):
            clean=old['x']
            wanted=clean if k=='clean' else old[k]
            np.testing.assert_array_equal(self.full[j,:672],wanted)
            np.testing.assert_array_equal(self.full[j,672:],clean)
            cols=train.COLUMNS[j]
            np.testing.assert_array_equal(self.x[j,:,:len(cols)],self.full[j][:,cols])
            np.testing.assert_array_equal(self.w[j,:,:len(cols)],e.NET['w1'][:,cols])
            self.assertFalse(np.any(self.x[j,:,len(cols):]))

    def test_frozen_columns(self):
        idx=train.COLUMNS[0]
        new=self.w[0].copy()
        new[0,1]+=1.
        loaded,pin=actor(new,idx,'threshold')
        self.assertEqual(np.count_nonzero(loaded.network['w1']!=e.NET['w1']),1)
        np.testing.assert_array_equal(loaded.network['w2'],e.NET['w2'])
        self.assertEqual(sha(e.FILE.read_bytes()),e.PIN)

    def test_gradient_recompute(self):
        from fit import distiller
        old=e.collect()
        rng=np.random.default_rng(762)
        for i,k in enumerate(train.GROUPS[:-1]):
            cols=train.COLUMNS[i]
            z=self.w[i].copy()
            z[:,:len(cols)]+=rng.normal(size=(48,len(cols)))*.001
            cpu,notes,q=metrics(self.d,i,z,self.full[i])
            delta=(z-self.w[i])[:,:len(cols)].flatten()
            ref,grad=distiller(old,k)(delta)
            self.assertAlmostEqual(ref,cpu[1],places=12)
            self.assertAlmostEqual(np.max(abs(grad)),cpu[3],places=11)

    def test_empty_world_control(self):
        self.assertEqual(len(serve.CASES),59)
        self.assertNotIn(('clean','fault','zero'),serve.CASES)
        obj,notes,scores=metrics(self.d,3,self.w[3],self.full[3])
        self.assertEqual(obj[0],0)
        self.assertEqual(notes['entries'],0)

if __name__=='__main__':
    unittest.main()
