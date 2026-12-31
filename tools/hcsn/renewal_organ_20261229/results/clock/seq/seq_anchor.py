"""Frozen reference and adaptive stratified gate. No raw data source or labels."""
from seq_e import Hia,Q,TABLE,MAX_N,check,integer,step
MIX=-1
DEN=131072
# 4/8 at 33/32, plus four rescue stakes. All factors are positive dyadics.
STAKES=(264,264,264,264,256,128,64,16)

def factors(engine):
    loss={}
    for k in (0,1,2):
        for r in range(k+1):
            v=tuple(DEN+(8*k-256*r)*p for p in STAKES)
            if engine and k:
                actual=tuple(engine.call('retain',2*r//k,p*k//2)for p in STAKES)
                check(actual==v,'loss weights')
                v=actual
            loss[k,r]=v
    return loss

def limits(j):
    H=20*j*(j+1)
    T=8*H
    b=T.bit_length()-1
    return H,b,((T<<57)+(1<<b)-1)>>b

class Cell:
    def __init__(self):
        self.state=((Q,0),)*8
        self.count=0
        self.hit=None

class Audit:
    """One predeclared audit. Every pair contains 2 episodes, each mask has two bits."""
    def __init__(self,j,weights,relative,engine=None,mode='python'):
        self.j=integer(j)
        self.weights=tuple(map(integer,weights))
        check(self.j>=1 and self.weights and min(self.weights)>0 and type(relative)is bool)
        check(mode in ('python','full','edge'))
        check(mode=='python'or isinstance(engine,Hia),'vm')
        self.h=engine if mode!='python'else None
        self.mode=mode
        if self.h:check(self.h.table==TABLE,'HIA factors')
        self.gtab=self.h.table if self.h else TABLE
        self.loss=factors(self.h)
        self.H,self.b,self.t=limits(self.j)
        self.relative=relative
        self.gains=[Cell() for _ in range(3)]
        self.keep=[[Cell()for _ in range(3)]for _ in self.weights]
        self.n=self.mix=self.skip=self.logical=self.unique=self.vm=self.neutral=0
        self.by_group=[0]*len(self.weights)
        self.supplement=[0]*len(self.weights)
        self.passed=False
    def recommend(self):
        if self.passed:return None
        if any(c.hit is None for c in self.gains):return MIX
        return min((self.by_group[i],i)for i,row in enumerate(self.keep)
                   if any(c.hit is None for c in row))[1]
    def need(self,route,k,refs):
        if route==MIX and any(c.hit is None for c in self.gains):return True
        return any(c.hit is None and(not self.relative or m!=0)
                   for c,m in zip(self.keep[k],refs))
    def advance(self,route,k,refs,candidate):
        route=integer(route);k=integer(k)
        check(not self.passed and self.n<MAX_N and
              0<=k<len(self.weights) and route in (MIX,k),'group or horizon')
        refs=tuple(map(integer,refs))
        check(len(refs)==3 and min(refs)>=0 and max(refs)<4,'references')
        if candidate is None:
            check(not self.need(route,k,refs),'candidate required')
        else:
            candidate=integer(candidate)
            check(0<=candidate<4,'candidate mask')
        actions=[]
        if route==MIX:
            for c,m in zip(self.gains,refs):
                if c.hit is None:
                    z=candidate.bit_count()-m.bit_count()
                    actions.append((c,self.gtab[0,z]))
        for c,m in zip(self.keep[k],refs):
            if c.hit is None:
                trials=m.bit_count()if self.relative else 2
                bad=(m&~candidate).bit_count()if trials else 0
                actions.append((c,self.loss[trials,bad]))
        # Share a product only if the exact normalized states and all factors match.
        neutral=0
        cache={}
        updates=[]
        vm=0
        for c,f in actions:
            if f[0]==DEN and min(f)==max(f):
                neutral+=1
                new,hit=c.state,False
            else:
                key=(c.state,f)
                if key not in cache:
                    result=step(c.state,f,self.b,self.t)
                    if self.h and(self.mode=='full' or result[2] or self.n%4096==0):
                        native=step(c.state,f,self.b,self.t,self.h)
                        check(native==result,'HIA update')
                        result=native
                        vm+=1
                    cache[key]=result
                new,_,hit=cache[key]
            updates.append((c,new,hit))
        self.n+=1
        self.mix+=int(route==MIX)
        self.skip+=int(candidate is None)
        self.by_group[k]+=1
        self.supplement[k]+=int(route!=MIX)
        self.logical+=len(actions)
        self.neutral+=neutral
        self.unique+=len(cache)
        self.vm+=vm
        for c,new,hit in updates:
            c.state=new
            c.count+=1
            if hit:c.hit=self.n
        self.passed=all(c.hit for c in self.gains)and all(c.hit for row in self.keep for c in row)
        return self.passed
    def report(self):
        return dict(j=self.j,threshold=self.H,relative=self.relative,n=self.n,mix=self.mix,
            pairs_by_group=list(self.by_group),supplement=list(self.supplement),
            gain_at=[c.hit for c in self.gains],loss_at=[[c.hit for c in row]for row in self.keep],
            passed=self.passed,skipped_candidate=self.skip,candidate_pairs=self.n-self.skip,
            logical=self.logical,neutral=self.neutral,unique_updates=self.unique,
            vm_updates=self.vm,mode=self.mode)

class Book:
    """Ordered replay reducer. The caller owns an append-only, unique, durable event log.
    Candidate and reference IDs must be stable frozen version commitments.
    """
    def __init__(self,parent,mother,strong,weights,relative=True,engine=None,mode='python'):
        self.versions=[parent,mother,strong]
        self.weights=tuple(weights)
        self.relative=relative
        self.engine=engine
        self.mode=mode
        self.seen=set()
        self.j=0
        self.pending=self.gate=self.candidate=None
        self.live=False
    def open(self,candidate):
        check(not self.live and self.pending is None and type(candidate)is str and candidate,
              'open candidate')
        self.gate=Audit(self.j+1,self.weights,self.relative,self.engine,self.mode)
        self.j+=1
        self.candidate=candidate
        self.live=True
    def reserve(self,uid,route):
        uid=integer(uid);route=integer(route)
        check(self.live and self.pending is None and 0<=uid and uid not in self.seen and
              MIX<=route<len(self.weights) and self.gate.n<MAX_N,'reused or open unit')
        self.seen.add(uid)
        self.pending=(uid,route)
    def observe(self,uid,k,p,a,s,c):
        uid=integer(uid)
        check(self.live and self.pending and self.pending[0]==uid,'reservation')
        accepted=self.gate.advance(self.pending[1],k,(p,a,s),c)
        self.pending=None
        if accepted:
            self.versions[0]=self.candidate
            self.live=False
        return accepted
    def decline(self):
        check(self.live,'candidate closed')
        self.live=False
        self.pending=None
    def apply(self,op,*payload):
        check(op in ('open','reserve','observe','decline'),'op')
        return getattr(self,op)(*payload)
