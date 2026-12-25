"""Independent checks for the different meanings of a portfolio weight."""
import hashlib
import unittest
from pathlib import Path
from belief import np,law,tables,json,TREES,OPEN,BITS,ETA
import exposure_bundle,pool_bundle,sharing_bundle,continuum_bundle
from continuum import coefficients,at,apply,policies,enclose
from sharing import START,NEXT,FLIP
from game import arrays
from exposure import value
from itertools import combinations_with_replacement,product
from math import comb

ROOT=Path(__file__).resolve().parent


def load(key):
    return json.loads((ROOT/(key+".json")).read_text())


def fixed_value(p,L,n,mask,count):
    # Different construction from the global solver. Given the selected mask and first counts,
    # directly enumerate second-action distributions by first head and marginalize each signal.
    allowed=[OPEN[TREES[OPEN,0]==i] for i in range(4)]
    assert sum(count)==n and not any(mask&(1<<i) and not v for i,v in enumerate(count))
    groups=[list(combinations_with_replacement(q,m)) for q,m in zip(allowed,count)]
    t=np.array([sum(x,()) for x in product(*groups)])
    raw=np.exp(ETA*L[t].mean(1))*p
    signal=BITS@[mask&(1<<i) for i in range(4)]
    v=sum(raw[:,signal==s].sum(1).min() for s in np.unique(signal))
    return np.log(v)/ETA


class Allocations(unittest.TestCase):
    def test_cloud(self):
        for key,provider,build in (("exposure","colab",exposure_bundle),("pool","kaggle",pool_bundle),
                    ("sharing","colab",sharing_bundle),("continuum","kaggle",continuum_bundle)):
            report=load(key+"_cloud")
            log=report["log"]
            raw=report["result"].encode()
            self.assertEqual(log[0]["provider"],provider)
            self.assertEqual(log[0]["source_sha256"],hashlib.sha256(build.source().encode()).hexdigest())
            self.assertEqual(log[-3]["state"],"COLLECTED")
            self.assertTrue(log[-2]["compute_succeeded"])
            if provider=="colab":
                self.assertEqual(log[-2]["release"],"confirmed")
            self.assertEqual(log[-1]["result_bytes"],len(raw))
            self.assertEqual(log[-1]["result_sha256"],hashlib.sha256(raw).hexdigest())
            a,b=json.loads(raw),load(key+"_results")
            self.assertEqual(len(a),6)
            for x,y in zip(a,b,strict=True):
                if key=="exposure":
                    self.assertLess(max(x["gaps"]),1.e-7)
                    for k in ("exact","mean_variance"):
                        self.assertAlmostEqual(x[k]["ce"],y[k]["ce"],places=8)
                elif key=="pool":
                    for n in y:
                        np.testing.assert_allclose([r[0] for r in x[n]],[r[0] for r in y[n]],atol=1.e-10)
                elif key=="sharing":
                    for s,t in zip(x,y,strict=True):
                        for k in ("shared","private","transfer"):
                            self.assertAlmostEqual(s[k],t[k],places=10)
                else:
                    self.assertLess(x[1]-x[0],5.e-6)
                    self.assertLessEqual(max(x[0],y["bracket"][0]),min(x[1],y["bracket"][1])+1.e-8)

    def test_exposure(self):
        p,w=law()
        _,L=tables(w)
        for prior,t,q in zip(p,L,load("exposure_results"),strict=True):
            a=np.zeros(36)
            for i,u in q["exact"]["support"]:
                a[i]=u
            a/=a.sum()
            v,g=value(prior,t,a)
            self.assertLess(a@g-g.min(),1.e-8)
            self.assertLess(v,q["pure"])
            self.assertLess(q["pure"],q["exact"]["lottery"])
            self.assertLessEqual(v,q["mean_variance"]["ce"]+1.e-9)
            for k in (1,2,4):
                r=q["blocks"][str(k)]
                self.assertEqual(r["combinations"],comb(35+k,k))
                self.assertAlmostEqual(r["shared"],value(prior,t,np.bincount(r["shared_ids"],minlength=36)/k)[0])

    def test_ties(self):
        p,w=law()
        _,L=tables(w)
        remote=json.loads(load("pool_cloud")["result"])
        for source in [load("pool_results"),remote]:
            for a,mat,cond in zip(p,L,source,strict=True):
                for n,rows in cond.items():
                    for j,(v,mask,c,_) in enumerate(rows):
                        self.assertLessEqual(mask.bit_count(),j)
                        self.assertAlmostEqual(v,fixed_value(a,mat,int(n),mask,c),places=10)
                    self.assertAlmostEqual(rows[3][0],rows[4][0])

    def test_broadcast(self):
        pool=load("pool_results")
        for j,(s,r) in enumerate(zip(load("sharing_results"),load("exposure_results"),strict=True)):
            self.assertAlmostEqual(s[0]["shared"],pool[j]["4"][4][0])
            self.assertAlmostEqual(s[0]["private"],r["blocks"]["4"]["shared"])
            self.assertAlmostEqual(s[-1]["private"],s[-1]["shared"])
            self.assertGreater(s[-2]["transfer"],s[-2]["private"])
            self.assertEqual(len(s),len(FLIP))

    def test_game(self):
        p,w=law()
        _,L=tables(w)
        for j,(a,t) in enumerate(zip(p,L,strict=True)):
            raw=arrays(a,t)
            for metric,g in load("game_results")[j].items():
                prior=np.array(g["weights"])
                self.assertAlmostEqual(prior.sum(),1.)
                base=np.exp(ETA*np.array([r[metric] for r in load("sharing_results")[j]]))
                dual=policies(np.tensordot(prior/base,raw,axes=1))
                self.assertAlmostEqual(g["bound"][0],np.log(dual)/ETA)
                achieved=apply(raw,g["support"])/base
                self.assertAlmostEqual(g["bound"][1],np.log(achieved.max())/ETA)
                self.assertLess(g["bound"][1]-g["bound"][0],1.e-8)

    def test_continuum(self):
        p,w=law()
        _,L=tables(w)
        for i,(a,t,row) in enumerate(zip(p,L,load("continuum_results"),strict=True)):
            tensor=coefficients(a,t)
            raw=np.stack([at(tensor,e) for e in row["rates"]])
            np.testing.assert_allclose(raw[:len(FLIP)],arrays(a,t),atol=1.e-11,rtol=0)
            plan=row["active"]
            weighted=np.array(plan["weights"])/policies(raw)
            lb=np.log(policies(np.tensordot(weighted,raw,axes=1)))/ETA
            _,ub,_=enclose(tensor,plan["support"])
            self.assertLess(ub-lb,5.e-6)
            np.testing.assert_allclose(row["bracket"],[lb,ub],atol=1.e-11)
            self.assertAlmostEqual(sum(z[-1] for z in plan["support"]),1.)
            self.assertGreaterEqual(min(z[-1] for z in plan["support"]),0.)


if __name__=="__main__":
    unittest.main()
