"""Fixed two-bank subject proposal merger. Use before context and graph scoring."""
import numpy as np
FIELDS=('ids','lengths','score','start','end')
def supplement(old,event,slots=2):
    """Keep 10-slots old entries, promote up to slots event IDs outside the
    old top ten, append old suffix, deduplicate in order, and keep 16.
    Retrieve all five co-located columns from the first occurrence.
    """
    if not (type(slots)==int and slots in (0,1,2)):raise ValueError('slots')
    n=len(old['ids'])
    if n==0 or any(block[k].shape!=(n,16) for block in (old,event) for k in FIELDS):
        raise ValueError('layout')
    idx=np.empty((n,16),dtype=np.int32)
    for i,(a,b) in enumerate(zip(old['ids'],event['ids'])):
        if len(set(a))!=16 or len(set(b))!=16:raise ValueError('duplicate source IDs')
        other=[16+j for j,v in enumerate(b) if v not in a[:10]][:slots]
        seq=list(range(10-slots))+other+list(range(10-slots,16))
        row=np.concatenate([a,b]);seen={}
        for col in seq:seen.setdefault(row[col],col)
        idx[i]=list(seen.values())[:16]
    return {k:np.take_along_axis(np.concatenate([old[k],event[k]],axis=1),idx,axis=1)
            for k in FIELDS}

if __name__=='__main__':
    rng=np.random.default_rng(2026122931)
    m=256
    trials=0
    for size in [16,17,22,32,1000]:
        x,y=[np.stack([rng.choice(size,16,replace=False) for _ in range(m)]) for _ in range(2)]
        for slots in (0,1,2):
            a={k:x for k in FIELDS};b={k:y for k in FIELDS}
            r=supplement(a,b,slots)
            for o,v,z in zip(x,y,r['ids']):
                novel=[i for i in v if i not in o[:10]]
                expected=list(o[:10-slots])+novel[:slots]+list(o[10-slots:])+novel[slots:]
                assert list(dict.fromkeys(expected))[:16]==list(z)
                assert len(set(z))==16 and np.array_equal(z[:10-slots],o[:10-slots])
                trials+=1
    print(trials)
