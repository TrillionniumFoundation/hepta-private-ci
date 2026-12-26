from fractions import Fraction as Q
import unittest
import numpy as np

import reuse as r


class Reuse(unittest.TestCase):
    def test_choices(self):
        base,models = r.locks()
        self.assertEqual((len(base),len(models)),(6,18))
        for record in list(base.values())+[p for row in models.values() for p in row["paths"].values()]:
            self.assertEqual(max(record["dev"],key=lambda pair:Q(pair[1])),
                             [record["chosen"],record["score"]])
        for name,record in models.items():
            self.assertEqual(set(record["paths"]),set(r.METHODS))
            self.assertEqual(len(record["paths"]["frozen"]["dev"]),16)
            self.assertEqual(len(record["paths"]["fresh"]["dev"]),32)
            self.assertLessEqual(record["shared"],record["history"])
            if name.endswith("/128"):
                k,t,_ = name.split("/")
                target = r.key(k,1-r.TARGETS.index(t))
                self.assertEqual(record["paths"]["fresh"],{field:base[target][field]
                                 for field in ("dev","chosen","score","weights")})

    def test_alignment(self):
        u,v = r.l.start(257,3,870)
        one = r.Source(None,None,("reply","common","old"),{"common":3,"old":9})
        two = r.Source(None,None,("reply","new","common"),{"common":9,"new":3})
        a,b = r.transfer(one,two,(u,v))
        for shift in (65,129):
            np.testing.assert_array_equal(a[shift+9],u[shift+3])
            self.assertFalse(a[shift+3].any())
        np.testing.assert_array_equal(a[:65],u[:65])
        np.testing.assert_array_equal(a[193:],u[193:])
        np.testing.assert_array_equal(b[:,2],v[:,1])
        self.assertFalse(b[:,1].any())

    def test_fitting(self):
        gen = np.random.default_rng(160)
        x = gen.integers(0,2,(40,r.D)).astype(float)
        y = np.eye(3)[gen.integers(0,3,len(x))]
        tab = r.Source(x,y,("a","b","c"),{})
        u,v = r.l.start(257,3,870)
        u[:,0] = 0
        a = u.copy()
        for key in r.RIDGE:
            w = r.direct(tab,key,4,u)
            if key=="raw":
                z,b = x,w[0]
            else:
                layer,b,norm = w
                z = np.maximum(x@layer,0.)
                if key=="skip":
                    self.assertEqual(norm[0],1)
                    z = np.column_stack((x,z/norm))
            self.assertLess(np.linalg.norm(z.T@(z@b-y)+4*b),1e-8)
            np.testing.assert_array_equal(r.classify(x,w,key),r.l.quantized(z@b).argmax(1))
        for name in ("frozen","warm"):
            runs = list(r.path(tab,name,None,.02,u,4))
            np.testing.assert_array_equal(u,a)
            gu = r.q.DECAY*a if name=="warm" else np.zeros_like(a)
            np.testing.assert_allclose(runs[0][1][0],a-.02*gu/(np.abs(gu)+1e-8),atol=1e-12)
            self.assertEqual(np.array_equal(runs[-1][1][0],a),name=="frozen")
            nov = np.zeros_like(v)
            _,g = r.q.gradient(x,y,u,nov)
            np.testing.assert_allclose(runs[0][1][1],-.02*g/(np.abs(g)+1e-8),atol=1e-12)


if __name__=="__main__":
    unittest.main()
