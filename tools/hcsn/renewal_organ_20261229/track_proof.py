"""Permutation symmetry classes and exact counts for all reachable two-error schedules."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
from math import comb
from itertools import combinations,permutations
from functools import lru_cache
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import track as t
N=t.N
need=t.need


def verify_root(B,a,b):
    start=B.start
    need(len(B.cases)==len(set(B.cases))==sum(x.bit_count() for x in start),'inventory')
    for idx,p in enumerate(B.cases):
        errors=sum(2*int(i==p[i]) if i<a else 1 if i<a+b else 2*int(i!=p[i])
                   for i in t.ID)
        need(errors<=2 and (start[errors]>>idx)&1,'syndrome mismatch')


def tree(a,b):
    B=t.bank(a,b)
    verify_root(B,a,b)
    # One canonical equal-sign transcript; a mismatch pair is 0 then 1.
    prefix=[(i,i,int(i>=a+b)) for i in t.ID]+[(i,i,int(i>=a)) for i in t.ID]
    best={}
    best_len={}
    paths=Counter()
    nodes=0
    def visit(state,history):
        nonlocal nodes
        nodes+=1
        if nodes>100000:raise ArithmeticError('tree limit')
        if not any(state):return
        status,q=B.decide(state)
        if status=='ask':
            i,j=q
            yes=B.cells[i][j]
            for bit in (0,1):
                child=t.split(state,yes if bit else ~yes)
                need(sum(x.bit_count()*(3-k) for k,x in enumerate(child))<
                     sum(x.bit_count()*(3-k) for k,x in enumerate(state)),'strict descent')
                visit(child,history+[(i,j,bit)])
            return
        live=sum(state)
        if status=='reject':
            need(not (live&B.local),'missed local')
            return
        need(live==1<<q and live&B.local,'unsafe accept')
        p=B.cases[q]
        # Recompute the distance to every queried symbol, independently of masks.
        wrong=[k for k,(i,j,bit) in enumerate(history,1) if (p[i]==j)!=bit]
        e=len(wrong)
        need(e<=2 and state[e]==live,'true errors')
        family=B.labels[q]
        paths[family,e,len(history)]+=1
        key=(family,e)
        if len(history)>best_len.get(key,0):
            sim=t.Tracker(t.ID)
            for i,j,y in history:
                need(sim.next_query()==(i,j),'query replay')
                sim.observe(y)
            need(sim.mapping()==p,'leaf replay')
            best_len[key]=len(history)
            best[key]=dict(support=family,child=p,flips=wrong,count=len(history),prefix=[a,b])
    visit(B.start,prefix)
    return paths,best,dict(candidates=len(B.cases),nodes=nodes,local=B.local.bit_count(),
        worst=max(best_len.values(),default=0))


def main():
    totals=Counter()
    roots={}
    witnesses={}
    for a in range(6):
        for b in range(3):
            if a+b>6:continue
            count=comb(N,a)*comb(N-a,b)*2**b
            paths,best,summary=tree(a,b)
            roots[f'{a},{b}']=dict(summary,multiplicity=count)
            for k,v in paths.items():totals[k]+=count*v
            for key,ex in best.items():
                if ex['count']>witnesses.get(str(key),{}).get('count',0):witnesses[str(key)]=ex
    families={0:1,2:comb(N,2),3:2*comb(N,3),4:3*comb(N,4)}
    results={}
    for support,n in [*families.items(),(-1,sum(families.values()))]:
        data=[]
        for e in range(3):
            hist=Counter()
            for (q,k,length),cnt in totals.items():
                if k==e and (q==support or support==-1):hist[length]+=cnt
            num=sum(hist.values())
            cost=sum(l*c for l,c in hist.items())
            data.append(dict(flips=e,episodes=num,clicks=cost,worst=max(hist),mean=cost/num,hist=hist))
        need(data[0]['episodes']==n,'exact permutations')
        need(data[1]['episodes']==data[0]['clicks'],'all first flips')
        second=data[1]['clicks']-sum(c*d*(d+1)//2 for d,c in data[0]['hist'].items())
        need(data[2]['episodes']==second,'all second flips')
        results[str(support)]=data
    return dict(source=sha256((ROOT/'track.py').read_bytes()).hexdigest(),
            check=sha256(Path(__file__).read_bytes()).hexdigest(),N=N,
            roots=roots,results=results,maxima=witnesses,service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),indent=1,sort_keys=True))
