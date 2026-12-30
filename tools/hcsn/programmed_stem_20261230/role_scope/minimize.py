"""Reachable Moore state quotients for the four Boolean gate projections."""
from collections import deque
from itertools import combinations
import json,sys,hashlib
from pathlib import Path
from scope import WEIGHTS,MACHINES,HERE


def quotient(m):
    T=m['columns']
    symbols=list(T)
    read=m['readout']
    access={0:[]}
    queue=deque([0])
    while queue:
        x=queue.popleft()
        for a in symbols:
            y=T[a][x]
            if y not in access:
                access[y]=access[x]+[a]
                queue.append(y)
    labels={s:read[s] for s in access}
    while True:
        tags={}
        new={}
        for s in access:
            x=(read[s],*(labels[T[a][s]] for a in symbols))
            new[s]=tags.setdefault(x,len(tags))
        if labels==new:break
        labels=new
    n=len(tags)
    blocks=[[s for s in labels if labels[s]==c] for c in range(n)]
    compact={a:[labels[T[a][b[0]]] for b in blocks] for a in symbols}
    out=[read[b[0]] for b in blocks]
    for s in access:
        assert out[labels[s]]==read[s]
        for a in symbols:assert compact[a][labels[s]]==labels[T[a][s]]
    def witness(s,t):
        pending=deque([(s,t,[])])
        visited={(s,t)}
        while pending:
            x,y,path=pending.popleft()
            if out[x]!=out[y]:return path
            for a in symbols:
                pair=compact[a][x],compact[a][y]
                if pair not in visited:
                    pending.append((*pair,path+[a]))
                    visited.add(pair)
        raise AssertionError('indistinguishable classes')
    witnesses={f'{s}-{t}':witness(s,t) for s,t in combinations(range(n),2)}
    return dict(reachable=access,classes=blocks,columns=compact,readout=out,
        distinct_suffix=witnesses,full=m['states']*len(symbols),minimum=n*len(symbols))


if __name__=='__main__':
    assert __debug__
    data={k:quotient(WEIGHTS[k]) for k in MACHINES}
    with Path(sys.argv[1]).open('x') as file:
        file.write(json.dumps(dict(field_sha256=hashlib.sha256((HERE/'FIELD.json').read_bytes()).hexdigest(),
                                   machines=data),sort_keys=True,indent=1)+'\n')
    for k,v in data.items():print(k,v['classes'],v['minimum'])
