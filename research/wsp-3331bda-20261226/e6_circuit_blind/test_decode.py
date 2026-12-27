"""Independent arithmetic, ambiguity, no-name and real-actor checks."""
from harness import *
import integer,tempfile,unittest
from fractions import Fraction as F
from itertools import combinations


def tanh_interval(x):
    if x<0:
        a,b=tanh_interval(-x)
        return -b,-a
    denom=2**169
    step=x*denom/(1<<45)
    u=step.numerator//step.denominator
    v=u+1
    u-=u**3//(3*denom**2)+1
    if x==0:return F(),F()
    for _ in range(45):
        u=2*u*denom**2//(denom**2+u**2)
        v=2*v*denom**2//(denom**2+v**2)+1
    return F(u,denom),F(v,denom)


def energy_interval(tensors,X,r,legal):
    w,b,o,d=alg.unpack(tensors)
    low=[];high=[]
    for line,v in zip(w,b,strict=True):
        h=F(v)+sum(F(x)*F(a)for x,a in zip(X,line,strict=True))
        l,u=tanh_interval(h)
        low.append(l);high.append(u)
    lower=upper=F()
    for role in (*legal,3):
        a=r[role]
        l=u=F(d[a])
        for x,y,s in zip(low,high,o[a],strict=True):
            z=F(s)
            l+=min(z*x,z*y)
            u+=max(z*x,z*y)
        if role==3:
            l,u=tanh_interval(l/2)[0],tanh_interval(u/2)[1]
        n=2 if role==3 else 1
        lower+=n*max(F(),l,-u)**2
        upper+=n*max(l*l,u*u)
    return lower,upper


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg,_=load('e6')
        cls.t,cls.g,cls.tab,cls.truth=anonymize(cls.cfg,0)
        cls.query=probes()[0]
        cls.bus,cls.y,cls.bit=record(actor(cls.cfg),cls.query,cls.truth['bus'])

    def test_path_and_reflection(self):
        ranks=alg.orient(self.g)
        self.assertEqual(len(ranks),2)
        self.assertEqual(ranks[0],ranks[1][:31][::-1]+ranks[1][31:][::-1])
        broken=deepcopy(self.g)
        broken[0]=np.zeros((33,33))
        with self.assertRaises(alg.Refuse):alg.orient(broken)
        none={k:np.eye(33)for k in self.tab}
        with self.assertRaises(alg.Refuse):alg.repair_cache(none,self.tab)

    def test_delay_obstruction(self):
        slots=np.argsort(self.truth['bus'])
        for pair in combinations(range(3),2):
            X=self.bus[list(pair)]
            cols=slots[15:36:4]
            a,b=next((a,b)for a,b in combinations(cols,2)if np.array_equal(X[:,a],X[:,b]))
            altered=X.copy();altered[:,[a,b]]=X[:,[b,a]]
            self.assertTrue(np.array_equal(X,altered))
            self.assertFalse(np.array_equal(self.bus[:,a],self.bus[:,b]))

    def test_no_names_no_sign(self):
        book,z,_=alg.observations(self.t,self.bus,self.query)
        with self.assertRaises(alg.Refuse):alg.diagnose(book,z,self.y,None)
        a,b,s=alg.diagnose(book,z,self.y,self.bit)
        swap,roles,t=alg.diagnose(book,z,self.y,1-self.bit)
        self.assertEqual((a,s),(swap,-t))
        self.assertTrue(np.array_equal(b,roles))
        other=self.bus.copy()
        other[:,[0,1]]=self.bus[:,[1,0]]
        w,u,o,d=alg.unpack(self.t)
        perm=w.copy();perm[:,[0,1]]=w[:,[1,0]]
        self.assertTrue(np.allclose(self.bus@w.T,other@perm.T,atol=1.e-13,rtol=0.))
        self.assertTrue(np.array_equal(alg.rewire((perm,u,o,d),np.arange(85),
                                  np.arange(4),1,(0,1))['w1'],w))

    def test_quantized_failure(self):
        confusion=np.array(self.cfg['confusion'])
        for n in (8,11):
            with self.assertRaises(alg.Refuse):
                alg.decode_codes(self.g,self.tab,confusion,self.query,
                         np.rint(self.bus*(1<<n)).astype(np.int64),n)
        order,slots,x=alg.decode_codes(self.g,self.tab,confusion,self.query,
                        np.rint(self.bus*512).astype(np.int64))
        self.assertTrue(np.array_equal(x,self.bus))

    def test_integer_vs_fraction(self):
        with tempfile.TemporaryDirectory(dir=HERE)as folder:
            v,packed,signed=integer.certify(integer.build(folder),self.t,self.bus,self.query)
        self.assertTrue(v['proved_24'])
        for j in (0,1,29,137,691,2198,8098,15737,85703):
            u,r=divmod(j,len(alg.ROUTES));a,b=alg.CROSS[u]
            for k,(p,s)in enumerate(self.query):
                x=self.bus[k].copy()
                x[[a,b]]=x[[b,a]]
                l,h=energy_interval(self.t,x,alg.ROUTES[r],alg.legal(p,s))
                origin=int(packed[j,k])
                self.assertLessEqual(max(abs(l*integer.U-origin),abs(h*integer.U-origin)),
                                     integer.COST)
        too_close=np.array([[900000,110000,21000],[900000,90000,25000]],np.int64)
        self.assertFalse(integer.cover(too_close,36))

    def test_real_anonymous_actors(self):
        t,g,c,secret=anonymize(self.cfg,12)
        inputs=np.stack([bus_values(p,s,actor(self.cfg))for p,s in self.query])[:,secret['bus']]
        score,tail,_=alg.observations(t,inputs,self.query)
        rng=np.random.default_rng(38515843)
        for _ in range(24):
            pair=tuple(sorted(rng.choice(85,2,replace=False)))
            order=rng.permutation(4)
            sign=int(rng.choice([-1,1]))
            cfg=observed_cfg(self.cfg,secret,pair,order,sign)
            restored=actor(codec.decode(encode(cfg)))
            x,measure,bit=record(restored,self.query,secret['bus'])
            pair2,answer,orientation=alg.diagnose(score,tail,measure,bit)
            self.assertEqual((pair,sign),(pair2,orientation))
            self.assertTrue(np.array_equal(order,answer))


if __name__=='__main__':unittest.main()
