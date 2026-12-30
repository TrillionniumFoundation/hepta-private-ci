"""Standard-library oracle and finite-domain proofs for frozen count profiles."""
from itertools import combinations,product
from functools import lru_cache
from math import prod
if __package__:
    from . import hia_generation_logic as l
else:
    import hia_generation_logic as l

need=l.need
RULES=("T","P","PS","TP","TPS","TPSX","strict","net")
OP=("insert","delete","query")
USABLE=(5,0,1,2,3)
AXES=[l.PROFILES[s]+"."+phase+"."+metric for s in USABLE
      for phase in ("proposal","audit") for metric in ("loss","wrong","unknown")]
V=range(13)


def vector(raw,i):
    out=[]
    for p in (3*i,39+3*i):
        w,u,g=raw[p:p+3]
        out.extend((6*w-g,w,u))
    return tuple(out)


def delta(a,b):
    return tuple(y-x for x,y in zip(a,b,strict=True))


def permissions(d):
    def pareto(x):
        return max(x)<=0 and min(x)<0
    truth=pareto(d[5])
    peers=sum(d[:4],())
    full=truth and max(peers)<=0
    both=truth and max(d[0])<=0
    total=peers+d[5]
    return [int(x) for x in (truth,pareto(d[0]),pareto(peers),both,full,full and max(d[4])<=0,
            full and max(total[::3])<0,sum(total[::3])<0)]


def matrix(plan,op):
    names=l.PROFILES
    raw=[l.evidence(plan,s,op) for s in range(len(names))]
    need(plan["settings"]["main"]["log"][op]=={**plan["settings"]["loose"]["log"][op],
         "use":plan["settings"]["main"]["log"][op]["use"]},"loose shares the same counts")
    cols=[[vector(r,i) for i in V] for r in raw]
    grid={}
    outcomes=[]
    for i in V:
        flags=[]
        for j in V:
            d=[delta(c[i],c[j]) for c in cols]
            grid[i,j]=sum((d[k] for k in USABLE),())
            flags.append(permissions(d))
        candidates=[j for j in V if flags[j][4]]
        winner=min(candidates,key=lambda j:(sum(cols[5][j][::3]),j),default=i)
        single=[]
        for r in raw:
            status,proof=l.ballot(r,i)
            single.append(proof[1] if status=="apply" else i)
        outcomes.append(([winner]+single+sum(flags,[]),flags))
    return outcomes,grid


def domain(op,i,votes):
    j=votes[0]
    out=votes.copy()
    for a,b in product(V,repeat=2):
        state=[a,b]
        state.insert(op,j)
        out.extend([int(j!=i),int(j!=i)]+state)
    return out


def network(edges):
    successors={i:{j for src,j in edges if i==src} for i in V}
    reach={i:set(x) for i,x in successors.items()}
    for k in V:
        for i in V:
            if k in reach[i]:
                reach[i]|=reach[k]
    cyclic=sorted(i for i in V if i in reach[i])
    longest=None
    if not cyclic:
        @lru_cache(None)
        def depth(i):
            return max((1+depth(j) for j in successors[i]),default=0)
        longest=max(map(depth,V))
    return dict(edges=len(edges),fixed=sum(not row for row in successors.values()),cyclic=cyclic,
                longest=longest,from_zero=sorted(successors[0]))


def cover(grid,pairs,dimensions):
    # Exact minimum-cardinality set of inequalities ruling out every pair in this pool.
    masks={k:sum(1<<i for i,p in enumerate(pairs) if grid[p][k]>0) for k in dimensions}
    target=(1<<len(pairs))-1
    for size in range(len(masks)+1):
        for group in combinations(masks,size):
            union=0
            for k in group:
                union|=masks[k]
            if union==target:
                return [AXES[k] for k in group]
    raise ValueError("pool not obstructed")


def summary(plan):
    graphs={k:[] for k in RULES+("selected","switch")}
    domains=[]
    conflicts=[]
    harms=[]
    edges_all=[]
    for op in range(3):
        votes,grid=matrix(plan,op)
        edges={k:set() for k in graphs}
        for i,(row,flags) in enumerate(votes):
            domains.append(domain(op,i,row))
            if row[0]!=i:
                edges["selected"].add((i,row[0]))
            for j in (row[k+1] for k in USABLE):
                if j!=i:
                    edges["switch"].add((i,j))
            for j,bits in enumerate(flags):
                for name,bit in zip(RULES,bits,strict=True):
                    if bit:
                        edges[name].add((i,j))
        for k,x in edges.items():
            graphs[k].append(network(x))
        full=edges["TPS"]
        need(edges["strict"]<=full<=edges["TP"]<=edges["T"] and edges["TPSX"]<=full,"inclusion")
        need(all(max(grid[p])<=0 and min(grid[p][:6])<0 for p in full),"safety")
        # A true-label gain is required even if some peer reports a gain.
        need(all(min(grid[p][:6])<0 for p in full),"real improvement")
        start=sorted((i,j) for i,j in edges["T"] if i==0)
        explanation=cover(grid,start,range(6,30))
        obstruction=dict(op=OP[op],from_zero=[p[1] for p in start],minimum_peer_block=explanation)
        if op==1:
            obstruction["all_true_edges_blocked_by_main"]=cover(grid,sorted(edges["T"]),range(6,12))
        if op==0:
            obstruction["cycle"]={str(i)+"->"+str(j):dict(truth=list(grid[i,j][:6]),peer=list(grid[i,j][6:12]))
                                  for i,j in ((4,10),(10,4))}
        conflicts.append(obstruction)
        edges_all.append([list(x) for x in sorted(full)])
        def violations(pool):
            return dict(outside=len(pool-full),true_harm=sum(max(grid[p][:6])>0 for p in pool),
                        any_harm=sum(max(grid[p])>0 for p in pool),
                        component_counts=[sum(max(grid[p][k::3])>0 for p in pool) for k in range(3)])
        harms.append({k:violations(edges[k]) for k in ("net","switch")})
    for k,rows in graphs.items():
        if k!="switch":
            need(all(not row["cyclic"] for row in rows),"cycle")
        graphs[k]=dict(ops=rows,transitions=sum(r["edges"] for r in rows)*169,
                       fixed=prod(r["fixed"] for r in rows),
                       longest=None if any(r["cyclic"] for r in rows) else sum(r["longest"] for r in rows))
    return dict(graphs=graphs,conflicts=conflicts,violations=harms,allowed=edges_all,
                domain_outputs=l.fp(domains)),domains
