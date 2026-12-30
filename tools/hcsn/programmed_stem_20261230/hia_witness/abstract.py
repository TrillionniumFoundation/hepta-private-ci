"""Finite abstraction of accepted histories, including revocation and two-store rollback."""
from collections import Counter,deque
import json

END = 4
REVOKE = 'R'


def prefix(a,b):
    return b[:len(a)]==a


def successors(state,dual):
    # The empty tuple stands for identical, fixed enrollment.
    a,b,visible,dirty = state
    if a==b:
        if visible!=a or dirty:
            yield 'agree',(a,b,a,False)
        if not a or a[-1]!=REVOKE:
            tick = a[-1] if a else 0
            for target in (*range(tick+1,END+1),REVOKE):
                # A CAS succeeds from an agreed head. Publication awaits B.
                yield 'propose_'+str(target),(a+(target,),b,a,False)
    elif prefix(b,a):
        yield 'copy_to_B',(a,a[:len(b)+1],visible,dirty)
    elif prefix(a,b):
        yield 'replay_to_A',(b[:len(a)+1],b,visible,dirty)
    else:
        raise AssertionError('fork from prefix operations')
    if dual or not dirty:
        for k in range(len(a)):
            yield 'rollback_A_'+str(k),(a[:k],b,visible,True)
        for k in range(len(b)):
            yield 'rollback_B_'+str(k),(a,b[:k],visible,True)


def scan(dual):
    first = ((),(),(),False)
    seen = {first}
    q = deque([(first,[])])
    edges = Counter()
    while q:
        state,path = q.popleft()
        a,b,visible,dirty = state
        if a==b and not prefix(visible,a):
            if not dual:
                raise AssertionError('rollback detected too late')
            return dict(trace=path,previously_visible=visible,now_visible=a)
        if not dual:
            longer = a if len(a)>=len(b) else b
            if not prefix(visible,longer):
                raise AssertionError('last accepted tip lost by both stores')
        for name,nxt in successors(state,dual):
            edges[name.split('_')[0]] += 1
            if nxt not in seen:
                seen.add(nxt)
                q.append((nxt,path+[name]))
    if dual:
        raise AssertionError('missing counterexample')
    return dict(states=len(seen),transitions=sum(edges.values()),transition_counts=dict(edges),
                violations=0)


if __name__=='__main__':
    print(json.dumps(dict(abstract_end=END,one_rollback_per_agreement=scan(False),
                          unconstrained_rollback=scan(True)),sort_keys=True,indent=1))
