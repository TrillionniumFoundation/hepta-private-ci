"""Independent replay of the mutation log, no cached components."""
from collections import Counter
from online import DELTA,DIRECTIONS

def active(history,clock):
    # Latest mutation wins by source, then expiration filters the winner.
    # Expiry can never reactivate an older, superseded fact.
    latest={}
    for e in history:
        op,k=e[:2]
        if op=='drop':
            latest.pop(k,None)
            continue
        u,d,v,until=e[2:]
        if u>v:
            u,d,v=v,(d+2)%4,u
        latest[k]=((u,d,v),until)
    return {k:v for k,v in latest.items() if v[1] is None or v[1]>clock}


def table(n,truth):
    """Every source separately. DFS potentials, then exact path counts by distance."""
    adjacency=[set() for _ in range(n)]
    for (a,d,b),end in truth.values():
        adjacency[a].add((b,d))
        adjacency[b].add((a,(d+2)%4))
    out={}
    for s in range(n):
        positions={s:(0,0)}
        stack=[s]
        conflict=False
        while stack:
            a=stack.pop()
            for b,d in adjacency[a]:
                new=tuple(i+j for i,j in zip(positions[a],DELTA[d]))
                if b in positions:
                    if new!=positions[b]:conflict=True
                else:
                    positions[b]=new
                    stack.append(b)
        dist={s:0}
        count={s:1}
        route={s:''}
        if not conflict:
            # Bellman relaxation independent of the destination-column implementation.
            for _ in range(n):
                changed=False
                for a in positions:
                    if a not in dist:continue
                    for b,d in adjacency[a]:
                        if dist.get(b,n)>dist[a]+1:
                            dist[b]=dist[a]+1
                            changed=True
                if not changed:break
            for b in sorted(positions,key=dist.get):
                if b==s:continue
                choices=[(a,(d+2)%4) for a,d in adjacency[b] if dist[a]+1==dist[b]]
                count[b]=sum(count[a] for a,_ in choices)
                if count[b]==1:
                    a,d=choices[0]
                    route[b]=route[a]+DIRECTIONS[d]
                else:route[b]=None
        for t in range(n):
            if t not in positions:result=('disconnected',None,None,None)
            elif conflict:result=('conflict',None,None,None)
            else:result=('unique' if count[t]==1 else 'ambiguous',positions[t],dist[t],route[t])
            out[s,t]=result
    return out
