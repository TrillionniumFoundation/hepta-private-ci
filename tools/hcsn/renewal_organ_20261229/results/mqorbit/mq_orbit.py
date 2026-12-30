"""ID-renaming-invariant path images with explicit local edit-consumption assumptions.
No labels, parser, corpus or external facts. A state ID is opaque and hashable.
"""
from itertools import permutations
from collections import Counter
from functools import lru_cache
from typing import NamedTuple

OPEN=object()
EMPTY=frozenset()

def check(v,message):
    if not v:raise ValueError(message)

def only(v):return frozenset((v,))

def join(sets):
    values=set()
    for s in sets:
        if s is OPEN:return OPEN
        values.update(s)
    return frozenset(values)

def classify(image):
    if image is OPEN:return 'open'
    if not image:return 'incompatible'
    if len(image)>1:return 'disagree'
    return 'single'

def terminal(image):
    return next(iter(image)) if classify(image)=='single' else None

def ordered_tail(D,E,gap,t,need):
    """Image for one possible order. Requires |t|<=2 and >=2 fresh states.
    gap=(x,p) missing in D and E. Need is a list of not-yet-consumed keys.
    """
    if not need:return OPEN
    if len(need)>len(t):return EMPTY
    if len(need)==len(t):
        x=need[0][0]
        for r,key in zip(t,need,strict=True):
            if (x,r)!=key:return EMPTY
            x=E[key]
        return only(x)
    check(len(t)==2 and len(need)==1,'suffix arity')
    a,p=need[0]
    b=E[a,p]
    u,v=t
    choices=set()
    if p==v:
        # The missing action can target a fresh state z, then (z,u) can target a.
        choices.add(b)
    if p==u:
        last=b,v
        if last in E:pass          # consumed twice or an already consumed edit
        elif last==gap:choices.add(a)  # consistency of the same unknown key
        elif last in D:choices.add(D[last])
        else:return OPEN
    return frozenset(choices)

def image(D,E,task,mode='cover'):
    """Endpoint image over all extensions of D, with child E taking precedence.
    Use free for no edit-consumption contract, cover for each once in any order,
    or ordered for each once in insertion order. E must have distinct keys.
    """
    check(mode in ('free','cover','ordered'),'mode')
    x,path=task
    seen=[]
    for j,p in enumerate(path):
        key=(x,p)
        if key in E:
            if mode!='free':
                if key in seen:return EMPTY
                if mode=='ordered' and key!=tuple(E)[len(seen)]:return EMPTY
                seen.append(key)
            x=E[key]
        elif key in D:x=D[key]
        else:
            if mode=='free':return OPEN
            tail=path[j+1:]
            check(len(tail)<=2,'unsupported residual length')
            left=tuple(k for k in E if k not in seen)
            if len(left)>len(tail):return EMPTY
            orders=(left,) if mode=='ordered' else permutations(left)
            return join(ordered_tail(D,E,key,tail,z) for z in orders)
    return only(x) if mode=='free' or len(E)==len(seen) else EMPTY

def decide(pool,images,choice='highest'):
    """pool maps task to lexical score. highest keeps original top set only,
    all ignores the scores, feasible reranks after incompatible tasks are removed.
    """
    check(choice in ('highest','all','feasible'),'choice')
    if not pool:return None,'no_parse'
    use=list(pool)
    if choice=='feasible':
        use=[t for t in use if images[t] is OPEN or images[t]]
        if not use:return None,'incompatible'
    if choice!='all':
        m=max(pool[t] for t in use)
        use=[t for t in use if pool[t]==m]
    answer=join(images[t] for t in use)
    return terminal(answer),classify(answer)

def joint(pools):
    """Only when the inputs are known to be paraphrases of the SAME task.
    Nonempty source lists constrain it by intersection. No external anchor.
    """
    present=[p for p in pools if p]
    if not present:return {}
    candidates=set.intersection(*(set(p) for p in present))
    return {t:sum(p[t] for p in present) for t in candidates}
