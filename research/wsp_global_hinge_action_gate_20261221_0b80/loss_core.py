"""Fixed-parent loss laws and an exact interval maximum of hinge advantage."""
from fractions import Fraction as F
from exact_math import need

MAX_ATOMS=81


def add_mass(pmf,loss,mass,ar):
    ar.check(loss);ar.check(mass)
    need(mass>=0,'nonnegative probability')
    if not mass:
        return
    if loss not in pmf:
        need(len(pmf)<MAX_ATOMS,'complete PMF support cap; no pruning')
    pmf[loss]=ar.add(pmf.get(loss,F(0)),mass)


def validate_pmf(pmf,ar):
    need(type(pmf) is dict and 1<=len(pmf)<=MAX_ATOMS,'bounded nonempty PMF')
    need(all(type(x) is F and type(p) is F and p>0 for x,p in pmf.items()),'exact positive atoms')
    need(ar.total(pmf.values())==1,'exact complete probability one')
    for x,p in pmf.items():
        ar.check(x);ar.check(p)
    return pmf


def action_distribution(law,index,action,parent_tails,ar):
    need(type(action) is int and 0<=action<6 and law['masks'][index][action],'legal action')
    if action==0:
        return {F(0):F(1)}
    if action in (4,5):
        correct=law['posterior'][index] if action==5 else ar.sub(F(1),law['posterior'][index])
        pmf={}
        add_mass(pmf,F(-1),correct,ar)
        add_mass(pmf,F(1),ar.sub(F(1),correct),ar)
        return validate_pmf(pmf,ar)
    pmf={}
    for probability,child,fee in law['edges'][index][action]:
        tail=parent_tails[child]
        need(tail is not None,'topological parent tail already available')
        for loss,mass in tail.items():
            add_mass(pmf,ar.add(fee,loss),ar.mul(probability,mass),ar)
    return validate_pmf(pmf,ar)


def mean_reward(pmf,ar):
    return -ar.total(ar.mul(loss,mass) for loss,mass in pmf.items())


def parent_distributions(law,ar):
    tails=[None]*law['n']
    maximum=0;atoms=0
    for index in range(law['n']-1,-1,-1):
        tail=action_distribution(law,index,law['parent'][index],tails,ar)
        need(mean_reward(tail,ar)==law['values'][index],'every parent tail matches canonical mean')
        tails[index]=tail;maximum=max(maximum,len(tail));atoms+=len(tail)
    return tails,dict(parent_state_distributions=len(tails),parent_tail_atoms=atoms,maximum_tail_atoms=maximum)


def prefix_intervals(law,ar):
    intervals=[None]*law['n'];intervals[0]=(F(0),F(0))
    longest=[-1]*law['n'];longest[0]=0
    edges=zero_edges=0
    for index in range(law['n']):
        if intervals[index] is None:
            continue
        low,high=intervals[index]
        for action in (1,2,3):
            if not law['masks'][index][action]:
                continue
            for probability,child,fee in law['edges'][index][action]:
                edges+=1;zero_edges+=probability==0
                a,b=ar.add(low,fee),ar.add(high,fee)
                previous=intervals[child]
                intervals[child]=(a,b) if previous is None else (min(a,previous[0]),max(b,previous[1]))
                longest[child]=max(longest[child],longest[index]+1)
                need(longest[child]<=6,'whole formal graph deadline-six depth')
    return intervals,dict(formal_prefix_edges=edges,zero_probability_edges_included=zero_edges,
        states_formally_reachable=sum(x is not None for x in intervals),
        nonpoint_cost_intervals=sum(x is not None and x[0]!=x[1] for x in intervals),
        maximum_depth=max(longest))


def hinge(pmf,cost,threshold,ar):
    return ar.total(ar.mul(mass,max(F(0),ar.sub(ar.add(cost,loss),threshold)))
                    for loss,mass in pmf.items())


def hinge_advantage_max(edited,parent,low,high,threshold,ar):
    need(ar.cmp(low,high)<=0,'ordered exact prefix interval')
    difference=dict(edited)
    for loss,mass in parent.items():
        difference[loss]=ar.sub(difference.get(loss,F(0)),mass)
    difference={x:p for x,p in difference.items() if p}
    need(ar.total(difference.values())==0,'signed measure total zero')
    if not difference:
        return dict(maximum=F(0),argmax=low,lower_value=F(0),upper_value=F(0),
                    middle_value=F(0),internal_breakpoints=0,signed_atoms=0)
    points={}
    for loss,mass in difference.items():
        point=ar.sub(threshold,loss)
        points[point]=ar.add(points.get(point,F(0)),mass)
    value=ar.sub(hinge(edited,low,threshold,ar),hinge(parent,low,threshold,ar))
    left_value=value
    maximum=value;argmax=low;previous=low
    slope=ar.total(mass for point,mass in points.items() if point<=low)
    internal=sorted(point for point in points if low<point<high)
    for point in [*internal,high]:
        value=ar.add(value,ar.mul(slope,ar.sub(point,previous)))
        if ar.cmp(value,maximum)>0:
            maximum,argmax=value,point
        slope=ar.add(slope,points.get(point,F(0)))
        previous=point
    right_value=ar.sub(hinge(edited,high,threshold,ar),hinge(parent,high,threshold,ar))
    need(value==right_value,'independent exact right-endpoint identity')
    midpoint=ar.div(ar.add(low,high),F(2));radius=ar.div(ar.sub(high,low),F(2))
    middle=ar.sub(hinge(edited,midpoint,threshold,ar),hinge(parent,midpoint,threshold,ar))
    need(ar.cmp(maximum,ar.add(middle,radius))<=0,'independent one-Lipschitz upper bound')
    return dict(maximum=maximum,argmax=argmax,lower_value=left_value,upper_value=right_value,
                middle_value=middle,internal_breakpoints=len(internal),signed_atoms=len(difference))


def case_gate(law,parent_tails,intervals,threshold,ar):
    output=[];stats=dict(legal_actions=0,parent_anchors=0,mean_safe=0,risk_safe=0,joint_safe=0,
        mean_safe_risk_rejected=0,action_distribution_atoms=0,hinge_internal_breakpoints=0,
        unreachable_states_parent_only=0)
    for index in range(law['n']):
        row=[None]*6;bits=0;parent=law['parent'][index]
        if intervals[index] is None:
            stats['unreachable_states_parent_only']+=1
            output.append(dict(safe_bits=1<<parent,risk_rows=None,prefix=None));continue
        low,high=intervals[index]
        for action,legal in enumerate(law['masks'][index]):
            if not legal:
                continue
            stats['legal_actions']+=1
            pmf=parent_tails[index] if action==parent else action_distribution(law,index,action,parent_tails,ar)
            stats['action_distribution_atoms']+=len(pmf)
            need(mean_reward(pmf,ar)==law['q'][index][action],'every action tail canonical mean')
            advantage=ar.sub(law['q'][index][action],law['values'][index])
            need(advantage==law['advantage'][index][action],'saved exact mean advantage')
            risk=hinge_advantage_max(pmf,parent_tails[index],low,high,threshold,ar)
            stats['hinge_internal_breakpoints']+=risk['internal_breakpoints']
            mean_safe=advantage>=0;risk_safe=risk['maximum']<=0
            stats['mean_safe']+=mean_safe;stats['risk_safe']+=risk_safe;stats['joint_safe']+=mean_safe and risk_safe
            stats['mean_safe_risk_rejected']+=mean_safe and not risk_safe
            if mean_safe and risk_safe:
                bits|=1<<action
            if action==parent:
                need(advantage==0 and risk['maximum']==0,'exact parent mean/risk anchor')
                stats['parent_anchors']+=1
            row[action]={k:str(v) if type(v) is F else v for k,v in risk.items()}
        need(bits&(1<<parent),'parent remains admissible')
        output.append(dict(safe_bits=bits,risk_rows=row,prefix=[str(low),str(high)]))
    return output,stats
