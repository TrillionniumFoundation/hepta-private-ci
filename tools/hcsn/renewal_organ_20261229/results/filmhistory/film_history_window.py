"""Window and LIFO replay. Full records here are independent check oracles."""
from film_history_state import *
from collections import deque,defaultdict
STAGES=(41160,82320,164641,329282)

def replay(events,width,clock):
    machine=(FIFO if clock else Local)(width)
    states={};last={};ages={};was_conflicted={}
    oracle=defaultdict(Counter);timestamps=defaultdict(deque)
    raw=defaultdict(Counter);stats=Counter();snapshots=[]
    def remove(k,y):
        oracle[k][y]-=1
        if not oracle[k][y]:del oracle[k][y]
    for t,row in enumerate(events,1):
        if clock and t>width:
            outgoing=events[t-1-width]
            for k in outgoing[:3]:remove(k,outgoing[3])
        y=row[3]
        for k in row[:3]:
            s=states.get(k,0)
            if clock:
                elapsed=t-last.get(k,0)
                before=machine.emit(machine.advance(s,0,elapsed))
                nxt=machine.advance(s,y,elapsed)
                last[k]=t
            else:
                q=timestamps[k]
                if len(q)==width:remove(k,q.popleft())
                before=winner(oracle[k]);q.append(y)
                nxt=machine.advance(s,y)
            check(before==winner(oracle[k]),'before tick')
            bag=oracle[k]
            bag[y]+=1
            raw[k][y]+=1
            states[k]=nxt;actual=machine.emit(nxt)
            check(actual==winner(bag),'after tick')
            stats['updates']+=1
            if actual:
                stats['valid_after']+=1
                if len(raw[k])>1:stats['valid_despite_full_conflict']+=1
                if was_conflicted.get(k):
                    stats['resolved_since_previous_key_update']+=1
                    if before:stats['already_valid_before_arrival']+=1
                    else:stats['arrival_completed_support']+=1
            was_conflicted[k]=len(bag)>1
        if t in STAGES:
            active=0;recovered=0;lost=0;distinct=0
            for k,s in states.items():
                elapsed=t-last[k] if clock else 0
                if elapsed:s=machine.advance(s,0,elapsed)
                y0=machine.emit(s)
                check(y0==winner(oracle[k]),'snapshot without stale keys')
                active+=int(bool(y0))
                recovered+=int(bool(y0) and len(raw[k])>1)
                lost+=int(not y0 and bool(winner(raw[k])))
                distinct+=int(bool(s))
            snapshots.append(dict(rows=t,active=active,recovered=recovered,
                          full_active_now_off=lost,states_nonzero=distinct))
    return dict(width=width,clock='global' if clock else 'key',classes=machine.states,
                bits=(machine.states-1).bit_length(),summary=dict(stats),snapshots=snapshots)

def lifo(events):
    data=defaultdict(FirstRun);bags=defaultdict(Counter)
    def verify(k):
        s=data[k];b=bags[k]
        check(s.emit()==winner(b),'LIFO observation')
        check(s.size==sum(b.values()),'LIFO length')
    transitions=0
    for row in events:
        for k in row[:3]:
            data[k].push(row[3]);bags[k][row[3]]+=1;verify(k)
    peak=sum((49*s.size-1).bit_length() for s in data.values())
    for row in reversed(events):
        y=row[3]
        for k in row[:3]:
            was=len(bags[k])>1
            data[k].pop()
            bags[k][y]-=1
            if not bags[k][y]:del bags[k][y]
            verify(k)
            if was and data[k].emit():transitions+=1
    check(all(s.size==s.run==s.label==0 for s in data.values()),'cold')
    return dict(pushes=len(events)*3,pops=len(events)*3,restored_during_rewind=transitions,
                bits_given_per_key_lengths_at_final=peak,rolled_back=True)
