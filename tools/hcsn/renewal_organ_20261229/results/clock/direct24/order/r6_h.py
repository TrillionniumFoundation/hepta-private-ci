"""Check directly written time coefficients using the same box and precision contract."""
from pathlib import Path
from functools import lru_cache
from fractions import Fraction as F
from contextlib import contextmanager
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_exact as r
import r5_ewma as e
import r5_tight as t
import r5_frontier as f
class Clock:
    def __init__(self,table):
        assert table[0]==[x[::-1]for x in table[2]]
        assert all(u[0]==u[1] for u in table[1])
        rows=[[[F(z)for z in x] for x in zip(*table[j])]for j in (0,2,1)]
        for row in rows:
            for d,g,b,a,c in row:
                assert min(d,g,b,a,c)>0 and max(d+g+b,a+c)<F(999,1000)
                assert max(d+g,a)<F(971,1000)
        region=(F(151,256),F(209,256),F(249,256),F(263,256))
        def reach(box):
            vals=[]
            for lo,hi in rows[:2]:
                for d,g,b,a,c in (lo,hi):
                    for u in box[:2]:
                        for v in box[2:]:
                            vals.append((a*u+c,d*v+(g+a-d)*u+b+c))
            a,b=zip(*vals)
            return min(a),max(a),min(b),max(b)
        B=(F(1,2),F(1,2),F(1),F(1))
        for _ in range(16):B=reach(B)
        for l,h,a,b in (B,reach(region)):
            assert region[0]<=l<=h<=region[1] and region[2]<=a<=b<=region[3]
        self.T=[[[int(z*r.Q)for z in x]for x in j]for j in rows]
    def back(self,v,s):
        x,y,z,t,b=v
        (d,g,q,a,c),(D,G,Q,A,C)=self.T[s]
        return (r.trunc(x*d),r.trunc(x*g+y*a),r.trunc(z*D),r.trunc(z*G+t*A),
                b+r.trunc(x*q+y*c+z*Q+t*C))
    decide=staticmethod(r.decide)
    @lru_cache(1)
    def boxes(self):
        v=[self.back((r.D,0,-r.D,0,0),2)]
        for j in range(16):v=[self.back(z,s)for s in (0,1) for z in v]
        sig=[self.decide(z)for z in v]
        assert all(x==-y for x,y in zip(sig,sig[::-1]))
        return sig,{i:w for i,w in enumerate(v)if not sig[i]}
def data(clock,w):
    with e.swap(clock):
        return [t.mass(r.LAWS[i],w)for i in (0,1,2,4)]
def models():
    original=Clock(json.loads((HERE/'r4_affine.json').read_bytes())[0])
    assert original.boxes()==r.boxes()
    return {x['bias']:Clock(x['coeff'])for x in json.loads((HERE/'r6_grid.json').read_bytes())['rows']}
if __name__=='__main__':
    import r5_abs as a
    for b,model in models().items():
        print('clock',b,len(model.boxes()[1]),flush=True)
        if not -1/16 <= b <= 3/32:continue
        X=data(model,6)
        print('prior',[f.out((F(x,r.DEN),F(y,r.DEN)))for _,(x,y)in X],flush=True)
        for eps in (0.,.00025,.00075,.00125):
            try:a.suggest(X,.81,eps,strict=True)
            except AssertionError:print('not solved',eps,flush=True)
