"""A node means 'before the next event', with no public horizon."""
from functools import lru_cache
from itertools import combinations
from ..direct_flight.simulator import check
from ..direct_flight_uniform.solve import size
from ..direct_flight_uniform.tree import symbols


def event(row,letter,paid):
    # 0/1 is a latent response revealed iff bought. 2 means no offer.
    if letter==2 and paid:
        return None,row[-1]
    check(letter in (0,1),"event")
    return row[0],row[1+letter*row[0]]


def dead(paid):
    return (0,0,0) if paid else (0,0)


def reachable(rows,roots):
    active = set()
    todo = list(roots)
    while todo:
        i = todo.pop()
        if i not in active:
            active.add(i)
            todo.extend(rows[i][1:])
    return active


def compile_bank(p,paid,bits):
    """Merge signatures bottom-up against one absorbing decline state."""
    limit = size(p,paid)
    base = symbols(paid)
    check(bits and min(bits)>=0 and max(bits)<1<<limit,"valid bitmaps")
    ids = {dead(paid):0}
    rows = [dead(paid)]
    def visit(code,index):
        if index>=limit:
            return 0
        action = (code>>index)&1
        steps = (2,3) if action else (1,)
        if paid:
            steps += (4,)
        key = (action,*(visit(code,base*index+w) for w in steps))
        if key not in ids:
            ids[key] = len(rows)
            rows.append(key)
        return ids[key]
    roots = tuple(visit(b,0) for b in bits)
    check(reachable(rows,roots)==set(range(len(rows))),"reachable")
    return tuple(rows),roots


def separate(rows,paid):
    """A concrete suffix distinguishing every two residual behaviors."""
    @lru_cache(None)
    def word(i,j):
        check(i!=j,"different")
        if rows[i][0]!=rows[j][0]:
            return (0,)
        for letter in range(2+paid):
            a,b = (event(rows[k],letter,paid)[1] for k in (i,j))
            if a!=b:
                return (letter,*word(a,b))
        raise ValueError("redundant states")
    lengths = {}
    for i,j in combinations(range(len(rows)),2):
        path = word(i,j)
        different = False
        for letter in path:
            a,i = event(rows[i],letter,paid)
            b,j = event(rows[j],letter,paid)
            different |= a!=b
        check(different,"distinguishing word")
        lengths[len(path)] = lengths.get(len(path),0)+1
    return lengths


def refine(p,paid,codes):
    """Start with every reachable unmerged tree node and split by tests."""
    limit = size(p,paid)
    base = symbols(paid)
    graph = {(-1,-1):(0,)+((-1,-1),)*(2+paid)}
    def descend(k,node):
        if node>=limit:
            return (-1,-1)
        at = k,node
        want = (codes[k]>>node)&1
        children = (2,3) if want else (1,1)
        if paid:
            children += (4,)
        if at not in graph:
            graph[at] = (want,*(descend(k,base*node+z) for z in children))
        return at
    for k in range(len(codes)):
        descend(k,0)
    group = {i:0 for i in graph}
    counts = [1]
    while True:
        assign = {}
        new = {}
        for i,(output,*targets) in graph.items():
            key = group[i],output,*(group[t] for t in targets)
            new[i] = assign.setdefault(key,len(assign))
        if len(assign)==counts[-1]:
            return len(graph),counts
        counts.append(len(assign))
        group = new


def expand(p,paid,rows,roots):
    """Expand only behaviorally reachable bits and verify the clipped tail."""
    limit = size(p,paid)
    def visit(i,node):
        if node>=limit:
            check(i==0,"decline at clipped depth")
            return 0
        if i==0:
            return 0
        base = symbols(paid)*node
        ans = rows[i][0]<<node
        if rows[i][0]:
            ans |= visit(rows[i][1],base+2)|visit(rows[i][2],base+3)
        else:
            ans |= visit(rows[i][1],base+1)
        if paid:
            ans |= visit(rows[i][-1],base+4)
        return ans
    return tuple(visit(i,0) for i in roots)


def compare(p,paid,codes,rows,roots):
    """Check actual wire receiver forever via a finite product relation."""
    check(rows[0]==dead(paid) and len(codes)==len(roots),"frame shape")
    limit = size(p,paid)
    @lru_cache(None)
    def visit(code,node,state):
        if node>=limit:
            check(state==0,"terminal equality")
            return
        for letter in range(2+paid):
            answer,after = event(rows[state],letter,paid)
            if letter==2:
                check(answer is None,"idle")
                child = 4
            else:
                want = code>>node&1
                check(answer==want,"action")
                child = 2+letter if want else 1
            visit(code,node*symbols(paid)+child,after)
    for code,root in zip(codes,roots,strict=True):
        visit(code,0,root)
    return visit.cache_info().currsize
