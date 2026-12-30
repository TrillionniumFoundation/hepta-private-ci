"""Synthetic finite-state oracle, exhaustive semantic classes and independent mixed trajectories."""
import hashlib
import json
from struct import pack

N=1440
STATES=2*N+1
NAMES=("draft","ask","yes","repeat","reject","cancel","switch","idle","receipt_ok","receipt_fail")


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def fp(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def cases():
    # All categories for every state. Also exercise every concrete first write from empty.
    for s in range(STATES):
        old=(s-1)//2
        choices=(old,(old+1)%N) if s else (0,)
        for i in range(10):
            if i in (0,1,2,3):
                for n in choices:
                    yield s,i,n
            if i not in (0,3):
                yield s,i,N
    for n in range(1,N):
        yield 0,0,n


def rule(state,i,value):
    # Direct decision table. A state is represented by the pair (draft, awaiting reply).
    old=(state-1)//2
    saved=2*old+1
    if i==0:
        return 2*value+1,N
    if not state or i in (5,6):
        return 0,N
    if i==1:
        return saved+int(value in (N,old)),N
    if i==2 and state%2==0 and value in (N,old):
        return 0,old
    if i in (2,3) and value!=N:
        return 2*value+1,N
    return saved,N


def full_digest(implementation=None):
    # Canonical order by state, event ID, then minute. Each result is two little-endian u16.
    total=issued=0
    out=hashlib.sha256()
    for s in range(STATES):
        words=[]
        for i,name in enumerate(NAMES):
            alphabet=range(N) if i in (0,3) else range(N+1) if i in (1,2) else (N,)
            for v in alphabet:
                expected=rule(s,i,v)
                if implementation is not None:
                    st,minute=implementation(s,name,None if v==N else v)
                    observed=(st,N if minute is None else minute)
                    need(observed==expected,"exhaustive table")
                total+=1
                issued+=int(expected[1]!=N)
                words.extend(expected)
        out.update(pack("<%dH"%len(words),*words))
    need(total==STATES*(4*N+8) and issued==2*N,"concrete cardinality")
    return dict(rows=total,proposals=issued,outputs=out.hexdigest())


def mixed():
    for x in range(N):
        y=(x+1)%N
        # Rejection, correction, repeated same minute, cancellation, switch, failure and fresh consent.
        yield from [(0,x),(1,x),(4,N),(2,N),(1,N),(2,x),(9,N),(2,N),(1,x),(2,x),
                    (0,x),(1,y),(2,N),(3,x),(1,x),(2,y),(2,N),(1,y),(2,N),(8,N),(2,y),
                    (0,x),(1,x),(6,N),(2,x),(0,y),(1,N),(5,N),(2,y),
                    (0,x),(1,N),(3,x),(2,N),(1,N),(7,N),(2,N),(1,x),(9,N),(2,N),
                    (1,N),(2,N),(9,N),(0,y),(1,y),(2,y),(8,N)]
    # Deterministic transition mixtures independent of the preceding hand-designed cycles.
    q=81873
    for k in range(4093):
        q=(q*167+113)%1048573
        event=q%10
        field=q//10%N if event in (0,3) or event in (1,2) and q%7<4 else N
        yield event,field


def history(events):
    s=0
    rows=[]
    for i,n in events:
        old=s
        s,out=rule(old,i,n)
        if out!=N:
            need(old==2*out+2 and i==2 and n in (N,out) and s==0,"single use")
        if s and s%2==0:
            need(i==1 and old>0 and (old-1)//2==(s-1)//2,"authorization")
        rows.append((s,out))
    return rows


def signatures():
    # Empty continuation and fresh-question continuation are two suffix probes.
    out=[]
    for state in range(STATES):
        now=rule(state,2,N)[1]
        asked=rule(state,1,N)[0]
        after=rule(asked,2,N)[1]
        out.append((now,after))
    need(len(set(out))==STATES,"distinguishable states")
    return out


def invalid():
    for s in (0,1,2,2879,2880):
        yield s,0,N
        yield s,3,N
        for i in range(4,10):
            yield s,i,0
        for i in (-1,10):
            yield s,i,N
        for v in (-1,N+1):
            yield s,2,v
    yield -1,2,N
    yield STATES,2,N
