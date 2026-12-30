from film_probe_masks import *
from functools import lru_cache

def solve(table):
    """Minimum cover of all observable pairs; rows with subsets are dominated."""
    rows,full=family(table)
    incident={j:tuple(i for i,m in enumerate(rows) if (m>>j)&1) for j in bits(full)}
    order=sorted(incident,key=lambda j:(len(incident[j]),j))
    @lru_cache(None)
    def opt(left):
        if not left:return ()
        j=next(j for j in order if (left>>j)&1)
        return min(((i,)+opt(left&~rows[i]) for i in incident[j]),key=lambda r:(len(r),r))
    chosen=opt(full)
    roots=[table[rows[i]] for i in chosen]
    stats=dict(distinct=len(table),maximal=len(rows),observable=full.bit_count(),
               minimum=len(chosen),dp_states=opt.cache_info().currsize)
    # Any pair collection with disjoint supporting rows requires distinct probes.
    disjoint=[];seen=set()
    for j in order:
        if seen.isdisjoint(incident[j]):
            seen.update(incident[j]);disjoint.append(j)
    stats['packing']=len(disjoint)
    stats['probe_pair_gains']=[]
    target=full
    for row in chosen:
        stats['probe_pair_gains'].append((target&rows[row]).bit_count())
        target&=~rows[row]
    check(not target and len(roots)==len(set(roots)),'cover')
    return stats,roots,rows,full

def classes(mask):
    parts=[]
    for i in range(N):
        for block in parts:
            j=block[0];bit=OFF[j]+i-j-1
            if not mask>>bit&1:block.append(i);break
        else:parts.append([i])
    return tuple(sum(1<<p for p in block) for block in parts)

def adaptive(rows):
    tests=[classes(q) for q in rows]
    @lru_cache(None)
    def strategy(group):
        n=group.bit_count()
        if n<=1:return (0,0,-1)
        best=None
        for i,partition in enumerate(tests):
            blocks=[z&group for z in partition if z&group]
            if len(blocks)<=1:continue
            info=[strategy(x) for x in blocks]
            proposal=(1+max(y[0] for y in info),n+sum(y[1] for y in info),i)
            if best is None or proposal<best:best=proposal
        check(best is not None,'unresolved groups')
        return best
    initial=(1<<N)-1
    height,cost,j=strategy(initial)
    dist=Counter()
    for i in range(N):
        g=initial;depth=0
        while g.bit_count()>1:
            a,b,q=strategy(g)
            g&=next(z for z in tests[q] if z>>i&1);depth+=1
        check(g==1<<i,'adaptive prediction')
        dist[depth]+=1
    return dict(worst=height,total_depth=cost,depth_counts=dict(dist),
                visited=strategy.cache_info().currsize)
