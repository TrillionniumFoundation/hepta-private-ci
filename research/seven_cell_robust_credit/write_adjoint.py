"""One reverse pass for all isolated writes on a fixed future write calendar."""
from fractions import Fraction as F
from event_data import Q,fixed
from event_fit import HORIZONS,Targets
from replay import same


def forecast(v,m,z,weights):
    return [v+fixed(c*Q+(v-z)*b+(v-m)*g,Q) for c,b,g in weights]


def sign(x):
    return (x>0)-(x<0)


class Metric:
    """Integral score numerators. The targets keep their original rational values."""
    def __init__(self,x,truth,train_end,weights,tau):
        target=Targets(truth)
        self.d,self.targets=target.d,target.v
        self.weights=weights
        self.n=train_end-4
        self.a0=sum((x[i]*target.d-target.v[i+h])**2 for i in range(self.n) for h in HORIZONS)
        if self.a0<=0 or self.n<=0:
            raise ValueError("training normalizer")
        self.scale=F(self.a0,4*self.n*(Q*target.d)**2)
        self.factor=200*self.n
        self.unit=self.a0*Q**2
        self.den=200*self.unit
        self.tau=tau
        # A common numerator multiplies a Q24 forecast by Q*d.
        self.coeff=[(-b*self.d,-g*self.d) for _,b,g in weights]
        self.eps=[self.d*(Q+2*(tau+1)*abs(b)) for _,b,_ in weights]

    def residual(self,i,prediction):
        return tuple((p*self.d-self.targets[i+h])*Q for p,h in zip(prediction,HORIZONS,strict=True))


def reverse(metric,residual,calendar,start,end):
    """Evaluate the continuous difference around actual quantized predictions.

    At each point s is the incoming trace displacement, u the current memory
    displacement. At the next point u persists only in the absence of a write.
    Keep coefficients of s, u, s*s, s*u and u*u, respectively.
    """
    a=F(metric.tau,metric.tau+1)
    b=1-a
    cs=cu=ss=su=uu=F(0)
    radius=0
    rows={}
    for t in range(end-1,start-1,-1):
        if t+1<end and calendar[t+1]:
            cu=su=uu=F(0)
        for (left,right),r,eps in zip(metric.coeff,residual[t],metric.eps,strict=True):
            cs+=2*r*left
            cu+=2*r*right
            ss+=left**2
            su+=2*left*right
            uu+=right**2
            radius+=eps*(2*abs(r)+eps)
        cs,cu,ss,su,uu=(cs*a,cs*b+cu,ss*a*a,2*ss*a*b+su*a,ss*b*b+su*b+uu)
        if calendar[t]:
            rows[t]=(cu,uu,radius)
    return rows


def value(metric,row,dm,remaining):
    linear,quadratic,constant=row
    linear*=dm
    curvature=quadratic*dm**2
    # Every future held displacement and trace displacement has magnitude <= |dm|.
    extra=sum(2*eps*(abs(l)+abs(r))*abs(dm) for eps,(l,r) in zip(metric.eps,metric.coeff,strict=True))
    error=metric.factor*(constant+remaining*extra)
    return linear,curvature,metric.factor*(linear+curvature)-2*metric.unit,error


class Forward:
    """Exact rational forward check using a shared power denominator per step."""
    def __init__(self):
        self.s=0
        self.d=1
        self.first=0
        self.second=0
        self.error=0

    def push(self,metric,residual,dm,dz,actual):
        k=metric.tau+1
        self.s=metric.tau*self.s+dm*self.d
        self.d*=k
        d=self.d
        self.first*=k
        self.second*=k*k
        if abs(d*dz-self.s)>2*k*d:
            raise ValueError("trace truncation")
        for (a,b),r,g,eps in zip(metric.coeff,residual,actual,metric.eps,strict=True):
            step=a*self.s+b*dm*d
            if abs(g*d-step)>eps*d:
                raise ValueError("readout rounding")
            self.first+=2*r*step
            self.second+=step**2
            self.error+=eps*(2*abs(r+g)+eps)

    def finish(self,metric,linear,curvature,calls,exact):
        same(self.first,linear*self.d,"adjoint linear term")
        same(self.second,curvature*self.d**2,"adjoint quadratic term")
        estimate=metric.factor*(linear+curvature)+metric.unit*calls
        if abs(exact-estimate)>metric.factor*self.error:
            raise ValueError("post-intervention error")
        return estimate
