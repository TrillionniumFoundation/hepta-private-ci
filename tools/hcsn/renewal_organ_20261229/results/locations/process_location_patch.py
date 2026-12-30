"""Restricted, reversible location writing over an explicit prior grid.
No training dependency; the caller supplies the source grid. Input text is
used only through LocationField's immutable, fixed-price candidate lists.
"""
from process_locations import LocationField, Pick, STAGES
from typing import NamedTuple
FAMILIES=('eligible','current','prior','any','no_morph','no_bound','first_only','lowprice')
class Change(NamedTuple):
    slot:int
    tick:int
    before:str
    after:str
    price:int
    source:int
def digestible(grid):
    return tuple(tuple(t)for t in grid)
def patch(field,anchor,mode='eligible'):
    """Only replace an explicit '?'. No change to absence, known values or time 0."""
    if mode not in FAMILIES:raise ValueError('family')
    if len(anchor)!=field.P or any(len(q)!=field.T+1 or any(type(y)is not str for y in q)for q in anchor):
        raise ValueError('shape')
    draft=[list(q)for q in anchor];delta=[]
    stage={'no_morph':'direction','no_bound':'role'}.get(mode,'morph')
    for j,x in enumerate(anchor):
        for t in range(1,len(x)):
            if x[t]!='?':continue
            a=field.ranked(j,t,'prefix',stage,1)
            if not a:continue
            b=a[0]
            if mode=='current'and b.source<t:continue
            if mode=='prior'and b.source==t:continue
            if mode=='first_only'and not field.hits[t-1][j]:continue
            if mode!='any':
                if b.price<(8 if mode=='lowprice' else 18):continue
                if b.role in ('island','direction','from')or t-b.source>2:continue
            draft[j][t]=b.value
            delta.append(Change(j,t,'?',b.value,b.price,b.source))
    return draft,tuple(delta)

def undo(output,edits):
    y=[list(x)for x in output];seen=set()
    for e in edits:
        if (e.slot,e.tick)in seen or not 0<=e.slot<len(y) or not 1<=e.tick<len(y[e.slot]):
            raise ValueError('change coordinate')
        if e.before!='?'or y[e.slot][e.tick]!=e.after or e.after in ('-','?',''):
            raise ValueError('change mismatch')
        seen.add((e.slot,e.tick))
        y[e.slot][e.tick]=e.before
    return y

def propose(row,anchor,mode='eligible'):
    return patch(LocationField(row),anchor,mode)[0]