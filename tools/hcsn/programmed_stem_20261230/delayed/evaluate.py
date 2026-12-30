"""Five-step feedback on disjoint utterances. Run with OPENBLAS_NUM_THREADS=1."""
from pathlib import Path
import copy
import hashlib
import json
import math
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
import feedback as f
import audio_v4_inputs as old
from audio_v2 import transfer

check=f.check
def sha(b):
    return hashlib.sha256(b).hexdigest()


def groups():
    out={}
    for s in old.SPEAKERS:
        rank=[]
        for d in range(10):
            ns=sorted((f'{d}_{s}_{i}.wav' for i in range(50)),
                key=lambda n:sha(f'hepta-fsdd-subset-v1:2961:{s}:{n}'.encode()))
            rank.extend(ns[25:])
        out[s]=sorted(rank,key=lambda n:sha(('audio-causal-v3:'+n).encode()))
        check(len(set(out[s]))==250 and set(out[s]).isdisjoint(old.groups()[s]))
    return out


def pinned():
    paths=["delayed/evaluate.py","delayed/PROTOCOL_ZH.md","FEEDBACK_LOCK.json",
           "audio_v2/transfer.py","audio_cell.py",*f.SOURCES]
    return dict(names_sha256=sha(json.dumps(groups(),sort_keys=True).encode()),
        sources={p:sha((ROOT/p).read_bytes()) for p in paths}, version=np.__version__)


def samples(root):
    # Reuse the exact vetted decoder with only the frozen name schedule changed.
    import types
    load=types.FunctionType(old.load.__code__,{**old.load.__globals__,'groups':groups})
    return load(root/'v5raw',root/'fsdd/FSDD_RECORDING_PINS.json')


def pair(y):
    bins=[sorted(np.where(y==i)[0].tolist(),key=lambda j:sha(f"paired-v4:{j}".encode()))
          for i in range(10)]
    def select(items):
        return [bins[(int(n[0])+(0 if i%2==0 else 1+i//2%9))%10].pop(0)
                for i,n in enumerate(items)]
    seen={j for ns in old.groups().values() for j in select(ns)}
    new={k:select(ns) for k,ns in groups().items()}
    check(len(seen)==200 and len(seen.union(*new.values()))==700)
    return new


INITIAL=np.array([5,1,1,1],float)/8
FLAT=np.ones(4)/4
CONFIG={"inherit":(INITIAL,1/64),"stay":(INITIAL,0),"flat_share":(FLAT,1/64),
        "original":(FLAT,0),"reset":(INITIAL,1/64)}

class Lane:
    def __init__(self):
        self.count=np.zeros((16,2),int)
        self.weights={k:w.copy() for k,(w,_) in CONFIG.items()}
        self.last=None

    def split(self):
        check(self.last is None)
        c=copy.deepcopy(self)
        c.weights['reset']=INITIAL.copy()
        check(not np.shares_memory(c.count,self.count))
        check(all(not np.shares_memory(self.weights[k],c.weights[k]) for k in CONFIG))
        return c

    def score(self,t,o):
        check(self.last is None)
        same,key,prior,prod=o
        missed,hit=self.count[key]
        v=np.clip([prior,prod,.5,(4*prior+hit)/(4+hit+missed)],.0001,.9999) if same else np.zeros(4)
        self.last=(t,key,same,v)
        out={k:float(w@v) for k,w in self.weights.items()}
        out.update(static=float(v[0]),conservative=float(v[1]),local=float(v[3]),
                   matched=.9999 if same else 0.,never=0.)
        return out

    def feedback(self,t,y):
        check(self.last is not None)
        prev,key,same,v=self.last
        check(prev==t and y in (0,1) and (same or not y))
        if same:
            self.count[key,y]+=1
            for name,w in self.weights.items():
                prior,alpha=CONFIG[name]
                mass=w*(v if y else 1-v)
                self.weights[name]=(1-alpha)*(mass/mass.sum())+alpha*prior
        self.last=None


def run(seq,target):
    n=len(seq)
    check(n==250 and len(target)==n)
    lanes=[Lane() for _ in range(5)]
    snapshots=[]
    pred=[]
    for t,s in enumerate(seq):
        k=t%5
        if t>=5:
            lanes[k].feedback(t-5,int(target[t-5]))
        if 125<=t<130:
            snapshots.append(lanes[k])
            lanes[k]=lanes[k].split()
        pred.append(lanes[k].score(t,s))
    for t in range(n-5,n):
        lanes[t%5].feedback(t,int(target[t]))
    def stats(start):
        return {k:f.measure([r[k] for r in pred[start:]],target[start:]) for k in pred[0]}
    tail=stats(125)
    full=stats(0)
    active=sum(s[0] for s in seq)
    upper=5*math.log(8/5)-max(0,active-1)*math.log(63/64)
    check(full["inherit"]["total_nll"]-full["static"]["total_nll"]<=upper+1e-9)
    passed=all(tail["inherit"]["total_nll"]<tail[k]["total_nll"] and
               tail["inherit"]["cost"]<=tail[k]["cost"] for k in ("static","stay","reset"))
    result=dict(tail=tail,full=full,active=active,passed=passed,regret_upper_static=upper,
        split=[p.weights["inherit"].tolist() for p in snapshots],
        final=[p.weights["inherit"].tolist() for p in lanes],
        prediction_digest=sha(json.dumps(pred,sort_keys=True).encode()))
    return result,pred


def main(data,weights):
    check(pinned()==json.loads((HERE/"LOCK.json").read_text()))
    cal=json.loads((ROOT/"FEEDBACK_LOCK.json").read_text())
    check(f.freeze(data,weights)==cal)
    x,y=f.read_rows(data,"test")
    scores=f.load_pen(weights).logits(x)
    rows=pair(y)
    res={}
    for name,(pcm,length,label) in samples(data).items():
        idx=rows[name]
        check(np.array_equal(label,[int(n[0]) for n in groups()[name]]))
        pen=scores[idx]
        voice=transfer.logits(pcm,length)
        seq=[f.observation(a,b,cal) for a,b in zip(pen,voice)]
        target=(pen.argmax(1)==y[idx])&(voice.argmax(1)==label)&(label==y[idx])
        result,pred=run(seq,target)
        for j in [i for i,o in enumerate(seq) if o[0]][::15]:
            alt=target.copy()
            alt[j]=~alt[j]
            check(pred[:j+5]==run(seq,alt)[1][:j+5])
        result.update(pen_correct=int((pen.argmax(1)==y[idx]).sum()),
                      voice_correct=int((voice.argmax(1)==label).sum()),
                      target_positive=int(target.sum()),row_digest=sha(np.asarray(idx,">i4").tobytes()))
        res[name]=result
    return dict(gate=all(r["passed"] for r in res.values()),speakers=res,devices=0,real_users=0)


if __name__=="__main__":
    if sys.argv[1:]==["identity"]:
        out=pinned()
    else:
        out=main(*map(Path,sys.argv[1:]))
    print(json.dumps(out,sort_keys=True,allow_nan=False,indent=2))
