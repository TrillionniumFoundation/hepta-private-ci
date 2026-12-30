"""Posted tariffs and one-bit feedback only. No environment, score or hidden-clock imports."""
from pathlib import Path
from hashlib import sha256
import math,os,sys
DEPS=Path(os.environ.get('AV_PERIOD_DEPS',Path(__file__).resolve().parent)).resolve()
sys.path.insert(0,str(DEPS))
if sha256((DEPS/'chooser_gate.py').read_bytes()).hexdigest()!='1323cda0cc181a330c2e642e743a17ea049002f4cf5ffefa480bb46192d2ebf0':
    raise ValueError('frozen chooser dependency')
import chooser_gate as g
Q,S,need=g.Q,g.S,g.need
BUDGET=48*256
PRIOR_VARIANCE=(20*256)**2
MAX={'icons':(28,35),'level':(15,19)}
MIN={'icons':(8,7),'level':(14,4)}
LOCAL={'icons':((8,28),(7,13)),'level':((14,15),(4,9))}
DISTANT={'icons':((8,28),(10,35)),'level':((14,15),(16,19))}
def activity(rule):return rule in ('raw','hard','safe')


class Level:
    """A fixed bounded integer identified by ordered Boolean comparisons with one possible lie."""
    def __init__(self,parent,arm):
        need(type(parent) is int and 0<=parent<128,'level parent')
        self.history=[]
        self.parent=parent
        self.arm=arm
        self.value=None
        self.gen=self.plan()
        self.ask=next(self.gen)
        self.lie_used=False

    def compare(self,k):
        if k==0:return True
        if k==128:return False
        x=yield k
        y=yield k
        if x==y:return x
        need(not self.lie_used,'repeated contradiction')
        self.lie_used=True
        return (yield k)

    def plan(self):
        lo,hi=0,128
        if self.arm:
            a,b=max(0,self.parent-1),min(128,self.parent+2)
            ok=yield from self.compare(a)
            after=yield from self.compare(b)
            if ok and not after:lo,hi=a,b
        while hi-lo>1:
            k=(lo+hi)//2
            if (yield from self.compare(k)):lo=k
            else:hi=k
        self.value=lo

    def next_query(self):return self.ask
    @property
    def calls(self):return len(self.history)
    def observe(self,bit):
        need(self.ask is not None and type(bit) in (int,bool) and bit in (0,1),'comparison')
        self.history.append((self.ask,int(bit)))
        try:self.ask=self.gen.send(int(bit))
        except StopIteration:self.ask=None

    def mapping(self):
        need(self.value is not None and self.ask is None,'early level handoff')
        need(sum((self.value>=k)!=a for k,a in self.history)<=1,'level certificate')
        return self.value


def launch(domain,parent,arm):
    return g.launch(parent,arm) if domain=='icons' else Level(parent,arm)


def local(domain,parent,child):
    return int(sum(x!=y for x,y in zip(parent,child))<=2) if domain=='icons' else int(abs(parent-child)<=1)


def range_after(domain,reference,parent,child):
    """Bounds after actual certification. No action replay. These bounds are used for any clock."""
    if domain=='icons' and reference==0:
        j=sum(min(6-i,1+sum(z<x for z in child[i+1:])) for i,x in enumerate(child[:-1]))
        return j+2,j+7
    return (LOCAL if local(domain,parent,child) else DISTANT)[domain][reference]


def posted_bound(quote):return quote[0]+quote[2],quote[1]+quote[3]
def full_time(domain,a,q,edit):return MAX[domain][a]*(q[3]+int(edit))+4*int(edit)
def service(quote,count):return posted_bound(quote)[0]*count[0],posted_bound(quote)[1]*count[1]


def penalty(variation):
    if not variation:return 0
    s=PRIOR_VARIANCE
    total=s+variation
    ratio=(400*total+s-1)//s
    k=(ratio-1).bit_length()
    return math.isqrt((7*k*total+9)//10)+1


class Ledger:
    """The one-step certificate takes only paid costs and admissible ranges."""
    def __init__(self,budget=BUDGET):
        need(type(budget) is int and budget>=0,'reserve')
        self.budget=budget
        self.lower=self.twice=self.variation=0

    @property
    def available(self):return self.budget+self.lower

    def reserve(self,baseline_lower,alternative_upper,base_overhead,alternative_overhead):
        charge=max(base_overhead,alternative_upper-baseline_lower+alternative_overhead)
        return self.available>=charge

    def settle(self,current,metered_overhead,intervened,offer,interval=None):
        """No sample from the unused alternative; whether a trial was free-randomized is public."""
        if intervened or offer:
            l,u=interval
            need(0<=l<=u,'post-certificate')
            if not intervened:need(l<=current<=u,'baseline consistency')
        lower=(l-current if intervened else 0)-metered_overhead
        self.lower+=lower
        if offer:
            self.twice+=(l+u-2*current if intervened else 2*current-l-u)-2*metered_overhead
            self.variation+=(u-l)**2
            self.lower=max(self.lower,(self.twice-penalty(self.variation))//2)
        else:self.twice+=2*lower
        return self.lower


def constant(w):return (0,0,0,0,w*(S//Q))
def update(w,i):return (i,i,S//8,0,7*w*(S//(8*Q)))
ZERO=(0,)*20


class Features:
    """Eight directly rewritten Q38 scalars. Only committed features survive an epoch."""
    def __init__(self,domain,engine):
        self.engine=engine
        init=(18,18,23,10) if domain=='icons' else (15,15,18,7)
        words=(Q//4,3*Q//4)+tuple(n*Q//40 for n in init)+(Q//2,Q//2)
        self.rows=tuple(constant(w) for w in words)+((0,)*5,)*12

    def read(self):
        a,r=self.engine.step((0,)*32,self.rows,ZERO)
        need(not any(r) and not any(a[8:]),'feature read')
        return tuple(a[:8])

    def rewrite(self,w,values):
        x=[0]*32
        blocks=[constant(v) for v in w]
        for i,v in values:
            need(0<=v<=Q,'feature update')
            x[i]=v
            blocks[i]=update(w[i],i)
        a,r=self.engine.step(tuple(x),tuple(blocks)+((0,)*5,)*12,ZERO)
        for i,v in values:
            need(8*a[i]<=7*w[i]+v<8*(a[i]+1),'Q38 blend')
        return tuple(a[:8])

    def observe_price(self,w,a,q,cost):
        low,high=posted_bound(q)
        f=(cost-low)*Q//(high-low) if high!=low else Q//2
        return self.rewrite(w,[(6+a,f)])

    def commit(self,w,base,arm,y,n):
        w=self.rewrite(w,[(base,y*Q),(2+2*arm+y,n*Q//40)])
        new=tuple(constant(v) for v in w)+((0,)*5,)*12
        changed=sum(k!=j for k,j in zip(new,self.rows))
        self.rows=new
        return changed


def estimate(w,base,a,q):
    lo,hi=posted_bound(q)
    rate=(lo+1)*Q+(hi-lo)*w[6+a]
    p=w[base]
    length=(Q-p)*w[2+2*a]+p*w[3+2*a]
    return rate*length  # common positive scale 40/Q**3 omitted


class Paid:
    def __init__(self,domain,parent,rule,coin=None,engine=None,budget=BUDGET):
        need(rule in ('raw','hard','safe','dominance','prior','transfer','restart','majority'),'rule')
        need(domain in MAX,'domain')
        self.domain=domain
        self.parent=g.valid(parent) if domain=='icons' else parent
        self.base=1
        self.rule=rule
        self.coin=coin
        self.ledger=Ledger(budget)
        self.features=Features(domain,engine if engine is not None else g.h.CarryAssembly()) if activity(rule) else None
        self.t=self.ones=0
        self.closed=None
        self.trial=None
        self.fixed=False

    def begin(self,quotes,deadline):
        need(self.trial is None and self.closed is None,'settle first')
        need(type(deadline) is int and deadline>0 and len(quotes)==2 and
             all(len(q)==4 and all(type(v) is int for v in q) and
             0<=q[0]<=q[1] and 0<q[2]<=q[3] for q in quotes),'tariff')
        d,b,r=self.domain,self.base,self.rule
        a=1-b
        self.offer=False
        self.risk_skip=self.time_skip=0
        self.fee=self.time=self.over=0
        self.quotes=tuple(tuple(x) for x in quotes)
        self.deadline=deadline
        if full_time(d,b,quotes[b],False)>deadline:
            self.closed='baseline_not_guaranteed'
            return None
        protected=r in ('hard','safe')
        if protected and self.ledger.available<4+MAX[d][b]:
            self.fixed=True
        self.on=activity(r) and not self.fixed and full_time(d,b,quotes[b],True)<=deadline
        self.w=None
        floor=posted_bound(quotes[b])[0]*MIN[d][b]
        ceil=posted_bound(quotes[a])[1]*MAX[d][a]
        if protected and self.on:
            if not self.ledger.reserve(floor,ceil,4+MAX[d][b],4+MAX[d][a]):
                self.risk_skip=1
                self.on=False
            elif full_time(d,a,quotes[a],True)>deadline:
                self.time_skip=1
                self.on=False
        if self.on:
            self.w=self.features.read()
            self.over=2
            proposal=a if estimate(self.w,b,a,quotes[a])<estimate(self.w,b,b,quotes[b]) else b
        elif r=='dominance':proposal=a if ceil<floor else b
        elif r=='majority':proposal=int(2*self.ones>=self.t)
        elif r in ('restart','transfer'):proposal=int(r=='transfer')
        else:
            proposal=b
            self.time_skip=int(activity(r) and not self.fixed and not self.risk_skip)
        if proposal!=b:
            if full_time(d,a,quotes[a],self.on)>deadline:
                self.time_skip=1
                proposal=b
            elif protected and not self.ledger.reserve(floor,ceil,4+MAX[d][b],4+MAX[d][a]):
                self.risk_skip=1
                proposal=b
            elif r=='safe':
                self.offer=True
                proposal=a if self.coin.randrange(2) else b
        self.arm=proposal
        self.trial=launch(d,self.parent,self.arm)
        return self.arm

    def next_query(self):
        need(self.closed is None and self.trial is not None,'closed')
        return self.trial.next_query()

    def observe(self,bit,fee,time):
        need(self.trial is not None and self.closed is None and self.next_query() is not None,'no pending query')
        need(type(fee) is int and type(time) is int and fee>=0 and time>0,'actual meter')
        self.fee+=fee
        self.time+=time
        lo,hi,tlo,thi=q=self.quotes[self.arm]
        if not (lo<=fee<=hi and tlo<=time<=thi):
            self.closed='tariff_breach'
            return False
        try:self.trial.observe(bit)
        except (ValueError,ArithmeticError):
            self.closed='incompatible_bits'
            return False
        if self.on:
            self.w=self.features.observe_price(self.w,self.arm,q,fee+time)
            self.over+=1
        return True

    def finish(self):
        need(self.closed is None and self.trial is not None and self.next_query() is None,'needs certificate')
        d,b,a=self.domain,self.base,self.arm
        child=self.trial.mapping()
        if d=='icons':need(self.trial.candidate_count()==1,'assignment')
        n=self.trial.calls
        y=local(d,self.parent,child)
        need(MIN[d][a]<=n<=MAX[d][a],'public call bound')
        writes=0
        if self.on:
            self.over+=2
            need(self.over==4+n,'charges')
        need(self.time+self.over<=self.deadline,'deadline')
        bounds=service(self.quotes[b],range_after(d,b,self.parent,child))
        self.ledger.settle(self.fee+self.time,self.over,a!=b,self.offer,bounds)
        if self.rule in ('hard','safe'):need(self.ledger.available>=0,'release account')
        if self.on:writes=self.features.commit(self.w,b,a,y,n)
        out=dict(arm=a,baseline=b,queries=n,local=y,fee=self.fee,time=self.time+self.over,
          extra=self.over,offer=int(self.offer),changed=int(a!=b),writes=writes,
          risk_skip=self.risk_skip,time_skip=self.time_skip,frozen=int(self.fixed),
          lower=self.ledger.lower)
        self.parent=child
        self.t+=1
        self.ones+=y
        self.base=y
        self.trial=None
        return out
