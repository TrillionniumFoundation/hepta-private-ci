"""Independent checks for instrumented transport. No external waveform or label input."""
from pathlib import Path
import runpy,hashlib,sys,json,tempfile,math,itertools
P=Path(__file__).resolve().parent
def need(q):
    if not q:raise ValueError("mark checks")
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(name,h):
    p=P/name
    need(p.is_file() and not p.is_symlink()and sha(p.read_bytes())==h)
    return p
info=json.loads(pin("history_av_mark_hia.json","4ddcf98e01bbc97411e351ec94826ba6c7680dcf0b1a03deb1e34fb603b7eb4f").read_bytes())
model=runpy.run_path(str(pin("history_av_mark_hia.py",info["builder"])))
tap=runpy.run_path(str(pin("history_av_tap.py","0ac2dd376cb9d4262bcbe9f8eb35587d482b6db01dd4c8ade8441a07df5b348e")))
np=tap["np"]
FULL=(1<<33)-1

def search():
    # Reproduce the deterministic finite marker-design run. Optimality follows separately.
    state=2959385
    def rnd():
        nonlocal state
        state=(1664525*state+1013904123)%(1<<32)
        return state>>24
    def score(w):
        slots=[(w>>i)&FULL for i in range(9)]
        return -sum(max(0,18-(x^y).bit_count())**2 for i,x in enumerate(slots) for y in slots[:i])
    for attempt in range(11):
        w=sum((rnd()&1)<<i for i in range(41))
        v=score(w)
        for j in range(280):
            q=w^(1<<(rnd()%41))
            z=score(q)
            if z>=v or rnd()/256<math.exp((z-v)/max(.001,9*(1-j/280))):
                w,v=q,z
            if not v:
                need(w==model["W"]and (attempt,j)==(10,145))
                return dict(trials=attempt+1,last_moves=j+1)
    raise ValueError("pilot")

def masks(k):
    return [sum(1<<j for j in v)for v in itertools.combinations(range(33),k)]
def corrupt(s,rng,f,e):
    order=list(map(int,rng.permutation(33)))
    flips=sum(1<<v for v in order[:f])
    known=FULL^sum(1<<v for v in order[f:f+e])
    raw=(s^flips) & known
    raw|=int(rng.integers(0,FULL+1))&(FULL^known)
    return raw,known
def probes(module):
    rng=np.random.default_rng(7328478)
    sensor=module.sensor
    small=half=boundary=random_words=ambiguous=outside=0
    slots=[int(model["pilot"][i:i+33][::-1],2)for i in range(9)]
    need(slots==info["slots"])
    errors=masks(0)+masks(1)+masks(2)
    for i,s in enumerate(slots):
        field=1<<(8-i)
        for a in errors:
            for b in errors:
                if a&b:continue
                need(sensor(s^a,FULL^b)==field)
                small+=1
        for f in range(9):
            for e in range(18-2*f):
                for _ in range(32):
                    raw,known=corrupt(s,rng,f,e)
                    need(sensor(raw,known)==field)
                    boundary+=1
        # Exactly half the differing valid bits on a closest pair. One more favors the other code.
        for j,t in enumerate(slots):
            if i==j:continue
            q=[1<<k for k in range(33)if (s^t)>>k&1]
            need(len(q)==18)
            for h in range(10):
                erase=sum(q[2*h:])
                raw=s^sum(q[:h])
                need(sensor(raw,FULL^erase)==0)
                ambiguous+=1
            need(sensor(s^sum(q[:10]),FULL)==1<<(8-j))
            outside+=1
    for a in (0,16):
        for z in range(1<<(16 if a==0 else 17)):
            raw=z<<a
            need(sensor(raw,FULL)==model["decode"](raw,FULL))
            half+=1
    for _ in range(16384):
        raw,known=map(int,rng.integers(0,FULL+1,2))
        need(sensor(raw,known)==model["decode"](raw,known))
        random_words+=1
    samples=0
    for pattern in range(512):
        for j in range(3):
            for x in itertools.product((0,1,2**21),repeat=3):
                need(module.partial(pattern,j,*x)==sum(v for k,v in enumerate(x)if pattern>>(3*j+k)&1))
                samples+=1
    return dict(small=small,all_accepted_cost_classes=boundary,indeterminate=ambiguous,
                errors_beyond_bound=outside,half_words=half,generic=random_words,partial=samples)

class Link:
    def __init__(self,module):
        self.module=module
        self.weight=bytearray((16,0))
        self.checked=self.changed=self.erased=0
    def apply(self,u,y,raw,known):
        need(y.shape==(34,)and u.shape==(26,)and int(abs(y).max())<2**20)
        field=self.module.sensor(raw,known)
        if not field:
            self.erased+=1
            return None
        need(field<=256 and field.bit_count()==1)
        old=self.weight[:]
        try:
            self.weight[:]=int(field).to_bytes(2,"little")
            self.changed+=int(old!=self.weight)
            mask=int.from_bytes(self.weight,"little")
            mixed=[]
            for t in range(26):
                z=list(map(int,y[t:t+9]+(1<<20)))
                value=sum(self.module.partial(mask,g,*z[3*g:3*g+3])for g in range(3))-(1<<20)
                mixed.append(value)
                self.checked+=1
            return mask,mixed,tap["centered"](u,mixed)
        finally:
            self.weight[:]=old

def replay(sensors,m):
    seed=95073214
    rng=np.random.default_rng(seed)
    link=Link(m)
    n=128
    cases=0
    outcome={k:[0]*3 for k in ("initial","unaligned","repaired","misattached")}
    def tally(key,val):
        outcome[key][int(val>0)-int(val<0)+1]+=1
    for j in range(n):
        x=tap["flow"]["synthetic"](rng,rng.uniform(-.5,2.5))[1]
        z=sensors.emit(x)
        clean=tap["views"](tap["observe"](z,0),False)["clock"]
        target_u,rows=clean
        target=rows[2].tolist()
        score=tap["centered"](target_u,target)
        tally("initial",score)
        for delta in map(int,rng.permutation(9)-4):
            obs=tap["observe"](z,delta)
            u,yy=tap["views"](obs,False)["clock"]
            need(np.array_equal(u,target_u))
            a=obs["clock"][:,2]-obs["clock"][:,3]
            tally("unaligned",tap["centered"](u,yy[2]))
            flips=int(rng.integers(0,9))
            erasures=int(rng.integers(0,18-2*flips))
            raw,known=corrupt(model["SLOTS"][4-delta],rng,flips,erasures)
            field,mixed,d=link.apply(u,a,raw,known)
            need(field==1<<(4+delta) and mixed==target and d==score)
            tally("repaired",d)
            # Deliberately attach a valid mark from another time position to this content.
            _,_,v=link.apply(u,a,model["SLOTS"][(5-delta)%9],FULL)
            tally("misattached",v)
            need(link.apply(u,a,0,0)is None and link.weight==bytearray((16,0)))
            cases+=1
    need(outcome["repaired"]==[9*k for k in outcome["initial"]])
    return dict(seed=seed,queries=n,episodes=cases,baseline_recovered=True,ltw=outcome,
         writes_with_negative_control=link.changed,values_with_negative_control=link.checked,rejections=link.erased)
def main(lib,new,old,out):
    maker=search()
    m=model["load"](lib,info)
    checked=probes(m)
    print(checked,flush=True)
    with tempfile.TemporaryDirectory()as work:
        sensors=tap["Sensors"](new,old,Path(work))
        tests=replay(sensors,m)
        print(tests,flush=True)
        tap["clock"].emit(out,dict(search=maker,probes=checked,replay=tests,clock=sensors.info(),
                            artifact=info["artifact_sha256"],source=sha(Path(__file__).read_bytes())))
if __name__=="__main__":main(*map(Path,sys.argv[1:]))
