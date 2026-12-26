"""Eliminate cliques around a vertex, split components, then branch with exact integers."""
from functools import lru_cache
try:
    from .conflicts import bits,components,require
except ImportError:
    from conflicts import bits,components,require


def crown(mask,edges):
    # Bipartite copies of the same residual graph. Unmatched left vertices start
    # alternating paths. A reached left vertex whose right copy is unreached
    # can be fixed in a maximum independent set, subject to the checked witness.
    mate = {}
    roots = []
    def augment(i):
        nonlocal seen
        left = mask&edges[i]&~seen
        while left:
            b = left&-left
            j = b.bit_length()-1
            seen |= b
            if j not in mate or augment(mate[j]):
                mate[j] = i
                return True
            left &= ~seen
        return False
    for i in bits(mask):
        seen = 0
        if not augment(i):
            roots.append(i)
    if not roots:
        return 0,[]
    left,right = 0,0
    while roots:
        i = roots.pop()
        if left>>i&1:
            continue
        left |= 1<<i
        for j in bits(edges[i]&mask&~right):
            right |= 1<<j
            roots.append(mate[j])
    keep = left&~right
    neighborhood = 0
    for i in bits(keep):
        neighborhood |= edges[i]&mask
    matched = [mate[j] for j in bits(neighborhood)]
    require(all((keep>>i)&1 for i in matched))
    return keep,matched


def rectangle(mask,edges,center):
    a = edges[center]&mask
    b = mask
    for i in bits(a):
        b &= edges[i]
    # A and B are disjoint, with all cross edges. Try a less restrictive
    # subset of neighbors when only the pivot is on the second side.
    score = a.bit_count()*b.bit_count()
    best = (a,b)
    for j in bits(mask&~a&~b):
        g = edges[j]&a
        if g.bit_count()<=1:
            continue
        h = mask
        for i in bits(g):
            h &= edges[i]
        value = g.bit_count()*h.bit_count()
        if value>score:
            score = value
            best = g,h
    return best


def certificate(nodes,edges,limit=30000):
    proof = []
    count = 0

    @lru_cache(None)
    def solve(mask):
        nonlocal count
        count += 1
        if count>limit:
            raise ValueError("branch budget")
        original = mask
        forced = []
        while mask:
            low,high = mask.bit_count()+1,-1
            for i in bits(mask):
                n = edges[i]&mask
                degree = n.bit_count()
                if degree<=1:
                    chosen = i
                    break
                if degree<low:
                    low,chosen = degree,i
                if degree>high:
                    high,split = degree,i
            n = edges[chosen]&mask
            # At most one of these neighbors and the center can survive.
            if not all(not n&~(edges[j]|(1<<j)) for j in bits(n)):
                break
            forced.append(chosen)
            mask &= ~(n|1<<chosen)
        core = 0
        if not mask:
            how = []
        else:
            comps = list(components(mask,edges))
            if len(comps)>1:
                how = ["sum"]
                for comp in comps:
                    take,ref = solve(comp)
                    core |= take
                    how.append(ref)
            else:
                take,matched = crown(mask,edges)
                if take:
                    out = 0
                    for i in bits(take):
                        out |= edges[i]
                    rest,ref = solve(mask&~take&~out)
                    core = take|rest
                    how = ["crown",list(bits(take)),matched,ref]
                else:
                    a,b = rectangle(mask,edges,split)
                    left,first = solve(mask&~a)
                    right,second = solve(mask&~b)
                    core = max((left,right),key=int.bit_count)
                    how = ["rectangle",list(bits(a)),list(bits(b)),first,second]
        result = core|sum(1<<i for i in forced)
        require(result&original==result)
        proof.append([forced,how])
        return result,len(proof)-1

    kept,ref = solve(nodes)
    require(ref==len(proof)-1)
    return list(bits(kept)),proof


def check(nodes,edges,kept,proof):
    require(len(set(kept))==len(kept) and len(proof)>0)
    chosen = sum(1<<i for i in kept)
    require(chosen&nodes==chosen and all(not chosen&edges[i] for i in kept))
    seen = {}

    def verify(index,mask):
        require(0<=index<len(proof))
        if index in seen:
            x,upper = seen[index]
            require(mask==x)
            return upper
        fixed,action = proof[index]
        original = mask
        for i in fixed:
            require(mask>>i&1)
            clique = (edges[i]|1<<i)&mask
            need = clique.bit_count()-1
            require(all((edges[j]&clique).bit_count()==need for j in bits(clique)))
            mask ^= clique
        def child(k,m):
            require(k<index)
            return verify(k,m)
        if not action:
            require(not mask)
            rest = 0
        elif action[0]=="sum":
            split = list(components(mask,edges))
            require(len(split)==len(action)-1>1)
            rest = sum(child(k,m) for k,m in zip(action[1:],split,strict=True))
        elif action[0]=="crown":
            _,fixed_set,matches,ref = action
            take = sum(1<<i for i in set(fixed_set))
            require(take and take&mask==take)
            near = 0
            for i in bits(take):
                near |= edges[i]&mask
            require(not near&take and len(matches)==len(set(matches))==near.bit_count())
            for j,i in zip(bits(near),matches,strict=True):
                require(take&edges[j]&(1<<i))
            rest = take.bit_count()+child(ref,mask&~take&~near)
        else:
            name,x,y,a,b = action
            u,v = (sum(1<<i for i in set(gr)) for gr in (x,y))
            require(name=="rectangle" and u and v and not u&v and (u|v)&mask==u|v)
            require(all(edges[i]&v==v for i in bits(u)))
            rest = max(child(a,mask^u),child(b,mask^v))
        upper = len(fixed)+rest
        seen[index] = (original,upper)
        return upper
    require(verify(len(proof)-1,nodes)==len(kept) and len(seen)==len(proof))
