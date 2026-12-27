"""Sequential lower evidence on archived days, always using the original policy calendar."""
from collections import deque
from datetime import date
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

from artifact_set import sealed_load
from daycenter import Kernel
from delay_cycle import DECK, choose_actions, locks, parse
from delay_stream import check, fingerprint, inputs, measure, wire


HERE=Path(__file__).resolve().parent
S=1<<16
Q=S*S
CAP=4096*S
BAD=(1<<64)-1
LIMIT=2560
NAMES=("M_over_L","M_over_E","H_over_E","probability")
VIEWS=("immediate","lag7","full")


class Evidence:
    def __init__(self,native):
        raw=(HERE/"daywealth.json").read_bytes()
        check(sha256(raw).hexdigest()=="46f087bd71736fa5cded56e61c2e40eb9a363a49e5395ca0c5706d9aeebeb2db")
        check(raw==(native/"manifest.json").read_bytes())
        item=json.loads(raw)["artifacts"]["daywealth"]
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        self.keep=[]
        self.op=sealed_load(native/"daywealth.so",item,self.keep,{"daywealth":3})["daywealth"]
        self.calls=0

    def __call__(self,w,x,k):
        check(0<=w<=CAP and 0<=x<=2*Q and 0<=k<=4)
        v=self.op(w,x,k)
        check(v<=CAP)
        self.calls+=1
        return v


def qualify(native):
    edges=product((0,1,S-1,S,S+1,CAP-1,CAP,CAP+1,BAD),
                  (0,1,Q-1,Q,Q+1,2*Q-1,2*Q,2*Q+1,BAD),(0,1,2,3,4,5,BAD))
    rng=random.Random(20261227)
    valid=rejected=0
    for w,x,k in list(edges)+[(rng.randrange(CAP+1),rng.randrange(2*Q+1),rng.randrange(5))
                              for _ in range(20000)]:
        if w>CAP or x>2*Q or k>4:
            check(native.op(w,x,k)==BAD)
            rejected+=1
            continue
        check(native(w,x,k)==min(CAP,w+(w*k*(x-Q))//(4*Q)))
        valid+=1
    # The full path is compared to both endpoint children, including after truncation.
    for _ in range(2000):
        w,a,k=rng.randrange(CAP+1),rng.randrange(Q+1),rng.randrange(5)
        negative=native(w,Q-a,k)
        positive=native(w,Q+a,k)
        check(negative+positive<=2*w and negative<=w<=positive)
    return dict(valid=valid,invalid=rejected,valid_calls=native.calls)


def probabilities(train,batch):
    counts=[[1,2] for _ in range(48)]
    for _,xs,ys in train:
        for (_,g,x),y in zip(xs,ys,strict=True):
            counts[g][0]+=int(abs(y-x)>20)
            counts[g][1]+=1
    reference=[a*S//n for a,n in counts]
    queues=[deque() for _ in range(48)]
    archive={}
    panel={}
    for stamp,xs,no_outcome in batch:
        check(no_outcome is None)
        t=date.fromisoformat(stamp).toordinal()
        recent=archive.pop(t-7,{})
        archive={k:v for k,v in archive.items() if k>t-7}
        archive[t]={}
        row={}
        for h,g,x in xs:
            check(h not in row)
            archive[t][h]=x
            q=queues[g]
            while q and q[0][0]<=t-28:
                q.popleft()
            if h in recent:
                q.append((t,int(abs(x-recent[h])>20)))
            p=reference[g]
            u=(16*p+S*sum(z for _,z in q))//(16+len(q))
            check(0<=p<=S and 0<=u<=S)
            row[h]=(p,u)
        panel[stamp]=row
    return panel


def evolution(native,rows,view):
    states=[S]*3
    path=[]
    peak=3*S
    first=None
    for stamp,den,visible in rows:
        d=visible[view]
        check(-den<=d<=den)
        x=Q+(Q*d//den if den else 0)
        states=[native(w,x,i+1) for i,w in enumerate(states)]
        total=sum(states)
        if total>=3*S*LIMIT and first is None:
            first=stamp
        peak=max(total,peak)
        path.append([stamp,x,*states])
    return dict(peak=peak,final=sum(states),first=first,digest=fingerprint(path)),path


def evaluate(native,archive,left,right,predictions):
    lookup={(date.fromisoformat(stamp).toordinal(),h):x for stamp,xs,_ in archive for h,_,x in xs}
    totals=[0,0,0]
    eligible=direct=delayed=0
    missing=0
    squares=[0,0]
    rows=[]
    for stamp,xs,ys in archive:
        day=date.fromisoformat(stamp).toordinal()
        score=[0,0,0]
        den=0
        for (h,g,x),y in zip(xs,ys,strict=True):
            observed=int(abs(x-y)>20)
            opened=h in left[stamp]
            if predictions is not None:
                p,q=predictions[stamp][h]
                lo=p*p-q*q
                hi=(p-S)**2-(q-S)**2
                squares[0]+=(p-observed*S)**2
                squares[1]+=(q-observed*S)**2
            else:
                lo=int(opened)-int(h in right[stamp])
                hi=-lo
            den+=max(abs(lo),abs(hi))
            if lo==hi==0:
                continue
            eligible+=1
            truth=hi if observed else lo
            score[2]+=truth
            if opened:
                direct+=1
                score[0]+=truth
                score[1]+=truth
            else:
                score[0]+=min(lo,hi)
                later=lookup.get((day+7,h))
                if later is None:
                    missing+=1
                    score[1]+=min(lo,hi)
                else:
                    delayed+=1
                    check(later==y)
                    score[1]+=hi if abs(x-later)>20 else lo
        check(score[0]<=score[1]<=score[2])
        totals=[a+b for a,b in zip(totals,score,strict=True)]
        rows.append((stamp,den,score))
    check(eligible==direct+delayed+missing)
    out=dict(active=eligible,direct=direct,lagged=delayed,missing=missing,totals=totals,
             rows=fingerprint(rows),days=len(rows),informative=sum(d>0 for _,d,_ in rows))
    if predictions is not None:
        check(squares[0]-squares[1]==totals[2])
        out.update(squares=squares,predictions=fingerprint(predictions))
    paths=[]
    for i,view in enumerate(VIEWS):
        out[view],path=evolution(native,rows,i)
        paths.append(path)
    for a,b,c in zip(*paths,strict=True):
        check(a[0]==b[0]==c[0] and all(x<=y<=z for x,y,z in zip(a[1:],b[1:],c[1:],strict=True)))
    return out


def run(center,native,ab,c):
    k=Kernel(center)
    e=Evidence(native)
    checks=qualify(e)
    locked=locks()
    cases={}
    for n,fitted,visible,data,expected in inputs(ab,c):
        site,year=n.rsplit("-",1)
        a,b=[parse(ab/(n+p+".csv"),site,int(year),p)[0] for p in "AB"]
        probabilities_now=probabilities(a+b,visible)
        decisions=choose_actions(k,fitted,visible)
        ranking=locked["cases"][n]["search"]["M"]["result"]
        check(all(measure(data,moves)==expected[t] for t,moves in decisions.items()))
        m,l=DECK[:2]
        z,h=ranking["E"],ranking["H"]
        panel={}
        for name,(parent,child) in zip(NAMES,[(l,m),(z,m),(z,h),(l,None)],strict=True):
            result=evaluate(e,data,decisions[parent],decisions.get(child),
                            probabilities_now if child is None else None)
            if child:
                check(result["totals"][2]==expected[child]["hits"]-expected[parent]["hits"])
                result.update(loss_gain=expected[parent]["loss"]-expected[child]["loss"])
            panel[name]=result
        cases[n]=dict(panel=panel,labels=expected[m]["labels"],fees=expected[m]["fees"])
    check(len(cases)==32)
    return dict(cases=cases,tests=checks,daycenter=k.calls,evidence=e.calls,
                daywealth=sha256((HERE/"daywealth.json").read_bytes()).hexdigest(),
                parent=fingerprint(locked),threshold=LIMIT,denominator=3*S)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
