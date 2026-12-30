from film_probe_solve import *

def distinct_search(lists,d,limit):
    selected=[]
    for m in sorted(lists,key=lambda m:-m.bit_count()):
        take=d-sum(1 for z in selected if (z&m)==m)
        if take>0:selected.extend([m]*min(take,len(lists[m])))
    support=sorted(set(sum(1<<i for i,m in enumerate(selected) if m>>j&1) for j in range(WIDTH)),
                   key=lambda m:(m.bit_count(),m))
    retained=[]
    for s in support:
        if not any(r&s==r for r in retained):retained.append(s)
    visits=set()
    def solve(picked):
        if picked in visits:return None
        visits.add(picked)
        remaining=limit-picked.bit_count()
        open_rows=[]
        for row in retained:
            count=d-(picked&row).bit_count()
            if count<=0:continue
            choices=row&~picked
            if count>remaining or count>choices.bit_count():return None
            open_rows.append((choices,count))
        if not open_rows:return picked
        taken=0;packing=0
        for opts,q in open_rows:
            if not (opts&taken):packing+=q;taken|=opts
        if packing>remaining:return None
        opts,n=min(open_rows,key=lambda item:(item[0].bit_count()-item[1],item[0].bit_count()))
        for group in combinations(bits(opts),n):
            result=solve(picked|sum(1<<i for i in group))
            if result is not None:return result
        return None
    witness=solve(0)
    return dict(limit=limit,candidates=len(selected),constraints=len(retained),
                nodes=len(visits),feasible=witness is not None),(
                  None if witness is None else Counter(selected[i] for i in bits(witness)))
