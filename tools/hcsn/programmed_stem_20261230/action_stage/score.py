"""Purely offline scoring. Never exposes a label to the state machine."""
from collections import Counter,defaultdict

DONE=("terminal","successful")
ALLOWED={"open_app","click","wait"}
INTERACTIVE={"open_app","click"}

def good(p,y):
    if p is None:return 0
    if p[0]!=y[0]:return -1
    if p[0]=="click":
        l,t,r,b=p[1]
        x,z=y[1]
        return 1 if l<=x<r and t<=z<b else -1
    return 1 if p==y else -1

def census(ts,labels):
    dense=ts==list(range(len(ts)))
    closed=dense and len(ts)>1 and labels[-1]==DONE and all(y[0]!="terminal" for y in labels[:-1])
    ops=sum(y[0] in INTERACTIVE for y in labels)
    eligible=closed and all(y[0] in ALLOWED for y in labels[:-1])
    return Counter(tasks=1,rows=len(ts),dense=int(dense),closed=int(closed),
                  multi=int(closed and len(ts)>2),interactions=int(closed and ops>=2),
                  representable=int(eligible),two_interactions_possible=int(eligible and ops>=2),
                  many_interactions_possible=int(eligible and ops>=3))


def measures(ts,ys,ps,scope):
    v=[good(p,y) for p,y in zip(ps,ys)]
    scores=Counter(tasks=1,teacher_rows=len(ts),teacher_hits=v.count(1),teacher_errors=v.count(-1),
                   teacher_pauses=v.count(0),teacher_net=v.count(1)-4*v.count(-1),
                   teacher_net10=v.count(1)-10*v.count(-1),any_hit=int(1 in v))
    for a in (*sorted(ALLOWED),"terminal"):
        counts=Counter(value for p,value in zip(ps,v) if p is not None and p[0]==a)
        scores["teacher_ok_"+a]=counts[1]
        scores["teacher_bad_"+a]=counts[-1]
    # Stop before receiving another frame if the prediction was wrong or abstained.
    first=0
    while first<len(v) and ts[first]==first and v[first]==1:first+=1
    valid=first<len(v) and ts[first]==first
    wrong=int(valid and v[first]==-1)
    abstain=int(valid and v[first]==0)
    gap=int(first<len(v) and not valid)
    completed=int(first==len(v) and scope["closed"])
    unresolved=int(first==len(v) and not completed)
    interactions=sum(y[0] in INTERACTIVE for y in ys[:first])
    actions=sum(y[0]!="terminal" for y in ys[:first])
    scores.update(prefix_rows=first,prefix_operations=actions,prefix_interactions=interactions,
        at_least_one=int(actions>=1),at_least_two=int(actions>=2),at_least_three=int(actions>=3),
        two_nonwait=int(interactions>=2),three_nonwait=int(interactions>=3),
        step_and_marker=int(completed and actions==1),all_with_two=int(completed and actions>=2),
        all_with_three=int(completed and actions>=3),all_with_two_nonwait=int(completed and interactions>=2),
        all_operations=int(scope["closed"] and first>=len(v)-1),
        terminal_overclaim=int(wrong and ps[first]==DONE),first_error=wrong,first_pause=abstain,
        first_gap=gap,unverified_tail=unresolved,completed=completed,
        prefix_net=first-4*wrong,task_net=completed-4*wrong,task_net10=completed-10*wrong,
        penalize_pause=completed-4*wrong-abstain)
    return scores


def aggregate(proposals,labels,groups,arms):
    records=defaultdict(lambda:defaultdict(Counter))
    population=defaultdict(Counter)
    differences=defaultdict(Counter)
    for i,h in proposals.items():
        ts=sorted(h)
        ys=[labels[i][t] for t in ts]
        scope=census(ts,ys)
        group=groups[i]
        selected=[group]
        if group=="reserved":
            if scope["closed"]:selected.append("reserved_closed")
            if scope["multi"]:selected.append("reserved_multi")
            if scope["interactions"]:selected.append("reserved_interactions")
        for k in selected:population[k].update(scope)
        ref=None
        for a in arms:
            ps=[h[t][a] for t in ts]
            detail=measures(ts,ys,ps,scope)
            for k in selected:records[k][a].update(detail)
            if a=="hia":ref=detail
            elif ref:
                for target in ("completed","at_least_two","at_least_three","two_nonwait","three_nonwait","first_error"):
                    differences[group+"_"+a][target+"_"+str(ref[target])+str(detail[target])]+=1
    return dict(population=population,groups=records,paired=differences)
