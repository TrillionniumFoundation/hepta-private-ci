"""All single-write deletion signs with endogenous future threshold crossings."""
from dataclasses import dataclass
from fractions import Fraction as F

from event_data import Q,fixed
from write_adjoint import Metric,forecast,sign,Forward
from replay import same


@dataclass
class Task:
    x:list
    memory:list
    trace:list
    calendar:list
    residual:list
    metric:Metric
    radius:int
    positions:list


def prepare(x,truth,start,end,train_end,radius,tau,weights):
    if not (0<start<end<=len(x)-4 and radius>=0 and tau in (1,3,7,15)):
        raise ValueError("grid")
    metric=Metric(x,truth,train_end,weights,tau)
    memory,trace,calendar=[x[0]],[x[0]],[1]
    for v in x[1:end]:
        chosen=int(abs(v-memory[-1])>radius)
        memory.append(v if chosen else memory[-1])
        n=tau*trace[-1]+memory[-1]
        trace.append(sign(n)*(abs(n)//(tau+1)))
        calendar.append(chosen)
    residual=[metric.residual(i,forecast(x[i],memory[i],trace[i],weights)) for i in range(end)]
    return Task(x[:end],memory,trace,calendar,residual,metric,radius,
                [t for t in range(start,end) if calendar[t]])


class Crossings:
    """Earliest strict exit from an inclusive interval; suffix query in O(log n)."""
    def __init__(self,x):
        self.n=len(x)
        self.size=1<<(self.n-1).bit_length()
        pad=self.size-self.n
        self.low=[0]*self.size+list(x)+[max(x)]*pad
        self.high=[0]*self.size+list(x)+[min(x)]*pad
        for k in range(self.size-1,0,-1):
            self.low[k]=min(self.low[2*k],self.low[2*k+1])
            self.high[k]=max(self.high[2*k],self.high[2*k+1])

    def next(self,start,m,r):
        if start>=self.n:
            return self.n
        low,high=m-r,m+r
        k=self.size+start
        while k:
            if k%2==1:
                if self.low[k]<low or self.high[k]>high:
                    while k<self.size:
                        k*=2
                        if self.low[k]>=low and self.high[k]<=high:
                            k+=1
                    return k-self.size
                k+=1
                if k&(k-1)==0:
                    return self.n
            k//=2
        return self.n


def hold(row,metric,r,base,shift):
    # row = (constant, s, m, s*s, s*m, m*m), denominator 2**shift.
    # First change coordinates to the current memory displacement.
    c,s,u,a,b,g=row
    c+=base*(u+base*g)
    s+=b*base
    u+=2*g*base
    for (l,h),res in zip(metric.coeff,r,strict=True):
        s+=(2*res*l)<<shift
        u+=(2*res*h)<<shift
        a+=(l*l)<<shift
        b+=(2*l*h)<<shift
        g+=(h*h)<<shift
    tau=metric.tau
    k=tau+1
    c,s,u,a,b,g=(c*k*k,s*k*tau,s*k+u*k*k,a*tau*tau,2*a*tau+b*k*tau,a+b*k+g*k*k)
    # Convert the displacement back to the absolute held value.
    return c+base*(g*base-u),s-b*base,u-2*g*base,a,b,g


def restrict(row,m):
    c,s,u,a,b,g=row
    return c+m*(u+g*m),s+b*m,a


def jump(i,j,m,hist,suffix,prefix,power,bits):
    # Include [i,j) at fixed m. From j on, replace the never-write value
    # by the result of writing x[j] and continuing under the same threshold.
    c,s,a=restrict(hist[i],m)
    if j==len(hist)-1:
        return c,s,a
    length=j-i
    t=power[length]
    scale=bits*length
    discounted=(prefix[j]-t*prefix[i])>>(bits*i)
    q=((m<<scale)-m*t)-discounted
    cc,ss,aa=restrict(hist[j],m)
    v,w,z=suffix[j]
    v,w,z=v-cc,w-ss,z-aa
    return (c+(v<<(2*scale))+q*((w<<scale)+z*q),
            s+t*((w<<scale)+2*z*q), a+z*t*t)


def indexed(task):
    """Return numerator, power-of-two denominator shift, error bound and call delta."""
    if not task.positions:
        return {}
    start=task.positions[0]
    metric=task.metric
    x,mem=task.x[start:],task.memory[start:]
    end=len(x)
    tree=Crossings(x)
    tau=metric.tau
    bits=tau.bit_length()
    if (1<<bits)!=tau+1:
        raise ValueError("dyadic clock only")
    size=max(max(x),task.memory[start-1])-min(min(x),task.memory[start-1])
    prefix=[0]
    power=[1]
    for i,m in enumerate(mem):
        prefix.append(tau*prefix[-1]+(m<<(bits*i)))
        power.append(tau*power[-1])
    hist=[(0,)*6]*(end+1)
    suffix=[(0,)*3]*(end+1)
    writes=[0]*(end+1)
    base_count=bound=0
    found={}
    constant=sum(e*(2*size*(abs(l)+abs(h))+e) for (l,h),e in zip(metric.coeff,metric.eps,strict=True))
    e0,e1=metric.eps
    for i in range(end-1,-1,-1):
        t=i+start
        row=task.residual[t]
        bound+=constant+2*(e0*abs(row[0])+e1*abs(row[1]))
        shift=2*bits*(end-i)
        hist[i]=hold(hist[i+1],metric,row,mem[i],shift-2*bits)
        j=tree.next(i+1,x[i],task.radius)
        suffix[i]=jump(i,j,x[i],hist,suffix,prefix,power,bits)
        writes[i]=1+writes[j]
        if task.calendar[t]:
            base_count+=1
            old=task.memory[t-1]
            j=tree.next(i+1,old,task.radius)
            # At a genuine write, making that write is the baseline.
            if suffix[i][0]!=0 or writes[i]!=base_count:
                raise ValueError("baseline suffix")
            delta=2*(writes[j]-base_count)
            result=jump(i,j,old,hist,suffix,prefix,power,bits)[0]
            numerator=metric.factor*result+((delta*metric.unit)<<shift)
            found[t]=(numerator,shift,metric.factor*bound,delta)
    return found


def replay(task,t,check=None):
    """One exact state rollout. Optionally verify the smooth polynomial too."""
    metric=task.metric
    v=task.x
    m,z=task.memory[t-1],task.trace[t-1]
    tau=metric.tau
    (c,b,g),(f,h,k)=metric.weights
    d=metric.d
    target=metric.targets
    score=calls=0
    if check is not None:
        forward=Forward()
    for i in range(t,len(v)):
        x=v[i]
        action=i>t and abs(x-m)>task.radius
        if action:
            m=x
        n=tau*z+m
        z=n//(tau+1) if n>=0 else -((-n)//(tau+1))
        calls+=2*(action-task.calendar[i])
        p=x+fixed(Q*c+(x-z)*b+(x-m)*g,Q)
        q=x+fixed(Q*f+(x-z)*h+(x-m)*k,Q)
        r,s=task.residual[i]
        y=(p*d-target[i+1])*Q
        w=(q*d-target[i+4])*Q
        score+=(y-r)*(y+r)+(w-s)*(w+s)
        if check is not None:
            forward.push(metric,(r,s),m-task.memory[i],z-task.trace[i],(y-r,w-s))
    exact=metric.factor*score+metric.unit*calls
    if check is not None:
        num,shift,bound,count=check
        same(calls,count,"policy-induced cost")
        linear=F(forward.first,forward.d)
        curvature=F(forward.second,forward.d**2)
        same(forward.finish(metric,linear,curvature,calls,exact),F(num,1<<shift),"responsive polynomial")
        if abs(num-(exact<<shift))>bound<<shift:
            raise ValueError("a priori bound")
    return exact,calls


def naive(task):
    return [sign(replay(task,t)[0]) for t in task.positions]


def fast(task):
    index=indexed(task)
    result=[]
    for t in task.positions:
        numerator,shift,error,_=index[t]
        if abs(numerator)<=error<<shift:
            numerator=replay(task,t)[0]
        result.append(sign(numerator))
    return result
