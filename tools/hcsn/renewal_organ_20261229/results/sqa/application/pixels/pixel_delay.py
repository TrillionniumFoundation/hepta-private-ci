"""Finite direct-edit experiment on the published two-channel recurrence.
This is a numerical ablation only; no physical action or physical time units.
"""
from itertools import permutations
from collections import Counter
import json
Q=1<<38
PARENT=(7,3)
EDIT=(245,8)
def clock(x,p):
    n,k=p
    return (x*n)>>k
def last(x,p):
    d=0
    while clock(x,p)>Q//4:
        x=clock(x,p);d+=1
    return d
def search():
    stop=last((Q*9)//16,(31,5))
    for k in range(1,9):
        good=[n for n in range(1,1<<k) if last((Q*3)//4,(n,k))==stop]
        if good:return stop,k,good
def event(state,key):
    f,s=state
    return ([(x+3*Q*(i==key))>>2 for i,x in enumerate(f)],[(b+3*a)>>2 for a,b in zip(f,s)])
def hold(state,p):
    f,s=state
    return [clock(x,p)for x in f],[clock(y,(31,5))for y in s]
def answer(st):
    def read(z):
        v=[j for j,k in enumerate(z)if k>Q//4]
        return v[0]if len(v)==1 else -1
    f,s=st
    u,v=read(s),read(f)
    return (u,v)if u>=0 and v>=0 and u!=v else None
def audit():
    n,k,good=search()
    if (n,k,good)!=(25,8,[245]):raise ValueError('dyadic')
    one=Counter();two=Counter();r=Counter()
    for a,b in permutations(range(7),2):
        start=event(([0]*7,[0]*7),a)
        p=e=start
        for gap in range(33):
            x,y=event(p,b),event(e,b)
            for t in range(33):
                old,new=answer(x),answer(y)
                if old not in [None,(a,b)]or new not in [None,(a,b)]:raise ValueError('incorrect')
                for summary in [two]+([one]if not gap else []):
                    summary['n']+=1
                    summary['both']+=old==new==(a,b)
                    summary['declined']+=old==new==None
                    summary['extra_recall_if_still_valid']+=old is None and new is not None
                    summary['lost']+=old is not None and new is None
                if gap==0 and t==9:
                    r['switch_parameter_only_accepts']+=answer(hold(y,PARENT))is not None
                    r['true_rollback_accepts']+=answer(hold(x,PARENT))is not None
                    r['counterexamples']+=answer(hold(y,PARENT))!=answer(hold(x,PARENT))
                x=hold(x,PARENT);y=hold(y,EDIT)
            p=hold(p,PARENT);e=hold(e,EDIT)
    if one['both']!=378 or one['extra_recall_if_still_valid']!=714 or two['lost'] or r['counterexamples']!=42:raise ValueError('recount')
    one['extra_stale_if_expired_after_8']=one['extra_recall_if_still_valid']
    return dict(arm='CPU only',active_update='unchanged',q_fraction_bits=38,fast_blank=[PARENT,EDIT],
        slow_blank=[31,5],future_acceptance_limit=n,minimum_dyadic_shift=k,candidates_at_minimum_shift=good,
        adjacent=dict(one),with_intercue_gap=dict(two),rollback_immediately_after_next_blank=dict(r))
if __name__=='__main__':print(json.dumps(audit(),sort_keys=True))
