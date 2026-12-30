"""Universal probe panels over all subgraphs of one fixed alphabet."""
from film_guard_exact import *
from film_guard_direct import direct

def prefixes(g,words,items):
    check(all(w[:j] in words for w in words for j in range(1,len(w))),'prefix closure')
    arcs=graph_index(g,items)
    patterns=set();probes=set();strong=set();exceptions=set()
    for e,(x,r,y) in enumerate(items):
        if x!=y:continue
        for j,w in enumerate(words):
            if len(w)==1 or w[-1].upper()!=r:continue
            states=[((x,),frozenset([e]))]
            for code in reversed(w[:-1]):
                states=[(path+(z,),support|{f}) for path,support in states
                        for z,f in arcs[path[-1]].get(code.swapcase(),())]
            for path,sub in states:
                s=path[-1]
                if s in path[:-1]:continue
                p=s*len(words)+j
                probes.add(p);patterns.add((e,tuple(sorted(sub))))
                if len(w)==2:strong.add(p);continue
                check(len(w)==3 and w[1:] in words,'suffix closure')
                t=path[1]
                # A suffix-only alternate path transfers to the long
                # word unless its intermediate vertex is the old root.
                if t==x:
                    strong.add(p);exceptions.add(p)
                for v,f in arcs[s].get(w[-1],()):
                    if v!=x:continue
                    strong.add(p);exceptions.add(p)
                    patterns.add((e,tuple(sorted(sub|{f}))))
    return probes,sorted(patterns),strong,exceptions

def unavoidable(items,words,patterns):
    compiled=plan(words)
    mandatory=defaultdict(list)
    n=0
    for e,sub in patterns:
        arcs=defaultdict(lambda:defaultdict(list))
        for f in sub:
            a,r,b=items[f]
            arcs[a][r].append((b,f))
            arcs[b][r.lower()].append((a,f))
        obs=[]
        for s in sorted(arcs):
            for j,support in enumerate(evaluate(arcs,s,compiled)):
                if e in support:obs.append(s*len(words)+j)
        if not obs:continue
        for i in obs:mandatory[i].append(n)
        n+=1
    return mandatory,n

def universal(g,words,items):
    count=len(words)
    direct_roots,direct_calls,base=direct(g,words,items)
    original,subsets,possible,exceptions=prefixes(g,words,items)
    demands,need=unavoidable(items,words,subsets)
    loop_picks,stats=exact(demands)
    check(not (set(demands)&direct_calls),'no overlap with one-step signals')
    candidates=possible|direct_calls
    lower=len(loop_picks)+len(direct_calls)
    rootdemands=defaultdict(set)
    for i,s in demands.items():rootdemands[i//count].update(s)
    for e,(x,r,y) in enumerate(items):
        if x==y:continue
        rootdemands[x].add(need+e)
        if r.lower() in words:rootdemands[y].add(need+e)
    root_rows={i:tuple(sorted(s)) for i,s in rootdemands.items()}
    root_min,st=exact(root_rows)
    mandatory={p//count for p in possible}
    final_roots=direct_roots|mandatory
    if mandatory<=root_min:final_roots=root_min
    check(len(root_min)<=len(final_roots) and lower<=len(candidates),'universal bounds')
    return final_roots,candidates,dict(direct=base,embedded_graphs=len(subsets),
        subgraph_demands=need,terminal_probes=len(original),suffix_probes=len(possible),exceptions=len(exceptions),terminal_starts=len(mandatory),
        roots_lower=len(root_min),roots_upper=len(final_roots),
        calls_lower=lower,calls_upper=len(candidates),loop_panel_lower=len(loop_picks),
        root_nodes=st['nodes'],loop_nodes=stats['nodes'])
