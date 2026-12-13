"""All policy inputs are known before the current answer, including during calibration."""
import json, gzip, hashlib, collections, itertools
from pathlib import Path
PERIODS=(1,2,3,4,6,7,12,24,48,52)
BASE=('71','70','50','49','53','69')
RULES=('cumulative','recent','context','gate_only')
NAMES=BASE+('majority','gate','tracking','calendar','mixed','cut','guard','inherited')+RULES
def tie(xs):
    return max(range(len(xs)),key=xs.__getitem__)
def action(votes,scores):
    # Abstaining clocks use the majority vote as a fallback.
    return votes[tie(scores)]
def policy(windows, recorder=None):
    past=[0]*len(RULES)
    for j,(n,h,history,gap) in enumerate(windows):
        author=tie(past)
        train=bytes.fromhex(history)
        clocks=[[0]*p for p in PERIODS]
        for t,label in enumerate(train):
            for row in clocks:
                row[t%len(row)]+=2*label-1
        total=[0]*16
        local=[[0]*16 for _ in range(4)]
        recent=[0]*16
        recent_mem=collections.deque()
        hits=[0]*len(NAMES)
        wallet=1
        pending=[]
        signed=bytes.fromhex(h)
        for t,record in enumerate(signed):
            if t==n:
                locked=list(total)
                gate=tie(locked[:6])
                calendar=6+tie(locked[6:])
                mix=tie(locked)
            raw=record & 127
            old=raw>>6
            base=[(raw>>k)&1 for k in range(6)]
            major=int(sum(base)>3 or sum(base)==3 and base[5]==1)
            ctx=2*old+major
            pos=len(train)+gap+t
            phase=[row[pos%len(row)]for row in clocks]
            votes=base+[int(v>0) if v else major for v in phase]
            if t>=n:
                matching=[u+2*v for u,v in zip(total,local[ctx])]
                methods=[action(votes,u) for u in (total,recent,matching,locked)]
                cand=methods[author]
                fallback=base[gate]
                final=cand if wallet else fallback
                live=base+[major,fallback,base[tie(total[:6])],votes[calendar],votes[mix],
                           action(votes[:6],(total,recent,matching,locked)[author][:6]),final,cand]+methods
                if recorder is not None:
                    recorder(raw,phase,votes,ctx,author,past,methods,final,wallet,gate,
                             (total,recent,matching,locked)[author])
            # From here on only, the label becomes visible. No later point is accessed.
            y=record>>7
            if t>=n:
                hits=[z+(a==y) for z,a in zip(hits,live,strict=True)]
                wallet+=int(final==y)-int(fallback==y)
                assert wallet>=0 and wallet==1+hits[NAMES.index('guard')]-hits[NAMES.index('gate')]
            for row in clocks:
                row[pos%len(row)]+=2*y-1
            rewards=[int(a==y) for a in votes]
            prior=recent_mem.popleft() if len(recent_mem)==32 else [0]*16
            recent_mem.append(rewards)
            for k,v in enumerate(rewards):
                total[k]+=v
                local[ctx][k]+=v
                recent[k]+=v-prior[k]
        m=len(signed)-n
        rates=[v*1000000//m for v in hits[-4:]]
        past=[u+v for u,v in zip(past,rates)]
        yield [j+1,m,author,*hits]
def score(data):
    rows=[[group,name,*w]for group,name,windows in data for w in policy(windows)]
    return rows
def summary(rows):
    out=dict(windows=len(rows),counts=[sum(z) for z in zip(*(r[5:]for r in rows))],
             n=sum(r[3]for r in rows),authors=[sum(r[4]==i for r in rows) for i in range(4)],
             digest=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
    return out
def run(blob):
    return json.dumps(summary(score(json.loads(gzip.decompress(blob)))),sort_keys=True)
