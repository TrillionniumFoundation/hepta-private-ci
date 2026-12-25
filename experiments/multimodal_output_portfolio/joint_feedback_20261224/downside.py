"""Finite-law NDU with explicit centered regression, a forward P and downside Z driver."""
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np
from resource_opt import Problem,require

PROFILES=('constant','forward','reverse')
SCALE=.05


def weight(pref,scheme):
    require(0.<=pref<=1. and scheme in PROFILES,'preference')
    return .2 if scheme=='constant' else .08+.24*(pref if scheme=='forward' else 1.-pref)


class Driver:
    def __init__(self,p):
        self.p=p=np.asarray(p,float)
        n=len(p)
        require(1<=n<=33 and np.all(p>0) and abs(p.sum()-1.)<1e-11,'supported law')
        self.m=np.eye(n)[:,:-1]-p[:-1]
        self.sigma=(self.m.T*p)@self.m
        if n>1:
            spectrum=np.linalg.eigvalsh(self.sigma)
            require(spectrum[0]>=1e-9 and spectrum[-1]<=spectrum[0]*1e6,'covariance')

    def solve(self,y,lam,audit=None):
        require(lam>=0 and lam<=1 and np.isfinite(y).all(),'domain')
        if len(y)==1:
            return float(y[0]),self.p.copy()
        p=self.p
        mu=p@y
        cross=self.m.T@(p*(y-mu))
        z=np.linalg.solve(self.sigma,cross)
        innovation=self.m@z
        gap=float(abs(y-mu-innovation).max())
        require(gap<1e-9,'unexplained noise')
        d=np.maximum(-innovation,0.)
        scale=np.sqrt(SCALE*SCALE+p@d**2)
        v=mu-lam*(scale-SCALE)
        g=p*(1.+lam*(d-p@d)/scale)
        require(abs(g.sum()-1)<1e-12 and np.min(g)>=-1e-15,'monotonicity')
        if audit is not None:
            audit.append((p,y,lam,v,z,gap))
        return v,g


class Downside(Problem):
    def __init__(self,q,w,first,last,mode,cap,scheme,price):
        super().__init__(q,w,first,last,mode,cap,'fixed',price)
        self.scheme=scheme
        self.log=None
        self.leaf=[]
        mass=[]
        for k in range(4):
            idx=np.flatnonzero(self.last==k)
            require(len(idx)>0 and np.all(self.first[idx]==k//2),'observed branch')
            z=self.w[idx].sum()
            mass.append(z)
            self.leaf.append((idx,Driver(self.w[idx]/z)))
        mass=np.array(mass).reshape(2,2)
        self.mid=[Driver(z/z.sum()) for z in mass]
        self.root=Driver(mass.sum(1))

    def aggregate(self,net):
        grad=np.ones_like(net)
        p0=.5
        means=[]
        for k in range(2):
            p1=(p0+k)/2.
            values=[]
            for j in range(2):
                idx,leaf=self.leaf[k*2+j]
                p2=(p1+j)/2.
                y,grad[idx]=leaf.solve(net[idx],weight(p2,self.scheme),self.log)
                values.append(y)
            v,g=self.mid[k].solve(np.array(values),weight(p1,self.scheme),self.log)
            means.append(v)
            for j in range(2):
                grad[self.leaf[2*k+j][0]]*=g[j]
        value,g=self.root.solve(np.array(means),weight(p0,self.scheme),self.log)
        grad*=g[self.first]
        return value,grad

    def trace(self,x,audit):
        self.log=audit
        try:
            return self.assess(x)
        finally:
            self.log=None


def verify_native(exe,receipt,data):
    require(hashlib.sha256(exe.read_bytes()).hexdigest()==
            json.loads(receipt.read_bytes())['executable'],'native image')
    lines=[]
    for p,y,lam,v,z,gap in data:
        for rate in (0,1):
            line=[str(len(p)),str(rate)]+[format(a,'.17g') for a in (lam,SCALE,*p,*y)]
            lines.append(' '.join(line))
    result=subprocess.run([str(exe.resolve())],text=True,input='\n'.join(lines)+'\n',
               capture_output=True,check=True,timeout=60)
    rows=result.stdout.splitlines()
    require(len(rows)==len(lines) and not result.stderr,'native frames')
    maxerr=np.zeros(5)
    cond=0.
    floor=1.
    exposure=0.
    n=0
    for i,(p,y,lam,v,z,gap) in enumerate(data):
        both=[]
        for line in rows[2*i:2*i+2]:
            values=np.fromstring(line,sep=' ')
            require(values.shape==(5+len(z),) and np.isfinite(values).all(),'native solve')
            r,e,c,l,s=values[:5]
            x=values[5:]
            maxerr=np.maximum(maxerr,[abs(r-v),abs(x-z).max(),gap,e,s])
            cond=max(cond,c)
            floor=min(floor,l)
            exposure=max(exposure,abs(x).max())
            both.append(x)
        require(np.max(abs(both[0]-both[1]))<1e-10,'increment / rate')
        n+=len(z)
    require(maxerr.max()<1e-9,'representation')
    return dict(nodes=len(data),native=len(rows),coordinates=n,max_condition=cond,
                min_eigen_floor=floor,max_exposure=exposure,errors=maxerr.tolist())


def test():
    rng=np.random.default_rng(908212)
    err=np.zeros(4)
    trials=0
    for k in (2,3,5,9,17,33):
        for _ in range(12):
            p=rng.dirichlet(np.full(k,2.))
            law=Driver(p)
            y,x=rng.normal(size=(2,k))
            lam=rng.uniform(.02,1.)
            record=[]
            v,g=law.solve(y,lam,record)
            mu=p@y
            direct=mu-lam*((SCALE**2+p@np.maximum(0.,mu-y)**2)**.5-SCALE)
            eps=1e-5
            diff=sum(s*law.solve(y+s*eps*x,lam)[0] for s in (-1.,1.))/(2*eps)
            other=law.solve(x,lam)[0]
            require(other<=v+g@(x-y)+1e-10,'concavity')
            require(law.solve(y+np.abs(x),lam)[0]>=v-1e-12,'comparison')
            # Full bases need not agree on Z, but their realized innovation agrees.
            m=law.m@np.linalg.qr(rng.normal(size=(k-1,k-1)))[0]
            rotated=np.linalg.solve((m.T*p)@m,m.T@(p*(y-mu)))
            err=np.maximum(err,[abs(v-direct),abs(g@x-diff),record[0][-1],
                                abs(m@rotated-(y-mu)).max()])
            trials+=1
    require(err.max()<1e-7,'driver')
    print('drivers',trials,err)
    return dict(trials=trials,errors=err.tolist())


if __name__=='__main__':
    test()
