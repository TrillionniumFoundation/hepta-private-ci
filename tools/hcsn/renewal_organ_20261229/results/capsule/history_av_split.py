"""Directly split a retained 12-bit timing parameter by an observable signal condition."""
from pathlib import Path
from functools import reduce
from operator import and_
import hashlib,json,sys,tempfile,runpy,struct
P=Path(__file__).resolve().parent
p=P/"history_av_policy.py"
if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!="aa39f0162067fe226191c97829f0fc059f0e44fa2ed3168abfe60be61a1d2232":raise ValueError("policy source")
core=runpy.run_path(str(p))
need,sha=core["need"],core["sha"]
FULL=core["FULL"]
np=core["np"]
LEAVES=8
def bucket(s,q):
    return min(LEAVES-1,max(min(s.cost),min(q.cost))//512)
def encode(cuts,w,allowed):
    n=sum(1<<(j-1)for j in cuts[1:-1])
    b=bytes([n])+struct.pack("<8H",*w)+b"".join(m.to_bytes(513,"little")for m in allowed)
    need(len(b)==4121)
    return b
def decode(raw):
    need(len(raw)==4121 and raw[0]<128)
    cuts=[0]+[j+1 for j in range(7)if raw[0]>>j&1]+[8]
    w=list(struct.unpack("<8H",raw[1:17]))
    allowed=[int.from_bytes(raw[i:i+513],"little")for i in range(17,4121,513)]
    need(all(0<=a<=4096 and mask<=FULL and mask>>a&1 for a,mask in zip(w,allowed)))
    need(all(len(set(w[j:k]))==1 for j,k in zip(cuts,cuts[1:])))
    return cuts,w,allowed
class Cells:
    def __init__(self,mode):
        need(mode in ("one","grow","fixed"))
        self.mode=mode
        self.cuts=list(range(9))if mode=="fixed"else [0,8]
        self.w=[0]*8
        self.allowed=[FULL]*8
        self.test=[]
        self.log=[]
        self.history=[]
        self.initial=self.pack()
    def pack(self):return encode(self.cuts,self.w,self.allowed)
    def advance(self,rows):
        before=self.pack()
        restricted=[core["protect"](a,data,t)for a,data,t in zip(self.allowed,rows,self.w)]
        def best(i,j):
            feasible=reduce(and_,restricted[i:j])
            group=[x for z in rows[i:j]for x in z]
            if not group:return self.w[i],0
            return core["optimum"](group,feasible,self.w[i])
        w=self.w.copy()
        extra=[]
        gain=0
        for i,j in zip(self.cuts,self.cuts[1:]):
            policy,improve=best(i,j)
            current=[policy]*(j-i)
            split=None
            if self.mode=="grow":
                for h in range(i+1,j):
                    if not(any(rows[i:h])and any(rows[h:j])):continue
                    a,la=best(i,h)
                    b,lb=best(h,j)
                    if la+lb>improve:
                        improve=la+lb
                        split=h
                        current=[a]*(h-i)+[b]*(j-h)
            if split is not None:extra.append(split)
            w[i:j]=current
            gain+=improve
        a=[core["protect"](m,b,k)for m,b,k in zip(restricted,rows,w)]
        after_cuts=sorted(self.cuts+extra)
        def correct(params):
            return sum(x.ok(params[i])for i,b in enumerate(rows)for x in b)
        need(correct(w)==correct(self.w)+gain)
        need(all(x.ok(w[i])for i,x in self.test))
        eliminated=sum((m^k).bit_count()for m,k in zip(self.allowed,a))
        need(not gain or eliminated>0)
        need(all((x&y)==y for x,y in zip(self.allowed,a)))
        self.test.extend((i,x)for i,b in enumerate(rows)for x in b if x.ok(w[i]))
        self.cuts,self.w,self.allowed=after_cuts,w,a
        now=self.pack()
        need(decode(now)==(self.cuts,self.w,self.allowed))
        delta=bytes(x^y for x,y in zip(now,before))
        self.history.append(delta)
        self.log.append(dict(previous=sha(before),state=sha(now),gain=gain,
                 batch_ok=correct(w),added_boundaries=extra,fields=w,allowed=[m.bit_count()for m in a],
                 successful_cases=len(self.test),removed=eliminated,changed_bytes=sum(v!=0 for v in delta)))
    def seal(self):
        cur=self.pack()
        raw=cur
        for record,delta in zip(reversed(self.log),reversed(self.history)):
            need(sha(raw)==record["state"])
            raw=bytes(x^y for x,y in zip(raw,delta))
            need(sha(raw)==record["previous"])
            decode(raw)
        need(raw==self.initial)
        for delta in self.history:raw=bytes(x^y for x,y in zip(raw,delta))
        need(raw==cur)
        return dict(cells=len(self.cuts)-1,cuts=self.cuts,fields=self.w,bytes=len(cur),sha256=sha(cur),
               total_gain=sum(x["gain"]for x in self.log),kept=len(self.test),undo_redo=True,log=self.log)
def demonstration():
    Trial,Read=core["Trial"],core["Read"]
    cases=[Trial(Read(1,3,-1,1),1,"shift"),Trial(Read(3585,3587,-1,1),1,"shift")]
    out={}
    for mode in ("one","grow","fixed"):
        cells=Cells(mode)
        # Distinct observable families receive disjoint profitable intervals.
        batch=[[]for _ in range(8)]
        batch[0]=[cases[0]]
        batch[7]=[cases[1]]
        cells.advance(batch)
        out[mode]={"gain":cells.log[0]["gain"],"fields":cells.w,"cells":len(cells.cuts)-1}
    need([out[k]["gain"]for k in ("one","grow","fixed")]==[1,2,2])
    return out

def fit(sensors,device):
    reference=json.loads(core["pin"]("history_av_policy.json","b9036a3134c12a703219a91721b5595f574b02c6348f822adeecec8171f3cd54").read_bytes())
    recipe=reference["training"]
    rng=np.random.default_rng(recipe["seed"])
    modes={k:Cells(k)for k in ("one","grow","fixed")}
    for step,level in enumerate(recipe["levels"]):
        batch=[[]for _ in range(8)]
        for _ in range(recipe["block_size"]):
            for s,q,x in core["cases"](core["feature_pair"](sensors,rng,level),"clock"):
                index=bucket(s,q)
                device.set(modes["grow"].w[index])
                device.emit(s,q,x.rule)
                batch[index].append(x)
        for c in modes.values():c.advance(batch)
        need(modes["one"].w[0]==recipe["retained"]["steps"][step]["end"])
    return modes

def test(sensors,device,cells):
    seed=46989211
    rng=np.random.default_rng(seed)
    reports={}
    for name,noise in (("common",0.),("different",1.2)):
        records={}
        for _ in range(64):
            pair=core["feature_pair"](sensors,rng,noise)
            for key in ("clock","reset"):
                for s,q,x in core["cases"](pair,key):
                    j=bucket(s,q)
                    z=x.rule
                    candidates={"off":0,"half":2049,**{k:state.w[j]for k,state in cells.items()}}
                    answers={k:(z.decision(a),z.active(a))for k,a in candidates.items()}
                    device.set(candidates["grow"])
                    need(device.emit(s,q,z)==answers["grow"][0])
                    a,b=[core["model"]["signal"](k.data)for k in (s,q)]
                    scores=[u+v for u,v in zip(a,b)]
                    w=tuple(int(v==max(scores))for v in scores)
                    answers["peak"]=(core["model"]["read"](q.dots,w),w!=core["OLD"])
                    gate,mask,w=core["model"]["select"](a,b,q.dots,core["run"]["PARAM"])
                    answers["fixed_gate"]=(core["model"]["read"](q.dots,w),gate==0)
                    group=records.setdefault(key,{}).setdefault(x.kind,{})
                    for k,(ans,edit)in answers.items():
                        row=group.setdefault(k,[0]*10)
                        items=(1,edit,ans==x.teacher,ans>z.original,ans<z.original,ans>0,ans==0,ans<0,
                               ans>answers["one"][0],ans<answers["one"][0])
                        for i,v in enumerate(items):row[i]+=int(v)
        reports[name]=records
    return dict(seed=seed,units_per_group=64,
                order=["n","applied","agreement","better","worse","positive","tie","negative","gain_over_one","loss_to_one"],
                groups=reports)
def run(lib,new,old,out):
    device=core["Device"](lib)
    with tempfile.TemporaryDirectory()as name:
        sensors=core["tap"]["Sensors"](new,old,Path(name))
        cells=fit(sensors,device)
        stages={k:v.seal()for k,v in cells.items()}
        print({k:(v["fields"],v["total_gain"],v["kept"])for k,v in stages.items()},flush=True)
        test_log=test(sensors,device,cells)
        for name,group in test_log["groups"].items():print(name,group["clock"]["shift"],flush=True)
        state=cells["grow"].pack()
        need(sha(state)==stages["grow"]["sha256"])
        core["run"]["emit"](out,dict(controls=demonstration(),training=stages,replay=test_log,packet=state.hex(),
                   sensor=sensors.info(),program=core["meta"]["artifact_sha256"],trials=device.trials,blends=device.output.ticks,
                   source=sha(Path(__file__).read_bytes())))
if __name__=="__main__":run(*map(Path,sys.argv[1:]))
