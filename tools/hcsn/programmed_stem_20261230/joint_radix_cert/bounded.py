from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/"joint_export"),str(E/"joint_portable"),str(E.parent/"work"/"np")]

"""One-step candidate. Two literal F32 affine maps consume input sign 1-2*bit."""
from codec import F,np,LAM,arithmetic,hazard,check,Profile
from exhaust import invariant,extend,terminal,unpack
import math

def ideal():
    lam=1.5-.375*math.exp(-.35)
    def slope(p):
        r=math.exp(-p)
        return r/(.5-r)-7-1/(lam-p)-1/p
    left,right=math.log(2),lam
    for _ in range(45):
        mid=(left+right)/2
        if slope(mid)>0:left=mid
        else:right=mid
    opt=.5*(left+right)
    r=math.exp(-opt)
    supremum=(.5-r)*r**7*(.5/opt-.5/lam)
    r=117/256
    actual=(.5-r)*r**7*(.5/(.5+.9125*math.exp(-1.15))-.5/lam)
    return dict(hazard=opt,opt_r=math.exp(-opt),supremum=supremum,
           candidate=actual,ratio=actual/supremum)

def design():
    r=F(117/256)
    x=np.array([1,.25],dtype=F)
    t=-np.log(r)/hazard(x)
    logit=np.log((t-.05)/(1-t))
    return np.array([.625,.375,(logit[0]+logit[1])*.5,(logit[0]-logit[1])*.5,r],F)

class Bounded:
    steps=1
    key="bounded"
    def __init__(self,weights=None):
        w=design() if weights is None else np.asarray(weights,dtype=F)
        check(w.shape==(5,) and np.array_equal(w,design()),"candidate coefficients")
        self.w=w.copy()
        self.r=w[4]
        self.x,self.t=self.project(np.arange(2))
        self.lam=hazard(self.x)
        self.eq=.5/self.lam
        check((self.t>.05).all() and (self.t<1).all())
    def project(self,bit):
        sign=F(1)-2*bit.astype(F)
        b,g,d,h,r=self.w
        return b+g*sign,F(.05)+F(.95)*arithmetic.logistic(d+h*sign)
    def write(self,b,a,bits):
        x,t=self.project(bits)
        return arithmetic.step(x,t,b,a)
    def decode(self,a,h):
        check(0<=h<=24 and a.dtype==F)
        z=(a-self.eq[0])/(self.eq[1]-self.eq[0])
        word=np.zeros(z.shape,'u4')
        for _ in range(h):
            bit=z>F(.5)
            word=2*word+bit
            z=(z-(1-self.r)*bit.astype(F))/self.r
        check(z.dtype==F)
        return word

def path(p,seq):
    z=np.full(8,.5,F)
    b=a=z
    for bit in seq:b,a=p.write(b,a,np.full(8,bit,'u1'))
    return float(a[0]),float(b[0])

def run():
    p=Bounded()
    w=np.exp(-p.lam*p.t)
    c=p.write(np.zeros(2,F),np.zeros(2,F),np.arange(2))[1]
    table=w[None],c[None]
    root=invariant(p,table)
    lo,hi=(np.array([a],F) for a,_ in root)
    z=np.array([.5],F)
    result=dict(ideal=ideal(),x=p.x.tolist(),t=p.t.tolist(),lam=p.lam.tolist(),
       eq=p.eq.tolist(),weights=p.w.tolist(),little_hex=p.w.astype('<f4').tobytes().hex(),
       root_chain=[bits for a,bits in root],maps=[w.tolist(),c.tolist()],depths=[])
    for h in range(1,21):
        old=lo,hi
        lo,hi=extend(p,table,lo,hi)
        bits=np.repeat([0,1],len(z))
        for i,state in enumerate((*old,z)):
            all_states=np.tile(state,2)
            exact=p.write(np.full_like(all_states,.5),all_states,bits)[1]
            if i<2:check(np.array_equal(exact,(lo,hi)[i]))
            else:z=exact
        words=np.arange(len(z),dtype='u4')
        left=p.decode(lo,h);right=p.decode(hi,h)
        bad=(left!=words)|(right!=words)
        result["depths"].append(dict(h=h,classes=len(z),unsafe=int(bad.sum()),
          nonseparated=int((lo[1:]<=hi[:-1]).sum()),no_older_errors=int((p.decode(z,h)!=words).sum())))
        if h==8:result["minimum_terminal"]=terminal(p,lo,hi)
        if bad.any() and "failure" not in result:
            i=int(np.flatnonzero(bad)[0]);s=int(left[i]==i)
            seq=root[s][1]+unpack(i,h)
            a,b=path(p,seq)
            check(a==(lo,hi)[s][i])
            result["failure"]=dict(h=h,inputs=seq,ready=a,boundary=b,expected=i,observed=int((left,right)[s][i]))
        order=np.argsort(z,kind="stable")
        dup=np.flatnonzero(z[order[1:]]==z[order[:-1]])
        if len(dup):
            i=int(dup[0]);u,v=[int(t) for t in order[i:i+2]]
            a,b=path(p,unpack(u,h));c,d=path(p,unpack(v,h))
            check(a==c==z[u] and u!=v)
            result["collision"]=dict(h=h,words=[u,v],ready=a,boundary=[b,d])
            break
    return result
if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
