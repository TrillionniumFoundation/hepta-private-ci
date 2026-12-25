"""Independent checks of the four-head kernel and marginal-preserving sampler."""
import unittest
from pathlib import Path
import json
import coupling as c
import tickets
from coupling import np
HOME=Path(__file__).resolve().parent


class CouplingTest(unittest.TestCase):
    def test_finite_law(self):
        rng=np.random.default_rng(531)
        p=[np.eye(4)[None]]+[rng.random((1,4,d)) for d in (4,2,6)]
        y=[np.eye(4)[None]]+[rng.random((1,4,d)) for d in (4,2,6)]
        h,loss=c.evaluate(p,y,[1.]*4)
        def get(q,index):
            return [z[0,j] for z,j in zip(q,index)]
        def gap(x,y):
            return np.array([np.mean((a-b)**2)*(2 if i==0 else 1) for i,(a,b) in enumerate(zip(x,y))])
        def k(x,y):
            return np.exp(-gap(x,y).mean())
        reference=[get(y,[j]*4) for j in range(4)]
        constant=sum(k(x,y) for x in reference for y in reference)/16
        for i,j in [(57,211),(0,0),(192,15)]:
            a,b=get(p,c.ATOMS[i]),get(p,c.ATOMS[j])
            expected=k(a,b)-sum(k(a,z)+k(z,b) for z in reference)/4+constant
            self.assertAlmostEqual(h[0,i,j],expected)
            q=np.exp(-gap(a,reference[c.ATOMS[i,0]]))
            self.assertAlmostEqual(loss[0,i],np.exp(c.m.ETA*(1-.6*q.mean()-.4*q.prod())))
        exact=c.evaluate(y,y,[1.]*4)[0][0]
        self.assertAlmostEqual(c.SHARED@exact@c.SHARED,0.)
        self.assertGreater(c.INDEP@exact@c.INDEP,.001)

    def test_discrete_coupling(self):
        record=json.loads((HOME/"tickets_results.json").read_text())
        z=np.zeros(256,np.int64)
        for i,n in record["tables"]["16"]["counts"].items():
            z[int(i)]=n
        edges=np.cumsum(z)
        hist=np.bincount(np.searchsorted(edges,np.arange(65536),side="right"),minlength=256)
        np.testing.assert_array_equal(hist,z)
        for j in range(4):
            np.testing.assert_array_equal(np.bincount(c.ATOMS[:,j],weights=z),np.full(4,16384))
        self.assertEqual(c.m.sha(z.astype("<u8").tobytes()),record["tables"]["16"]["sha"])
        with self.assertRaises(ValueError):
            tickets.select(z,65536)
        for row in record["tables"].values():
            self.assertLessEqual(row["mmd2"],record["level"])

    def test_sampler_programs(self):
        import hia_sampler
        import swap_tickets
        record=json.loads((HOME/"swap_results.json").read_text())
        group=json.loads((HOME/"hia_sampler_results.json").read_text())
        for k,row in record["tables"].items():
            bits=int(k)
            counts=hia_sampler.table(bits)
            self.assertLessEqual(record["dev"][k][0],record["level"])
            self.assertEqual(sum(t!=0 for t in counts),group[k]["support"])
            if bits<=16:
                self.assertEqual(group[k]["machine"],4+(1<<bits))
            raw=hia_sampler.source(bits)
            self.assertEqual(c.m.sha(raw),group[k]["source_sha256"])
            if bits in (8,16):
                self.assertEqual((HOME/("omni_draw"+k+".hia")).read_bytes(),raw)
        # A loose quadratic constraint and diagonal reward permit pairwise improvements.
        v=.39*c.INDEP+.61*c.SHARED
        h=np.eye(256)
        risk=1.-c.SHARED
        a,_=swap_tickets.improve(v,h,risk,1.,8)
        self.assertLessEqual(a@risk,tickets.allocate(v,8)@risk/256.)
        np.testing.assert_array_equal(c.EQ@a,c.RHS)

    def test_rounding(self):
        rng=np.random.default_rng(1394)
        for trial in range(20):
            v=np.zeros(256)
            for w in rng.dirichlet(np.ones(9)):
                skeleton=tuple(rng.permutation(4) for j in range(4))
                v[np.ravel_multi_index(skeleton,(4,)*4)]+=w/4
            for bits in (8,16,32):
                z=tickets.allocate(v,bits)
                np.testing.assert_array_equal(c.EQ@z,c.RHS*(1<<bits))
                self.assertLessEqual(np.abs(v-z/(1<<bits)).sum()/2,(v>0).sum()/(1<<bits))

    def test_observation_and_risk(self):
        doc=json.loads((HOME/"coupling_results.json").read_text())
        self.assertEqual(doc["groups"],[95,31,133,54])
        p=doc["optimizer"]
        z=np.zeros(256)
        for digits,w in p["support"].items():
            z[int(digits,4)]=w
        np.testing.assert_allclose(c.EQ@z,c.RHS,rtol=0,atol=1.e-10)
        self.assertLessEqual(p["dev_h"],p["level"])
        # These are independent training and scoring choices under a common criterion.
        r=json.loads((HOME/"risk_results.json").read_text())
        for group in r.values():
            for record in group.values():
                fit=record["fit"]
                self.assertAlmostEqual(fit["1.5"]["ce"][2]-fit["0.0"]["ce"][2],record["delta"])
        timings=json.loads((HOME/"latency_results.json").read_text())
        for key,val in timings["seconds"].items():
            self.assertAlmostEqual(np.median(val[1:]),timings["medians_after_first"][key])
        self.assertEqual(timings["digests"]["full_hia"],timings["digests"]["sparse_hia"])
        self.assertEqual(sum(sum(r) for r in timings["counts"]["sparse_hia"]),646*6)


if __name__=="__main__":
    unittest.main()
