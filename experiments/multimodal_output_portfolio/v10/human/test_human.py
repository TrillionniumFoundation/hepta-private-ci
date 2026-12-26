"""Pure numerical and archived-summary tests; raw crowd responses are unnecessary."""
from pathlib import Path
import sys,itertools,unittest,json
import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import human_law as h
import pilot,perception


class Reports(unittest.TestCase):
    def test_fixed_point_and_inverse(self):
        probs=np.array([[.68,.12,.2],[0.,.23,.77],[1/3]*3])
        for eta in (0.,.1,1.5,4.,8.):
            q=h.simplex_report(probs,eta)
            np.testing.assert_allclose(q.sum(1),1.,atol=1.e-12)
            self.assertEqual(q[1,0],0.)
            inv=q*np.exp(eta*q)
            np.testing.assert_allclose(inv/inv.sum(1,keepdims=True),probs,rtol=0,atol=5.e-12)
            v=h.criterion(probs,h.brier(q),eta)
            self.assertTrue(np.all(v<=h.criterion(probs,h.brier(probs),eta)+1.e-13))

    def test_standalone_convex_solve(self):
        rng=np.random.default_rng(872)
        for eta in (0.,1.5,4.):
            for w in (.15,.5,1.):
                p=rng.dirichlet(np.ones(6))
                q,l,_=h.joint_report(p[None,None],np.array([1]),eta,w)
                def direct(z):
                    losses=(1-w)*(np.arange(6)!=1)+w*(np.square(z-np.eye(6)).sum(1)/2)
                    return p@losses if not eta else np.log(p@np.exp(eta*losses))/eta
                fit=minimize(direct,np.ones(6)/6,method="SLSQP",bounds=[(0.,1.)]*6,
                        constraints=[dict(type="eq",fun=lambda u:sum(u)-1.)],options=dict(ftol=1.e-13))
                self.assertTrue(fit.success)
                self.assertLess(abs(direct(q[0,0])-fit.fun),1.e-10)

    def test_exclusion_and_independence(self):
        values=np.array([[[2,1,0,0,1,0],[1,0,0,0,1,0],[0,2,1,0,0,0]]])
        law=pilot.pair_law(values)[0]
        for a,b in itertools.product(range(3),repeat=2):
            count=np.zeros((6,6))
            for i,j in enumerate(np.repeat(np.arange(6),values[0,a])):
                for k,l in enumerate(np.repeat(np.arange(6),values[0,b])):
                    if a!=b or i!=k:
                        count[j,l]+=1
            np.testing.assert_allclose(law[a,:,b],count/count.sum())
        with self.assertRaises(ValueError):
            pilot.pair_law(np.zeros((1,3,6),int))

    def test_temperature_and_projection(self):
        rng=np.random.default_rng(18452)
        p=rng.dirichlet(np.ones(6),size=(6,6))
        j=rng.random((6,6,6))
        j/=j.sum()
        for eta in (0.,1.5):
            rec=pilot.temperature(p,j,eta,grid_size=65)
            beta=np.linspace(0.,4.,1001)
            reports=softmax(np.log(p)[None]*beta[:,None,None,None],axis=-1)
            e=h.brier(reports)
            z=np.expm1(eta*e)/eta if eta else e
            actual=h.ce((z*j).sum((1,2,3)),eta).min()
            self.assertLessEqual(rec["ce"],actual+rec["bound"]+1.e-13)
        a=np.array([[.1,.2,.7]])
        q=h.simplex_report(a,1.5)
        beta=np.diff(np.log(q))/np.diff(np.log(a))
        self.assertGreater(abs(np.diff(beta)).item(),.01)


class Policy(unittest.TestCase):
    def test_allocation_bruteforce_and_binary_invariance(self):
        rng=np.random.default_rng(21945)
        for _ in range(16):
            x=rng.random((5,3))
            cap=rng.integers(0,6)
            choice=h.allocate(x,cap)
            z=h.allocate(np.expm1(2)*x/2,cap)
            np.testing.assert_array_equal(z,choice)
            ref=min(sum(x[i,j] for i,j in enumerate(c)) for c in itertools.product(range(3),repeat=5)
                    if c.count(2)<=cap)
            self.assertAlmostEqual(x[np.arange(5),choice].sum(),ref)

    def test_exhaustive_two_round_tree(self):
        rng=np.random.default_rng(4332)
        joint=pilot.pair_law(rng.integers(1,6,(6,3,6)))
        for eta in (0.,1.5):
            src,dst,loss=pilot.policy(joint,eta)
            for label in range(6):
                active=joint[label]
                step=loss[label]
                z=np.expm1(eta*step)/eta if eta else step
                costs=(active*z).sum(-1)
                menu=np.asarray(list(itertools.product(range(3),repeat=6)))
                best=min(costs[f,np.arange(6),menu].sum(1).min() for f in range(3))
                f=src[label]
                selected=costs[f,np.arange(6),dst[label,f]].sum()
                self.assertAlmostEqual(best,selected)
                one=pilot.payoff((src,dst,loss),(np.array([0]),np.array([label]),active[None]),eta)[0]
                self.assertAlmostEqual(one[0],selected)

    def test_visible_features_and_unknown_script(self):
        rng=np.random.default_rng(2661)
        x=rng.random((26,20,40))
        v=rng.random((26,5,10,10))
        for mode in ("compact","raw"):
            a=perception.design(x,v,1,mode)
            y=x.copy()
            y[:,4:]=0.
            z=v.copy()
            z[:,1:]=1.
            np.testing.assert_array_equal(perception.design(y,z,1,mode),a)
        def data():
            return dict(a=np.arange(26),y=rng.integers(6,size=26),sp=x,v=v,
                        p=rng.dirichlet(np.ones(6),size=(26,3)))
        fn,_=perception.fit_law(data(),data(),1,False,"report")
        obs=data()
        baseline=fn(obs)
        obs["y"]=(obs["y"]+2)%6
        obs["p"]=rng.dirichlet(np.ones(6),size=(26,3))
        np.testing.assert_array_equal(fn(obs),baseline)


class Evidence(unittest.TestCase):
    def test_archived_sources(self):
        record=lambda name:json.loads((HERE/(name+"_results.json")).read_text())
        p=record("perception")
        detail=p["audit"]
        self.assertEqual(detail["total"]-detail["dropped"],detail["kept"])
        self.assertEqual(detail["kept"],212000)
        self.assertEqual(detail["replicate_cells"],7442*3*6)
        self.assertEqual(sum(detail["halves"]),detail["reviewers"])
        for x in ("all","disjoint"):
            for i,group in enumerate(("original","extra")):
                n=p[x]["coverage"][2+i]["kept"]
                self.assertEqual(p[x]["forecast"][group]["same_mode"],n)
                route=p[x]["route"][group]
                for name,hist in route["hist"].items():
                    self.assertEqual(sum(hist),n)
                    if name!="av":
                        self.assertLessEqual(hist[2],route["cap"])
        pilot_report=record("pilot")
        check=record("stability")
        for cohort in ("novel","all"):
            for x in ("report","dynamic"):
                j=pilot_report[cohort][x]["1.5"]
                for k,val in j["pairs"].items():
                    a,b=k.split("-")
                    self.assertAlmostEqual(val[0],j["score"][a]-j["score"][b])
            for name,tag in (("neutral","neutral"),("only_report","report_only"),
                             ("hidden","hidden"),("temperature","temp_tree"),("affine",None)):
                d=check[cohort][name]
                self.assertEqual(d["wins"],sum(t<0 for t in d["deltas"]))
                expected=pilot_report[cohort]["dynamic"]["1.5"]["pairs"]["ndu-"+tag][0] if tag else check["primary"][cohort][0]
                self.assertAlmostEqual(d["deltas"][0],expected,places=7)


if __name__=="__main__":
    unittest.main()
