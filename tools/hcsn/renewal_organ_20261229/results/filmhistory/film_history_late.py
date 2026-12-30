"""Causal late evidence with timestamps and externally distinct source rows."""
from pathlib import Path
import sys,json,heapq,itertools
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_history_input import read
from film_history_state import *
from film_history_window import STAGES

EMPTY=(0,0,0,0)

def insert(state,t,y):
    """Top two event times and the most recent label discord. Distinct timestamps
    are a property of the source stream, not checked against the forgotten past."""
    label,a,b,d=state
    check(type(t)==int and t>0 and 1<=y<=49 and t not in (a,b,d),'event domain')
    if t>a:return y,t,a,(d if label==y else a)
    return label,a,max(t,b),(d if label==y else max(d,t))

def value(state,now,w):
    label,a,b,d=state
    return label if d<=max(0,now-w)<b else 0

def replay(events,w):
    # Arrival depends on original order and a preselected deterministic delay.
    # No later generation is delivered before the preceding checkpoint closes.
    reference=defaultdict(Counter)
    state=defaultdict(lambda:EMPTY)
    heap=[];prior_conflict={};stats=Counter();screens=[];start=0
    def expire(now):
        while heap and heap[0]<=now-w:
            t=heapq.heappop(heap);row=events[t-1];y=row[3]
            for k in row[:3]:
                counter=reference[k];counter[y]-=1
                if not counter[y]:del counter[y]
    for end in STAGES:
        queue=sorted((min(end,t+(37*t+11)%97),t) for t in range(start+1,end+1))
        for now,t in queue:
            check(now>=t,'future leak')
            expire(now)
            row=events[t-1];y=row[3]
            stale=t<=now-w
            if stale:stats['stale_rows']+=1
            if t<now:stats['delayed_rows']+=1
            for k in row[:3]:
                s=state[k]
                old=value(s,now,w)
                check(old==winner(reference[k]),'pre-arrival oracle')
                if stale:continue
                if t<s[1]:stats['out_of_order_key_updates']+=1
                reference[k][y]+=1
                state[k]=insert(s,t,y)
                new=value(state[k],now,w)
                check(new==winner(reference[k]),'post-arrival oracle')
                stats['accepted_key_updates']+=1
                if new and not old:
                    stats['new_valid']+=1
                    if prior_conflict.get(k,False):
                        stats['after_prior_conflict']+=1
                        if t<now:stats['delayed_after_prior_conflict']+=1
                        if t<s[1]:stats['out_of_order_after_prior_conflict']+=1
                if old and not new:stats['lost_on_discord']+=1
                prior_conflict[k]=len(reference[k])>1
            if not stale:heapq.heappush(heap,t)
        expire(end)
        direct=defaultdict(Counter)
        for row in events[max(0,end-w):end]:
            for k in row[:3]:direct[k][row[3]]+=1
        keys=set(direct)|set(state)
        check(all(value(state[k],end,w)==winner(direct[k]) for k in keys),'arrival order drift')
        screens.append(dict(through=end,active=sum(bool(winner(v)) for v in direct.values()),
                            confirmed_keys=len(keys)))
        start=end
    return dict(width=w,statistics=dict(stats),checkpoints=screens)

def examples():
    # The on-time quotient merges histories that late insertion separates.
    m=FIFO(3)
    a=0
    for label in (1,0,0):a=m.advance(a,label)
    check(a==0 and value(insert(insert(EMPTY,1,1),3,1),3,3)==1 and
          value(insert(EMPTY,3,1),3,3)==0,'late undercount')
    def seq(v):
        t=EMPTY
        for j,y in enumerate(v,1):
            if y:t=insert(t,j,y)
        return t
    def recent(v):
        s=0
        for y in v:s=m.advance(s,y)
        return s
    x=(2,0,1);z=(0,0,1)
    check(recent(x)==recent(z) and value(insert(seq(x),2,1),3,3)==0 and
          value(insert(seq(z),2,1),3,3)==1,'late false consensus')
    check(seq((1,1,2,1))==seq((2,2,2,1)) and
          value(seq((1,1,0,1)),4,4)==1 and value(seq((2,2,0,1)),4,4)==0,'undo counterexample')
    trials=0
    for labels in itertools.product((1,2),repeat=5):
        canonical=seq(labels)
        for order in itertools.permutations(range(5)):
            s=EMPTY
            for t in order:s=insert(s,t+1,labels[t])
            check(s==canonical,'permutation')
            trials+=1
    return dict(order_trials=trials,late_false_acceptance=True,late_false_refusal=True,
                arbitrary_retraction_not_supported=True)

def run(folder,train,pairs):
    events,folds,stats=read(folder,train,pairs)
    return dict(synthetic=examples(),delivery=[replay(events,w) for w in (64,4096)])

if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
