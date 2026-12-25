"""Compensating time-zero fees on a fixed six-tariff policy under nonlinear recursive prices."""
import numpy as np
from optional_motion import U,V,BASE,Price,require
from late_eval import root,PRICES,optional


def slope(x,b):
    z=x-.6
    return 1.-b*z/np.hypot(z,.35)


class Fee:
    """Keep all continuation values fixed. Reprice only date zero and the outer lottery."""
    def __init__(self,price,rules):
        p=self.p=price
        self.y=p.y[0,:,:,0]
        follow=[]
        for f,r in zip(PRICES,rules,strict=True):
            buy,offer=r["optional"]
            a,b=p.choices(f/256.)
            best=np.where(buy,p.pool(np.where(offer,b,a)),p.close)
            layer=U(V(best,p.b2),p.before)
            one=V((p.early+2.*p.step(layer))/3.,p.b1)
            follow.append(3.*p.root(U(one,p.r0)))
        self.future=np.stack(follow)
        self.current,gradient=self.value(0.,True)
        self.gradient=gradient
        require(abs(self.current-root(optional(p,rules))).max()<5.e-11 and
                np.all((gradient<0.)&np.isfinite(gradient)),"fee")

    def value(self,fee,grad=False):
        p=self.p
        x=self.y-np.asarray(fee).reshape(-1,1)
        q=p.g[0](U(x,p.b[:,0]))
        v=V((self.future+q)/4.,p.b0)
        ans=V((U(v,BASE)@p.g[0].prob).mean(0),BASE)
        if grad:
            weight=slope(v,BASE)/slope(v,p.b0)
            local=p.g[0](slope(x,p.b[:,0]))
            deriv=-((weight*local)@p.g[0].prob).mean(0)/(4.*slope(ans,BASE))
            return ans,deriv
        return ans

    def solve(self,target):
        target=np.asarray(target)
        lo=-np.ones_like(self.current)
        hi=-lo
        for _ in range(20):
            m=self.value(lo)<target
            n=self.value(hi)>target
            if not (m|n).any():
                break
            lo[m]*=2.
            hi[n]*=2.
        else:
            raise ArithmeticError("unbounded fee")
        for _ in range(48):
            mid=(lo+hi)*.5
            feasible=self.value(mid)>=target
            lo,hi=np.where(feasible,mid,lo),np.where(feasible,hi,mid)
        fee=.5*(lo+hi)
        residual=abs(self.value(fee)-target)
        require(residual.max()<2.e-10 and
                ((fee*(self.current-target))>=-1.e-18).all(),"compensator")
        return fee,float(residual.max())

    def compare(self,rules,s,w):
        p=self.p
        fees=np.linspace(-.5,.5,len(self.current))
        y=p.y.copy()
        y[:,:,:,0]-=fees[:,None]
        external=root(optional(Price(s,y,w,"recursive"),rules))
        gap=float(abs(external-self.value(fees)).max())
        h=1.e-5
        error=float(abs((self.value(h)-self.value(-h))/(2.*h)-self.gradient).max())
        require(gap<1.e-10 and error<2.e-7,"independent repricing")
        return gap,error
