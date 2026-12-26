from unittest import TestCase

import numpy as np

from ..direct_line.dyadic import U,point,prepare,product,upward
from ..direct_pcg.certificate import D
from ..direct_pcg.solver import partition
from ..direct_roots.search import rotation as previous
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N,frame
from .bound import bound,ceiling,contract,decoded,error,interval
from .search import judge,rotation
from .wire import REPLY,Paired,masks,plan,status


class Envelope(TestCase):
    def test_fixed_point(self):
        for n in (0,1,2,3,4,D**4-1,D**4,D**4+1):
            z = ceiling(n)
            self.assertGreaterEqual(z*z,n)
            self.assertTrue(not z or (z-1)**2<n)
        for n in (0,1,-1,U-1,-U-1,3*U+1,3*U-1):
            center,radius = interval(n/U)
            self.assertLessEqual(abs(center-n),radius)
        with self.assertRaises(ValueError):
            decoded(1.,-1.,0.)
        invalid = np.full((1,N),1.)
        with self.assertRaises(ValueError):
            contract(prepare(invalid,np.zeros(1)))

    def test_rounded_endpoints(self):
        rng = np.random.default_rng(608514)
        a = rng.normal(size=(7,N)).astype("<f4")/np.float32(6.)
        a[0,0] = np.nextafter(np.float32(0.),np.float32(1.))
        data = prepare(a,rng.integers(0,2,len(a)))
        contract(data)
        for step in (-1.5,-.234,0.,1./D,.125,.7134,8.):
            x = rng.normal(size=N).astype("<f4")
            p = rng.normal(size=N).astype("<f4")
            x[0] = a[0,0]
            p[1] = a[0,0]
            s = np.float32(step)
            candidate = point(x,p,s)
            before = data.residual(x)
            after = data.residual(candidate)
            v = data.residual(p,False)
            loss = product(before,before)
            terms = decoded(product(before,v)/U,product(v,v)/U,upward(loss))
            hi,correction = bound(terms,len(a),*error(x,p,s,candidate))
            self.assertGreaterEqual(hi,(product(after,after)-loss)*D*D)
            self.assertGreaterEqual(correction,0)
            if not step:
                self.assertEqual((hi,correction),(0,0))

    def test_masks_and_budget(self):
        self.assertEqual(masks(False,4),(1,127))
        self.assertEqual(masks(True,8),(1,127))
        with self.assertRaises(ValueError):
            status({3:frame(REPLY,3,1,bytes([0]),seq=4)},True,4)
        with self.assertRaises(ValueError):
            status({3:frame(REPLY,3,1,bytes([1]),seq=4)},True,3)
        with self.assertRaises(ValueError):
            judge(Paired(plan(20000),1),1,None,None,None,None)
        for key,cost in (("offer",5509),("observed",5656),("prior",5845)):
            for j in range(1,7):
                cap = 7735+j*cost
                self.assertEqual(plan(cap)[key]["rounds"],j)
                self.assertEqual(plan(cap-1)[key]["rounds"],j-1)

    def test_replay(self):
        rng = np.random.default_rng(41143)
        x = np.zeros((40,N-1),"<f4")
        x[:,:64] = rng.integers(0,2,(40,64))
        x[:,64:80] = rng.uniform(-.25,.25,(40,16))
        for y in (rng.integers(0,2,len(x)).astype("<f4"),np.zeros(len(x),"<f4")):
            rows = partition(x,y,np.repeat(np.arange(8),5))
            integer = [prepare(a,b) for a,b in rows]
            center = solve_model(stats(x,y))[0]
            for cap in (24400,24750,30000):
                models,trace = {},{}
                previous(rows,integer,cap,2,center,models,"arm",trace)
                fresh,details = {},{}
                v,_ = rotation(rows,integer,cap,2,center,"arm",models,trace,fresh,details)
                count = v["plan"]["prior"]["rounds"]
                for m,fields in v["methods"].items():
                    self.assertTrue(fields[str(count)][-1])
                    self.assertEqual(fresh["arm_"+m+"_"+str(count)].tobytes(),
                                     models["arm_"+m].tobytes())
                    self.assertTrue(all(s[2]<=s[3] for s in details["arm_"+m]))
