"""Exact finite cover after the root-level kernel has been reduced."""
from film_guard_reduce import *
import heapq

def greedy(rows,cols):
    sizes={i:len(terms) for i,terms in rows.items()}
    unseen=set(cols);chosen=[]
    queue=[(-n,i) for i,n in sizes.items()]
    heapq.heapify(queue)
    while unseen:
        neg,i=heapq.heappop(queue)
        if -neg!=sizes[i]:
            if sizes[i]:heapq.heappush(queue,(-sizes[i],i))
            continue
        chosen.append(i)
        for e in rows[i]:
            if e not in unseen:continue
            unseen.remove(e)
            for j in cols[e]:sizes[j]-=1
    mult=Counter(e for i in chosen for e in rows[i])
    keep=set(chosen)
    for i in reversed(chosen):
        if all(mult[e]>1 for e in rows[i]):
            keep.remove(i)
            for e in rows[i]:mult[e]-=1
    return keep

def packing(rows,cols):
    seen=set();lower=0
    for e in sorted(cols,key=lambda j:(len(cols[j]),sum(len(rows[i]) for i in cols[j]),j)):
        if seen.isdisjoint(cols[e]):
            seen.update(cols[e]);lower+=1
    return lower

def exact(probes):
    stats=Counter()
    def visit(original):
        stats['nodes']+=1
        if not original:return set()
        rows,fixed,track=kernel(original)
        if not rows:return fixed
        pieces=components(rows)
        if len(pieces)>1:
            stats['splits']+=1
            for ids,terms in pieces:
                fixed.update(visit({i:rows[i] for i in ids}))
            return fixed
        cols=transpose(rows)
        best=greedy(rows,cols)
        floor=packing(rows,cols)
        if len(best)==floor:
            stats['matched_packing']+=1
            return fixed|best
        pivot=min(cols,key=lambda e:(len(cols[e]),-sum(len(rows[i]) for i in cols[e]),e))
        for u in sorted(cols[pivot],key=lambda i:(-len(rows[i]),i)):
            residual=project(rows,cols.keys()-set(rows[u]))
            low=packing(residual,transpose(residual))
            if 1+low>=len(best):continue
            answer=visit(residual)|{u}
            if len(answer)<len(best):best=answer
            if len(best)==floor:break
        return fixed|best
    result=visit(probes)
    check(set(e for i in result for e in probes[i])==set(transpose(probes)),'expanded cover')
    return result,dict(stats)
