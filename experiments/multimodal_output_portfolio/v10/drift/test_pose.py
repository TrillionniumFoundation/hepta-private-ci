"""Visible-source and feasibility checks for the expanded family."""
import unittest
from test_drift import fake,HERE
import pose as p
import pose_tail as t
import capped
from bounds import np,json,c,scales
from tail import T,M


def augmented(n,seed):
    a,x,y,_=fake(n,seed)
    rng=np.random.default_rng(seed)
    f=rng.integers(256,size=(n,5,100))/255.
    s=rng.integers(256,size=(n,20,40))/255.
    x[:,2:102]=f[:,-1]
    x[:,102:142]=s[:,-4:].mean(1)
    x[:,142:182]=s.mean(1)
    x[:,182:282]=f.mean(1)
    x[:,282:322]=s[:,-4:].mean(1)-s[:,:4].mean(1)
    x[:,322:422]=f[:,-1]-f[:,0]
    return a,x,y,(f,s)


class VisibleTests(unittest.TestCase):
    def test_old_support_and_interval(self):
        tr=augmented(24,300)
        bag=augmented(1,757)
        _,x,y,(f,s)=bag
        mu=p.local_mean(tr,x,p.PARAM)
        atom=p.atoms([q[0] for q in mu],p.residual_bank(tr,p.PARAM),f[0])
        old=capped.build(tr,bag,p.PARAM)
        right=[z[0] for z in y]
        gram,mom=p.coefficients(atom,right,p.scale(tr))
        idx=np.arange(4*p.WIDTH).reshape(4,p.WIDTH)[:,:p.N].ravel()
        np.testing.assert_allclose(gram[np.ix_(idx,idx)],old[1][0],atol=1.e-12)
        np.testing.assert_allclose(mom[idx],old[2][0],atol=1.e-12)
        lo,hi=t.bounds(atom,right,scales(tr[2]))
        self.assertTrue(np.all((lo/M<=gram)&(gram<=hi/M)))
        lower,upper=t.paired(lo,hi,t.initial())
        self.assertLessEqual(float(lower),float(t.initial()@gram@t.initial())/(T*T))
        self.assertLessEqual(lower,upper)
        self.assertTrue(np.all((atom[1].reshape(4,p.WIDTH,-1)[:,p.N:]==
                                atom[1].reshape(4,p.WIDTH,-1)[:,:1])))

    def test_draw_without_target(self):
        tr=augmented(24,81)
        other=augmented(3,134)
        cap=json.loads((HERE/'cap_lock.json').read_text())
        lock=json.loads((HERE/'pose_lock.json').read_text())['plans']
        raw=p.build(tr,other)
        for v in other[2][1:]:v.fill(0.)
        perturbed=p.build(tr,other)
        np.testing.assert_array_equal(raw[1],perturbed[1])
        self.assertFalse(np.array_equal(raw[2],perturbed[2]))
        for rule in lock.values():
            table=p.columns(cap,rule['expand'])
            gated=rule['use_gate']
            q=p.evaluate(raw,table,gated,rule)[2]
            changed=p.evaluate(perturbed,table,gated,rule)[2]
            np.testing.assert_array_equal(q,changed)
            for item in q:
                t.project(item,"capped")
            self.assertLessEqual(rule["moment"],cap["cap"])
            self.assertLess(rule["gap"],1.e-6)

    def test_oracles(self):
        rng=np.random.default_rng(51)
        a=np.repeat(np.eye(4),p.WIDTH,axis=1)
        matrix=np.zeros((4*p.K,t.SIZE))
        for i in range(4):
            for j in range(p.K):
                matrix[i*p.K+j,i*p.WIDTH+1+j:i*p.WIDTH+p.N:p.K]=1.
        for _ in range(10):
            costs=rng.integers(-(1<<43),1<<43,size=t.SIZE)
            for k in ("capped","uniform","free"):
                proposal=t.oracle(costs,k)
                args=dict(A_eq=np.ones((1,t.SIZE)),b_eq=[1.])
                if k!="free":args.update(A_eq=a,b_eq=np.ones(4)/4)
                if k=="capped":
                    args.update(A_ub=matrix,b_ub=np.full(4*p.K,1/32))
                score=costs.astype(float)/(1<<43)
                lp=c.linprog(score,bounds=(0,None),**args)
                self.assertTrue(lp.success)
                self.assertAlmostEqual(proposal@score/T,lp.fun,places=9)

    def test_certificates(self):
        earlier=json.loads((HERE/'tail_results.json').read_text())
        result=json.loads((HERE/'pose_tail_results.json').read_text())
        for g in result:
            for typ in ("requests","actors"):
                counts=[]
                for k,row in result[g].items():
                    part=row[typ]
                    self.assertEqual(part["undecided"],0)
                    self.assertEqual(part["impossible"]+part["feasible"],part["n"])
                    self.assertLessEqual(part["impossible"],earlier[g][k][typ]["impossible"])
                    counts.append(part["impossible"])
                self.assertEqual(counts,sorted(counts,reverse=True))


if __name__=="__main__":
    unittest.main()
