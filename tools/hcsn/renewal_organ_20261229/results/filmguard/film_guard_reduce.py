"""Cost-preserving unit cover simplifications. All rules are exact."""
from film_guard import *
from functools import lru_cache

def transpose(rows):
    back={}
    for i,terms in rows.items():
        for v in terms:back.setdefault(v,[]).append(i)
    return back

def lighter(rows,cols,remains):
    """Keep maximal rows when remains is True; minimal columns otherwise.
    The shortest incidence list of a query row contains every superset.
    """
    @lru_cache(maxsize=4096)
    def as_set(i):return frozenset(rows[i])
    remove=set()
    if remains:
        for i,group in rows.items():
            demand=min(group,key=lambda e:len(cols[e]))
            n=len(group)
            for j in cols[demand]:
                if j==i or j in remove:continue
                z=len(rows[j])
                if z<n or (z==n and j>i):continue
                if n==1 or as_set(j).issuperset(group):
                    remove.add(i);break
    else:
        # If support(e) subset support(f), covering e implies f.
        # Visit potential smaller supports first and mark every superset.
        for i in sorted(rows,key=lambda i:(len(rows[i]),i)):
            if i in remove:continue
            group=rows[i];demand=min(group,key=lambda e:len(cols[e]))
            n=len(group)
            for j in cols[demand]:
                if j==i or j in remove:continue
                z=len(rows[j])
                if z<n:continue
                if n==1 or as_set(j).issuperset(group):
                    remove.add(j)
    as_set.cache_clear()
    return remove

def project(rows,keep):
    out={}
    for name,values in rows.items():
        sub=tuple(e for e in values if e in keep)
        if sub:out[name]=values if len(sub)==len(values) else sub
    return out

def kernel(probes,watch=None):
    rows=probes;fixed=set();track=[]
    while rows:
        cols=transpose(rows)
        units={v[0] for v in cols.values() if len(v)==1}
        if units:
            seen=set(e for i in units for e in rows[i])
            keep=cols.keys()-seen
            track.append(('required',len(units),len(seen)))
            fixed.update(units);del cols
            rows=project(rows,keep)
        else:
            subs=lighter(rows,cols,True)
            if subs:
                rows={i:v for i,v in rows.items() if i not in subs}
                del cols
                cols=transpose(rows)
            extra=lighter(cols,rows,False)
            track.append(('dominance',len(subs),len(extra)))
            if not (subs or extra):break
            if extra:
                keep=cols.keys()-extra;del cols
                rows=project(rows,keep)
            else:del cols
        if watch:watch(track[-1],rows)
    return rows,fixed,track

def components(rows):
    adj=transpose(rows)
    todo=set(rows);out=[]
    while todo:
        start=todo.pop()
        stack=[start];seen=set();active=[]
        while stack:
            i=stack.pop();active.append(i)
            for e in rows[i]:
                if e in seen:continue
                seen.add(e)
                for j in adj[e]:
                    if j in todo:
                        todo.remove(j);stack.append(j)
        out.append((sorted(active),seen))
    return sorted(out,key=lambda w:-len(w[0]))
