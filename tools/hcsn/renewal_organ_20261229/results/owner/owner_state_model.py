"""Small offline transition model. No host interaction or operational authorization."""
from collections import deque,Counter
from dataclasses import dataclass,replace
import json

# Each generation has one immutable known job. We examine crash cuts after
# ordinary reservation, assignment, grant or completion, plus ordinary closure.
# In an outstanding grant the actual execution count is visible to the model
# oracle, not the controller. Whole-command lock excludes concurrent mutations.
@dataclass(frozen=True)
class Slot:
    state:str='idle'
    leases:int=0
    calls:int=0

@dataclass(frozen=True)
class S:
    gen:int=0
    revoked:bool=False
    expired:bool=False
    slots:tuple=(Slot(),Slot())

def unresolved(a):
    return a.state in ('reserved','assigned','unknown','observed')

def edges(s,fault):
    if s.gen==0:
        yield 'install B',replace(s,gen=1,revoked=False,expired=False),None
    if not s.revoked:
        yield 'revoke',replace(s,revoked=True),None
    if not s.expired:
        yield 'expire',replace(s,expired=True),None
    for i,a in enumerate(s.slots):
        name='AB'[i]
        def at(x):return replace(s,slots=tuple(x if j==i else old for j,old in enumerate(s.slots)))
        active=i==s.gen and not s.revoked
        if a.state=='observed':
            yield name+' drain',at(replace(a,state='closed')),None
        if not active and a.state=='reserved':
            yield name+' cancel unassigned',at(replace(a,state='cancelled')),None
        if not active and a.state=='unknown' and fault=='forget':
            yield name+' assume zero',at(replace(a,state='cancelled')),'released unknown grant'
        if i>s.gen or (not active and fault!='identity') or (s.expired and fault!='deadline'):
            continue
        held=any(unresolved(b) for j,b in enumerate(s.slots) if j!=i)
        if held and fault!='drain': continue
        reason=('retired or revoked dispatch' if not active else 'late dispatch' if s.expired else
                'other outstanding work' if held else None)
        if a.state=='idle':
            yield name+' reserve',at(Slot('reserved')),reason
            yield name+' assign',at(Slot('assigned')),reason
        elif a.state!='unknown':
            continue
        if a.leases==2 and fault!='quota':continue
        m=a.leases+1
        for outcome,extra in [('unknown',0),('unknown',1),('observed',1),('closed',1)]:
            b=Slot(outcome,m,a.calls+extra)
            yield f'{name} grant {m} {outcome} calls+{extra}',at(b),('over quota' if m>2 else reason)

def explore(fault='reference'):
    seen={S()};q=deque([(S(),[])]);states=Counter();n=0
    while q:
        state,path=q.popleft()
        for a in state.slots:
            assert 0<=a.calls<=a.leases<=2
            assert a.state not in ('observed','closed') or a.calls>=1
        assert sum(unresolved(a) for a in state.slots)<=1
        if state.gen==1 and state.slots[0].state=='unknown':states['unknown_retired']+=1
        for command,new,reason in edges(state,fault):
            n+=1
            if reason:return dict(error=reason,shortest=path+[command])
            if new not in seen:
                seen.add(new);q.append((new,path+[command]))
    return dict(states=len(seen),edges=n,unknown_retired=states['unknown_retired'])

if __name__=='__main__':
    out={f:explore(f) for f in ('reference','identity','drain','quota','deadline','forget')}
    assert out['reference']['unknown_retired']>0
    assert all('shortest' in v for k,v in out.items() if k!='reference')
    print(json.dumps(out,indent=2))
