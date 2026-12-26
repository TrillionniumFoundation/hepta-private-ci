"""Independent direct rational series and bisections, no assembly-engine calls."""
from fractions import Fraction as Q
import time
from exact_arithmetic import Invalid, ResourceLimit

BITS=80
SCALE=1<<BITS
ORDER=96
STEPS=96
CAPS={"exp_calls":256,"exp_terms":24576,"rounds":4096,"sqrt_probes":2048,
      "cubic_calls":64,"cubic_probes":6144,"log_calls":8,"log_probes":768}


class Reference:
    def __init__(self,deadline,emit):
        self.deadline=deadline;self.emit=emit
        self.counts={k:0 for k in CAPS}

    def tick(self,key):
        self.counts[key]+=1
        if self.counts[key]>CAPS[key]:raise ResourceLimit("Independent reference count: "+key)
        if time.monotonic()>self.deadline:raise ResourceLimit("Independent reference deadline")

    def q(self,x):
        if type(x) is not Q:raise Invalid("Reference requires Fraction")
        if max(abs(x.numerator).bit_length(),x.denominator.bit_length())>16384:
            raise ResourceLimit("Independent reference integer bits")
        return x

    def round(self,a,b):
        self.tick("rounds");self.q(a);self.q(b)
        if a>b:raise Invalid("Reference interval order")
        x,y=a*SCALE,b*SCALE
        return (Q(x.numerator//x.denominator,SCALE),
                Q(-((-y.numerator)//y.denominator),SCALE))

    def exp(self,x):
        self.q(x)
        if abs(x)>8:raise Invalid("Reference fixed exponential domain")
        self.tick("exp_calls")
        y=abs(x);term=total=Q(1)
        # Direct exact sum; unlike the vendor, no per-term dyadic rounding.
        for n in range(1,ORDER+1):
            self.tick("exp_terms")
            term=self.q(term*y/n);total=self.q(total+term)
        tail=self.q(term*y/(ORDER+1)/(1-y/Q(ORDER+2)))
        lo,hi=total,self.q(total+tail)
        if x<0:lo,hi=self.q(1/hi),self.q(1/lo)
        result=self.round(lo,hi)
        self.emit("reference_exp_return",input=x,exact_partial_sum=total,
                  exact_remainder_upper=tail,result=result,counts=dict(self.counts))
        return result

    def sqrt(self,x):
        self.q(x)
        if not 0<=x<=2:raise Invalid("Reference square-root domain")
        lo,hi=Q(0),max(Q(1),x)
        for n in range(STEPS):
            self.tick("sqrt_probes");mid=(lo+hi)/2;value=mid*mid
            self.emit("reference_sqrt_probe",iteration=n,input=x,low=lo,high=hi,
                      midpoint=mid,square=value)
            if value==x:lo=hi=mid;break
            if value<x:lo=mid
            else:hi=mid
        result=self.round(lo,hi)
        self.emit("reference_sqrt_return",input=x,result=result)
        return result

    def tanh_square(self,interval):
        lo,hi=interval
        if not Q(-4)<=lo<=hi<=Q(4):raise Invalid("Reference tanh-square domain")
        near=Q(0) if lo<=0<=hi else min(abs(lo),abs(hi))
        far=max(abs(lo),abs(hi))
        def single(x):
            if x==0:return (Q(0),Q(0))
            a,b=self.exp(2*x)
            return self.round(((a-1)/(a+1))**2,((b-1)/(b+1))**2)
        a,b=single(near),single(far)
        result=(a[0],b[1])
        self.emit("reference_tanh_square_return",input=interval,result=result)
        return result

    def cubic(self,rhs,rho,cubic):
        for x in (rhs,rho,cubic):self.q(x)
        if abs(rhs)>2 or rho<0 or cubic<0:raise Invalid("Reference cubic profile")
        self.tick("cubic_calls")
        # Independent fixed [-2,2] bracket rather than rhs/(1+rho).
        lo,hi=Q(-2),Q(2)
        for n in range(STEPS):
            self.tick("cubic_probes");mid=(lo+hi)/2
            value=self.q((1+rho)*mid+cubic*mid**3)
            self.emit("reference_cubic_probe",iteration=n,low=lo,high=hi,
                      midpoint=mid,value=value,rhs=rhs)
            if value==rhs:lo=hi=mid;break
            if value<rhs:lo=mid
            else:hi=mid
        result=self.round(lo,hi)
        self.emit("reference_cubic_return",rhs=rhs,rho=rho,cubic=cubic,result=result)
        return result

    def h1(self,children,p,coefficients):
        rho,cubic,amplitude=coefficients
        mean=sum((w*x for w,x in zip((1-p,p),children) if x is not None),Q())
        if p in (0,1):risk=(Q(0),Q(0))
        else:
            a,b=self.sqrt(p*(1-p));delta=children[1]-children[0]
            z=self.round(min(a*delta,b*delta),max(a*delta,b*delta))
            risk=self.tanh_square(z)
        rhs=self.round(mean-amplitude*risk[1],mean-amplitude*risk[0])
        a=self.cubic(rhs[0],rho,cubic);b=self.cubic(rhs[1],rho,cubic)
        result=(a[0],b[1])
        self.emit("reference_h1_return",children=children,p=p,coefficients=coefficients,result=result)
        return result

    def log_point(self,x):
        self.q(x)
        if not Q(1,1024)<=x<=8:raise Invalid("Reference positive log profile")
        self.tick("log_calls")
        lo,hi=Q(-8),Q(8)
        for n in range(STEPS):
            self.tick("log_probes");mid=(lo+hi)/2
            a,b=self.exp(mid)
            self.emit("reference_log_probe",iteration=n,input=x,low=lo,high=hi,
                      midpoint=mid,exp_interval=(a,b))
            if b<x:lo=mid
            elif a>x:hi=mid
            else:
                # exp'(t)>=exp(-8)>1/4096 on this fixed bracket.
                radius=4096*(b-a)
                lo=max(lo,mid-radius);hi=min(hi,mid+radius)
                break
        result=self.round(lo,hi)
        self.emit("reference_log_return",input=x,result=result)
        return result

    def pooled(self,values):
        terms=[self.exp(-4*x) for x in values]
        moment=self.round(sum(x[0] for x in terms)/2,sum(x[1] for x in terms)/2)
        a,b=self.log_point(moment[0]),self.log_point(moment[1])
        result=(-b[1]/4,-a[0]/4)
        self.emit("reference_pooled_return",values=values,moment=moment,result=result)
        return result
