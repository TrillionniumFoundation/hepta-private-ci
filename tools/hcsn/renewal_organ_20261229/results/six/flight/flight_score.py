"""Explicit RN pairs and aggregate bounds for the rank-32 quadratic head."""
import numpy as np
from flight_load import need
from six_curve import calc,project
from voice_ops import word,fp
TEMP=.35
I,J=np.triu_indices(32)
JOBS=list(zip(I.tolist(),J.tolist()))
def expand(u,r):
    """Bound every rounded quadratic feature using four corners per pair."""
    a=np.nextafter(u-r,-np.inf);b=np.nextafter(u+r,np.inf)
    v=np.hstack((u,u[:,I]*u[:,J]))
    q=[x[:,I]*y[:,J]for x in (a,b)for y in (a,b)]
    lo=np.hstack((a,np.minimum.reduce(q)))
    hi=np.hstack((b,np.maximum.reduce(q)))
    rad=np.maximum(np.maximum(v-lo,hi-v),2.**-460)
    return v,np.nextafter(rad,np.inf)
def host(x,w):
    need(x.dtype==np.float32 and x.ndim==2 and x.shape[1]==186 and abs(x).max()<128,'feature')
    dx=x.astype(float)-w['center']
    proj=w['project'].astype(float)
    u=dx@proj
    r=np.ldexp(abs(dx)@abs(proj),-44)+2.**-400
    v,rad=expand(u,r)
    need(np.array_equal(project(x,w),v),'feature order')
    def term(z,bank,k,delta=None):
        c=w[bank].astype(float)
        v=calc(w[bank],z)
        pos=abs(c[:,:-1].T)
        s=abs(z.astype(float))@pos+abs(c[:,-1])
        b=np.ldexp(s,k)+2.**-400
        if delta is not None:b+=2.*(delta@pos)
        return v,np.nextafter(v-b,-np.inf),np.nextafter(v+b,np.inf)
    linear=term(x,'emit',-44)
    curve=term(v,'curve',-42,rad)
    score,lo,hi=[(l+c)*TEMP for l,c in zip(linear,curve)]
    need(np.all((lo<=score)&(score<=hi))and np.isfinite(hi).all(),'nominal')
    return score,lo,hi
def paired_ref(x,w):
    """Pure NumPy left-fold of adjacent pairs, independent of native calls."""
    def dot(y,p,bias=0.):
        t=np.zeros((len(y),p.shape[0]))
        for j in range(0,y.shape[1],2):
            t+=y[:,j,None]*p[None,:,j]+y[:,j+1,None]*p[None,:,j+1]
        return t+bias
    x=x.astype(float)
    u=dot(x-w['center'],w['project'].astype(float).T)
    z=np.hstack((u,u[:,I]*u[:,J]))
    m=w['emit'].astype(float);c=w['curve'].astype(float)
    return (dot(x,m[:,:-1],m[:,-1])+dot(z,c[:,:-1],c[:,-1]))*TEMP
def bits(x):
    return np.ascontiguousarray(x,dtype='<f8').view('<u8').tolist()
def pairbank(x):
    return [(row[::2],row[1::2]) for row in bits(x)]
class Selected:
    def __init__(self,k,w):
        self.mac=k.engine.ready
        self.two=k.engine.boundary
        self.one=word(1.);self.temp=word(TEMP)
        self.nc=bits(-w['center'])
        self.p=pairbank(w['project'].T)
        self.lin=pairbank(w['emit'][:,:-1]);self.b1=bits(w['emit'][:,-1])
        self.curve=pairbank(w['curve'][:,:-1]);self.b2=bits(w['curve'][:,-1])
    def frame(self,row,ids):
        # .boundary yields (x*w+y*v)+old, each multiply and add rounded.
        mac=self.mac;two=self.two;one=self.one
        def dot(e,o,bank):
            a,b=bank
            acc=0
            for x,y,w,v in zip(e,o,a,b,strict=True):acc=two(x,y,w,v,acc)
            return acc
        r=bits(row)
        v=[mac(x,one,c)for x,c in zip(r,self.nc,strict=True)]
        a,b=v[::2],v[1::2]
        z=[dot(a,b,w)for w in self.p]
        z=z+[mac(z[i],z[j],0) for i,j in JOBS]
        a,b=r[::2],r[1::2];c,d=z[::2],z[1::2]
        out=[]
        for j in ids:
            l=mac(dot(a,b,self.lin[j]),one,self.b1[j])
            q=mac(dot(c,d,self.curve[j]),one,self.b2[j])
            out.append(fp(mac(mac(l,one,q),self.temp,0)))
        return out
    @staticmethod
    def cost(frames,classes):
        return (186+93*32+528)*frames+(93+280+4)*classes
