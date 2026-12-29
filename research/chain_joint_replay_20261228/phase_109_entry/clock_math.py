"""Integer feasible intervals only. No clock setting, estimation or tolerance."""
NS=1_000_000_000
def need(v,why):
    if not v:raise ValueError(why)
def intersect(sets):
    l=max(p for p,q in sets)
    h=min(q for p,q in sets)
    return (l,h) if l<=h else None
def calibrate(rows,reported,n=NS):
    """A single optional unit-slope offset per recording session."""
    stamps=[]
    order=[]
    for row in rows:
        a,w,b=row['before'];c,v,d=row['after']
        need(all(type(k)is int for k in (a,w,b,c,v,d)),'integer nanoseconds')
        need(0<=a<=b<=c<=d and (not order or order[-1]<=a),'event bracket order')
        order.append(d)
        stamps.extend([(w-b,w-a),(v-d,v-c)])
    events=[]
    for row in rows:
        i=row['i']
        if i in reported:
            s=reported[i]
            need(type(s)is int,'integer wall seconds')
            b=row['before'][2];c=row['after'][0]
            events.append((s*n-c,(s+1)*n-1-b))
    return intersect(stamps),intersect(stamps+events)
def projection(row,offset,reported=None,n=NS):
    """Jointly attainable endpoints for a single event's time, or None."""
    if offset is None:return None
    lo,hi=offset
    x=row['before'][2];y=row['after'][0]
    if reported is None:return (x,y)
    return intersect([(x,y),(reported*n-hi,(reported+1)*n-1-lo)])
def seconds(row,offset,n=NS):
    if offset is None:return None
    lo,hi=offset
    return ((row['before'][2]+lo)//n,(row['after'][0]+hi)//n)
def account(rows,reported):
    bracket,offset=calibrate(rows,reported)
    out=[]
    for r in rows:
        i=r['i'];b=r['before'][2];c=r['after'][0]
        observed=reported.get(i)
        w=r['before'][1]//NS;v=r['after'][1]//NS
        if observed is not None:need(w<=observed<=v,'returned wall seconds within observed endpoint floors')
        a=projection(r,offset,observed);s=seconds(r,offset)
        out.append(dict(i=i,action=r['argv'][0],parent_wall_s=[w,v],explicit='--logical-now'in r['argv'],
            returned_wall_s=observed,possible_wall_s_if_sampled=None if s is None else list(s),
            candidate_call_ns=c-b+1,conditioned_width_in_candidates=None if a is None else a[1]-a[0]+1,
            excluded_prefix_ns=None if a is None else a[0]-b,excluded_suffix_ns=None if a is None else c-a[1]))
    return dict(pairs=len(rows)*2,wall_seconds_returned=len(reported),
                parent_only_offset_ns=list(bracket)if bracket else None,
                conditional_offset_ns=list(offset)if offset else None,
                offset_candidates=None if offset is None else offset[1]-offset[0]+1,
                crosses_utc_second=[r['i']for r in out if r['parent_wall_s'][0]!=r['parent_wall_s'][1]],
                rows=out)
