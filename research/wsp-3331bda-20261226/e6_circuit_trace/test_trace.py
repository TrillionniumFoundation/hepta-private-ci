"""Independent checks of proofs, integer pruning, logs and the closed-loop law."""
import unittest,tempfile
from fixtures import *
from evaluation import distribution,metrics
from inverse import build,interval_candidates,raw,request,bounds
from dense import manifest,SEEDS
from run_trial import seal
from check_direction import lock
from full_rank import dyadic,D
from dense_solver import design
from directional import supports,range_at
from collections import defaultdict


def read(name):return json.loads((HERE/name).read_bytes())


def independent(policy,world):
    # Posterior-at-stop enumeration instead of propagating unnormalized masses.
    law=CTX.Oracle(world,OWN,policy.artifact['confusion'])
    losses=defaultdict(float);data=np.zeros(5)
    def visit(s,prob):
        q=policy.predict(world,s)['q']
        a=int(np.argmax(np.where(CTX.legal(world,s),q,-np.inf)))
        data[0]+=prob
        if a in (0,4,5):
            cost=s['charges']
            data[1]+=cost*prob
            if a==0:
                losses[cost]+=prob;data[3]+=prob
            else:
                t=law.posterior(s)
                success=t if a==5 else 1-t
                losses[cost-1]+=success*prob
                losses[cost+1]+=(1-success)*prob
                data[2]+=success*prob
            return
        data[4]+=prob*(a==2)
        due=CTX.due_request(world,s,a)
        if due is None:visit(CTX.successor(world,s,a,None),prob);return
        t=s['tick']
        p=law.belief(s)@law.transitions[t]@law.emissions[t]
        f=world['failure_probability']
        visit(CTX.successor(world,s,a,dict(observation_tick=due,failure=True)),prob*f)
        for i in (0,1):
            visit(CTX.successor(world,s,a,dict(observation_tick=due,observation=i)),prob*(1-f)*p[i])
    visit(CTX.initial(world),1.)
    # Convex-hinge definition of the empirical tail, independent of sorted fill.
    tail=min(t+20*sum(max(y-t,0)*p for y,p in losses.items())for t in losses)
    return data,losses,tail


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(dir=HERE)
        cls.exe=build(cls.temp.name)
        cls.data=cohort(0)
        cls.net=cls.data['healthy']['network']

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_seals(self):
        for name,fn in [('seal.json',seal),('dense_seal.json',manifest),('direction_seal.json',lock)]:
            self.assertEqual((HERE/name).read_bytes(),canonical(fn())+b'\n')
        for f,h in read('minimum.json')['files'].items():self.assertEqual(digest(f),h)
        for i,k in enumerate(NAMES):
            self.assertEqual(read('diagnosis.json')[k]['source'],load(k)[1])
        for name,doc in read('direction.json').items():
            for trial in doc.values():
                self.assertEqual(trial['scores']['trim']['plans'],0)
                self.assertFalse(trial['margin']['unknown'])

    def test_grid(self):
        rng=np.random.default_rng(3315)
        h=rng.integers(-U,U,(11,48),dtype=np.int64)
        rad=U//512
        for index in (0,1,2):
            # The bad row still rounds to the same bias as a good row.
            z=h[:,7]*3-2*U
            z[index]+=2*K*rad
            cutoff=K*rad
            slow={(j,m,b)for j in range(48)for m in range(-8,9)if m or not j
                  for b in range(-8,9)if np.count_nonzero(abs(z-h[:,j]*m-b*U)>cutoff)<=1}
            self.assertEqual(set(interval_candidates(h,z,rad)),slow)
            self.assertIn((7,3,-2),slow)

    def test_swap_and_fixed_kernel(self):
        x=self.data['observations'][16].x.reshape(-1,85)
        pairs=alg.CROSS[[0,1,119,731,1805,2726,3570]]
        values=request(self.exe,self.net,x,pairs)/U
        w,b,v,d=arrays(self.net)
        for (i,j),out in zip(pairs,values,strict=True):
            altered=x.copy();altered[:,[i,j]]=altered[:,[j,i]]
            pred=np.tanh(altered@w.T+b)
            self.assertLess(np.max(abs(pred-out[:,:48])),220/U)
            self.assertLess(np.max(abs(pred@v.T+d-out[:,48:])),GUARD/U)

    def test_trace_contract(self):
        for idx in range(7):
            trial=cohort(idx)
            for name in SCOPE:
                cfg,truth=trial['variants'][name]
                obs=trial['observations'][16]
                h=request(self.exe,cfg['network'],obs.x.reshape(-1,85),[truth.bridge])[0]
                blocks=h.reshape(4,-1,52)
                terms=[(j,int(a*K),int(b*K))for j,a,b in truth.terms]
                pred=raw(blocks[0],3,terms[3])
                lo,hi,_=bounds(obs.y[0],16).T
                self.assertLessEqual(np.count_nonzero((pred<K*lo)|(pred>K*hi)),1)
                for k,z in enumerate(blocks[1:]):
                    pred=raw(z,0,terms[0])
                    if k:pred+=raw(z,k,terms[k])
                    err=abs(pred-obs.y[k+1]*(U>>16)*K)
                    self.assertLessEqual(np.count_nonzero(err>((U>>16)*3//2+GUARD)*K),1)

    def test_independent_law(self):
        agents=[actor(self.data['healthy']),actor(self.data['variants']['joint'][0])]
        for world in worlds.sample(81172321,12,'independent-replay'):
            rows,pmfs,_=distribution(world,agents)
            for i,a in enumerate(agents):
                scores,l,tail=independent(a,world)
                self.assertLess(np.max(abs(scores-rows[i])),1.e-11)
                self.assertLess(sum(abs(pmfs[i][k]-l[k])for k in l.keys()|pmfs[i].keys()),1.e-11)
                self.assertAlmostEqual(metrics(pmfs[i],rows[i])['CVaR95'],tail,places=10)

    def test_direction(self):
        plans=probes(SEEDS[0],52)
        cfg=self.data['healthy']
        x=inputs(cfg,plans)
        obs=noisy(x,measure(cfg,plans),SEEDS[1],24)
        src=supports(design(self.net,obs.x),obs)
        w,b,_,_=arrays(self.net)
        self.assertEqual(dyadic([.25])[0],D//4)
        for p in worlds.sample(2177545,8,'direction-check'):
            state0=CTX.initial(p);a=actor(cfg)
            h=np.r_[np.tanh(w@bus_values(p,state0,a)+b),1.]
            lo,hi=range_at(src,h)
            actual=a.predict(p,state0)['q']
            self.assertTrue(np.all(lo<=actual)and np.all(hi>=actual))


if __name__=='__main__':unittest.main()
