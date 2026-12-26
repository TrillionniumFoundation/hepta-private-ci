"""Independent directional gradients, branch costs, causal masking and permutations."""
from control import *
from deployment import execute
from run import permuted
from test_network import example
import unittest,itertools,json


def finite():
    a,x,y=g.packet(example(12))
    prep=prepare(x,y)
    z=inputs(prep,x)
    p=start(1667,11)
    rng=np.random.default_rng(2180)
    alpha=balanced(a)
    for name in ("first","second","bias","prior","head"):
        p[name]+=rng.normal(size=p[name].shape)*.12
    errors={}
    for mode in MODES:
        for clock in CLOCKS:
            for eta in COEFF:
                obj,grads=train_step(p,prep,mode,clock,z,y,alpha,eta)
                checks={}
                for name in p:
                    u=rng.normal(size=p[name].shape)
                    u/=np.linalg.norm(u)
                    exact=float(np.sum(u*grads[name]))
                    def objective(sign):
                        params=dict(p)
                        params[name]=params[name]+sign*1.e-5*u
                        hs=g.roll(params,mode,z)
                        first,second=actors(params,z,hs,clock)[3:5]
                        loss=emit_all(params,prep,z,hs,y,False)[-1]
                        val=0.
                        for i,(a1,a2) in enumerate(BRANCHES):
                            weights=first[:,a1]
                            if a1:
                                weights=weights*second[:,a1-1,a2]
                            point=np.exp(eta*loss[:,i]) if eta else loss[:,i]
                            val+=np.sum(alpha*weights*point)
                        return np.log(val)/eta if eta else val
                    numeric=float((objective(1)-objective(-1))/2.e-5)
                    checks[name]=abs(exact-numeric)
                errors[f"{mode}-{clock}-{eta}"]=checks
    return errors


class DynamicTests(unittest.TestCase):
    def test_gradient(self):
        errors=finite()
        self.assertLess(max(max(row.values()) for row in errors.values()),1.e-8)

    def test_all_branches(self):
        self.assertEqual(len(A),17)
        self.assertEqual(MAC.max(),92912)
        self.assertEqual(MAC.min(),56984)
        data=example(12)
        a,x,y=g.packet(data)
        prep=prepare(x,y)
        z=inputs(prep,x)
        p=start(13)
        p["first"][:]=0
        p["second"][:]=0
        for j,(a1,a2) in enumerate(BRANCHES):
            p["prior"][:]=0
            p["prior"][a1]=2.
            p["bias"][:]=0
            p["bias"][:,a2]=2.
            for clock in CLOCKS:
                for mode in MODES:
                    out,paths,mac=execute(p,prep,mode,clock,data[1],data[3][:,:20],data[4][:,:5])
                    self.assertTrue(np.all(paths==j))
                    self.assertTrue(np.all(mac==MAC[j]))
                    loss,q,act,stage=evaluate(p,prep,mode,clock,z,y)
                    np.testing.assert_array_equal(act,paths)
                    np.testing.assert_allclose(q.sum(1),1.)
                    expected=stage[:,[2 if m==a2 else 1 if m==a1 else 0 for m in range(1,5)],np.arange(4)]
                    np.testing.assert_allclose(g.errors(out,y,prep["variance"],True)[0],expected)
        with self.assertRaises(ValueError):
            execute(p,prep,"event","feedback",data[1],data[3],data[4])

    def test_time(self):
        data=example()
        a,x,y=g.packet(data)
        prep=prepare(x,y)
        p=start(83)
        words,a,v=data[1],data[3][:,:20].copy(),data[4][:,:5].copy()
        for clock in CLOCKS:
            orig=execute(p,prep,"event",clock,words,a,v)[1]
            audio=a.copy()
            audio[:,12:]=.23
            video=v.copy()
            video[:,3:]=.91
            mod=execute(p,prep,"event",clock,words,audio,video)[1]
            np.testing.assert_array_equal(A[orig],A[mod])
            if clock=="committed":
                np.testing.assert_array_equal(orig,mod)

    def test_permutations(self):
        rng=np.random.default_rng(811)
        m=rng.uniform(.3,1.,(6,len(A)))
        plans=np.array([0,3,4,4,7,8])
        for frozen in (False,True):
            vals=[]
            for path in itertools.permutations(plans):
                ix=np.array(path)
                if frozen and not np.array_equal(A[ix],A[plans]):
                    continue
                self.assertEqual(MAC[ix].sum(),MAC[plans].sum())
                vals.append(m[np.arange(6),ix].mean())
            self.assertAlmostEqual(permuted(m,plans,frozen),np.mean(vals))


if __name__=="__main__":
    unittest.main()
