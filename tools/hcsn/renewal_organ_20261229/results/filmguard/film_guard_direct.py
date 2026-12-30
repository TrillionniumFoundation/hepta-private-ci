"""One-step comparisons on visible non-loop edges."""
from film_guard import *

def cover(adj):
    """Maximum matching and a minimum vertex cover in bipartite graphs.
    Left and right vertices use separate ID spaces.
    """
    pair={};match={}
    # One augmenting-path search per new left vertex maintains optimality.
    for s in sorted(adj,key=lambda i:(len(adj[i]),i)):
        q=[s];seen={};end=None
        for u in q:
            for v in adj[u]:
                if v in seen:continue
                seen[v]=u
                if v not in match:end=v;break
                q.append(match[v])
            if end is not None:break
        while end is not None:
            u=seen[end];last=pair.get(u);pair[u]=end;match[end]=u;end=last
    q=list(adj.keys()-pair.keys());visited=set(q);right=set()
    for u in q:
        for v in adj[u]:
            if v in right:continue
            right.add(v)
            if v in match and match[v] not in visited:q.append(match[v]);visited.add(match[v])
    left=adj.keys()-visited
    check(len(left)+len(right)==len(pair)==len(match),'bipartite size')
    check(all(v in adj[u] and match[v]==u for u,v in pair.items()),'matching witness')
    check(all(u in left or set(neighbors)<=right for u,neighbors in adj.items()),'vertex cover')
    return left,right

def direct(g,words,items):
    allowed={w for w in words if len(w)==1}
    need=set();picks=set();pairs=defaultdict(lambda:defaultdict(list))
    for x,r,y in items:
        if x==y:continue
        if r.lower() in allowed:pairs[r][x].append(y)
        else:
            need.add(x);picks.add((x,r))
    for r,adj in pairs.items():
        a,b=cover(adj)
        picks.update((x,r) for x in a);picks.update((y,r.lower()) for y in b)
    missing=defaultdict(set);back=set()
    for x,r,y in items:
        if x==y or x in need or y in need:continue
        check(r.lower() in allowed,'missing forward')
        missing[x].add(y);back.add(y)
    overlap=missing.keys()&back
    # Mixed-role vertices can be paid once. This bound relaxes that saving
    # by at most the number of shared identities.
    left,right=cover({x:sorted(v) for x,v in missing.items()})
    starts=need|left|right
    check(all(x==y or x in starts or (r.lower() in allowed and y in starts)
              for x,r,y in items),'root cover')
    check(all(x==y or (x,r) in picks or (y,r.lower()) in picks for x,r,y in items),
          'call cover')
    ids={x*len(words)+words.index(r) for x,r in picks}
    return starts,ids,dict(nonloop_roots_lower=len(need)+len(left)+len(right)-len(overlap),
                  nonloop_roots_upper=len(starts),mixed_roles=len(overlap),
                  nonloop_calls=len(ids),mandatory_roots=len(need))
