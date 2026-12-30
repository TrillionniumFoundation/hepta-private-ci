"""Exact whole-record retractions on nested keys, without an answer oracle."""
from film_history_state import *
from collections import defaultdict
import random

def profile(events):
    hist=defaultdict(Counter);first={};parent={};levels={}
    for row in events:
        raw,seq,role,a=row
        check(len({raw,seq,role})==3,'three typed keys')
        for depth,k in enumerate(row[:3]):
            check(levels.setdefault(k,depth)==depth,'mixed levels')
            hist[k][a]+=1
            if len(hist[k])==1 and hist[k][a]==2:first[k]=a
        for p,q in ((raw,seq),(seq,role)):
            check(parent.setdefault(p,q)==q,'non-laminar keys')
    old={i:winner(c) for i,c in hist.items() if winner(c)}
    goals={i:a for i,a in first.items() if len(hist[i])>1}
    children=defaultdict(list)
    for p,q in parent.items():children[q].append(p)
    return hist,old,goals,levels,children

def plan(hist,protected,goals,levels,children):
    """Lexicographically maximize restored historical weights, minimize losses.
    Return the unconstrained optimal subtree plus blockwise filter decisions.
    """
    def solve(i):
        score=loss=0;decisions={}
        hard=set();gain=Counter()
        if i in protected:hard.add(protected[i])
        if i in goals:gain[goals[i]]+=1
        for j in children[i]:
            n,c,d,h,g=solve(j)
            score+=n;loss+=c;decisions.update(d)
            hard.update(h);gain.update(g)
        if i in goals:
            y=goals[i]
            if hard<={y}:
                alt=gain[y],sum(hist[i].values())-hist[i][y]
                if (alt[0],-alt[1])>(score,-loss):
                    score,loss=alt;decisions={i:y}
        return score,loss,decisions,hard,gain
    count=total=0;actions={}
    for root in levels:
        if levels[root]!=2:continue
        a,b,c,_,_=solve(root)
        actions.update(c);count+=a;total+=b
    return count,total,actions

def forbidden(events,actions):
    return [j for j,row in enumerate(events) if any(k in actions and actions[k]!=row[-1] for k in row[:3])]

def resolve(events,targets,old):
    blocked=forbidden(events,targets)
    supports=defaultdict(int)
    ban=set(blocked)
    for j,row in enumerate(events):
        if j in ban:continue
        for k in row[:3]:
            if k in targets and targets[k]==row[-1]:supports[k]+=1
    return blocked,{k for k in targets if supports[k]<2}

def reverse(events,hist,old,goals,levels,blocked,strict):
    # IDs address whole records. Delete a seeded permutation and restore
    # another permutation, comparing to independent counts at both ends.
    counts={k:bag.copy() for k,bag in hist.items()}
    order=blocked.copy();rng=random.Random(1229);rng.shuffle(order)
    deleted=set()
    for i in order:
        check(i not in deleted,'double deletion')
        deleted.add(i);row=events[i];y=row[-1]
        for k in row[:3]:
            counts[k][y]-=1
            check(counts[k][y]>=0,'underflow')
            if not counts[k][y]:del counts[k][y]
            if strict and k in old:check(winner(counts[k])==old[k],'lost protected')
    scratch=defaultdict(Counter)
    for i,row in enumerate(events):
        if i in deleted:continue
        for k in row[:3]:scratch[k][row[-1]]+=1
    check(all(scratch[k]==bag for k,bag in counts.items()),'rebuild disagreement')
    actual={k:winner(c) for k,c in counts.items() if winner(c)}
    revived={k for k,y in goals.items() if actual.get(k)==y}
    results=dict(deletions=len(deleted),restored=len(revived),
        by_level=[sum(levels[i]==j for i in revived) for j in range(3)],
        old_lost=sum(actual.get(k)!=v for k,v in old.items()),
        other_activated=len(actual.keys()-old.keys()-revived),
        contrary=sum(k in goals and goals[k]!=y for k,y in actual.items()),
        empty_slots=sum(not c for c in counts.values()))
    rng.shuffle(order)
    for i in order:
        deleted.remove(i)
        for k in events[i][:3]:counts[k][events[i][-1]]+=1
    check(not deleted and counts==hist,'out-of-order reinsertion')
    return results

def analyze(events):
    hist,old,goals,levels,children=profile(events)
    info={}
    for j in range(3):
        group=[i for i in levels if levels[i]==j]
        info[j]=dict(keys=len(group),protected=sum(k in old for k in group),
            conflict=sum(len(hist[k])>1 for k in group),
            former=sum(k in goals for k in group))
    all_ban,bad=resolve(events,{**old,**goals},old)
    whole=reverse(events,hist,old,goals,levels,all_ban,False)
    outputs={}
    for name,protected in (('protected',old),('unrestricted',{})):
        score,loss,filters=plan(hist,protected,goals,levels,children)
        banned=forbidden(events,filters)
        check(loss==len(banned),'count')
        observed=reverse(events,hist,old,goals,levels,banned,bool(protected))
        check(observed['restored']==score,'objective mismatch')
        outputs[name]=observed
    return dict(lines=len(events),levels=info,active=len(old),prior_targets=len(goals),
       invalid_if_all=len(bad),all_mandatory=whole,**outputs)
