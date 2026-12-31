"""Finite distortion editing with a persistent memory of which policy values preserve successes."""
from pathlib import Path
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib,json,runpy,sys,itertools,tempfile
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def need(q):
    if not q:raise ValueError("policy proof")
def pin(name,h):
    p=P/name
    need(p.is_file()and not p.is_symlink()and sha(p.read_bytes())==h)
    return p
run=runpy.run_path(str(pin("history_av_id_run.py","5d65908e0052c0994bdfc991e3833ce155c5e2693eb39b90ac9c022450864a0c")))
meta=json.loads(pin("history_av_policy_hia.json","7d67ab249e4ac574da2d8a91a9dbbc8c74171498b52f753b5bc975d24641cb3d").read_bytes())
kernel=runpy.run_path(str(pin("history_av_policy_hia.py",meta["builder"])))
np=run["np"]
model=run["model"]
tap=run["tap"]
OLD=run["OLD"]
GRID=kernel["SCALE"]
FULL=(1<<(GRID+1))-1

@dataclass(frozen=True)
class Signals:
    curve:tuple
    cost:tuple
    dots:tuple
    data:object
def signals(z):
    u,v=model["views"](z,1)
    score=tuple(tap["signed"](u,y)for y in v)
    rounded=tuple(round(max(0,s)*255)for s in score)
    cost=tuple(GRID-int(max(0,s)*GRID)for s in score)
    return Signals(rounded,cost,model["direction"](z),z)

@dataclass(frozen=True)
class Read:
    lower:int
    upper:int
    original:int
    chosen:int
    def active(self,w):return self.lower<=w<=self.upper
    def decision(self,w):return self.chosen if self.active(w)else self.original
    def mask(self):
        if self.lower>self.upper:return 0
        return (1<<(self.upper+1))-(1<<self.lower)
def cut(s,q):
    lower=max(min(s.cost),min(q.cost))+1
    k=tuple(map(min,s.cost,q.cost))
    sign=tuple(model["sign"](d)for d in q.dots)
    upper=GRID
    for i,b in enumerate(k):
        if abs(i-4)<2 or not sign[i]:upper=min(upper,b)
        for j in range(i):
            if i-j>2 or sign[i]!=sign[j]:upper=min(upper,max(b,k[j]))
    turn=sign[k.index(min(k))]if lower<=upper else sign[4]
    return Read(lower,upper,sign[4],turn)

def election(s,q,w):
    if min(s.cost)>=w or min(q.cost)>=w:return 1,OLD
    ids=[j for j,(a,b)in enumerate(zip(s.cost,q.cost))if min(a,b)<w]
    if any(abs(i-4)<2 for i in ids):return 2,OLD
    if max(ids)-min(ids)>2:return 3,OLD
    signs={model["sign"](q.dots[i])for i in ids}
    if 0 in signs or len(signs)!=1:return 4,OLD
    return 0,tuple(max(1,g)**2 if i in ids else 0 for i,g in enumerate(s.curve))
def verify_interval(s,q,r):
    breaks=sorted({0,GRID+1,*[v+1 for v in s.cost+q.cost]})
    for a,b in zip(breaks,breaks[1:]):
        status,w=election(s,q,a)
        need((status==0)==r.active(a)==r.active(b-1))
        need(model["read"](q.dots,w)==r.decision(a)==r.decision(b-1))
    return len(breaks)-1

class Device:
    def __init__(self,lib):
        self.m=kernel["load"](lib,meta)
        self.output=run["Link"](self.m)
        self.reg=bytearray((0,0))
        self.trials=self.mixed=0
    def set(self,w):
        need(type(w)is int and 0<=w<=GRID)
        self.reg[:]=w.to_bytes(2,"little")
    def emit(self,s,q,r):
        w=int.from_bytes(self.reg,"little")
        a=[self.m.cut(w,x,y,g)for x,y,g in zip(s.cost,q.cost,s.curve)]
        alive=min(s.cost)<w and min(q.cost)<w
        mask=sum(1<<i for i,x in enumerate(a)if x)if alive else 0
        pos=sum(1<<i for i,x in enumerate(q.dots)if x>0)
        neg=sum(1<<i for i,x in enumerate(q.dots)if x<0)
        decision=self.m.certify(mask,pos,neg)
        values=tuple(a) if not decision else OLD
        need((decision,values)==election(s,q,w))
        self.trials+=1
        if not decision:self.mixed+=1
        try:
            self.output.weights[:]=model["field"](values)
            d=self.output.mix(q.data)
            need(d==sum(x*y for x,y in zip(q.dots,values)))
        finally:
            self.output.weights[:]=model["field"](OLD)
        need(self.output.mix(q.data)==q.dots[4])
        need(r.active(w)==(decision==0) and r.decision(w)==model["sign"](d))
        return model["sign"](d)

@dataclass(frozen=True)
class Trial:
    rule:Read
    teacher:int
    kind:str
    def successful(self):
        k=self.rule
        return ((FULL^k.mask())if k.original==self.teacher else 0)|(k.mask()if k.chosen==self.teacher else 0)
    def ok(self,w):return self.rule.decision(w)==self.teacher

def protect(pool,rows,policy):
    bit=1<<policy
    for s in rows:
        z=s.successful()
        need(bool(z&bit)==s.ok(policy))
        if z&bit:pool&=z
    need(pool&bit)
    return pool

def optimum(rows,allowed,old):
    need(allowed>>old&1)
    delta=[0]*(GRID+2)
    base=0
    for x in rows:
        z=x.rule
        prior=int(z.original==x.teacher)
        base+=prior
        if z.lower<=z.upper:
            gain=int(z.chosen==x.teacher)-prior
            delta[z.lower]+=gain
            delta[z.upper+1]-=gain
    best=None
    for j,v in enumerate(delta[:-1]):
        base+=v
        if allowed>>j&1:
            t=(base,-abs(j-old),-j)
            if best is None or t>best:best=t
    chosen=-best[2]
    # Independently evaluate both endpoints of every active interval, on the full grid.
    grid=np.arange(GRID+1,dtype=np.int64)
    utility=np.zeros_like(grid)
    for x in rows:
        z=x.rule
        pred=np.where((grid>=z.lower)&(grid<=z.upper),z.chosen,z.original)
        utility+=pred==x.teacher
    truth=max((int(v),-abs(j-old),-j)for j,v in enumerate(utility)if allowed>>j&1)
    need(best==truth and int(utility[old])==sum(x.ok(old)for x in rows))
    return chosen,best[0]-int(utility[old])
def digest(w,a):
    return sha(w.to_bytes(2,"little")+a.to_bytes(513,"little"))
class Policy:
    def __init__(self,memory):
        self.memory=memory
        self.grid=FULL
        self.w=0
        self.log=[]
        self.reverse=[]
        self.test=[]
    def step(self,rows):
        old=self.w
        available=protect(self.grid,rows,old)
        w,gain=optimum(rows,available,old)
        need((old==w)==(gain==0))
        nextgrid=protect(available,rows,w)if self.memory else FULL
        if self.memory and w!=old:need(not(nextgrid>>old&1))
        lost=sum(not x.ok(w)for x in self.test)
        reg=sum(x.ok(old)and not x.ok(w)for x in self.test)
        need(not self.memory or lost==0)
        after=sum(x.ok(w)for x in rows)
        need(after==sum(x.ok(old)for x in rows)+gain)
        self.test.extend(x for x in rows if x.ok(w))
        packet=digest(w,nextgrid)
        self.log.append(dict(start=old,end=w,n=len(rows),gain=gain,batch_ok=after,
                        active_before=self.grid.bit_count(),admissible=available.bit_count(),
                        retain_after=nextgrid.bit_count(),previous_failed=lost,new_regression=reg,
                        obligations=len(self.test),sha256=packet))
        self.reverse.append((old,self.grid^nextgrid))
        self.w=w
        self.grid=nextgrid
    def receipt(self):
        mask=self.grid
        word=self.w
        for entry,(old,delta)in zip(reversed(self.log),reversed(self.reverse)):
            need(digest(word,mask)==entry["sha256"]and not(delta&mask))
            mask|=delta
            word=old
        need((word,mask)==(0,FULL))
        return dict(final=self.w,steps=self.log,allowed=self.grid.bit_count(),
             updates=sum(r["gain"]>0 for r in self.log),rollback=True,
             lost=sum(not x.ok(self.w)for x in self.test),obligations=len(self.test),
             state=self.w.to_bytes(2,"little").hex()+self.grid.to_bytes(513,"little").hex())

def feature_pair(sensors,rng,level):
    lag=rng.uniform(-.25,2.25)
    return [sensors.emit(tap["flow"]["synthetic"](rng,lag+rng.normal()*level)[1])for _ in range(2)]
def cases(pair,kind):
    z=[]
    for a in pair:
        z.append([signals(tap["observe"](a,k)[kind])for k in range(-4,5)])
    for source,target in (z,z[::-1]):
        teacher=model["sign"](target[4].dots[4])
        for d,s in enumerate(source):
            for t in ((d,4)if d!=4 else (4,)):
                q=target[t]
                need(model["sign"](q.dots[t])==teacher)
                tag="shift"if t!=4 else "clean"if d==4 else "drift"
                yield s,q,Trial(cut(s,q),teacher,tag)
def train(sensors,m,seed):
    rng=np.random.default_rng(seed)
    full=Policy(True)
    local=Policy(False)
    levels=[0.,0.,.6,1.2,.6,1.8,0.,.3,1.5,.9,0.,1.2]
    pieces=0
    words=[]
    checks=0
    for noise in levels:
        batch=[]
        for _ in range(4):
            for s,q,x in cases(feature_pair(sensors,rng,noise),"clock"):
                pieces+=verify_interval(s,q,x.rule)
                m.set(full.w)
                need(m.emit(s,q,x.rule)==x.rule.decision(full.w))
                batch.append(x)
                checks+=1
        full.step(batch)
        local.step(batch)
        words.append(full.w)
    return dict(seed=seed,levels=levels,block_size=4,pieces=pieces,records=checks,
                retained=full.receipt(),latest=local.receipt()),words,local.w

def evaluate(sensors,m,seed,words,last):
    rng=np.random.default_rng(seed)
    # Fixed policies and every prefix of the persistent updater. No held-out selection.
    settings={"off":0,"half":GRID//2+1,"retained":words[-1],"latest":last}
    for i,w in enumerate(words):settings["round%d"%(i+1)]=w
    result={}
    for group,level in (("common",0.),("different",1.2)):
        cohorts={}
        for _ in range(64):
            pair=feature_pair(sensors,rng,level)
            for channel in ("clock","reset"):
                data=cohorts.setdefault(channel,{})
                for s,q,x in cases(pair,channel):
                    r=x.rule
                    m.set(words[-1])
                    selected=m.emit(s,q,r)
                    need(selected==r.decision(words[-1]))
                    slate={k:(r.decision(w),r.active(w))for k,w in settings.items()}
                    a,b=[model["signal"](z.data)for z in (s,q)]
                    status,mask,u=model["select"](a,b,q.dots,run["PARAM"])
                    slate["fixed_gate"]=(model["read"](q.dots,u),status==0)
                    scores=[u+v for u,v in zip(a,b)]
                    w=tuple(int(v==max(scores))for v in scores)
                    slate["peak"]=(model["read"](q.dots,w),w!=OLD)
                    block=data.setdefault(x.kind,{})
                    for key,(v,active)in slate.items():
                        count=block.setdefault(key,[0]*8)
                        values=(1,active,v==x.teacher,v>r.original,v<r.original,v>0,v==0,v<0)
                        for i,t in enumerate(values):count[i]+=int(t)
        result[group]=cohorts
    return dict(seed=seed,units_per_group=64,
         order=["n","edits","teacher_match","better","worse","positive","tie","negative"],
         policy_fields=settings,groups=result)

def main(lib,new,old,out):
    device=Device(lib)
    with tempfile.TemporaryDirectory()as name:
        sensors=tap["Sensors"](new,old,Path(name))
        train_log,words,last=train(sensors,device,190446)
        print(words,last,train_log["retained"]["updates"],train_log["latest"]["lost"],flush=True)
        results=evaluate(sensors,device,6019921,words,last)
        for key,group in results["groups"].items():
            print(key,[(k,v)for k,v in group["clock"]["shift"].items()if not k.startswith("round")],flush=True)
        ledger=dict(fields=9*device.trials,mask_tests=device.trials,activated=device.mixed,
                    values=device.output.ticks,trials=device.trials)
        tap["clock"].emit(out,dict(training=train_log,test=results,clock=sensors.info(),device=ledger,
            artifact=meta["artifact_sha256"],source=sha(Path(__file__).read_bytes())))
if __name__=="__main__":main(*map(Path,sys.argv[1:]))
