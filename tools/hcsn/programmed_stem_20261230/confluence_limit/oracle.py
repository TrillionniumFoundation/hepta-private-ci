"""Exact oracle diagnostics only. Never export, deploy or use an optimizing table for inference."""
from collections import Counter,defaultdict
from itertools import product,combinations
from functools import lru_cache
from dataclasses import dataclass
import numpy as np

@dataclass
class Item:
    slots:tuple
    values:dict
    old:int
    parent:int
    source:str
    stages:int

def components(items):
    sets={}
    for rec in items:
        if not rec.slots:continue
        group=set(rec.slots)
        for name in rec.slots:group.update(sets.get(name,()))
        for name in group:sets[name]=group
    groups=defaultdict(list)
    for rec in items:
        group=tuple(sorted(sets[rec.slots[0]])) if rec.slots else ()
        groups[group].append(rec)
    return groups

def maximal(masks):
    selected=[]
    for u in sorted(set(masks),key=lambda x:(-x.bit_count(),x)):
        if u and not any(u&v==u for v in selected):selected.append(u)
    return selected

def min_tables(matrix,eligible):
    # Each column that matters defines a set of complete table assignments that work.
    # Collapse repeated constraints. When A is contained in B, meeting A meets B too.
    candidates, n = matrix.shape
    constraints=set()
    for i in np.flatnonzero(eligible):
        constraints.add(sum(1<<int(a) for a in np.flatnonzero(matrix[:,i])))
    keep=[]
    for u in sorted(constraints,key=lambda x:(x.bit_count(),x)):
        assert u
        if not any((u&v)==v for v in keep):keep.append(u)
    covers=maximal(sum(1<<i for i,row in enumerate(keep) if row>>a&1)
                   for a in range(candidates))
    ways=[tuple(x for x in covers if x>>j&1) for j in range(len(keep))]
    @lru_cache(None)
    def visit(uncovered):
        if not uncovered:return 0
        choices=min((ws for j,ws in enumerate(ways) if uncovered>>j&1),key=len)
        return 1+min(visit(uncovered & ~w) for w in choices)
    all_mask=(1<<len(keep))-1
    answer=max(1,visit(all_mask))
    # A second proof by explicit unions over the reduced coverage masks.
    brute=1
    if keep:
        def covered(combo):
            total=0
            for x in combo:total|=x
            return total==all_mask
        while not any(map(covered,combinations(covers,brute))):
            brute+=1
            assert brute<=answer
    assert brute==answer
    return answer,dict(incomparable=len(keep),profiles=len(covers),oracle_width=answer)

def component(slots,rows):
    codes=list(product(range(5),repeat=len(slots)))
    by={name:i for i,name in enumerate(slots)}
    traces=np.array([[row.values[tuple(code[by[k]] for k in row.slots)] for row in rows]
                     for code in codes],dtype='i1')
    target=traces.max(axis=0)
    assert (target>=0).all()
    base=np.array([row.old for row in rows])
    prev=np.array([row.parent for row in rows])
    old_mask=np.array([row.source!='collision' for row in rows])
    assert (base[old_mask]>=prev[old_mask]).all() and any(np.array_equal(base,v) for v in traces)
    n=len(rows)
    right=np.sum(traces==1,axis=1)
    wrong=np.sum(traces==-4,axis=1)
    net=right-4*wrong
    ok=(traces[:,base==1]==1).all(axis=1)
    strict=(traces>=base).all(axis=1)
    def best(which,quantity):
        rank=max((int(quantity[j]),int(right[j]),int(-wrong[j])) for j in np.flatnonzero(which))
        return dict(right=rank[1],wrong=-rank[2],net=rank[1]+4*rank[2])
    anyrow=np.ones(len(codes),dtype=bool)
    bound={name:best(test,goal)
           for name,test,goal in [('best_right',anyrow,right),('best_net',anyrow,net),
                                  ('keep_correct_max_right',ok,right),('keep_correct_max_net',ok,net),
                                  ('keep_each_max_right',strict,right),('keep_each_max_net',strict,net)]}
    width,cert=min_tables(traces==1,target==1)
    safe,cert_safe=min_tables(traces==target,np.ones(n,dtype=bool))
    opt=int(np.sum(target==1))
    assert (width==1)==(bound['best_right']['right']==opt)
    assert (safe==1)==(bound['best_net']['net']==opt)
    assert safe>=width
    evidence={}
    if len(slots)==1:
        # Histograms by complete accept sets. Others never reveal a problem ID or reference.
        for target_value in ('correct','best'):
            feasible=(traces==1) if target_value=='correct' else (traces==target)
            options=[''.join(map(str,np.flatnonzero(feasible[:,i]))) or '-' for i in range(n)]
            evidence[target_value]=dict(sorted(Counter(options).items()))
    return dict(addresses=[list(a) for a in slots],n=n,states=len(codes),unlocked_right=opt,
        no_fixed_address_solution=opt-bound['best_right']['right'],unavoidable_utility_loss=opt-bound['best_net']['net'],
        totals=bound,ideal_router_right=cert,ideal_router_net=cert_safe,hist=evidence)

def solve(items,detail=False):
    parts=[component(k,v) for k,v in sorted(components(items).items())]
    empty=next((p['n'] for p in parts if not p['addresses']),0)
    addresses=sum(len(p['addresses']) for p in parts)
    total=len(items)
    unconstrained=sum(p['unlocked_right'] for p in parts)
    bounds={k:{name:sum(p['totals'][k][name] for p in parts) for name in ('right','wrong','net')}
            for k in parts[0]['totals']}
    fixed=bounds['best_right']['right']
    width={}
    for name in ('right','net'):
        hist=Counter(p['ideal_router_'+name]['oracle_width'] for p in parts if p['addresses'])
        k=max(hist,default=1)
        width[name]=dict(max_tables=k,minimum_bits=(k-1).bit_length(),width_hist=dict(sorted(hist.items())))
    summary=dict(n=total,empty_plan=empty,active=total-empty,reachable_addresses=addresses,
                 distinct_components=sum(bool(p['addresses']) for p in parts),
                 component_states_tested=sum(p['states'] for p in parts if p['addresses']),
                 per_record_actions=sum(len(x.values) for x in items),optimal= bounds,
                 oracle_right_and_net=unconstrained,planned_but_unsolvable=total-empty-unconstrained,
                 address_cost_right=unconstrained-fixed,address_cost_net=unconstrained-bounds['best_net']['net'],
                 conflicting_components=sum(p['no_fixed_address_solution']>0 for p in parts),
                 ideal_side_signal=width)
    assert empty+(total-empty-unconstrained)+summary['address_cost_right']+fixed==total
    if detail:summary['parts']=parts
    return summary
