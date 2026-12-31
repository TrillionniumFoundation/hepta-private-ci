from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
P=D.parent/"joint_persist"
sys.path[:0]=[str(D),str(P)]

from head import *
from scipy.stats import binom
from scipy.special import betaincinv
from contract import tasks
N=(512,1024,2048,4096,8192,16384,32768)
PREVIOUS=107818250000000

def base(pin):
    # Only one public PST2 protocol commit can start this study.
    need(len(pin)==40 and int(pin,16)>=0)
    return 300000000000000+int(pin[:6],16)*10000000

def lower(repaired,lost,n,eps=.05/24):
    A=float(betaincinv(repaired,n-repaired+1,eps)) if repaired else 0.
    B=float(betaincinv(lost+1,n-lost,1-eps)) if lost<n else 1.
    return A-B
def estimate(d):
    n=len(d)
    counts=[(int((d>=t).sum()),int((d<=-t).sum())) for t in (.5,1.)]
    return dict(counts=counts,simultaneous_lower=sum(lower(r,l,n) for r,l in counts)*.5)
def budget(changes):
    need(len(changes)==6)
    return all(v>=(.05 if i in (0,3) else -.02) for i,v in enumerate(changes))
def planning(counts):
    records=[]
    for n in N:
        floors=[]
        for repaired,lost in counts:
            pr=max(0,repaired-1)/4096
            pl=min(1,(lost+1)/4096)
            r=int(binom.ppf(.10/24,n,pr))
            l=int(binom.isf(.10/24,n,pl))
            floors.append(lower(r,l,n))
        records.append(dict(n=n,bounds=floors,meets=budget(floors)))
    return dict(counts=counts,grid=records,planned=next(row["n"] for row in records if row["meets"]))

def develop():
    # The old 4096-pair batch is used only to plan sample size, after fixing the gate.
    old=D.parent.parent/"work"/"joint_persist"/"official"/"more"
    fields=consume(load())
    counts=[]
    for j,s in enumerate(tasks.HELDOUT_SCENARIOS):
        with np.load(old/(s.name+".npz"),allow_pickle=False) as a:
            b=a["belief"].sum(axis=2)
            gate=(b@fields["reduction"][:4].astype("f8")>=0)&(abs(a["hcsn_prior"])<=.25)
            pred=np.where(gate,-a["h"][:,3],a["hcsn_prior"])
            old_sign=a["hcsn_prior"]>0;new_sign=pred>0;positive=a["label"]>0
            d=((new_sign==positive).astype("i1")-(old_sign==positive)).reshape(-1,2).mean(axis=1)
            need(len(d)==4096 and np.isin(d,[-1.,0.,1.]).all())
            counts.append([int((d==1).sum()),int((d==-1).sum())])
    return planning(counts)
if __name__=="__main__":
    print(json.dumps(develop(),sort_keys=True,indent=2))
