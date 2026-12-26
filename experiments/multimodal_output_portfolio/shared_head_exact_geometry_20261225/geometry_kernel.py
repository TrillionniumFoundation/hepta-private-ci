"""Exact row-space/facet tests and constructive box witnesses, rank at most four."""
from fractions import Fraction as Q
from itertools import combinations
from exact_arithmetic import Invalid,Interval


def transpose(a):
    return tuple(tuple(row[j] for row in a) for j in range(len(a[0])))


def admitted(a,b,work):
    if (type(a) is not tuple or not 1<=len(a)<=4 or type(b) is not tuple
            or not 1<=len(b)<=9 or any(type(row) is not tuple or len(row)!=len(b) for row in a)):
        raise Invalid("One to four rows and one to nine generators")
    for row in a:
        for x in row:work.checked(x)
    for x in b:
        if work.checked(x)<=0 or x>2:raise Invalid("Strictly positive generator widths at most two")


def rref(a,work):
    work.tick("rank_calls")
    rows=[list(row) for row in a]
    if not rows or not rows[0]:return tuple(tuple(x) for x in rows),()
    if any(len(row)!=len(rows[0]) for row in rows):raise Invalid("RREF dimensions")
    pivot=[];i=0
    for j in range(len(rows[0])):
        k=next((k for k in range(i,len(rows)) if rows[k][j]!=0),None)
        if k is None:continue
        rows[i],rows[k]=rows[k],rows[i]
        divisor=rows[i][j]
        rows[i]=[work.div(x,divisor) for x in rows[i]]
        for k in range(len(rows)):
            if k!=i and rows[k][j]!=0:
                scale=rows[k][j]
                rows[k]=[work.sub(x,work.mul(scale,y)) for x,y in zip(rows[k],rows[i])]
        pivot.append(j);i+=1
        if i==len(rows):break
    return tuple(tuple(row) for row in rows),tuple(pivot)


def determinant(a,work):
    n=len(a)
    if n==0:return Q(1)
    if any(len(row)!=n for row in a):raise Invalid("Square determinant")
    if n==1:return work.checked(a[0][0])
    values=[]
    for j,x in enumerate(a[0]):
        minor=tuple(tuple(row[k] for k in range(n) if k!=j) for row in a[1:])
        term=work.mul(x,determinant(minor,work))
        values.append(term if j%2==0 else -term)
    return work.total(values)


def support(a,b,v,work):
    return work.total(work.mul(width,abs(work.dot(v,column))) for width,column in zip(b,transpose(a)))


def geometry(a,b,work):
    admitted(a,b,work);work.tick("geometry_calls")
    reduced,pivots=rref(transpose(a),work)
    rows=pivots;rank=len(rows);free=[j for j in range(len(a)) if j not in rows]
    annihilators=[]
    for j in free:
        v=[Q() for _ in a];v[j]=Q(1)
        for i,k in enumerate(rows):v[k]=-reduced[i][j]
        annihilators.append(tuple(v))
    ar=tuple(a[i] for i in rows);facets=[];seen=set()
    if rank:
        for chosen in combinations(range(len(b)),rank-1):
            work.tick("facet_candidates")
            matrix=tuple(tuple(ar[i][j] for j in chosen) for i in range(rank))
            v=tuple(work.mul(Q(1) if i%2==0 else Q(-1),determinant(
                tuple(matrix[k] for k in range(rank) if k!=i),work)) for i in range(rank))
            if all(x==0 for x in v):continue
            first=next(x for x in v if x!=0)
            v=tuple(work.div(x,first) for x in v)
            if v in seen:continue
            seen.add(v)
            for sign in (Q(1),Q(-1)):
                normal=tuple(work.mul(sign,x) for x in v)
                h=support(ar,b,normal,work)
                if h<=0:raise ArithmeticError("Full-rank positive-width support must be positive")
                facets.append((normal,h))
    result={"a":a,"b":b,"row_basis":rows,"rank":rank,"annihilators":tuple(annihilators),
            "facets":tuple(facets)}
    work.emit("geometry_return",result=result,counts=dict(work.counts))
    if len(facets)>168:raise ArithmeticError("Declared nine-generator facet bound")
    return result


def lift(g,v):
    full=[Q() for _ in g["a"]]
    for i,j in enumerate(g["row_basis"]):full[j]=v[i]
    return tuple(full)


def check_witness(a,b,t,theta,work):
    work.tick("witness_checks");admitted(a,b,work)
    if type(theta) is not tuple or len(theta)!=len(b) or type(t) is not tuple or len(t)!=len(a):
        raise Invalid("Complete witness dimensions")
    for x,width in zip(theta,b):
        work.checked(x)
        if abs(x)>width:raise Invalid("Witness outside original parameter box")
    for row,target in zip(a,t):
        if work.dot(row,theta)!=work.checked(target):raise Invalid("Witness does not produce target")
    return True


def check_separator(a,b,t,v,work):
    admitted(a,b,work)
    if (type(v) is not tuple or len(v)!=len(a) or type(t) is not tuple
            or len(t)!=len(a)):raise Invalid("Separator dimensions")
    for x in t:work.checked(x)
    for x in v:work.checked(x)
    lhs=work.dot(v,t);rhs=support(a,b,v,work)
    if lhs<=rhs:raise Invalid("No strict separating inequality")
    return {"normal":v,"target_value":lhs,"support_value":rhs,"strict_gap":work.sub(lhs,rhs)}


def solve(g,t,work,depth=0):
    a,b=g["a"],g["b"]
    if type(t) is not tuple or len(t)!=len(a) or depth>4:raise Invalid("Target/recursion domain")
    for x in t:work.checked(x)
    work.emit("box_target_before",target=t,depth=depth,rank=g["rank"])
    for v in g["annihilators"]:
        dot=work.dot(v,t)
        if dot:
            v=v if dot>0 else tuple(-x for x in v)
            answer={"status":"strictly_outside","reason":"outside_column_span",
                    "separator":check_separator(a,b,t,v,work)}
            work.emit("box_return",answer=answer,depth=depth);return answer
    tr=tuple(t[i] for i in g["row_basis"])
    for v,h in g["facets"]:
        if work.dot(v,tr)>h:
            answer={"status":"strictly_outside","reason":"facet",
                    "separator":check_separator(a,b,t,lift(g,v),work)}
            work.emit("box_return",answer=answer,depth=depth);return answer
    if all(x==0 for x in t):
        theta=tuple(Q() for _ in b)
        answer={"status":"exact_real_witness","theta":theta,"radial_scale":Q(1)}
    else:
        choices=[]
        for index,(v,h) in enumerate(g["facets"]):
            dot=work.dot(v,tr)
            if dot>0:choices.append((work.div(h,dot),index))
        if not choices:raise ArithmeticError("Nonzero bounded-span ray has a supporting facet")
        scale,index=min(choices,key=lambda pair:(pair[0],pair[1]))
        if scale<1:raise ArithmeticError("Feasibility and radial scale disagree")
        v,h=g["facets"][index];ar=tuple(a[i] for i in g["row_basis"])
        dots=tuple(work.dot(v,col) for col in transpose(ar))
        free=tuple(j for j,d in enumerate(dots) if d==0)
        theta=[Q() if d==0 else (b[j] if d>0 else -b[j]) for j,d in enumerate(dots)]
        q=tuple(work.mul(scale,x) for x in t)
        residual=tuple(work.sub(x,work.dot(row,theta)) for row,x in zip(a,q))
        if free:
            suba=tuple(tuple(row[j] for j in free) for row in a)
            subg=geometry(suba,tuple(b[j] for j in free),work)
            if subg["rank"]!=g["rank"]-1:raise ArithmeticError("An exposed facet must drop rank by one")
            sub=solve(subg,residual,work,depth+1)
            if sub["status"]!="exact_real_witness":raise ArithmeticError("A feasible face failed construction")
            for j,x in zip(free,sub["theta"]):theta[j]=x
        elif any(x!=0 for x in residual):
            raise ArithmeticError("A zero-dimensional exposed face has residual")
        theta=tuple(work.div(x,scale) for x in theta)
        answer={"status":"exact_real_witness","theta":theta,"radial_scale":scale,"facet_index":index}
    work.emit("box_return_before_check",answer=answer,depth=depth)
    check_witness(a,b,t,answer["theta"],work)
    return answer


def interval_target(g,intervals,work):
    if type(intervals) is not tuple or len(intervals)!=len(g["a"]):
        raise Invalid("Complete target interval rows")
    for value in intervals:
        if type(value) is not Interval:raise Invalid("Exact target interval")
        work.checked(value.lower);work.checked(value.upper)
    center=tuple(work.div(work.add(x.lower,x.upper),Q(2)) for x in intervals)
    answer=solve(g,center,work)
    if answer["status"]=="exact_real_witness":
        return {"status":"midpoint_witness","target_midpoint":center,"result":answer,
                "max_target_radius":max(work.div(work.sub(x.upper,x.lower),Q(2)) for x in intervals)}
    v=answer["separator"]["normal"]
    lower=work.total(work.mul(k,x.lower if k>=0 else x.upper) for k,x in zip(v,intervals))
    h=support(g["a"],g["b"],v,work)
    return {"status":"whole_interval_excluded" if lower>h else "interval_undetermined",
            "midpoint_result":answer,"minimum_target_projection":lower,"support":h}


def gauge_necessary(g,targets,work):
    """Only necessary full row-gauge conditions; no sufficiency claim."""
    if type(targets) is not tuple or len(targets)!=10:
        raise Invalid("Ten complete token target columns")
    for target in targets:
        if type(target) is not tuple or len(target)!=len(g["a"]):raise Invalid("Token rows")
        for x in target:work.checked(x)
    for v in g["annihilators"]:
        projections=tuple(work.dot(v,t) for t in targets)
        if min(projections)!=max(projections):
            return {"status":"all_gauges_excluded","reason":"log_odds_outside_span",
                    "normal":v,"projections":projections}
    for vr,h in g["facets"]:
        v=lift(g,vr);projections=tuple(work.dot(v,t) for t in targets)
        width=work.sub(max(projections),min(projections))
        if width>work.mul(Q(2),h):
            return {"status":"all_gauges_excluded","reason":"log_odds_width",
                    "normal":v,"projections":projections,"width":width,"twice_support":work.mul(Q(2),h)}
    return {"status":"necessary_tests_passed_not_sufficient"}
