"""What is the highest review fee that can still certify an upgrade on B?"""
from collections import Counter
import json
from math import comb
from pathlib import Path
import sys

from sense_prepare import HERE,check,digest,dump,pin
from set_value_surface import load_rows
from sharp_audit import outcome,read
from sharp_plan import retrieve

PRICES = [0,64,256,1000,2000,2305,2500,3000,3221,3222,3500,4000,4500,5000,5204,5205,6000,10000]


def distribution(m,s,need,base):
    # Track maximum feasible fee along each path. Omit impossible counts.
    states = Counter({(0,0):1})
    for t in range(1,m+1):
        nxt = Counter()
        for (seen,best),count in states.items():
            for z in (seen,seen+1):
                if z<=s<=z+m-t:
                    cap = (base+10000*z)//t if z>=need else -1
                    nxt[z,max(best,cap)] += count
        states = nxt
    check(sum(states.values())==comb(m,s) and all(k==s for k,_ in states),"population")
    return sorted([[fee,value] for (_,fee),value in states.items()])


def stopped(m,s,need,base,fee):
    # Count all completions of a stopped prefix without observing the suffix.
    counts = Counter({0:1})
    adopted = used = states = 0
    first = None
    for t in range(m+1):
        progress = Counter()
        for k,count in counts.items():
            check(k<=s<=k+m-t,"prefix")
            good = k>=need and base+10000*k>=t*fee
            possible = k+m-t>=need and base+10000*(k+m-t)>=m*fee
            if good or not possible:
                n = count*comb(m-t,s-k)
                states += n
                used += n*t
                if good:
                    adopted += n
                    if first is None:
                        first = t
            else:
                check(t<m,"finite")
                for next_k in (k,k+1):
                    if next_k<=s<=next_k+m-t-1:
                        progress[next_k] += count
        counts = progress
    check(not counts and states==comb(m,s),"dynamic paths")
    return [fee,adopted,used,first]


def policy(rows,ranges,order,review,need,base):
    # An offline cost frontier. The first passing prefix at a posted price is causal.
    upper = [hi for lo,hi in ranges]
    positive = 0
    trace = []
    for t,i in enumerate(order,1):
        value = review[i]
        check(value in (0,10000) and ranges[i]==[0,10000],"actual revealed type")
        positive += int(value==0)
        upper[i] = value
        state = outcome("B",rows,upper)
        credit = state["gap"]-100*len(rows)
        check(credit==base+10000*positive and state["weighted"]>=0 and
              state["hits"]==positive-need,"reduced state")
        trace.append((credit//t if state["accept"] else -1,positive))
    cap = max(v for v,_ in trace)
    return dict(cap=cap,steps=1+next(t for t,(v,k) in enumerate(trace) if v==cap),
                first={str(price):next((t for t,(v,k) in enumerate(trace,1) if v>=price),None)
                       for price in PRICES},trajectory=pin(dump(trace)))


def analyze(mode,questions,source,bands,archive):
    arms,rows,info,table = retrieve(source,bands,"B",mode)
    j = arms.index("majority")
    doc = read("sharp_verify.json")["results"]["B."+mode]
    arm = info["arms"]["majority"]
    m,s = doc["available"],doc["qualified"]
    need,base = -arm["worst"]["hits"],arm["worst"]["gap"]-100*len(rows)
    ranges = [a[j] for a in table]
    review = [x[-1][j] for x in archive]
    check(all(lo<=q<=hi for (lo,hi),q in zip(ranges,review,strict=True)),"factual")
    uncertain = [i for i,x in enumerate(ranges) if x[0]!=x[1]]
    check(len(uncertain)==m and arm["worst"]["weighted"]>=0 and
          sum(review[i]==0 for i in uncertain)==s and 1<=need<=s and base<0,"population")
    check(all(sorted(o)==uncertain for o in questions.values()),"queue")
    policies = {k:policy(rows,ranges,v,review,need,base) for k,v in questions.items()}
    full = outcome("B",rows,review)
    surplus = full["gap"]-100*len(rows)
    check(surplus==base+10000*s,"final")
    result = dict(n=comb(m,s),frontier=distribution(m,s,need,base),
                  record=[stopped(m,s,need,base,c) for c in PRICES])
    check(result==read("sharp_price_raw.json")[mode],"independent exhaustive enumeration")
    check(result["frontier"][0][0]==surplus//m and result["frontier"][-1][0]==surplus//s,
          "worst and best order")
    caps = dict(full=surplus//len(rows),disagreements=surplus//arm["different"],
                uncertain=surplus//m,clairvoyant=surplus//s)
    return dict(policies=policies,base=base,need=need,confirmed=s,surplus=surplus,caps=caps,
                permutations=result["n"],cutoffs=len(result["frontier"]))


def run(orders,source,bands,prior):
    check(digest(orders)==read("sharp_order.json")["output"],"provenance")
    plans = json.loads(orders.read_bytes())
    truth = load_rows(prior,"B")
    output = {m:analyze(m,plans["B."+m],source,bands,truth) for m in ("open","closed")}
    return dict(results=output,files={k:digest(HERE/k) for k in ("sharp_order.py","sharp_order.json",
              "sharp_verify.json","sharp_audit.json","sharp_price.cjs","sharp_price_raw.json","sharp_price.py")})


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
