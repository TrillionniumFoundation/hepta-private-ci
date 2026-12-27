import json,unittest
from agreement import sample,sha,PINS,Path,np
from steering import feature,rms,propose
from prompts import prompts,binding
D=Path(__file__).resolve().parent
class Steering(unittest.TestCase):
    def test_golden(self):
        d=json.loads((D/'agreement.json').read_bytes())
        assert d['sources']==PINS
        assert d['match']==dict(delta_w=100,u=100,v=100)
        for key,value in d['scripts'].items():assert sha(D/key)==value
    def test_inputs(self):
        assert binding()=='66539486ae891d09474468c8d85241d80723c447b0e49340f40980935c28fdda'
        for s in ['transfer','stress']:
            data=prompts(s)
            assert len(data)==20
            assert sorted(r['target'] for r in data)==sorted(list(range(10))*2)
            assert all(d['positive']==d['negative']*(3 if s=='stress' else 5) for d in data)
    def test_negative_slope(self):
        g=np.array([-12.,2.])
        w=g/(1+np.exp(-g))
        assert .72*g.mean()<0<w.mean()
        assert abs(.72*g.mean()-w.mean())>.4
    def test_algebra(self):
        for case in range(1,10):
            h,n,g,p,d,t=sample(case)
            k=len(h)//3
            x=rms(h,n);a=x@g.T;a=a/(1+np.exp(-a))
            args=(h,n,g,p,d,t,x,a)
            u,v,m=propose(*args,'aligned')
            b,c,q=propose(*args,'gradient')
            np.testing.assert_allclose(u,b,rtol=1.e-7,atol=1.e-8)
            np.testing.assert_array_equal(v,c)
            assert q['relative_gradient']<1.e-10
            assert abs(((x[:k]-x[k:2*k])@v).mean()-1)<1e-12
            out=lambda w: ((x@w.T)*a)@d.T
            diff=out(p+np.outer(u,v))-out(p)
            np.testing.assert_allclose(diff,(x@v)[:,None]*((a*u)@d.T),rtol=1.e-10,atol=1.e-10)
            assert abs(diff[:k].mean(0)@t/np.linalg.norm(t)-m['target'])<1e-9
if __name__=='__main__':unittest.main()
