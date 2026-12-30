"""One challenger then resume fixed baseline. Interval transport for total variation ambiguity."""
from pathlib import Path
from hashlib import sha256
from itertools import accumulate
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from id_gate import F,EPS,check,mass,inner,norm,radius
from id_plan import SCENES
H=F(1,2)
D=10**18

def distribution(p,v,sign,rad):
    # At pilot step 1 the jump probabilities are the joint masses. At target h<=1 add (1-h) stay.
    order=sorted(range(5),key=v.__getitem__)
    cdf=list(accumulate(p[i]for i in order))
    adjusted=mass([max(F(0),min(F(1),x+rad*sign)) for x in cdf[:-1]])
    original=[None]*5
    for rank,i in enumerate(order):original[i]=H*adjusted[rank]+(1-H)*(i==3)
    return tuple(original)
def step(v,p,rad,lower,alternative=False):
    values=(v[2]-F(1,2),v[2],v[1]-F(1,2),v[0],v[1])
    prob=distribution(p,values,1 if lower else -1,rad)
    score=inner(prob,values,H,EPS if alternative else F(0))[int(not lower)]/(1+2*H)
    out=F(score*D//1,D) if lower else -F((-score*D)//1,D)
    check(-1<=out<=0,'box')
    return out
def envelope(pair,takeup):
    source=[norm(c) or (1,0,0,0,0) for c in pair]
    radii=[radius(sum(c)) for c in pair] if takeup else [F(0)]*2
    x=(F(-1,4),F(0),F(-1))
    y=x
    for _ in range(3):
        # y1=y1/(1+2h); y2=(y2-h)/(1+2h)
        x=(step(x,source[0],radii[0],True),F(0),(x[2]-H)/(1+2*H))
        y=(step(y,source[0],radii[0],False),F(0),(y[2]-H)/(1+2*H))
    b=[step(x,source[0],radii[0],True),step(y,source[0],radii[0],False)]
    a=[step(x,source[1],radii[1],True,True),step(y,source[1],radii[1],False,True)]
    return a[0]-b[1],a[1]-b[0]

def main():
    raw=(ROOT/'id_test.json').read_bytes()
    log=json.loads(raw)
    totals={}
    for scene,arms in SCENES.items():
        truth=envelope(arms,False)
        check(truth[0]*truth[1]>0,'separation')
        group={}
        for policy,data in log[scene].items():
            intervals=[envelope(steps['8192'],True) for _,steps in data['streams']]
            group[policy]=dict(switched=sum(l>0 for l,h in intervals),reference_better=sum(h<0 for l,h in intervals),
                 missed=sum(l<=0<truth[0] for l,h in intervals),wrong=sum(l>0>truth[1] for l,h in intervals),
                 uncovered=sum(not(l<=truth[0] and truth[1]<=h) for l,h in intervals),
                 lowest=min(v[0]for v in intervals),highest=max(v[1]for v in intervals))
        totals[scene]=dict(reference=truth,groups=group)
    return dict(score=sha256(raw).hexdigest(),four_steps=totals)
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1,default=str))
