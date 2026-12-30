"""Direct edits to two levels of a decision rule. Evaluation-only feedback."""
from dataclasses import dataclass,field
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import numpy as np

import audio_v4_inputs as fresh
from audio_v2 import transfer
from pen_cell import PenHead, read_rows

HERE = Path(__file__).parent
SOURCES = ("FEEDBACK_PROTOCOL_ZH.md","feedback.py","audio_v4_inputs.py","audio_v2/LOCK.json",
           "audio_v2/weights.json","PEN_LOCK.json","pen_cell.py","stem.py","hia_theta.py")


def check(v):
    if not v:
        raise ValueError("feedback experiment failed a consistency check")


def gap(x):
    z=np.partition(x,-2,axis=1)[:,-2:]
    return z[:,1]-z[:,0]


def calibrate(x,y):
    q=np.quantile(gap(x),[.25,.5,.75])
    ids=np.searchsorted(q,gap(x))
    n=np.bincount(ids,minlength=4)
    s=np.bincount(ids,weights=x.argmax(1)==y,minlength=4)
    return {"edges":q.tolist(),"p":((s+.5)/(n+1)).tolist(),"n":n.tolist(),"correct":s.tolist()}


def source_hashes():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in SOURCES}


def load_pen(checkpoint):
    m=PenHead.load(checkpoint)
    check(m.arm=="paired" and m.digest()==json.loads((HERE/"PEN_LOCK.json").read_text())[
        "heads"]["paired"]["deployed_research_copy"])
    return m


def freeze(root,checkpoint):
    m=load_pen(checkpoint)
    x,y=read_rows(root,"validation")
    f=root/"fsdd"/"FSDD_RECORDING_PINS.json"
    check(sha256(f.read_bytes()).hexdigest()==fresh.PINS)
    pins={n:(size,b) for n,size,b in json.loads(f.read_bytes())["records"]}
    scores=[];labels=[]
    for group in transfer.GROUPS:
        pcm,length=transfer.read_new(root/"v2raw",pins,group)
        scores.append(transfer.logits(pcm,length))
        labels.extend(int(n[0]) for n in transfer.names_for(group))
        check(not set(transfer.names_for(group)).intersection(fresh.groups()[group]))
    return dict(sources=source_hashes(),pen=calibrate(m.logits(x),y),
                voice=calibrate(np.vstack(scores),np.array(labels)),manifest=fresh.manifest())


def observation(x,z,cal):
    def rate(v,field):
        table=cal[field]
        k=int(np.searchsorted(table["edges"],gap(v[None])[0]))
        return k,table["p"][k]
    i,u=rate(x,"pen")
    j,v=rate(z,"voice")
    f=u*v/(u*v+(1-u)*(1-v)*(1/9+8/81)+(u*(1-v)+(1-u)*v)/9)
    return int(x.argmax())==int(z.argmax()),4*i+j,f,u*v


@dataclass
class Editor:
    counts:np.ndarray=field(default_factory=lambda:np.zeros((16,2),int))
    mix:np.ndarray=field(default_factory=lambda:np.ones(4)/4)
    outstanding:object=None
    step:int=0

    def split(self,inherit):
        check(self.outstanding is None)
        return Editor(self.counts.copy(),self.mix.copy() if inherit else np.ones(4)/4,step=self.step)

    def predict(self,obs):
        check(self.outstanding is None)
        same,key,f,uv=obs
        fail,ok=self.counts[key]
        posterior=(4*f+ok)/(4+ok+fail)
        v=np.clip([f,uv,.5,posterior],.0001,.9999) if same else np.zeros(4)
        self.outstanding=(self.step,key,same,v.copy())
        return dict(inherit=float(v@self.mix),static=float(v[0]),conservative=float(v[1]),
                    half=float(v[2]),local=float(v[3]),uniform=float(v.mean()),
                    same=.9999 if same else 0.,never=0.)

    def reveal(self,t,y):
        check(self.outstanding is not None and y in (0,1))
        idx,key,same,v=self.outstanding
        check(idx==t and (same or not y))
        if same:
            self.counts[key,y]+=1
            self.mix*=v if y else (1-v)
            self.mix/=self.mix.sum()
        self.step+=1
        self.outstanding=None


def measure(seq,y):
    p=np.array(seq)
    act=p>.9
    fp=int(np.sum(act & ~y));fn=int(np.sum(~act & y))
    likelihood=np.where(y,p,1-p)
    nll=float(-np.log(likelihood).sum()) if np.all(likelihood>0) else None
    return dict(n=len(y),total_nll=nll,brier=float(np.mean((p-y)**2)),proposals=int(act.sum()),
                false_positive=fp,missing=fn,cost=9*fp+fn)


def run_episode(obs,y):
    parent=Editor()
    records=[]
    for t,signal in enumerate(obs):
        if t==50:
            left=parent.split(True)
            right=parent.split(False)
            check(not np.shares_memory(left.counts,right.counts))
            check(np.array_equal(left.counts,right.counts))
            inherited=left.mix.tolist()
            original=parent.counts.copy()
        curr=parent if t<50 else left
        row=curr.predict(signal)
        if t>=50:
            alt=right.predict(signal)
            check(row['local']==alt['local'])
            row["reset"]=alt["inherit"]
        records.append(row)
        curr.reveal(t,int(y[t]))
        if t>=50:
            right.reveal(t,int(y[t]))
    check(np.array_equal(parent.counts,original))
    def summarize(start):
        return {k:measure([r[k] for r in records[start:]],y[start:]) for k in records[start]}
    full=summarize(0)
    tail=summarize(50)
    regret=full['inherit']['total_nll']-min(full[k]['total_nll'] for k in ("static","conservative","half","local"))
    check(regret<=math.log(4)+1e-10)
    ok=all(tail["inherit"]["total_nll"]<tail[k]["total_nll"] and
           tail["inherit"]["cost"]<=tail[k]["cost"] for k in ("reset","static"))
    digest=sha256(json.dumps(records,sort_keys=True).encode()).hexdigest()
    return dict(full=full,tail=tail,initial_inherited=inherited,final=left.mix.tolist(),
                final_reset=right.mix.tolist(),regret=regret,passed=ok,digest=digest)


def evaluate(root,checkpoint,lock):
    check(freeze(root,checkpoint)==lock)
    m=load_pen(checkpoint)
    x,y=read_rows(root,"test")
    p=m.logits(x)
    bins=[sorted(np.where(y==i)[0].tolist(),key=lambda j:sha256(f"paired-v4:{j}".encode()).digest())
          for i in range(10)]
    samples=fresh.load(root/"v4raw",root/"fsdd"/"FSDD_RECORDING_PINS.json")
    results={}
    for speaker,(pcm,length,label) in samples.items():
        # Construct matched challenges before inference. No labels in the online editor.
        rows=[bins[(int(d)+(0 if i%2==0 else 1+i//2%9))%10].pop(0) for i,d in enumerate(label)]
        z=transfer.logits(pcm,length)
        signals=[observation(a,b,lock) for a,b in zip(p[rows],z)]
        target=(p[rows].argmax(1)==y[rows])&(z.argmax(1)==label)&(y[rows]==label)
        stats=run_episode(signals,target)
        check(stats==run_episode(signals,target))
        stats.update(pen_correct=int(np.sum(p[rows].argmax(1)==y[rows])),
                     voice_correct=int(np.sum(z.argmax(1)==label)),positives=int(target.sum()),
                     pen_index_digest=sha256(np.array(rows,">i4").tobytes()).hexdigest())
        results[speaker]=stats
    e=Editor()
    e.predict((True,0,.6,.4))
    for f in [lambda:e.predict((True,0,.5,.5)),lambda:e.reveal(1,1),lambda:e.split(True)]:
        try:
            f()
        except ValueError:
            continue
        raise RuntimeError("rejected protocol input accepted")
    return dict(speakers=results,gate=all(r["passed"] for r in results.values()),
                invalid_order_rejections=3,action_authority=False,independent_live_users=0)


if __name__=="__main__":
    phase,root,cp=sys.argv[1:]
    lock=HERE/"FEEDBACK_LOCK.json"
    if phase=="freeze":
        result=freeze(Path(root),cp)
    elif phase=="evaluate":
        result=evaluate(Path(root),cp,json.loads(lock.read_text()))
    else:
        raise ValueError("unknown operation")
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
