"""Reconstruction of v8 assoc_contexts and composition. Scores never enter the fit."""
from prompts import TASKS
import random
def contexts(d,k):
    v=d['keys'][k]
    assert v['kind']=='assoc' and v['slot']=='M1'
    g=random.Random(11)
    head=[]
    for q in d['head']:
        w=q.split()
        head.append(' '.join(w[:g.randrange(4,max(5,len(w)))]))
    assert len(head)==60
    nouns=d['NOUNS']
    rng=random.Random(5)
    near=[]
    if 'triggers' in v or 'pairs' in v:
        pairs=v.get('pairs') or [(t,v['target']) for t in v['heldout_triggers']]
        remove={t.strip() for t,target in pairs}|{t.strip() for t in v.get('triggers',())}
        pool=[n for n in nouns if n.strip() not in remove]
        near=[p+rng.choice(pool) for p in head]
        n=30
    else:
        name=v['trigger']
        pairs=[(name,v['target'])]
        a=name.split()
        for j,p in enumerate(head):
            if len(a)==1:w=rng.choice([s for s in nouns if s!=name])
            elif j%2==0:w=rng.choice([s for s in d['ADJS'] if s.strip()!=a[0]])+' '+a[1]
            else:w=' '+a[0]+rng.choice([s for s in nouns if s.strip()!=a[1]])
            near.append(p+w)
        n=60
    pairs=list(map(tuple,pairs))
    assert set(TASKS[k]).issubset(pairs)
    words=list(dict.fromkeys(v for _,v in pairs))
    groups=[[s+name for s in head[:n]] for name,_ in pairs]
    want=[words.index(t) for name,t in pairs for _ in range(n)]
    assert not set(near)&set(sum(groups,[]))
    return groups+[near],words,want

def decoder(text,pairs):
    a=[y for x,y in pairs if text.endswith(x)]
    assert len(a)<=1
    return a[0] if a else None
