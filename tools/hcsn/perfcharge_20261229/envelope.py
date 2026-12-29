"""Extrema given tick bins and independent post-request process CPU readings.
The final accounting cap is NOT part of this per-lane observation model.
"""
from itertools import pairwise


class Infeasible(ValueError):
    pass


def must(ok):
    if not ok:
        raise Infeasible("incompatible observations")


def spans(path, flags, a, b, step):
    # A cut after observed marker b can occur anywhere before marker b+1.
    # At the terminal cut, append a zero-credit dummy tail to a fixed endpoint.
    merged = []
    for t in range(a+1, min(b+2,len(path))):
        if flags[t]:
            lo = 0 if t == 0 else path[t-1]*step
            hi = (path[t]+1)*step-1
            if merged and merged[-1][1] >= lo:
                merged[-1] = merged[-1][0], hi
            else:
                merged.append((lo,hi))
    return merged


def cover(ranges, value):
    return sum(max(0,min(b,value)-a) for a,b in ranges)


def vertices(paths, flags, cuts, live, step):
    # The first/last cut has fixed cumulative amounts. Interior cuts split
    # the known process time between two separately truncated columns.
    periods = [-1,*cuts,len(flags)-1]
    last = [(p[-1]+1)*step-1 for p in paths]
    totals = [0,*live,sum(last)]
    must(totals == sorted(totals))
    starts = [{0}]
    bounds = [(0,0)]
    for i,stamp in zip(cuts, live, strict=True):
        a,b = [(p[i]*step,(p[i+1]+1)*step-1) for p in paths]
        lower, upper = max(a[0], stamp-b[1]), min(a[1], stamp-b[0])
        must(lower <= upper)
        starts.append({lower,upper})
        bounds.append((lower,upper))
    starts.append({last[0]})
    bounds.append((last[0],last[0]))
    # The artificial zero-cost tail introduces one knot at the final
    # lower bin edge in each column, even when no earlier interval
    # boundary reaches that value.
    for value in (paths[0][-1]*step, totals[-2]-paths[1][-1]*step):
        if bounds[-2][0] <= value <= bounds[-2][1]:
            starts[-2].add(value)
    intervals = []
    for j,(l,r) in enumerate(pairwise(periods)):
        group = []
        for mask in (flags,[not x for x in flags]):
            xy = []
            for col,p in enumerate(paths):
                ranges = spans(p,mask,l,r,step)
                for pair in ranges:
                    for v in pair:
                        for h in (j,j+1):
                            val = v if not col else totals[h]-v
                            if bounds[h][0] <= val <= bounds[h][1]:
                                starts[h].add(val)
                xy.append(ranges)
            group.append(xy)
        intervals.append(group)
    # A vertex has at least one active unary bound or knot in each connected
    # block of tight adjacent inequalities. Propagate along each simple path.
    choices = [set(s) for s in starts]
    for j,knot in enumerate(starts):
        for direction in (-1,1):
            active = knot
            for k in range(j+direction, len(starts) if direction>0 else -1, direction):
                shift = totals[k]-totals[k-direction]
                active = {x+d for x in active for d in (0,shift)
                          if bounds[k][0] <= x+d <= bounds[k][1]}
                choices[k].update(active)
    return intervals, totals, choices


def extrema(paths, flags, cuts, live, step=10_000_000):
    """Two monotone parent counters, known process sums strictly between markers.
    Return min and max selected CPU, also min and max unselected CPU.
    """
    must(len(paths)==2 and len(flags)>0 and 0<step and len(cuts)==len(live))
    must(all(0<=t<len(flags)-1 for t in cuts) and list(cuts)==sorted(set(cuts)))
    must(all(len(path)==len(flags) and list(path)==sorted(path) and path[0]>=0
             for path in paths))
    group, totals, choices = vertices(paths, flags, cuts, live, step)
    dp = {0:(0,0,0,0)}
    for j,((su,ss),(ou,os)) in enumerate(group):
        change = totals[j+1] - totals[j]
        at = {}
        for end in choices[j+1]:
            # Freeze the last dummy interval at zero cost for both masks.
            # It has to be eligible in *both* complements when minimizing.
            def prefix(u,s):
                def contribution(ranges,x,k):
                    if j+1 < len(group):
                        return cover(ranges,x)
                    # Any units above the last observed bin's lower edge
                    # can be assigned to the uncharged post-measurement tail.
                    floor = paths[k][-1]*step
                    return cover(ranges,min(x,floor))+max(0,x-floor)
                return (u+s-contribution(ou,u,0)-contribution(os,s,1),
                        cover(su,u)+cover(ss,s),
                        u+s-contribution(su,u,0)-contribution(ss,s,1),
                        cover(ou,u)+cover(os,s))
            p = prefix(end,totals[j+1]-end)
            found = []
            for start,prev in dp.items():
                if not 0<=end-start<=change:
                    continue
                q = prefix(start,totals[j]-start)
                found.append(tuple(a+b-c for a,b,c in zip(prev,p,q,strict=True)))
            if found:
                at[end] = tuple(f(r) for f,r in zip((min,max,min,max),zip(*found),strict=True))
        must(at)
        dp = at
    [result] = dp.values()
    must(0<=result[0]<=result[1] and 0<=result[2]<=result[3])
    return result
