"""Independent objective, directional derivatives, non-anticipation, reload."""
from network import *
from train import write_checkpoint,read_checkpoint,balanced,fit
import tempfile,unittest


def example(n=15):
    rng=np.random.default_rng(4229)
    data=np.arange(n),["DFA","TIE","IOM"]*(n//3),np.arange(n)%4,rng.uniform(.08,.89,(n,48,40)),rng.uniform(.08,.89,(n,13,10,10))
    return data


def numerical(features=0):
    a,raw_x,y=packet(example())
    prep=prepare(raw_x,y,features)
    x=inputs(prep,raw_x)
    alpha=balanced(a)
    p=start(401,13,[q.shape[1] for q in x[:3]])
    rng=np.random.default_rng(137)
    for name in ("head","prior","actor"):
        p[name]+=rng.normal(size=p[name].shape)*.12
    results={}
    for mode in MODES:
        for eta in (0.,1.5):
            val,g=train_step(p,prep,mode,x,y,alpha,eta)
            key=mode+str(eta)
            differences={}
            for name in p:
                u=rng.normal(size=p[name].shape)
                u/=np.linalg.norm(u)
                dot=np.sum(u*g[name])
                def calc(sign):
                    q=dict(p)
                    q[name]=p[name]+sign*1.e-5*u
                    return train_step(q,prep,mode,x,y,alpha,eta)[0]
                estimate=(calc(1)-calc(-1))/(2.e-5)
                differences[name]=[float(dot),float(estimate),float(abs(estimate-dot))]
            results[key]=differences
    return results


class NetworkTests(unittest.TestCase):
    def test_gradient(self):
        for key,row in numerical().items():
            for name,(analytic,finite,gap) in row.items():
                self.assertLess(gap,2.e-8,(key,name,analytic,finite))

    def test_compressed_derivative(self):
        for feature in (1,2):
            for key,row in numerical(feature).items():
                for name,(analytic,finite,gap) in row.items():
                    self.assertLess(gap,2.e-8,(feature,key,name,analytic,finite))

    def test_anticipation(self):
        raw=example()
        _,z,y=packet(raw)
        for feature in (0,1,2):
            prep=prepare(z,y,feature)
            x=inputs(prep,z)
            p=start(23,9,[q.shape[1] for q in x[:3]])
            for stage,k in enumerate((1,3,5)):
                alt=tuple(v.copy() for v in raw)
                alt[3][:,4*k:]=.321
                alt[4][:,k:]=.123
                other=inputs(prep,packet(alt)[1])
                for mode in MODES:
                    original,new=roll(p,mode,x),roll(p,mode,other)
                    for j in range(stage+1):
                        np.testing.assert_array_equal(original[j][0],new[j][0])

    def test_matched(self):
        import itertools
        from matched import independent,crossed
        rng=np.random.default_rng(304)
        actions=np.array([1,3,0,1,2])
        costs=rng.uniform(size=(5,4))
        direct=np.mean([costs[np.arange(5),list(order)].mean() for order in itertools.permutations(actions)])
        self.assertAlmostEqual(independent(costs,actions),direct)
        matrix=np.array([[.5,.2],[.4,.3]])
        total,gen,ctl=crossed(matrix)
        self.assertAlmostEqual(total,-.2)
        self.assertAlmostEqual(gen,0.)
        self.assertAlmostEqual(ctl,-.2)

    def test_repair(self):
        from repair import edit
        for feature in (0,1,2):
            ds=example()
            a,obs,y=packet(ds)
            prep=prepare(obs,y,feature)
            x=inputs(prep,obs)
            p=start(123,7,[t.shape[1] for t in x[:3]])
            for mode in MODES:
                val,g=train_step(p,prep,mode,x,y,balanced(a),1.5)
                for j in range(3):
                    np.testing.assert_array_equal(g["w"+str(j)][3],np.zeros(7))
                for rule in ("average","zero"):
                    q=edit(p,prep,rule)
                    before=deploy(p,prep,mode,x)
                    after=deploy(q,prep,mode,x)
                    np.testing.assert_array_equal(before[1],after[1])
                    for r,s in zip(before[0],after[0],strict=True):
                        np.testing.assert_array_equal(r,s)
                q=edit(p,prep,"average")
                words=["OOV"]*len(a)
                u=visible(words,ds[3][:,:20],ds[4][:,:5])
                full=inputs(prep,u)
                prior=[t.copy() for t in full]
                for j in range(3):
                    prior[j][:,:4]=0
                for a1,a2 in zip(roll(q,mode,full),roll(p,mode,prior),strict=True):
                    np.testing.assert_allclose(a1[0],a2[0],atol=1.e-13)
            prep["mu0"][3]=.1
            with self.assertRaises(ValueError):
                edit(p,prep,"zero")

    def test_recurrence(self):
        a,raw_x,y=packet(example())
        prep=prepare(raw_x,y)
        x=inputs(prep,raw_x)
        p=start(414,13)
        h=roll(p,"event",x)
        old=np.zeros_like(h[0][0])
        adapt=old.copy()
        for k,(state,release,*_) in enumerate(h):
            v=.7*old+x[k]@p["w"+str(k)]+p["b"+str(k)]
            threshold=.2+np.log(2)+.15*adapt
            self.assertTrue(np.all(abs(state)<=abs(v)+1.e-14))
            self.assertTrue(np.array_equal(release!=0,abs(v)>threshold))
            old=state
            adapt=.8*adapt+abs(release)

    def test_reload_mask(self):
        ds=example()
        a,z,y=packet(ds)
        prep=prepare(z,y)
        x=inputs(prep,z)
        mod=tuple(v.copy() for v in ds)
        mod[2][:]=(mod[2]+1)%4
        mod[3][:,20:]=.2
        mod[4][:,5:]=.3
        _,other,_=packet(mod)
        perturbed=inputs(prep,other)
        p=start(23,6)
        for mode in MODES:
            with tempfile.TemporaryDirectory() as d:
                filename=Path(d)/"model.npz"
                write_checkpoint(filename,p,prep,mode,1)
                copy,metadata,kind,idx=read_checkpoint(filename)
            self.assertEqual(hash_model(p),hash_model(copy))
            self.assertEqual(hash_model(prep),hash_model(metadata))
            self.assertEqual(kind,mode)
            out,action,counts=deploy(p,prep,mode,x)
            duplicated,alt,_=deploy(copy,metadata,kind,perturbed)
            self.assertTrue(np.array_equal(action,alt))
            self.assertEqual(counts.sum(),len(a))
            for z1,z2 in zip(out,duplicated,strict=True):
                self.assertTrue(np.array_equal(z1,z2))
            pi,loss,base,last=evaluate(p,prep,mode,x,y)
            self.assertTrue(np.array_equal(action,pi.argmax(1)))
            err=errors(out,y,prep["variance"],True)[0]
            self.assertTrue(np.allclose(err,np.where(np.eye(4,dtype=bool)[action],last,base)))
            quality=np.exp(-err)
            direct=1.-.6*quality.mean(1)-.4*quality.prod(1)+.004
            np.testing.assert_allclose(loss[np.arange(len(a)),action],direct)
        with self.assertRaises(ValueError):
            visible(ds[1],ds[3],ds[4])
        with self.assertRaises(ValueError):
            fit(packet(ds),packet(ds),"event",22,1.5,end=0)

    def test_mixture(self):
        rng=np.random.default_rng(1403)
        loss=rng.random((6,4))
        pi=softmax(rng.normal(size=(6,4)))
        alpha=balanced(np.array([1,1,2,3,3,3]))
        for eta in (0.,1.5):
            expected=0.
            for i,j in np.ndindex(loss.shape):
                expected+=alpha[i]*pi[i,j]*(loss[i,j] if not eta else np.exp(eta*loss[i,j]))
            obj,weights,delta=objective(loss,pi,alpha,eta)
            self.assertAlmostEqual(obj,np.log(expected)/eta if eta else expected)
            self.assertAlmostEqual(weights.sum(),1.)
            self.assertLess(abs(delta.sum(1)).max(),1.e-14)


if __name__=="__main__":
    unittest.main()
