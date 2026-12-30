"""Local construction of witness roots and a decoder over graph IDs.
Never export roots, decoded source text, or response vectors to a report.
"""
from film_probe_bench import *

def make_decoder(g,words,fault='none'):
    """Return a tuple of local graph ID probes and a function mapping a
    sequence of endpoint sets to the unique program string or None.
    Requires exactly the registered vocabulary and a matching frozen graph.
    """
    check(fault in ('none','erasure','replacement','deletion'),'fault model')
    check(len(words)==49,'vocabulary')
    compiled=plan(words)
    table={};groups=defaultdict(list)
    for x in range(len(g)):
        q=masks(g,words,x,multi(g,x,compiled))['all']
        if q:table.setdefault(q,x)
        groups[q].append(x)
    if fault=='none':
        meta,starts,_,universe=solve(table)
        check(universe==FULL,'ambiguous programs')
    else:
        d,k=(3,8) if fault=='replacement' else (2,5)
        info,selection=distinct_search(groups,d,k)
        check(info['feasible'],'no witness for this graph')
        starts=[x for m,n in selection.items() for x in groups[m][:n]]
    starts=tuple(starts);signals=codebook(g,words,starts)
    lookup=None
    if fault=='deletion':
        lookup=deletion_decoding(g,words,starts,return_book=True)
        check(all(j is not None for j in lookup.values()),'ambiguous deletion')
    def identify(values):
        values=tuple(None if v is None else frozenset(v) for v in values)
        if len(values)!=len(starts):return None
        if sum(v is None for v in values)>int(fault=='erasure'):return None
        i=lookup.get(values) if lookup is not None else decode(signals,values,int(fault=='replacement'))
        return None if i is None else words[i]
    return starts,identify
