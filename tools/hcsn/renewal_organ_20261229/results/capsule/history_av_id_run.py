"""Anonymous panel runner. The inference function has no access to delay, labels, files or identifiers."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
import numpy as np
from pathlib import Path
import argparse,json,math,struct,sys,os,hashlib,runpy,itertools,tempfile
P=Path(__file__).resolve().parent
SOURCE="fc06429bf889647d6a05aeed685cec184535e631fc0468005a60275cf8ef21ba"
MODEL="6dfc5974b3cae4cf3f3a1a10dd6a61e5fa458054048074253029514e667a86d1"
HIA_META="3c5db124d09231f04efef519602a02a91dec860e44ad037b49b6d75d84ff7980"
def need(q):
    if not q:raise ValueError("ID receipts")
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(name,h):
    p=P/name
    need(p.is_file()and not p.is_symlink()and sha(p.read_bytes())==h)
    return p
source=runpy.run_path(str(pin("history_av_id_source.py",SOURCE)))
model=runpy.run_path(str(pin("history_av_id.py",MODEL)))
meta=json.loads(pin("history_av_id_hia.json",HIA_META).read_bytes())
kernel=runpy.run_path(str(pin("history_av_id_hia.py",meta["builder"])))
tap=model["tap"]
OLD=model["OLD"]
PARAM=kernel["PARAMS"]
need(list(PARAM)==meta["parameters"])
HEADS=model["HEADS"]
ARMS=("main","cold","reset","ewma","level","linear","previous","loose","support","query","single","peak","uniform")
def emit(path,z):
    b=(json.dumps(z,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    path.open("xb").write(b)
    print(path.name,len(b),sha(b),flush=True)

class Link:
    def __init__(self,m):
        self.m=m
        self.weights=bytearray(model["field"](OLD))
        self.clear()
    def clear(self):
        need(bytes(self.weights)==model["field"](OLD))
        self.attempts=self.admitted=self.undo=self.ticks=0
        self.ledger=hashlib.sha256()
    def mix(self,z):
        # Split the mutable 18-byte field into groups of three u16 values.
        w=struct.unpack("<9H",self.weights)
        packed=[int.from_bytes(self.weights[j:j+6],"little")for j in (0,6,12)]
        x,y=model["views"](z,-1)
        target=np.array(w,np.int64)@y
        actual=[]
        for col in y.T:
            v=list(map(int,col+(1<<20)))
            out=sum(self.m.mix(p,*v[3*j:3*j+3])for j,p in enumerate(packed))-sum(w)*(1<<20)
            actual.append(out)
        need(actual==target.tolist())
        self.ticks+=len(actual)
        return tap["centered"](x,actual)
    def execute(self,l,r,d,z):
        old=self.weights[:]
        need(old==model["field"](OLD))
        self.attempts+=1
        u,v=max(l)+255,max(r)+255
        a=tuple(self.m.mass(x+255,y+255,u,v)for x,y in zip(l,r))
        mask=sum(1<<i for i,x in enumerate(a)if x)
        p=sum(1<<i for i,x in enumerate(d)if x>0)
        n=sum(1<<i for i,x in enumerate(d)if x<0)
        status=self.m.certify(mask,p,n)
        if not status:
            self.weights[:]=model["field"](a)
            self.admitted+=1
        self.ledger.update(self.weights)
        new=struct.unpack("<9H",self.weights)
        try:
            fitted=self.mix(z)
            need(fitted==sum(k*t for k,t in zip(new,d)))
        finally:
            self.weights[:]=old
        need(self.mix(z)==d[4])
        self.undo+=int(status==0)
        return status,mask,new
    def receipt(self):
        need(self.admitted==self.undo and self.ticks==52*self.attempts)
        return dict(steps=self.attempts,accepted=self.admitted,restored=self.undo,values=self.ticks,
           score_calls=9*self.attempts,gate_calls=self.attempts,blend_calls=3*self.ticks,
           digest=self.ledger.hexdigest(),hia=meta["artifact_sha256"],initial=model["field"](OLD).hex())

def lift(w):
    z=[0]*9
    z[::2]=w
    return tuple(z)

def infer(left,right,link):
    s,q,d=[{k:f(z[k])for k in HEADS}for f,z in ((model["signal"],left),(model["signal"],right),(model["direction"],right))]
    runs={k:model["select"](s[k],q[k],d[k],PARAM)for k in HEADS}
    status,mask,w=runs["clock"]
    if link is not None:need(runs["clock"]==link.execute(s["clock"],q["clock"],d["clock"],right["clock"]))
    default=d["clock"]
    first=tap["views"](left,True)
    _,previous,loose=tap["edit"](first,"clock")
    support=model["select"](s["clock"],s["clock"],default,PARAM)[2]
    query=model["select"](q["clock"],q["clock"],default,PARAM)[2]
    single=w if mask.bit_count()==1 else OLD
    joint=[a+b for a,b in zip(s["clock"],q["clock"])]
    peak=tuple(int(x==max(joint))for x in joint)
    unit=tuple(int(a>0)for a in w)
    mapping={"main":w,"cold":OLD,**{k:runs[k][2]for k in HEADS[1:]},"previous":lift(previous),"loose":lift(loose),
              "support":support,"query":query,"single":single,"peak":peak,"uniform":unit}
    need(tuple(mapping)==ARMS)
    results={k:(z,model["read"](d.get(k,default),z))for k,z in mapping.items()}
    need(results["uniform"][1]==results["main"][1])
    return results,runs,d

def measure(out,truth):
    # The reference lag is used only by this evaluator.
    results,attempts,dots=out
    scores={k:(v,round(256*abs(truth-model["centroid"](w))))for k,(w,v)in results.items()}
    events={}
    for key,(status,mask,w)in attempts.items():
        name="main"if key=="clock"else key
        d=dots[key]
        admitted=status==0
        hit=bool(admitted and mask>>(truth+4)&1)
        oracle=model["sign"](d[truth+4])
        y=scores[name][0]
        frozen=model["sign"](d[4])
        need(not hit or y==oracle)
        need(admitted or y==frozen)
        events[name]=(status,int(admitted and mask.bit_count()==1),int(hit),int(admitted and y!=oracle),
                      int(y>frozen),int(y<frozen),int(y!=frozen and hit),oracle,frozen)
    return scores,events
def trial(pair,h):
    rows=[]
    for a,b in (pair,pair[::-1]):
        for d in range(-4,5):
            s,q=model["observe"]((a,b),d,d)
            rows.append(("shift" if d else "clean",d,*measure(infer(s,q,h),d)))
            if d:
                changed=tap["observe"](b,0)
                rows.append(("drift",d,*measure(infer(s,changed,h),0)))
    need(len(rows)==34)
    return rows
def matrix(rows,k):
    return [[sum(s["main"][0]==i and (0 if k=="chance"else s[k][0])==j for s,_ in rows)
             for j in (-1,0,1)]for i in (-1,0,1)]
def outcomes(people,kind):
    def keep(x,d):return x==kind or (kind=="odd" and x=="shift"and d%2)
    group=[[(s,e)for x,d,s,e in row if keep(x,d)]for row in people]
    n=dict(shift=16,clean=2,drift=16,odd=8)[kind]
    need(all(len(z)==n for z in group))
    rows=list(itertools.chain.from_iterable(group))
    rates={}
    for key in ARMS:
        y,t=zip(*(s[key]for s,e in rows))
        rates[key]=[y.count(-1),y.count(0),y.count(1),sum(t)]
    tests={}
    for k in ("mae","chance",*ARMS[1:]):
        ref="cold"if k=="mae"else k
        diff=[]
        for items in group:
            if k=="mae":delta=sum(s["cold"][1]-s["main"][1]for s,e in items)
            else:delta=sum(s["main"][0]-(0 if k=="chance"else s[k][0])for s,e in items)
            diff.append(delta)
        tests[k]=[sum(diff),sum(z>0 for z in diff),sum(z<0 for z in diff),diff.count(0),matrix(rows,ref)]
    audits={}
    for k in ("main",*HEADS[1:]):
        z=list(zip(*(e[k]for _,e in rows)))
        audits[k]=dict(status=[z[0].count(j)for j in range(5)],single=sum(z[1]),covered=sum(z[2]),
                 disagrees=sum(z[3]),better=sum(z[4]),worse=sum(z[5]),covered_changes=sum(z[6]),
                 oracle=[z[7].count(j)for j in (-1,0,1)],cold=[z[8].count(j)for j in (-1,0,1)],
                 people_harmed=sum(any(e[k][5]for s,e in group1)for group1 in group))
    return dict(n=len(rows),arms=rates,tests=tests,audits=audits)
def summarize(people):
    return dict(people=len(people),**{k:outcomes(people,k)for k in ("shift","clean","drift","odd")})

def probe(m):
    n=0
    # Exhaust all candidate membership and sign combinations, ignoring signs outside the support.
    for z in itertools.product(range(4),repeat=9):
        a=[j for j,v in enumerate(z)if v]
        bit=sum(1<<j for j in a)
        pos=sum(1<<j for j,v in enumerate(z)if v==2)
        neg=sum(1<<j for j,v in enumerate(z)if v==3)
        if not a:r=1
        elif any(abs(i-4)<2 for i in a):r=2
        elif max(a)-min(a)>2 or min(a)<4<max(a):r=3
        elif not all(z[i]==2 for i in a)and not all(z[i]==3 for i in a):r=4
        else:r=0
        need(m.certify(bit,pos,neg)==r)
        n+=1
    checks=0
    for top in range(-255,256):
        for v in range(-255,top+1):
            for other,high in ((-255,5),(-255,6),(2,6),(6,6),(169,255),(255,255)):
                for x,y,u,t in ((v,other,top,high),(other,v,high,top)):
                    active=min(u,t)>=6 and (u-x<=max(2,u//3) or t-y<=max(2,t//3))
                    expected=max(1,x)**2 if active else 0
                    need(m.mass(x+255,y+255,u+255,t+255)==expected)
                    checks+=1
    mix=0
    for c in itertools.product((0,1,65025,65534,65535),repeat=3):
        field=int.from_bytes(struct.pack("<3H",*c),"little")
        for z in itertools.product((0,1,1<<20,2<<20),repeat=3):
            need(m.mix(field,*z)==sum(x*y for x,y in zip(c,z)))
            mix+=1
    return dict(membership=n,mass=checks,blend=mix)

def engine(args,tmp):
    sensors=tap["Sensors"](args.lib,args.baseline,tmp)
    native=kernel["load"](args.hia,meta)
    return sensors,Link(native)
def stamp(sensors,h):
    return dict(clock=sensors.info(),link=h.receipt(),source=SOURCE,model=MODEL,runner=sha(Path(__file__).read_bytes()),meta=HIA_META)
class Material(source["Data"]):
    def segment(self,idx):
        v=source["voice"](self.member(0,idx))[0]
        u=source["mouth"](self.member(1,idx))[0]
        return np.stack((u,v))
def public(args,tmp):
    need(args.output.is_dir()and not args.output.is_symlink())
    targets=[args.output/("history_av_id_%d.json"%i)for i in range(4)]
    need(not any(p.exists()or p.is_symlink()for p in targets))
    sensors,h=engine(args,tmp)
    (args.output/".history_av_id_started").open("xb").write(bytes.fromhex(MODEL))
    reader=Material()
    for i,p in enumerate(targets):
        reader.seal=hashlib.sha256()
        h.clear()
        start=reader.received
        people=[]
        for j in range(5+5*i,10+5*i):
            channels=[sensors.emit(np.stack([pair[r][k]for k in (0,1)for r in (0,1)],1))for pair in reader.collect(j)]
            people.append(trial(channels,h))
        emit(p,dict(block=i,summary=summarize(people),transport=reader.receipt(),member_bytes=reader.received-start,
                    **stamp(sensors,h)))

def examples(sensors,h):
    flat=sensors.emit(np.full((44,4),1<<38,np.int64))
    q=tap["observe"](flat,0)
    z=infer(q,q,h)
    need(all(y==0 and w==OLD for k,(w,y)in z[0].items()if k!="peak"))
    need(z[1]["clock"][0]==1)
    # Conflict between a shared pulse and the contrast of two recordings.
    t=np.arange(44,dtype=np.int64)
    base=50+100*((8<=t)&(t<=16)|(25<=t)&(t<=30)).astype(np.int64)
    for shift in (5,4):
        audio=np.roll(base,shift)
        a=sensors.emit(np.stack((base,base,audio,audio),1))
        u=tap["observe"](a,0)
        for level,period in itertools.product((20,12,30,40),(8,6,10)):
            g=np.where(t%period<period//2,level,-level)
            f=np.roll(g,1)
            b=sensors.emit(np.stack((base+g,base-g,audio+f,audio-f),1))
            v=tap["observe"](b,0)
            vals,gates,dots=infer(u,v,h)
            if vals["cold"][1]==1 and vals["main"][1]==-1:
                return dict(shift=shift,level=level,period=period,gate=gates["clock"],dots=dots["clock"],
                            source=model["signal"](u["clock"]),target=model["signal"](v["clock"]),flat=True)
    raise ValueError("missing counterexample")
def swaps(pair,h):
    n=0
    for k in (-3,0,4):
        s,q=model["observe"](pair,k,k)
        base,runs,_=infer(s,q,h)
        for order in ([1,0,2,3],[0,1,3,2],[1,0,3,2]):
            sign=1 if order==[1,0,3,2]else -1
            def switch(x):return {k:v[:,order]for k,v in x.items()}
            r,t,_=infer(switch(s),q,None)
            need(r==base and t==runs)
            r,t,_=infer(s,switch(q),None)
            need(t==runs and all(r[key]==(w,y*sign)for key,(w,y)in base.items()))
            n+=2
    return n
def control(args,tmp):
    sensors,h=engine(args,tmp)
    probes=probe(h.m)
    print(probes,flush=True)
    case=examples(sensors,h)
    print(case,flush=True)
    seed=6061175
    rng=np.random.default_rng(seed)
    groups={}
    checks=0
    for key,scale in (("common",0.),("uncertain",1.2)):
        rows=[]
        for i in range(64):
            lag=rng.uniform(-.25,2.25)
            pair=[sensors.emit(tap["flow"]["synthetic"](rng,lag+scale*rng.normal())[1])for _ in range(2)]
            if i<3:checks+=swaps(pair,h)
            rows.append(trial(pair,h))
        x=summarize(rows)
        for m in ("shift","clean","drift"):
            print(key,m,x[m]["arms"]["main"],x[m]["arms"]["cold"],x[m]["audits"]["main"],flush=True)
        groups[key]=x
    emit(args.output,dict(probes=probes,example=case,swaps=checks,seed=seed,groups=groups,**stamp(sensors,h)))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("control","public"))
    for key in ("lib","baseline","hia","output"):p.add_argument("--"+key,type=Path,required=True)
    args=p.parse_args()
    with tempfile.TemporaryDirectory()as folder:
        (control if args.mode=="control"else public)(args,Path(folder))
