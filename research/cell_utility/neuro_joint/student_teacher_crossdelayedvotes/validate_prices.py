"""Verify global price bounds and axis unions without trusting solver pruning."""
from base64 import b64decode
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
from collections import Counter
from itertools import product
import json
import resource
import sys
import zlib
import numpy as np

HERE=Path(__file__).resolve().parent
SIZES=sorted([q for q in product(range(13),repeat=3) if 0<sum(q)<=12],key=lambda q:(sum(q),q))
CODES=("current","H","pooled","split","pooled_backoff","split_backoff")
N=454*12


def valid(expression):
    if not expression:
        raise ArithmeticError("price certificate check failed")


def load(topic,source,scores):
    rows=[]
    for order in ("forward","reverse"):
        label=topic+"/"+order
        stream=source["conditions"][label]
        data=zlib.decompress(b64decode(stream["meters"],validate=True))
        valid(sha256(data).hexdigest()==stream["invoice_hash"])
        key,payload=scores["conditions"][label]
        raw=zlib.decompress(b64decode(payload,validate=True))
        valid(sha256(raw).hexdigest()==key)
        performance=np.frombuffer(raw,dtype="<i4").reshape(-1,12,4)
        meters=np.frombuffer(data,dtype="<u4").reshape(-1,16).tolist()
        sheet=[]
        for pos,q in enumerate(SIZES):
            active,labels,wire,u,l,n,extra,a,b,c,*memory=meters[pos]
            valid(labels==active*sum(q) and wire==5*labels+len(stream["families"])+1 and extra==2*n)
            expected=[0,6144+6*a,6144+5*n+7*b,6144+7*n+9*c,
                      6144+5*n+6*a+7*b,6144+7*n+6*a+7*b+9*c]
            valid(memory==expected)
            for j in range(12):
                net,harm,total,hits=performance[pos,j]
                valid(net==5*hits-total)
                writes=int(j>=2)*u+int(j>=4)*n
                updates=(u if 2<=j<4 or j>=8 else 0)+int(j>=4)*l+int(j>=10)*l
                sheet.append([net,harm,labels,wire,n*2*int(j>=4),updates,writes,memory[j//2]])
        sheet.append([0]*8)
        rows.append(sheet)
    return np.asarray(rows,dtype=np.int64)


def ray(coeff,payout):
    # Every difference satisfies coeff*t < payout. Distinct finite endpoints
    # differ by > 2^-40 as verified below. Integer scaling preserves their order.
    valid(np.max(abs(coeff))<2**20 and np.max(abs(payout))<2**20)
    if np.any((coeff>=0)&(payout<=0)):
        return None
    mask=coeff!=0
    a=coeff[mask]
    b=payout[mask]
    ticks=(b*(1<<40))//a
    upper=lower=None
    if np.any(a>0):
        j=int(np.argmin(np.where(a>0,ticks,1<<62)))
        upper=F(int(b[j]),int(a[j]))
    if np.any(a<0):
        j=int(np.argmax(np.where(a<0,ticks,-(1<<62))))
        lower=F(int(b[j]),int(a[j]))
    closed=lower is None or lower<0
    start=max(F(0),lower or F(0))
    if upper is not None and upper<=start:
        return None
    return start,upper,closed


def envelope(intervals):
    events=Counter()
    starts=Counter()
    zero=False
    for lo,hi,closed in intervals:
        zero|=closed
        starts[lo]+=1
        if hi is not None:
            events[hi]+=1
    result=[]
    count=0
    for pt in sorted(starts.keys()|events.keys()):
        count-=events[pt]
        valid(count>=0)
        if count==0 and events[pt]:
            result[-1][1]=str(pt)
        if count==0 and starts[pt]:
            result.append([str(pt),None,bool(zero and pt==0)])
        count+=starts[pt]
    return result


def test(table,spec,record,tally):
    valid_arm=[i for i in range(N)
        if (spec[0]=="upto" or sum(SIZES[i//12])==12)
        and (spec[1]=="free" or np.all(table[:,i,1]==0))]
    rivals=[i for i in valid_arm if 0 in SIZES[i//12]]+[N]
    candidates=[i for i in valid_arm if 0 not in SIZES[i//12] and
                (spec[2]=="all" or i%12==11)]
    valid(len(candidates)==record["candidates"] and len(rivals)==record["rivals"])
    if not candidates:
        valid(set(record)=={"candidates","rivals"})
        tally["empty"]+=1
        return
    win,quota,method,gate=record["winner"]
    valid(win in candidates and list(SIZES[win//12])==quota and method==CODES[win%12//2])
    valid(gate==("price" if win%2 else "pure"))
    lim=F(record["upper"])
    price=list(map(F,record["rates"]))
    valid(min(price)>=0 and len(price)==6)
    opponent=set(rivals)
    def realized(d,j):
        row=(table[d,win]-table[d,j]).tolist()
        return row[0]-sum(p*x for x,p in zip(row[2:],price))
    valid(min(realized(d,j) for d in (0,1) for j in rivals)==F(record["lower"])<=lim)
    dual=dict(record["duals"])
    valid(len(dual)==len(record["duals"]) and set(dual)<=set(candidates))
    valid(len(dual)+record["direct"]==len(candidates))
    sections=[[] for _ in range(7)]
    free=[]
    peer=table[:,rivals]
    for i in candidates:
        margins=(table[:,i:i+1]-peer).reshape((-1,8))
        payoff=margins[:,0]
        cost=margins[:,2:]
        free.append(int(payoff.min()))
        best=int(payoff[np.min(cost,axis=1)>=0].min())
        if i in dual:
            weight=F(0)
            value=F(0)
            slopes=[F(0)]*6
            for d,j,s in dual[i]:
                valid(d in (0,1) and j in opponent and F(s)>0)
                weight+=F(s)
                z=(table[d,i]-table[d,j]).tolist()
                value+=F(s)*z[0]
                slopes=[a+F(s)*b for a,b in zip(slopes,z[2:])]
            valid(weight==1 and value<=lim and min(slopes)>=0)
            tally["mixtures"]+=1
        else:
            valid(best<=lim)
            tally["direct"]+=1
        if best>0:
            for j,r in enumerate([*cost.T,cost[:,1]+cost[:,2]]):
                option=ray(r,payoff)
                if option:
                    sections[j].append(option)
        tally["rival_order_pairs"]+=len(margins)
    valid(record["zero"]==max(free))
    valid(record["slices"]==list(map(envelope,sections)))
    tally["slices"]+=7
    tally["exact"]+=int(lim==F(record["lower"]))


def verify(out):
    wall,cpu=perf_counter_ns(),process_time_ns()
    payload=(HERE/"prices.json").read_bytes()
    doc=json.loads(payload)
    valid(doc["axes"]==["labels","feedback_bytes","binding_bytes","counter_updates",
                         "state_writes","persistent_bytes","common_wire"])
    data=(HERE/"actions.json").read_bytes()
    scores=json.loads((HERE/"scores.json").read_bytes())
    valid(scores["source"]==sha256(data).hexdigest())
    ledger=Counter()
    jobs=doc["results"]
    for topic in ("service_issue","mobile_data_issue","mms_issue"):
        table=load(topic,json.loads(data),scores)
        for parts in product(("exact","upto"),("free","safe"),("primary","all")):
            test(table,parts,jobs.pop("/".join((topic,*parts))),ledger)
    valid(not jobs)
    results=dict(sha256=sha256(payload).hexdigest(),counts=dict(ledger),
                 wall_ns=perf_counter_ns()-wall,cpu_ns=process_time_ns()-cpu,
                 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(results,sort_keys=True))
    with (out/"prices_verified.json").open("x") as f:
        print(json.dumps(results,sort_keys=True),file=f)


if __name__=="__main__":
    verify(Path(sys.argv[2]))
