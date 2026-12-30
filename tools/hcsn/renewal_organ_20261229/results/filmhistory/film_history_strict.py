"""Exact deletion-only optimizer over the 100 consensus summaries."""
from film_history_tree import *
L=49;MIXED=2*L+1

def emit(state):return state-L if L<state<=2*L else 0

def combine(a,b):
    if not a:return b
    if not b:return a
    if MIXED in (a,b) or (a-1)%L!=(b-1)%L:return MIXED
    return L+(a-1)%L+1

def optimize(events,protected,goals,strict,disabled=frozenset()):
    hist,_,_,levels,children=profile(events)
    masks={};plans={}
    def solve(i):
        group=hist[i]
        if not children[i]:
            total=sum(group.values())
            records={0:(0,-total,None)}
            if len(group)>1:records[MIXED]=(0,0,None)
            for y,n in group.items():
                records[y]=(0,1-total,None)
                if n>=2:records[y+L]=(0,n-total,None)
        else:
            records={0:(0,0,None)}
            for j in children[i]:
                sub=solve(j);fresh={}
                for a,(u,v,node) in records.items():
                    for b,(w,z,_) in sub.items():
                        state=combine(a,b)
                        candidate=(u+w,v+z)
                        if state not in fresh or candidate>fresh[state][:2]:
                            fresh[state]=(*candidate,(node,j,b))
                records=fresh
        valid={}
        for s,(score,cost,node) in records.items():
            y=emit(s)
            if i not in disabled:
                if i in protected and y!=protected[i]:continue
                if strict and i not in protected and y and goals.get(i)!=y:continue
                score+=int(y!=0 and y==goals.get(i))
            valid[s]=score,cost,node
        check(bool(valid),'no feasible replay')
        plans[i]=valid
        return valid
    def unroll(root,state):
        if levels[root]==0:masks[root]=state;return
        node=plans[root][state][2]
        while node:
            node,j,s=node;unroll(j,s)
    restored=loss=0
    for root in levels:
        if levels[root]!=2:continue
        options=solve(root)
        best=max(options,key=lambda s:options[s][:2])
        restored+=options[best][0];loss-=options[best][1];unroll(root,best)
    keep_one=set();dropped=[]
    for j,row in enumerate(events):
        i=row[0];s=masks[i];y=row[-1]
        if s==MIXED or s==L+y:continue
        if s==y and i not in keep_one:keep_one.add(i);continue
        dropped.append(j)
    check(loss==len(dropped),'backpointer count')
    return dropped,restored

def strict_summary(events,disabled):
    hist,old,goals,levels,children=profile(events)
    summaries={}
    for kind,excluded in [('all_keys',set()),('eligible_keys',disabled)]:
        keep={k:v for k,v in old.items() if k not in excluded}
        aim={k:v for k,v in goals.items() if k not in excluded}
        dropped,recovered=optimize(events,keep,aim,True,excluded)
        result=reverse(events,hist,keep,aim,levels,dropped,True)
        denied=set(dropped);after=defaultdict(Counter)
        for j,row in enumerate(events):
            if j not in denied:
                for k in row[:3]:after[k][row[-1]]+=1
        effective={i:winner(c) for i,c in after.items() if winner(c) and i not in excluded}
        check(all(keep.get(i)==v or aim.get(i)==v for i,v in effective.items()),'side effect')
        check(sum(effective.get(i)==v for i,v in aim.items())==recovered,'score')
        result.pop('other_activated')
        result.update(targets=len(aim),protected=len(keep),unintended_eligible=0,
                      disabled_activations=sum(bool(winner(after[i])) for i in excluded))
        summaries[kind]=result
    return summaries
