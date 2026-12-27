"""Oracle isolation, radius bounds, compressed kernels and packet checks."""
import unittest
import json

import radius as r
import affine as control
import geometry as geo
import latent
import innovation_packets as sparse
from test_pose import augmented,HERE
from pose import np,scale,local_mean,PARAM,residual_bank
from tail import T,M,LEVEL,scales

def read(name):
    return json.loads((HERE/name).read_text())

class RadiusTests(unittest.TestCase):
    def test_two_target_radius(self):
        train=augmented(24,40)
        other=augmented(2,337)
        y=other[2]
        lower,upper=r.gram(y,scales(train[2]))
        radius,mean=r.unrestricted(lower,upper)

        q=0.
        for j,w in enumerate(scale(train)):
            z=y[j].reshape(8,-1)
            q+=geo.c.distance(z[None],w,j)[0]
        kernel=np.exp(-q*.25)
        exact=(kernel[:4,:4].mean()+kernel[4:,4:].mean()-2*kernel[:4,4:].mean())*.25
        for bounds in (radius,mean):
            self.assertLessEqual(float(bounds[0]),exact)
            self.assertLessEqual(exact,float(bounds[1]))
        same=r.unrestricted(np.full((3,3),M,dtype=np.int64),np.full((3,3),M,dtype=np.int64))
        self.assertEqual(same,((0,0),(0,0)))

    def test_actor_certificate(self):
        rng=np.random.default_rng(52)
        x=rng.normal(size=(256,18))*.03
        target=rng.normal(size=(3,18))*.04
        h=x[None]-target[:,None]
        g=h@h.transpose(0,2,1)
        lo=np.floor(g*M).astype(np.int64)
        hi=np.ceil(g*M).astype(np.int64)
        u=r.initial()
        p=r.simplex(np.ones(3))
        bottom,top=r.bound_at(lo,hi,u,p)
        self.assertLessEqual(bottom,top)
        for _ in range(20):
            v=r.oracle(rng.standard_normal(256),"capped")
            self.assertLessEqual(bottom,float((g@v@v).max()*M)+1.e-9)
        self.assertGreaterEqual(top,float((g@u@u).max()*M))

    def test_cartesian_vs_direct(self):
        tr=augmented(24,623)
        te=augmented(2,447)
        bank=residual_bank(tr,PARAM)
        w=scale(tr)
        mu=local_mean(tr,te[1],PARAM)
        space=geo.cartesian([t[0] for t in mu],bank,te[3][0][0])
        self.assertEqual(4*space[1].shape[1]*space[0].shape[1],25976)
        y=te[2]
        labels,index=geo.reduce_support(space,y,w,2)
        prob=geo.blocks(space,y,w,labels,index)
        p,_=geo.propose(prob,labels,maxsteps=4)
        outputs,mass=geo.selected(space,labels,index,p)
        results=geo.certify(mass,outputs,y,scales(tr[2]))
        app,cross,const=prob
        h=const+(p*app(p)).sum()/T**2-2*np.einsum('ijk,jk->i',cross,p)/T
        self.assertEqual(int(mass.sum()),T)
        for val,(lo,hi) in zip(h,results,strict=True):
            self.assertTrue(float(lo)<=val<=float(hi))

    def test_legal_controls(self):
        tr=augmented(24,51)
        te=augmented(3,97)
        lock=read("cap_lock.json")
        model=control.train_gate(tr),control.train_direction(tr)
        a,x,y,(f,s)=te
        ycopy=[z.copy() for z in y]
        for z in ycopy[1:]:z.fill(1.)
        raw=control.build(tr,te,lock,model)
        raw2=control.build(tr,(a,x,ycopy,(f,s)),lock,model)
        np.testing.assert_array_equal(raw[3],raw2[3])
        self.assertFalse(np.array_equal(raw[1],raw2[1]))
        plans=read("affine_lock.json")
        for name,item in plans["plans"].items():
            u=np.array(item["weights"])
            data=control.use(raw,item["expand"],item["gated"])
            actual=control.measure(data,u)[2]
            if item["gated"]:
                left,right=u.reshape(2,-1)
                z=raw[-1][:,None]
                v=(1-z)*left+z*right
            else:
                v=np.broadcast_to(u,(len(a),len(u)))
            np.testing.assert_allclose(v.sum(1),1.,atol=1.e-12)
            k=v.shape[1]
            h=np.einsum("ni,nij,nj->n",v,raw[1][:,:k,:k],v)
            np.testing.assert_allclose(h,actual[:,0],atol=1.e-12)
            self.assertLessEqual(item["moment"],lock["cap"])
            self.assertLess(item["gap"],1.e-6)

    def test_latent_projection(self):
        tr=augmented(24,141)
        te=augmented(2,193)
        mu=local_mean(tr,te[1],PARAM)
        b=latent.factors(tr)
        np.testing.assert_allclose(b[0]@b[0].T,np.eye(len(b[0])),atol=1.e-10)
        z=latent.project_targets(b,mu,te[2])
        digits=latent.encode(z)
        a=latent.deliver(b,mu,digits[:,:,:7])
        extended=np.zeros_like(z)
        extended[:,:,:7]=digits[:,:,:7]
        b2=sparse.render(b,mu,extended)
        for x,y in zip(a,b2,strict=True):
            np.testing.assert_array_equal(x,y)
        with self.assertRaises(ValueError):latent.deliver(b,mu,digits+7)

    def test_packet_format(self):
        words=set()
        for mode in range(5):
            for i in range(379):
                for amplitude in (-3,-2,-1,1,2,3):
                    code=sparse.packet(mode,i,amplitude)
                    self.assertEqual(sparse.decode(code),(mode,i,amplitude))
                    words.add(code)
        self.assertEqual(len(words),5*379*6)
        for i in set(range(1<<14))-words-{sparse.STOP}:
            with self.assertRaises(ValueError):sparse.decode(i)
        self.assertIsNone(sparse.decode(sparse.STOP))
        q=np.zeros((4,379))
        sparse.apply(q,sparse.packet(4,55,-1))
        sparse.apply(q,sparse.packet(3,55,1))
        np.testing.assert_array_equal(q[:,55],[-1,-1,-1,0])

    def test_aggregates(self):
        radius=read("radius_results.json")
        for scope,record in radius.items():
            for key,item in record.items():
                self.assertEqual(item["unknown"],0)
                self.assertEqual(item["feasible"]+item["impossible"],27)
                self.assertLessEqual(item["maximum"][0],item["maximum"][1])
            self.assertLess(record["full_radius"]["maximum"][1],float(LEVEL))
        self.assertEqual(radius["pooled"]["supported_radius"]["impossible"],5)
        p=read("latent_results.json")["request_per_label"]
        self.assertTrue(p["fixed_rank_success"])
        self.assertLess(p["table"][-1][-2],float(LEVEL))
        result=read("sparse_results.json")
        self.assertEqual(result["covered"],187)
        self.assertEqual(result["curve"],sorted(result["curve"]))
        self.assertEqual(len(result["curve"])*14,result["bit_counts"][-1])
        self.assertLess(result["upper"],float(LEVEL))
        compare=read("affine_validation.json")
        old=read("cap_assessment.json")
        for group,row in compare.items():
            np.testing.assert_allclose(row["third"]["mean"],old[group]["local_protect_ce"]["mean"],
                                       atol=1.e-12,rtol=0.)
            for key,model in row.items():
                if key=="third":continue
                count=row["third"]["above"]+model["changed_to_over"]-model["changed_to_pass"]
                self.assertEqual(model["above"],count)

if __name__=="__main__":
    unittest.main()
