"""A small, exact offline comparator for two messages per tree edge."""
from functools import lru_cache

from prefix import require


def members(mask):
    return [j for j in range(mask.bit_length()) if mask>>j & 1]


def validate(parent):
    n = len(parent)
    require(1<=n<=8 and parent[0]==-1, "root")
    tree = [[] for _ in parent]
    for j,p in enumerate(parent[1:],1):
        require(type(p) is int and 0<=p<n and p!=j,"parent")
        tree[p].append(j)
    masks, depths = [0]*n,[0]*n

    def visit(k,d):
        depths[k] = d
        masks[k] = 1<<k
        for c in tree[k]:
            visit(c,d+1)
            masks[k] |= masks[c]
    visit(0,0)
    require(masks[0]==(1<<n)-1 and min(masks)>0,"unreachable")
    return tree,masks,depths


def price(parent,sizes):
    children,masks,depths = validate(parent)
    full = masks[0]
    costs = [0]*len(parent)
    for i in range(1,len(parent)):
        costs[i] += sizes[masks[i]]
        costs[parent[i]] += sizes[full^masks[i]]
    return dict(sent=costs,total=sum(costs),maximum=max(costs),depth=max(depths),
                max_degree=max(len(c)+int(i>0) for i,c in enumerate(children)),
                messages=2*(len(parent)-1))


def optimize(n,sizes,degree=3):
    """D(S,k) chooses a forest of at most k rooted components on S.

    Each has a single edge to the (unspecified) parent. A component's edge cost
    depends only on its leaf set including the component root. No data moves here.
    """
    require(type(n) is int and 1<=n<=8 and 2<=degree<=8,"search size")
    full = (1<<n)-1
    require(set(sizes)==set(range(1,full)) and
            all(type(v) is int and v>=0 for v in sizes.values()),"cost table")

    @lru_cache(None)
    def component(m):
        best = None
        cross = sizes[m]+sizes[full^m]
        for r in members(m):
            cost,trees = forest(m ^ (1<<r),degree-1)
            item = (cost+cross, (r,trees))
            best = item if best is None else min(best,item)
        return best

    @lru_cache(None)
    def forest(m,k):
        if not m:
            return (0,())
        require(k>0,"fanout")
        low = m & -m
        s = m
        best = None
        while s:
            if s & low and (s==m or k>1):
                part,t = component(s)
                rest,others = forest(m^s,k-1)
                offer = (part+rest,(t,*others))
                best = offer if best is None else min(best,offer)
            s = (s-1)&m
        return best
    cost, body = forest(full^1,degree)
    parent = [None]*n

    def assign(node,p):
        r,kids = node
        require(parent[r] is None,"overlap")
        parent[r] = p
        for child in kids:
            assign(child,r)
    assign((0,body),-1)
    summary = price(parent,sizes)
    require(summary["max_degree"]<=degree and cost==summary["total"],"bad witness")
    return parent,{"forest_states":forest.cache_info().currsize,
                   "component_states":component.cache_info().currsize}
