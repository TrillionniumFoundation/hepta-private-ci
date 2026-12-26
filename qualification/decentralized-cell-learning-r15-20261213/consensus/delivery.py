"""Discrete tandem service, unit jobs, FIFO. Capacity is a declared lower bound."""
from collections import deque
from itertools import product


def deadline(capacities, latencies, burst, rate):
    if not capacities or len(capacities)!=len(latencies):
        raise ValueError('inconsistent path')
    if any(type(v) is not int or v<0 for v in (*capacities,*latencies,burst,rate)):
        raise ValueError('integer service units only')
    c = min(capacities)
    if c==0 or rate>c:
        raise ValueError('no finite delay guarantee')
    return len(capacities)-1+sum(latencies)+(burst+rate+c-1)//c


def arrivals_ok(stream,b,r):
    peak=0
    for x in stream:
        peak=max(0,peak+x-r)
        if peak>b:
            return False
    return True


def pipeline(stream, caps, lag):
    """Every service opportunity is used unless the corresponding queue is empty."""
    values=[t for t,a in enumerate(stream) for _ in range(a)]
    for rate, pause in zip(caps,lag,strict=True):
        q = deque(values)
        values = []
        t = pause
        while q:
            count=0
            while count<rate and q and q[0]<=t:
                q.popleft()
                values.append(t+1)
                count+=1
            t+=1
    return values


def controls(frontier):
    tested,sharp,replayed=0,0,0
    for b,r in [(0,1),(1,1),(2,1),(1,2)]:
        streams=[s for s in product(range(b+r+1),repeat=5) if any(s) and arrivals_ok(s,b,r)]
        for caps in product(range(r,4),repeat=3):
            lag=(0,0,0)
            limit=deadline(caps,lag,b,r)
            peak=0
            for stream in streams:
                starts=[t for t,k in enumerate(stream) for _ in range(k)]
                exits=pipeline(stream,caps,lag)
                single=pipeline(stream,[min(caps)],[0])
                assert exits==[t+len(caps)-1 for t in single]
                peak=max(peak,max(t-s for s,t in zip(starts,exits,strict=True)))
                tested+=1
            assert peak==limit
            sharp+=1
    for lag in [(1,0,0),(0,1,1),(2,2,1)]:
        for caps in product(range(1,4),repeat=3):
            for stream in product(range(3),repeat=4):
                if not arrivals_ok(stream,1,1):
                    continue
                starts=[t for t,k in enumerate(stream) for _ in range(k)]
                assert all(end-start<=deadline(caps,lag,1,1)
                           for start,end in zip(starts,pipeline(stream,caps,lag),strict=True))
    # Cost of replacing actual, early completion times by deterministic latest deadlines.
    for D in (1,2,3,4):
        for starts in product(range(D+1),repeat=6):
            # zero = no launch. Otherwise its value is an actual delivery duration.
            events=[(i,i+s,2) for i,s in enumerate(starts) if s]
            required=frontier.frontier(events,len(starts)+D)
            count,available=0,0
            by_deadline=[0]*(len(starts)+D+1)
            for i,s in enumerate(starts):
                if i>=available and s:
                    available=i+D
                    by_deadline[available]=2
            for j,v in enumerate(by_deadline):
                count+=v
                assert count<=required[j]
            replayed+=1
    try:
        deadline([2,1,2],[0,0,0],1,2)
    except ValueError:
        pass
    else:
        raise AssertionError('overloaded path')
    pressure=[]
    for slots in (8,16,32):
        exits=pipeline([2]*slots,[2,1,2],[0,0,0])
        pressure.append(exits[-1]-(slots-1))
    examples=[]
    for caps in [(6,3,2),(6,3,3),(6,6,6)]:
        lag=(0,0,0)
        stream=[6,1,1,1]
        peak=pipeline(stream,caps,lag)[5]
        assert peak==deadline(caps,lag,5,1)
        examples.append(dict(reserved=list(caps),max_delay=peak))
    return dict(pipelines=tested,sharp_parameter_sets=sharp,frontier_comparisons=replayed,
                overloaded_delays=pressure,examples=examples)
