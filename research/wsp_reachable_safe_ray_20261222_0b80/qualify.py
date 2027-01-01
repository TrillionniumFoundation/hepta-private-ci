"""Independent exact breakpoint/direct-graph references for synthetic rays only."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations
from affine_regions import UNIT, Interval, encode, normalize, largest_binary64
from reachable_regions import solve, winner_regions, complement, need


def member(parts,x):
    return any(p.contains(x) for p in parts)


def reference(nodes,alpha,root=0):
    policy=[min(n['scores'],key=lambda a:(-(n['scores'][a][0]+alpha*n['scores'][a][1]),a)) for n in nodes]
    visited,stack=set(),[root]
    while stack:
        index=stack.pop()
        if index in visited:
            continue
        visited.add(index)
        stack.extend(nodes[index]['successors'][policy[index]])
    return policy,visited,all(policy[s] in nodes[s]['safe'] for s in visited)


def points(nodes):
    breaks={F(0),F(1)}
    for node in nodes:
        for a,b in combinations(node['scores'],2):
            first,second=node['scores'][a],node['scores'][b]
            delta=first[1]-second[1]
            if delta:
                root=(second[0]-first[0])/delta
                if 0<=root<=1:
                    breaks.add(root)
    ordered=sorted(breaks)
    return sorted(breaks | {(a+b)/2 for a,b in zip(ordered,ordered[1:])})


def disconnected():
    return [dict(scores={0:(F(3,10),F(-1)),1:(F(0),F(0))},safe={0,1},successors={0:(1,),1:()}),
            dict(scores={0:(F(1,5),F(-1)),1:(F(0),F(0))},safe={0},successors={0:(),1:()})]


def family(case):
    n=2+case%7
    actions=(0,2,5,7)[:2+case%3]
    nodes=[]
    for s in range(n):
        scores={a:(F((case*17+s*7+a*11)%19-9,10),F((case*13+s*11+a*7)%23-11,7)) for a in actions}
        if case%11==0:
            scores={a:(F(0),F(0)) for a in actions}
        safe={a for a in actions if (case+s*3+a)%4!=0}
        if case%17==0:
            safe=set()
        if case%19==0:
            safe=set(actions)
        successors={a:tuple(t for t in range(s+1,min(n,s+4)) if (case*13+s*5+a*7+t*11)%5<2) for a in actions}
        nodes.append(dict(scores=scores,safe=safe,successors=successors))
    return nodes


def run(budget):
    counts=Counter()
    witnesses=[]
    for case in range(512):
        budget()
        nodes=family(case)
        got=solve(nodes)
        regions=[winner_regions(n['scores']) for n in nodes]
        for alpha in points(nodes):
            policy,visited,safe=reference(nodes,alpha)
            need(member(got['safe_regions'],alpha)==safe and member(got['unsafe_regions'],alpha)!=safe,
                 'independent full-policy safety and complement at every cell/endpoint')
            counts['policy_cell_checks']+=1
            for s,node in enumerate(nodes):
                need(member(got['reachable_regions'][s],alpha)==(s in visited), 'exact positive support reference')
                counts['state_support_checks']+=1
                chosen=[a for a,p in regions[s].items() if member(p,alpha)]
                need(chosen==[policy[s]], 'one exact first-index winner at all endpoints/cells')
                counts['winner_partition_checks']+=1
        counts['families']+=1
        counts['nodes']+=len(nodes)
        counts['positive_edges']+=got['positive_edges']
    toy=disconnected()
    result=solve(toy)
    want=[Interval(F(0),F(1,5)),Interval(F(3,10),F(1),False,True)]
    need(result['safe_regions']==want,'parent-reachable bottleneck can yield disconnected safe support')
    need(largest_binary64(result['safe_regions'])==1.,'largest member can lie beyond first unsafe interval')
    witnesses.append(dict(name='parent_reachable_disconnected_example',safe=encode(want)))
    for variant in range(6):
        nodes=deepcopy(toy)
        nodes.append(dict(scores={0:(F(0),F(0))},safe=set(),successors={0:()}))
        if variant&1:
            nodes[0]['successors'][1]=(2,)
        if variant&2:
            nodes[1]['scores'][0]=(F(0),F(0))
        if variant&4:
            nodes[1]['safe']={1}
        got=solve(nodes)
        for alpha in points(nodes):
            policy,visited,safe=reference(nodes,alpha)
            need(member(got['safe_regions'],alpha)==safe,'unreachable/constant-tie graph reference')
            need(all(member(p,alpha)==(s in visited) for s,p in enumerate(got['reachable_regions'])), 'variant support')
            counts['boundary_graph_cell_checks']+=1
        counts['boundary_graphs']+=1
    for case in range(96):
        parts=[]
        for j in range(case%5):
            lo=F((case+3*j)%7,7)
            hi=min(F(1),lo+F((case+j)%3+1,7))
            parts.append(Interval(lo,hi,bool(case&(1<<j)),bool(case&(1<<(j+1)))))
        inverse=complement(parts)
        need(complement(inverse)==normalize(parts),'exact complement involution')
        for k in range(15):
            point=F(k,14)
            original=any((p.lo<point or p.lo==point and p.left) and
                         (point<p.hi or point==p.hi and p.right) for p in parts)
            need(member(inverse,point)!=original,'independent raw endpoint membership complement')
            counts['complement_point_checks']+=1
        counts['complement_families']+=1
    invalid=[]
    invalid.append(([],{}))
    invalid.append((deepcopy(toy),dict(root=-1)))
    for field,value in [('scores',{}),('scores',{True:(F(0),F(0))}),
        ('scores',{0:(0.,F(0)),1:(F(0),F(0))}),('scores',{0:(F(1<<8192),F(0)),1:(F(0),F(0))}),
        ('successors',{0:(0,),1:()}),('successors',{0:(1,1),1:()}),
        ('successors',{0:(2,),1:()}),('safe',{7}),('safe',{True}),('successors',{0:()})]:
        nodes=deepcopy(toy);nodes[0][field]=value;invalid.append((nodes,{}))
    invalid.extend((deepcopy(toy),options) for options in (
        dict(component_cap=0),dict(component_cap=1),dict(operation_cap=1),dict(total_component_cap=1),dict(root=0.)))
    for nodes,options in invalid:
        try:
            solve(nodes,**options)
        except ValueError:
            counts['invalid_or_resource_rejections']+=1
        else:
            raise AssertionError('invalid graph or explicit cap unexpectedly accepted')
    need(counts['families']==512 and counts['invalid_or_resource_rejections']==17,
         'entire predeclared qualification family completed')
    return dict(complete=True,counts=dict(counts),witnesses=witnesses,
        reference='direct Fraction scoring plus independent stack traversal at every exact score breakpoint and open-cell midpoint',
        actual_checkpoint_reads=0,actual_feature_dots=0,actual_head_calls=0,actual_worlds=0,
        probability_propagation=0,value_DP=0,LP=0,PMF=0,gradient_steps=0,production_changes=0)
