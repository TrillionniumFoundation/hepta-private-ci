import unittest
from unittest.mock import patch
from policy import (np, F, HERE, context, codec, worlds, json, orbit, sigmoid, project,
                    group_world, bias_patch, DYNAMIC, BASE, CTX, OWN, logit, likelihoods,
                    sha256, PIN, MODEL, Counter, itertools, math)
from assessment import cvar, hash_file, TRAIN, TEST
from certificate import cap, interval, channel, choose
from sparse_action import bernoulli, descendants, online, actuate, scalar, MARGIN
from transfer import SEED
from sparse_testset import SEED as SPARSE
from dual_limit import bound
from scipy.optimize import minimize_scalar


class E6(unittest.TestCase):
    def test_finite_projection(self):
        z=np.array([-4.,-.2,.01,.65,3.])
        p=sigmoid(z)
        w=np.array([.15,0.,.2,.25,.4])
        center,r,alpha=project(z,p,w)
        self.assertGreater(alpha,0.)
        self.assertLess(alpha,1.)
        self.assertLessEqual(np.max(abs(logit(r)-z)),5/8)
        for target in np.linspace(0.,1.,11):
            change=w@((r-target)**2-(p-target)**2)
            self.assertAlmostEqual(change,-(2*alpha-alpha**2)*(w@(p-center)**2),places=14)
        self.assertTrue(np.array_equal(project(z,p,w*0)[1],p))

    def test_public_history(self):
        p=worlds.sample(974201,1,"test")[0]
        for stress in [True,False]:
            _,records,keys,ids,w,_,_,cnt=group_world(p,stress,True)
            self.assertEqual(cnt["online_compatible_paths"],len(records))
            values=likelihoods(OWN,p,keys)
            self.assertAlmostEqual(w@values[ids,0],27,places=12)
            for i,record in enumerate(records):
                self.assertAlmostEqual(record[3]["bank"][7],values[ids[i],1],places=12)

    def test_rollback_exception(self):
        p=worlds.sample(974201,1,"test")[0]
        state=CTX.initial(p)
        pred=BASE.predict(p,state)
        target=sigmoid(pred["logit"]+.06)
        with patch.object(DYNAMIC,"predict",side_effect=RuntimeError("injected")):
            with self.assertRaises(RuntimeError):
                bias_patch(p,state,pred,target)
        self.assertTrue(np.array_equal(DYNAMIC.network["b2"].view("u8"),BASE.network["b2"].view("u8")))
        self.assertIsNone(actuate(p,state,([(3,48,1.)],1.),1))
        self.assertEqual(sha256(codec.canonical(MODEL["network"])).hexdigest(),PIN)

    def test_cvar_atom(self):
        self.assertAlmostEqual(cvar(np.asarray([-2.,1.,3.]),np.asarray([.80,.18,.02])),1.8)
        # A boundary threshold inside (-1,1) is active for this pair.
        loss=[F(-3,4),F(9,8)]
        prob=[F(2,3),F(1,3)]
        v=cap(loss,prob)
        self.assertEqual(v,F(5,14))
        for i in range(-64,32):
            t=F(i,32)
            left=v*max(1-t,0)+(1-v)*max(-1-t,0)
            right=sum(p*max(l-t,0) for l,p in zip(loss,prob))
            self.assertLessEqual(left,right)

    def test_interval_tight(self):
        # A real E6 counterexample to requiring unanimity before stopping.
        p=worlds.sample(SEED,194,"act_transfer")[193]
        state=CTX.initial(p)
        leaves=descendants(p,state,(),None,[])
        lo,hi=interval(p,state,leaves,Counter())
        self.assertTrue(F(0)<lo<hi<F(1))
        self.assertEqual(len({v[1] for v in leaves}),2)
        def feasible(q):
            for sign in itertools.product((0,1),repeat=6):
                ref=[]
                for path,y,cost in leaves:
                    w=F(1)
                    f=F(p["failure_probability"])
                    for i,(_,e) in enumerate(path):
                        if e==-1:
                            w*=f
                        elif e>=0:
                            w*=(1-f)*channel(p["reliability"][i])[sign[i]][e]
                    ref.append((w,cost+(-1 if y==sign[-1] else 1)))
                self.assertEqual(sum(w for w,_ in ref),1)
                wrong=q if sign[-1]==0 else 1-q
                for t in {F(-2),F(-1),F(1)}|{l for _,l in ref}:
                    old=sum(w*max(l-t,0) for w,l in ref)
                    new=wrong*max(1-t,0)+(1-wrong)*max(-1-t,0)
                    if new>old:
                        return False
            return True
        self.assertTrue(feasible(lo) and feasible(hi))
        self.assertFalse(feasible(lo-F(1,10**9)))
        self.assertFalse(feasible(hi+F(1,10**9)))
        self.assertIsNone(choose(hi,lo,.5))
        self.assertEqual(online(p,state,2,lambda:0),5)
        self.assertEqual(online(p,state,2,lambda:1),4)

    def test_dyadic_randomization(self):
        for i in range(33):
            outcomes=[bernoulli(F(i,32),iter(bits).__next__)
                      for bits in itertools.product((0,1),repeat=5)]
            self.assertEqual(sum(outcomes),i)
        with self.assertRaises(ValueError):
            bernoulli(F(1,2),lambda:True)
        with self.assertRaises(ValueError):
            bernoulli(.5,lambda:0)

    def test_scalar_convex(self):
        s=[0.,1.,1.64]
        for z in [-.24,-.07,.12,.36,.44]:
            qs=(.35,.18,-1.)
            x=scalar(z,qs,(1,1,0,2),s,"direct")
            y=scalar(z,qs,(1,1,0,2),s,"gradient")
            self.assertAlmostEqual(x[0],y[0],places=11)
            def f(t):
                a=max(2*math.atanh(t+MARGIN)-z,0.)
                return sum(max(q-t,0.)**2 for q in qs)+a*a/s[2]
            limit=min(max(qs),math.tanh((z+.625*math.sqrt(s[2]))/2)-MARGIN)
            ref=minimize_scalar(f,bounds=(0.,limit),method="bounded")
            self.assertLessEqual(x[0],ref.fun+1.e-10)

    def test_dual_residual(self):
        a=np.array([[1.,0.],[0.,1.],[-1.,0.],[0.,-1.]])
        limits=np.array([.1,.2,.3,.4])
        costs=bound(a,limits,np.array([[.25,-.5],[-.5,.5]]),np.array([1.,1.]))
        self.assertAlmostEqual(float(costs[0]),.775)
        self.assertAlmostEqual(float(costs[1]),.75)

    def test_results(self):
        for filename in ("results.json","dual_limit.json","transfer.json","sparse.json","necessity.json"):
            data=json.loads((HERE/filename).read_text())
            for name,value in data.get("source_pins",data.get("pins",{})).items():
                self.assertEqual(hash_file(HERE/name),value)
        data=json.loads((HERE/"sparse.json").read_text())
        for panel in data["panels"].values():
            for law in ("learned","independent"):
                m=panel[law]
                self.assertEqual(m["direct_4"]["unmatched_leaves"],0)
                self.assertGreater(m["direct_2"]["delta"]["J"],0.)
                self.assertEqual(m["direct_4"]["metrics"]["submit"],1.)
                for k in (1,2,4):
                    self.assertEqual(m[f"direct_{k}"]["metrics"],m[f"gradient_{k}"]["metrics"])

    def test_fresh(self):
        for stress in [False,True]:
            ids=set()
            for seed,n in [(TRAIN,64),(TEST,256),(SEED,2048),(SPARSE,2048)]:
                for p in worlds.sample(seed,n,"test"):
                    variants=orbit(p,stress)
                    for v in (variants if seed in (TRAIN,TEST) else [next(variants)]):
                        tag=context.canonical({k:v[k] for k in worlds.DOMAIN})
                        self.assertNotIn(tag,ids)
                        ids.add(tag)


if __name__=="__main__":
    unittest.main(verbosity=2)
