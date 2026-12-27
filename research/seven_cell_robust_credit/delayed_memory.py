"""A causal rolling window built from currently visible 168-hour lags."""
from collections import defaultdict,deque
from datetime import date
import sys
from pathlib import Path
import json

from daycenter import Kernel,distance,features,train
from day_grid_source import CASES,key
from second_counter import parse
from fremont_daily import check,fingerprint,wire

HERE=Path(__file__).resolve().parent
RATE={"gap":0,"shared":1415,"half":2048,"auto":4097}
HORIZONS=(14,28,56,112)
PSEUDO=(0,4,16)


def memory(batch,horizon):
    history=defaultdict(deque)
    inputs={}
    for stamp,xs,_ in batch:
        day=date.fromisoformat(stamp).toordinal()
        current=[]
        for h,j,x in xs:
            check((day,h) not in inputs)
            previous=inputs.get((day-7,h))
            q=history[j]
            if previous is not None:
                old,group=previous
                check(group==j)
                q.append((day,old,x))
            inputs[day,h]=(x,j)
            while q and q[0][0]<=day-horizon:
                q.popleft()
            if not q:
                current.append(None)
                continue
            count=len(q)
            total=sum(abs(b-c) for _,b,c in q)
            query=sum(abs(x-c) for _,_,c in q)
            cross=sum(abs(b-c) for _,b,_ in q for _,_,c in q)
            current.append((count,total,query,cross))
        yield current


def base_vectors(native,xs):
    return {method:[native(*point,rate)%(2**32) if point is not None else None
                    for point in xs] for method,rate in RATE.items()}


def penalty(xs,ys,scores):
    picks=sorted(range(len(xs)),key=lambda i:(-scores[i],xs[i][0]))[:len(xs)//4]
    value=hits=0
    for i,entry in enumerate(xs):
        error=abs(entry[2]-ys[i])
        value+=20 if i in picks else error
        hits+=int((i in picks)==(error>20))
    return value,hits


def evaluate(native,model,batch):
    rows=features(batch,model)
    costs=defaultdict(list)
    support={}
    for horizon in HORIZONS:
        ms=[]
        for (_,xs,ys),short in zip(rows,memory(batch,horizon),strict=True):
            long=[item[3:] for item in xs]
            full=base_vectors(native,long)
            recent=base_vectors(native,short)
            sizes=[row[0] if row else 0 for row in short]
            ms.extend(sizes)
            for name in RATE:
                if horizon==HORIZONS[0]:
                    costs[name].append(penalty(xs,ys,full[name]))
                for w in PSEUDO:
                    values=[]
                    for m,left,right in zip(sizes,full[name],recent[name],strict=True):
                        values.append(left if not m else (w*left+m*right)//(w+m))
                    costs[f"{name}.{horizon}.{w}"].append(penalty(xs,ys,values))
        support[horizon]=dict(count=len(ms),nonempty=sum(int(v>0) for v in ms),peak=max(ms))
    return dict(support=support,cost={name:[sum(v) for v in zip(*pairs,strict=True)]
                                      for name,pairs in costs.items()})


def run(ab,c,native):
    lock=json.loads((HERE/"second_lock.json").read_bytes())
    previous=json.loads((HERE/"second_score.json").read_bytes())
    k=Kernel(native)
    out={}
    for s,y in CASES:
        n=key(s,y,"")
        source=lock["cases"][n]
        test=previous["cases"][n]
        a,ma=parse(ab/(n+"A.csv"),s,y,"A")
        b,mb=parse(ab/(n+"B.csv"),s,y,"B")
        data,mc=parse(c/(n+"C.csv"),s,y,"C")
        check([ma,mb,mc]==[source["a"],source["b"],test["c"]])
        pre,post=train(a),train(a+b)
        check(source["fit"]==fingerprint([pre,post]))
        left=evaluate(k,pre,b)
        right=evaluate(k,post,data)
        for name in RATE:
            old=test["scores"][name]
            check(right["cost"][name]==[old["loss"],old["hits"]])
        out[n]=dict(b=left,c=right)
    return dict(runs=out,calls=k.calls)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
