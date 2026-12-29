import unittest
from spectral import *
from infer import verified_model
from program import episodes


class TestSpectral(unittest.TestCase):
    def test_orientations(self):
        m=verified_model("compact")
        eye=np.eye(m.d,dtype=F)
        for dub in (False,True):
            z=Spectral("compact",dub)
            for i in range(z.layers):
                for j in range(4):
                    obs=eye@z.matrix(i,j).T
                    np.testing.assert_allclose(obs,m.matrix(i,j).T,rtol=0,atol=9e-8)

    def test_reject_dense_publication(self):
        m=Spectral("compact")
        with self.assertRaises(ValueError):
            m.run(episodes(21,1,1),trace=[])
        with self.assertRaises(ValueError):
            m.materialize()
        with self.assertRaises(ValueError):
            m.save(None)

    def test_all_fields(self):
        for s in SIZES:
            m=verified_model(s,'ci')
            z=Spectral(s,variant='ci')
            self.assertTrue(np.array_equal(z.head,m.head))
            self.assertTrue(np.array_equal(z.input,m.input))
            self.assertFalse(hasattr(z,'C'))
            v=np.random.default_rng(123).uniform(-1,1,size=(3,z.d)).astype(F)
            for l in [0,z.layers-1]:
                for i in range(4):
                    np.testing.assert_allclose(v@z.matrix(l,i).T,v@m.matrix(l,i).T,rtol=0,atol=4e-6)

    def test_state(self):
        x=episodes(123,4,16)
        m=verified_model("compact")
        z=Spectral("compact")
        a,b=m.run(x)
        c,d=z.run(x)
        self.assertLess(float(np.abs(m.predict(a)-z.predict(c)).max()),1e-5)
        self.assertLessEqual(int(abs(b-d).max()),20)
        self.assertTrue(np.any(b!=d))


if __name__=='__main__': unittest.main()
