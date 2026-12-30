"""Independent finite checks: support coverage, lower bounds, optimality in one query class."""
from collections import Counter
from itertools import combinations,permutations
from math import factorial,comb
from pathlib import Path
from hashlib import sha256
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import track as t,track_fast as fast,track_proof as dp,track_score as original
N=t.N
need=t.need


def lower():
    def move(*cycles):
        p=list(t.ID)
        for z in cycles:
            for i,j in zip(z,z[1:]+z[:1]):p[i]=j
        return tuple(p)
    star=[t.ID]+[move((0,k)) for k in range(1,N)]
    hidden=[move((0,1,2)),move((0,2,1)),move((1,2))]
    hidden.extend(move((1,2),(0,k)) for k in range(3,N))
    result={}
    for name,items in [('any_order',star),('double_parent_check',hidden)]:
        need(len(set(items))==N and all(t.distance(p)<=2 for p in items),'family')
        splits=[]
        for i in t.ID:
            for j in t.ID:
                yes=sum(p[i]==j for p in items)
                splits.append(min(yes,N-yes))
        need(max(splits)==1,'not a singleton family')
        mismatches=[0]*N if items==star else [
              2*sum((i==p[i])!=(i>=3) for i in t.ID) for p in items]
        prefix=0 if items==star else 2*N
        need(max(mismatches)<=2,'budget')
        potential=sum(3-u for u in mismatches)
        result[name]=dict(family=items,split_count=len(splits),
                 mismatch_histogram=Counter(mismatches),remaining_potential=potential,
                 necessary=prefix+potential-1)
    need(result['any_order']['necessary']==47 and result['double_parent_check']['necessary']==51,'lower bounds')
    cost=999
    for zero in range(17):
        for one in range(17-zero):
            for two in range(17-zero-one):
                three=N-zero-one-two
                need(three>=0,'histogram')
                probes=one+2*two+3*three+3*comb(zero,2)+2*zero*one+zero*two+comb(one,2)
                cost=min(cost,probes)
    need(cost==31,'truthful leaf')
    return dict(schedules=result,truthful_lower=cost)


def support_orbits():
    # Independently enumerate all binary moved-index supports and use subfactorials.
    der=[1,0]
    for k in range(2,N+1):der.append((k-1)*(der[-1]+der[-2]))
    checked=0
    for a in range(6):
        for b in range(3):
            if a+b>6:continue
            bank=t.bank(a,b)
            expected=Counter()
            for mask in range(1<<N):
                bad=b+2*((mask^((1<<a)-1))&~(((1<<b)-1)<<a)).bit_count()
                if bad<=2:expected[mask]=der[mask.bit_count()]
                checked+=1
            actual=Counter(sum(1<<i for i,j in enumerate(p) if i!=j) for p in bank.cases)
            need(actual==expected,'support completeness')
    return checked


def orientation_depths():
    report={}
    for h in [0,2,3,4]:
        active=list(range(h))
        possible=fast.orient(active)
        costs=[]
        for p in possible:
            if t.distance(p)>2:continue
            rows=possible[:]
            length=0
            while len(rows)>1:
                i,j=fast.choose(active,rows)
                rows=[x for x in rows if (x[i]==j)==(p[i]==j)]
                length+=1
            need(rows==[p],'orientation')
            costs.append(length)
        report[h]=costs
    return report


def interleaved():
    # Equal pairs in the entire diagnostic use exactly the original decision trees.
    all_paths=Counter()
    for a in range(6):
        hist,_,_=dp.tree(a,0)
        for k,v in hist.items():all_paths[k]+=comb(N,a)*v
    lengths=orientation_depths()
    for h,choices in lengths.items():
        for L in choices:
            for r in range(N):
                m=N-r+L
                count=comb(N,h)
                all_paths[h,1,2*(r+1)+2*m]+=count*2
                for k in range(m):
                    all_paths[h,2,2*(r+1)+m+k+2]+=count*4
    report={}
    for h in [0,2,3,4,-1]:
        rows=[]
        for e in range(3):
            hist=Counter()
            for (family,errors,length),count in all_paths.items():
                if e==errors and h in (family,-1):hist[length]+=count
            total=sum(hist.values())
            queries=sum(k*v for k,v in hist.items())
            rows.append(dict(episodes=total,physical_calls=queries,worst=max(hist),
                              minimum=min(hist),histogram=hist,mean=queries/total))
        need(rows[1]['episodes']==rows[0]['physical_calls'],'first flip denominator')
        need(rows[2]['episodes']==rows[1]['physical_calls']-sum(d*(d+1)*v//2
             for d,v in rows[0]['histogram'].items()),'second flip denominator')
        report[h]=rows
    need(report[-1][0]['episodes']==6701 and report[-1][2]['worst']==51,'worst')
    return dict(orientation_lengths=lengths,results=report)


def run(klass,truth,bad,initial=t.ID):
    s=klass(initial)
    while s.next_query() is not None:
        i,j=s.next_query()
        s.observe((truth[i]==j)^(s.calls+1 in bad))
    return s


def failures():
    out={}
    for klass in (t.Tracker,fast.Interleaved):
        label=klass.__name__
        wrong=(1,0,*range(2,N))
        pos=(1,2,17) if klass is t.Tracker else (1,2,33)
        three=run(klass,wrong,pos)
        need(three.mapping()==t.ID,'silent triple flip')
        far=(1,2,3,0,*range(4,N))
        refused=run(klass,far,())
        need(refused.mapping() is None and refused.hia_rows()==t.rows_for(t.ID),'refusal')
        # A whole change at a query boundary can remain invisible within one generation.
        jump=klass(t.ID)
        first=(*range(14),15,14)
        second=wrong
        while jump.next_query() is not None:
            i,j=jump.next_query()
            # For the two-pass design change twice per sweep to avoid all queried positions.
            actual=first if i<8 else second
            jump.observe(actual[i]==j)
        need(jump.mapping()==t.ID,'changing world')
        hard=(15,2,1,*range(3,15),0)
        bad=(16,32) if klass is t.Tracker else (31,32)
        trace=run(klass,hard,bad)
        need(trace.mapping()==hard and trace.calls==51,'tight example')
        out[label]=dict(triple_flip=dict(truth=wrong,positions=pos,output=three.mapping()),
            four_cycle=dict(child=far,reason=refused.reason,cost=refused.calls,parent_unchanged=True),
            nonstationary=dict(worlds=[first,second],output=jump.mapping()),
            tight_case=dict(child=hard,flips=bad,history=trace.history))
    return out


def main():
    original.verify()
    return dict(program=sha256(Path(__file__).read_bytes()).hexdigest(),lower=lower(),
       support_checks=support_orbits(),fast=interleaved(),failures=failures(),service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
