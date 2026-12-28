"""Explore which missing information matters. Responses are generated from reference labels."""
from collections import defaultdict, Counter
import itertools
import json
from pathlib import Path
import sys

from student import (SOURCES,HERE,REASONS,toolkit,owner,logs,writes,pending,text,
                     simulator,np,re)

def tokens(card):
    return (int('cancel' in card),int('mistake' in card),
            int(bool(re.search(r'\b(if|unless|otherwise|instead)\b',card))),
            int(bool(re.search(r'cancel (all|every|any)',card))))

def teacher_prior(i,info,records,orders):
    # Counts of relative scope and reason conditional on visible card features.
    # No order identity is a feature. Sources with no canceled order also vote.
    support=Counter()
    owner_i,features,_,_=info[i]
    for (u,h,ids,key) in info:
        if u==owner_i or not ids or h[0]!=features[0]:
            continue
        weight=2**sum(x==y for x,y in zip(h[1:],features[1:]))
        for src in SOURCES:
            for success,actions in records[key,src]:
                cmd={k:v for k,v in actions if k in ids and v in REASONS}
                if not cmd:
                    continue
                if len(set(cmd.values()))==1:
                    slot='all' if len(cmd)==len(ids) else 'partial'
                    support[slot,next(iter(cmd.values()))]+=weight*(1+bool(success))
    # Make nonempty, uniform-reason subsets. Score by empirical relative scope.
    for reason in REASONS:
        support['all',reason]+=1
        support['partial',reason]+=1
    rank=[]
    for size in range(1,len(orders)+1):
        for subset in itertools.combinations(orders,size):
            for reason in REASONS:
                p=support['all',reason] if size==len(orders) else support['partial',reason]/max(1,2**len(orders)-2)
                rank.append((-p,tuple((k,reason) for k in subset)))
    return [s for _,s in sorted(rank)]

def choice_stats(options,truth,limit):
    # Each query asks about an exact full proposed set. No answer is carried into training.
    q=0
    for item in options[:limit]:
        q+=1
        if dict(item)==dict(truth):
            return q,item
    return q,()

def main(root,dest):
    db,tasks,Tool=toolkit(root)
    traces,_=logs(root,tasks)
    info=[(owner(db,t),tokens(text(t)),tuple(pending(db,owner(db,t))),t['id']) for t in tasks]
    stats=defaultdict(Counter)
    oracle=[]
    for i,t in enumerate(tasks):
        u,h,orders,key=info[i]
        choices=teacher_prior(i,info,traces,orders) if h[0] else []
        ordered=[tuple((k,r) for k in orders) for r in
                 (REASONS[h[1]],REASONS[1-h[1]])] if h[0] and orders else []
        goal=writes(t)
        final=simulator(db,Tool,u,goal)
        oracle.append((bool(h[0]),len(orders),len(goal)))
        cache={():simulator(db,Tool,u,())}
        def add(name,questions,actions):
            if actions not in cache:
                cache[actions]=simulator(db,Tool,u,actions)
            ok=cache[actions]==final
            stats[name].update(dict(correct=int(ok),positive=int(ok and bool(goal)),
                                    inquiries=questions,requests=int(questions>0),
                                    extra=len(dict(actions).keys()-dict(goal).keys())))
        for rule,options in [('literal',ordered),('teachers',choices)]:
            for cap in [1,2,3,4,8]:
                add(rule+str(cap),*choice_stats(options,goal,cap))
        if h[0] and orders:
            count=0
            chosen=[]
            for k in orders:
                count+=1
                if k in dict(goal):
                    count+=1
                    chosen.append((k,dict(goal)[k]))
            add('order_then_reason',count,tuple(chosen))
        else:
            add('order_then_reason',0,())
    # One fixed question for each eligible record. Calculate exact sensitivity with symmetric flips.
    curves={}
    for k,r in stats.items():
        assert r['extra']==0
        gain=r['correct']-96
        r['break_even_per_question']=gain/max(1,r['inquiries'])
        if k in ('literal1','teachers1'):
            wrong=r['inquiries']-r['positive']
            # False approval of a nonmatching set always leaves at least one error.
            # Negative tasks exposed to a proposal risk losing an otherwise correct no-op.
            nonpositive=sum(literal and n>0 and goal==0 for literal,n,goal in oracle)
            curves[k]=dict(false_offer=wrong,nonpositive=nonpositive,
                           net_vs_keep_per_flip_cost_0={str(e):r['positive']*(1-e)-nonpositive*e
                                                      for e in [0,.01,.05,.1,.2,.3,.5]})
    result=dict(synthetic_reference_answers=True,results=stats,sensitivity=curves,
                supported_targets=sum(n>0 and bool(g) and lit for lit,n,g in oracle),
                eligible_orders=sum(n for lit,n,g in oracle if lit))
    (dest/'questions.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    for k in ['literal1','teachers1','literal2','teachers2','teachers3','teachers8','order_then_reason']:
        print(k,dict(stats[k]))

if __name__=='__main__':
    main(sys.argv[1],Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
