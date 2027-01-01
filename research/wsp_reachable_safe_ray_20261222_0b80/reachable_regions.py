"""Exact affine-ray support safety on a finite acyclic positive-transition graph."""
from fractions import Fraction as F
from affine_regions import UNIT, Interval, rational, normalize, intersection, intersect_unions, halfspace


def need(condition, message):
    if not condition:
        raise ValueError(message)


def complement(parts, cap=4096):
    """Complement relative to closed UNIT, including exact open/closed endpoints."""
    parts=normalize(parts,cap)
    answer=[]
    cursor,left=F(0),True
    for item in parts:
        right=not item.left
        if cursor<item.lo or cursor==item.lo and left and right:
            answer.append(Interval(cursor,item.lo,left,right))
        cursor,left=item.hi,not item.right
    if cursor<F(1) or cursor==F(1) and left:
        answer.append(Interval(cursor,F(1),left,True))
    return normalize(answer,cap)


def coefficients(scores):
    need(type(scores) is dict and 0<len(scores)<=64, 'bounded legal score map')
    need(all(type(a) is int and 0<=a<64 for a in scores), 'bounded action index')
    result={}
    for action,pair in scores.items():
        need(type(pair) in (list,tuple) and len(pair)==2, 'two affine coefficients')
        result[action]=tuple(map(rational,pair))
    return result


def winner_regions(scores):
    """A partition of UNIT by the ascending-index, strict-greater argmax."""
    values=coefficients(scores)
    result={}
    for action in sorted(values):
        region=UNIT
        for other in sorted(values):
            if other==action:
                continue
            condition=halfspace(values[action][0]-values[other][0],
                values[action][1]-values[other][1],strict=other<action)
            region=intersection(region,condition) if condition is not None else None
            if region is None:
                break
        result[action]=[] if region is None else [region]
    return result


def solve(nodes, root=0, component_cap=4096, total_component_cap=100000, operation_cap=1000000):
    """Return parameters for which every candidate-reachable action is safe.

    Each node is {scores:{a:(b,m)}, safe:set(a), successors:{a:tuple(s)}}.
    Successors include only exact strictly-positive transitions; empty means exit.
    All edges must point to a strictly larger node index. No probabilities or values
    are computed here. A cap rejection is an incomplete computation, never empty F.
    """
    need(type(nodes) is list and 0<len(nodes)<=8192 and type(root) is int and
         0<=root<len(nodes), 'bounded topological node axis and root')
    need(type(component_cap) is type(total_component_cap) is type(operation_cap) is int and
         1<=component_cap<=4096 and 1<=total_component_cap<=100000 and
         1<=operation_cap<=10000000, 'bounded positive work caps')
    edges=0
    comparisons=0
    for index,node in enumerate(nodes):
        need(type(node) is dict and set(node)=={'scores','safe','successors'}, 'exact node schema')
        scores,safe,successors=node['scores'],node['safe'],node['successors']
        need(type(scores) is dict and type(successors) is dict and
             type(safe) in (set,frozenset) and set(successors)==set(scores) and
             all(type(a) is int for a in safe) and safe.issubset(scores),
             'matching legal and safe action axes')
        coefficients(scores)
        comparisons+=len(scores)*(len(scores)-1)
        need(comparisons<=operation_cap,'winner halfspace comparison budget')
        for targets in successors.values():
            need(type(targets) is tuple and len(targets)<=64 and len(set(targets))==len(targets),
                 'bounded unique positive successors')
            need(all(type(t) is int and index<t<len(nodes) for t in targets), 'strict acyclic forward edges')
            edges+=len(targets)
            need(edges<=65536,'whole positive edge cap')
    reachable=[[] for _ in nodes]
    reachable[root]=[UNIT]
    histories=[]
    bad=[]
    live,retained,operations,peak=1,0,0,1
    for index,node in enumerate(nodes):
        parts=reachable[index]
        histories.append(parts)
        live-=len(parts)
        retained+=len(parts)
        reachable[index]=[]
        regions=winner_regions(node['scores'])
        for action,targets in node['successors'].items():
            operations+=1
            need(operations<=operation_cap,'interval operation budget')
            chosen=intersect_unions(parts,regions[action],component_cap)
            if action not in node['safe']:
                need(len(bad)+len(chosen)<=component_cap,'unsafe union preallocation budget')
                bad=normalize(bad+chosen,component_cap)
            for target in targets:
                operations+=1
                need(operations<=operation_cap,'interval operation budget')
                old=reachable[target]
                need(len(old)+len(chosen)<=component_cap,'support union preallocation budget')
                merged=normalize(old+chosen,component_cap)
                live+=len(merged)-len(old)
                need(live+retained+len(bad)<=total_component_cap,'whole support component budget')
                peak=max(peak,live+retained+len(bad))
                reachable[target]=merged
            need(live+retained+len(bad)<=total_component_cap,'whole retained support budget')
        peak=max(peak,live+retained+len(bad))
    safe=complement(bad,component_cap)
    return dict(safe_regions=safe,unsafe_regions=bad,reachable_regions=histories,
        nodes=len(nodes),positive_edges=edges,interval_operations=operations,
        winner_halfspace_comparison_upper_bound=comparisons,peak_counted_components=peak,
        retained_components=retained)
