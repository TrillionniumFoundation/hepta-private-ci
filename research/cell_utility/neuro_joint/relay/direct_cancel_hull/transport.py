"""Phase-one rational proposal and independent marginal checks."""
from fractions import Fraction as F
from itertools import product
from ..direct_repeated.study import check


def simplex(rows,n,maxiter=4096):
    # Cover constraints A x - slack + artificial = b, with sum(x) + slack0 = 1.
    m = len(rows)
    if (m+1)*(n+2*m+1)>250000:
        return None,"size",0
    zero = F(0)
    table,basic = [],[]
    for i,(mask,mass) in enumerate(rows):
        row = [F(bool(mask>>j&1)) for j in range(n)]+[zero]*(2*m+1)+[mass]
        row[n+i] = F(-1)
        row[n+m+i] = F(1)
        table.append(row)
        basic.append(n+m+i)
    table.append([F(1)]*n+[zero]*(2*m)+[F(1),F(1)])
    basic.append(n+2*m)
    objective = [sum((row[j] for row in table[:-1]),zero) for j in range(n+2*m+2)]
    for i in range(m):
        objective[n+m+i] -= 1
    for it in range(maxiter+1):
        if objective[-1]==0:
            result = [zero]*n
            for row,index in zip(table,basic,strict=True):
                if index<n:
                    result[index] = row[-1]
            result[0] += 1-sum(result)
            return result,"pass",it
        check(objective[-1]>0,"objective")
        col = next((j for j,c in enumerate(objective[:-1]) if c>0),None)
        if col is None:
            return None,"residual",it
        choices = [(row[-1]/row[col],basic[i],i) for i,row in enumerate(table) if row[col]>0]
        check(choices,"pivot")
        _,_,r = min(choices)
        pivot = table[r][col]
        table[r] = [v/pivot for v in table[r]]
        basic[r] = col
        for i,row in enumerate(table+[objective]):
            if i!=r and row[col]:
                z = row[col]
                for j,v in enumerate(table[r]):
                    if v:
                        row[j] -= z*v
    return None,"iterations",maxiter+1


def components(items):
    bucket = {}
    for i,case in enumerate(items):
        for k in case.keys:
            bucket.setdefault(k,set()).add(i)
    atoms = sorted(set(tuple(sorted(v)) for v in bucket.values()))
    groups = [{i} for i in range(len(items))]
    for atom in atoms:
        cluster = set().union(*(groups[i] for i in atom))
        for i in cluster:
            groups[i] = cluster
    for group in sorted({tuple(sorted(g)) for g in groups}):
        yield group,[a for a in atoms if a[0] in group]


def masks(ids,bases,active,private):
    worlds = set()
    for signals in product(range(3),repeat=len(active)):
        level = dict.fromkeys(ids,0)
        for atom,status in zip(active,signals,strict=True):
            for i in atom:
                level[i] = max(level[i],status)
        def options(i):
            if level[i]==2:
                return 1
            value = 4 if bases[i] or level[i]==1 else 2
            return value|5 if i in private else value
        worlds.add(tuple(options(i) for i in ids))
    return sorted(worlds)


def requirements(worlds,targets):
    for i,p in enumerate(targets):
        for labels in range(1,8):
            mass = sum((p[k] for k in range(3) if labels>>k&1),F(0))
            mask = sum(1<<j for j,w in enumerate(worlds) if w[i]&labels)
            yield mask,mass


def attempt(worlds,targets):
    constraints = {}
    for mask,b in requirements(worlds,targets):
        if not mask and b>0:
            return None,"support",0
        if b>0 and mask+1!=1<<len(worlds):
            constraints[mask] = max(constraints.get(mask,F(0)),b)
    law,reason,it = simplex(sorted(constraints.items()),len(worlds))
    if law is not None:
        check(min(law)>=0 and sum(law)==1,"law")
        for i,p in enumerate(targets):
            check(min(p)>=0 and sum(p)==1,"target")
            for labels in range(1,8):
                demand = sum(p[k] for k in range(3) if labels>>k&1)
                supply = sum(v for w,v in zip(worlds,law,strict=True) if w[i]&labels)
                check(demand<=supply,"marginal")
    return law,reason,it


def verify(ids,atoms,bases,targets):
    private = {a[0] for a in atoms if len(a)==1}
    shared = [a for a in atoms if len(a)>1]
    core = [a for a in shared if any(i not in private for i in a)]
    out = dict(shared=len(shared),core=len(core),private=len(private),
               worlds=0,pivots=0,nonzero=0,phase="limit")
    for stage,active in (("core",core),("all",shared)):
        if stage=="all" and active==core:
            break
        if len(active)>8:
            out["phase"] = "limit"
            break
        worlds = masks(ids,bases,active,private)
        law,reason,it = attempt(worlds,[targets[i] for i in ids])
        out.update(worlds=out["worlds"]+len(worlds),pivots=out["pivots"]+it,phase=reason)
        if law is not None:
            out.update(phase=stage,nonzero=sum(bool(p) for p in law))
            return True,out
    return False,out
