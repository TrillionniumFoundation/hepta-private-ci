"""Bound simultaneous changes to the first GELU layer and the final effective row.
The enclosure is numerical on the pinned analytic graph. No fitted prices required.
"""
import itertools
import json
from pathlib import Path
import sys
from fractions import Fraction as F
import numpy as np
from numpy.linalg import norm
from scipy.special import ndtr, softmax
from price import Archive, gelu, sha


class Row:
    """One example, four altered hidden channels, seven candidate classes."""
    def __init__(self,a,i,knots=129,scale=1.,last_scale=1.):
        self.h=a.H[i]
        self.x=a.Z[i]
        self.s=a.S[i]
        self.w=abs(a.w[:4])
        self.r1=a.r1*scale+1e-6
        self.r3=a.r3*last_scale+1e-6
        self.p=softmax(a.zp[i])
        u=self.x.mean(0)
        u=u/norm(u)
        self.ax=self.x@u
        e=self.x-self.ax[:,None]*u
        self.en=norm(e,axis=1)
        self.gram=e@e.T
        r=self.r1
        t=np.linspace(-r,r,knots)
        self.step=t[1]-t[0]
        z=self.s[:,:,None]+self.ax[:,None,None]*t
        self.g=gelu(z)-gelu(self.s)[:,:,None]
        self.gp=ndtr(z)+z*np.exp(-.5*z*z)/np.sqrt(2*np.pi)
        rho=np.minimum(abs(t[1:]),abs(t[:-1]))
        rho[t[1:]*t[:-1]<=0]=0.
        self.rad=np.sqrt(np.maximum(0.,r*r-rho*rho))
        self.maxdev=self.fluctuation(np.eye(7))+2e-5
        assert self.maxdev.max()<1.

    def fluctuation(self,q):
        # Subtract the same shift (the central logit) on every class.
        q=q.copy()
        q[:,3]-=q.sum(1)
        B=self.gp[None]*q[:,:,None,None]
        # ||sum_j q_j g'_j e_j||^2 using the 7 x 7 Gram matrix.
        b=np.sqrt(np.maximum(0.,np.einsum('ijkt,jl,ilkt->ikt',B,self.gram,B))+1e-15)
        v=abs(np.einsum('ij,jkt->ikt',q,self.g))
        ferr=.798*self.step**2/8*(abs(q)@(self.ax**2))
        berr=.798*self.step/2*(abs(q)@(abs(self.ax)*self.en))
        rem=.399*(abs(q)@(self.en**2))
        eta=(np.maximum(v[:,:,1:],v[:,:,:-1])+ferr[:,None,None]+
               self.rad*(np.maximum(b[:,:,1:],b[:,:,:-1])+berr[:,None,None])+
               rem[:,None,None]*self.rad**2).max(2)
        proj=abs(q@self.h)
        proj[:,:4]+=eta
        return eta@self.w+self.r3*norm(proj,axis=1)+1e-10

    def upper(self,w):
        # Sign of pairwise expected action difference after multiplying
        # through by the common positive softmax denominator.
        q=self.p*(w+1e-8)
        m=self.maxdev
        slack=2e-5*abs(q).sum(1)
        remainder=np.maximum(q,0.)@(.5*np.exp(m)*m*m)
        return q.sum(1)+self.fluctuation(q)+slack+remainder+1e-9


def support(a,m,law,scale,last_scale):
    menu=np.zeros((2,360,3,3),bool)
    menu[:,:,:,0]=True
    high=0.
    rng=np.random.default_rng(191214)
    checks=0
    for i,t in enumerate(m['ids']):
        if t<120: continue
        row=Row(a,i,scale=scale,last_scale=last_scale)
        high=max(high,float(row.maxdev.max()))
        val=np.zeros((2,2,3,7))
        for j in range(2):
            wait=law['V'][t%4,j+1]*15/16
            cont=law['V'][t%4,j]*15/16
            val[:,j,0]=wait
            for k,s in enumerate((1,-1),1):
                x=np.clip(s*law['M']-m['cost'][i]+cont,-4,4)
                val[0,j,k]=x
                val[1,j,k]=law['beta']@x+float(law['alpha'])*x
        w=val[:,:,:,None,:]-val[:,:,None,:,:]
        up=row.upper(w.reshape(-1,7)).reshape(2,2,3,3)
        menu[:,t,1:,:]=(up>=0).all(3)
        # Compare analytical enclosure with direct nonlinear action comparisons.
        x=rng.normal(size=(8,4,768))
        x[0]=a.L-a.P
        x[1:5]=0.
        for k in range(4): x[k+1,k]=row.x.mean(0)
        x*=row.r1/norm(x,axis=(1,2))[:,None,None]
        y=rng.normal(size=(8,768))
        y[0]=a.l-a.p
        y[1:5]=np.eye(4,768)
        y*=row.r3/norm(y,axis=1)[:,None]
        z=gelu(row.s[None]+np.einsum('ij,bkj->bik',row.x,x))-gelu(row.s)[None]
        dz=y@row.h.T+np.einsum('bik,bk->bi',z,a.w[:4]+y[:,:4])
        dz-=dz[:,3:4].copy()
        assert (abs(dz)<=row.maxdev).all()
        comparisons=(row.p*np.exp(dz))@w.reshape(-1,7).T
        assert np.all(comparisons<=up.ravel())
        checks+=comparisons.size
        assert np.all(menu[:,t,1:].any(-1))
    return menu,high,checks


def terminal_only(path,pay,fee):
    amounts=[s*F(float(gross))-abs(s)*(F(float(cost))+fee)
             for s,(gross,cost) in zip(path,pay,strict=True)]
    v=F(0)
    for z in reversed(amounts):
        v=max(-4,min(4,z+F(15,16)*v))
    return sum(amounts),v


def scan(m,menu,original,lag,fee,value):
    valid=np.zeros(360,bool)
    valid[m['ids']]=m['label']>=0
    valid&=np.isfinite(m['pay'][:,lag]).all(1)
    days=[[F(0),F(0)] for _ in range(6)]
    n=amb=0
    for s in range(120,360,4):
        paths=[()]
        for j in range(4):
            paths=[p+(k,) for p in paths for k in (0,1,-1)
                   if menu[s+j,2-sum(map(abs,p)),k]]
        ref=tuple(map(int,original[s:s+4]))
        assert ref in paths
        if not valid[s:s+4].all(): continue
        n+=1
        if len(paths)<2: continue
        amb+=1
        pay=m['pay'][s:s+4,lag]
        base=value(ref,pay,fee)
        opts=[value(p,pay,fee) for p in paths]
        for k in (0,1):
            days[s//40-3][k]+=max(x[k] for x in opts)-base[k]
    upper=[sum(sorted(x)[:4]) for x in zip(*days)]
    return dict(hours=n,ambiguous=amb,days_with_possible_gain=sum(max(d)>0 for d in days),
                robust_upper=list(map(float,upper)))


def main(root,host):
    sys.path.insert(0,str(host))
    from archive import policy,PINS,forward
    from bound import value
    a=Archive(root/'WSP12/review/source')
    def read(name):
        p=root/name
        assert sha(p.read_bytes())==PINS[name]
        return dict(np.load(p,allow_pickle=False))
    m=read('R13/native/input/market.npz')
    law=read('WSP12/edit/market.npz')
    for k in ('M','V','alpha','beta'): law[k]=np.asarray(law[k],float)
    m['cost']=m['cost'].astype(float)
    raw,_=forward(m,[a.raw])
    res=[]
    for scale,last_scale in [(1.,1.),(2.,1.),(4.,1.),(1.,2.),(1.,4.),(1.,8.)]:
        menu,high,checks=support(a,m,law,scale,last_scale)
        scenarios=[]
        for j,y in enumerate([raw,law['beta']+law['alpha']*raw]):
            act=policy(m,law,y)[0]
            for lag,fee in itertools.product(range(3),(F(0),F(1,10),F(1,4),F(1,2))):
                d=scan(m,menu[j],act,lag,fee,value)
                t=scan(m,menu[j],act,lag,fee,terminal_only)
                assert d['robust_upper'][0]==t['robust_upper'][0]
                scenarios.append(dict(undivided_utility_upper=t['robust_upper'][1],
                    undivided_gain_days=t['days_with_possible_gain'],mode=['raw','fixed_affine'][j],
                    lag_ms=[1,250,1000][lag],fee=float(fee),**d))
        res.append(dict(checks=checks,first_scale=scale,last_scale=last_scale,r1=a.r1*scale+1e-6,r3=a.r3*last_scale+1e-6,max_centered_change=high,
                zero_upper=sum(d['robust_upper']==[0.,0.] and d['undivided_utility_upper']==0 for d in scenarios),scenarios=scenarios))
    return dict(source=sha(a.raw),bounds=res)


if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,allow_nan=False))
