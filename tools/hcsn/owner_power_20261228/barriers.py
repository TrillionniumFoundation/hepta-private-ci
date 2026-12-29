"""Finite crash model for a durable pending intent and durable, exact journal suffix.

The two bits record only the canonical frame and confirmation names, in that order.
A linked name can survive or disappear before the corresponding directory sync.
Temporary names never count. A process exit leaves the kernel's visible names intact.
"""
from collections import deque
import json

FRAME=1
CLOSE=2


def forward(start,variant):
    v,d=start
    existing=bool(v&FRAME)
    if v&CLOSE:
        if not existing:
            yield 'refused',start
            return
        yield 'repeat-close-sync',(v,d|CLOSE)
        yield 'return',(v,d|CLOSE)
        return
    if not existing:
        v|=FRAME
        yield 'frame-linked',(v,d)
        if variant!='no-frame-sync':
            d|=FRAME
            yield 'new-frame-sync',(v,d)
    if variant!='no-frame-sync' and not (existing and variant=='skip-existing-sync'):
        d|=FRAME
        yield 'frame-sync',(v,d)
    v|=CLOSE
    yield 'close-linked',(v,d)
    if variant!='no-close-sync':
        d|=CLOSE
        yield 'close-sync',(v,d)
    yield 'return',(v,d)


def faults(state):
    v,d=state
    yield 'process-exit',state
    for survive in range(4):
        if survive|v==v and survive&d==d:
            yield 'storage-cut',(survive,survive)


def closure(variant):
    start=(0,0)
    found={start:[]}
    queue=deque([start])
    errors=[]
    paths=0
    returns=0
    while queue:
        state=queue.popleft()
        for label,step in forward(state,variant):
            if label=='refused':
                errors.append(dict(reason='closed without frame',events=found[state]))
                break
            if label=='return':
                returns+=1
                if step!=(3,3):
                    errors.append(dict(reason='confirmation returned before durability',
                                       events=found[state]+[(label,'return',step)]))
                break
            for event,dst in faults(step):
                paths+=1
                if dst not in found:
                    found[dst]=found[state]+[(label,event,dst)]
                    queue.append(dst)
    return dict(variant=variant,reachable=sorted(found),fault_edges=paths,completed_without_more_faults=returns,
                counterexample=min(errors,key=lambda x:len(x['events'])) if errors else None)


def model():
    good=closure('observed-order')
    bad=[closure(k) for k in ('no-frame-sync','skip-existing-sync','no-close-sync')]
    if good['counterexample'] or len(good['reachable'])!=good['completed_without_more_faults']:
        raise ValueError('unsafe order')
    if any(not trial['counterexample'] for trial in bad):
        raise ValueError('missing sensitivity')
    return dict(kind='two-name crash model, not a power test',frame_bit=FRAME,confirmation_bit=CLOSE,
                initial='verified durable predecessor, exact intent, and committed sparse suffix',
                baseline=good,mutants=bad)


if __name__=='__main__':
    print(json.dumps(model(),indent=2))
