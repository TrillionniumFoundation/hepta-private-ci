"""Candidate simplex Bernstein envelopes, with symbolic continuation intervals."""
from fractions import Fraction as Q
from itertools import combinations
from fixed_spec import exponents

def falling(n,k):
    value = 1
    for i in range(k):
        value *= n-i
    return value

def theta_linear(terms, work):
    out = {}
    for scalar,poly in terms:
        if scalar == 0:
            continue
        for key,value in poly.items():
            value = work.mul(scalar,value)
            value = work.add(out.get(key,Q(0)),value)
            if value:
                out[key] = value
            else:
                out.pop(key,None)
    return work.size(out)

def table(poly, work):
    indices = tuple(exponents(8))
    result = {a:{} for a in indices}
    factors = {}
    for (power,theta),coefficient in poly.items():
        if power not in factors:
            denominator = falling(8,sum(power))
            entries = []
            for alpha in indices:
                if all(g <= a for g,a in zip(power,alpha)):
                    numerator = 1
                    for a,g in zip(alpha,power):
                        numerator *= falling(a,g)
                    entries.append((alpha,Q(numerator,denominator)))
            factors[power] = tuple(entries)
        for alpha,factor in factors[power]:
            target = result[alpha]
            value = work.add(target.get(theta,Q(0)),work.mul(coefficient,factor))
            if value:
                target[theta] = value
            else:
                target.pop(theta,None)
    for value in result.values():
        work.size(value)
    return result

def theta_interval(poly, boxes, work):
    lower = upper = Q(0)
    for indices,coefficient in sorted(poly.items()):
        if not indices:
            lo = hi = Q(1)
        elif len(indices) == 1:
            lo,hi = boxes[indices[0]]
        elif len(indices) == 2:
            al,ah = boxes[indices[0]]
            bl,bh = boxes[indices[1]]
            if indices[0] == indices[1]:
                endpoints = (work.mul(al,al),work.mul(ah,ah))
                lo = Q(0) if al <= 0 <= ah else min(endpoints)
                hi = max(endpoints)
            else:
                values = (work.mul(al,bl),work.mul(al,bh),
                          work.mul(ah,bl),work.mul(ah,bh))
                lo,hi = min(values),max(values)
        else:
            raise ValueError("continuation degree")
        ends = (work.mul(coefficient,lo),work.mul(coefficient,hi))
        lower = work.add(lower,min(ends))
        upper = work.add(upper,max(ends))
    if lower > upper:
        raise ArithmeticError("interval orientation")
    return lower,upper

def shifted(alpha, i, amount=1):
    out = list(alpha)
    out[i] += amount
    return tuple(out)

def directional_coefficients(base, i, j, order, active, work):
    degree = 8-order
    result = {}
    for alpha in exponents(degree):
        if active is not None and any(alpha[k] and k not in active for k in range(4)):
            continue
        if order == 1:
            parts = ((Q(8),base[shifted(alpha,i)]),
                     (Q(-8),base[shifted(alpha,j)]))
        elif order == 2:
            both = shifted(shifted(alpha,i),j)
            parts = ((Q(56),base[shifted(alpha,i,2)]),
                     (Q(-112),base[both]),
                     (Q(56),base[shifted(alpha,j,2)]))
        else:
            raise ValueError("predeclared derivative order")
        result[alpha] = theta_linear(parts,work)
    return result

def enclose_coefficients(table, boxes, work):
    rows = []
    for alpha,poly in sorted(table.items()):
        lo,hi = theta_interval(poly,boxes,work)
        rows.append({"alpha":list(alpha),"lower":str(lo),"upper":str(hi)})
    return rows

def family_rows(mean_d, var_d, boxes, work):
    result = []
    for name,cm,cv in (("eight",Q(8),Q(-1)),("sixty_four",Q(64),Q(-7))):
        values = {a:theta_linear(((cm,mean_d[a]),(cv,var_d[a])),work) for a in mean_d}
        rows = enclose_coefficients(values,boxes,work)
        smallest = min(Q(r["lower"]) for r in rows)
        result.append({"family":name,"minimum_lower":str(smallest),
                       "proven_nonnegative":smallest >= 0,"coefficients":rows})
    return result

def qualify_state(progress, moments, boxes, work):
    mean_b = table(moments["mean"],work)
    var_b = table(moments["variance"],work)
    mean_rows = enclose_coefficients(mean_b,boxes,work)
    mean_upper = min(Q(0),max(Q(r["upper"]) for r in mean_rows))
    active = tuple(i for i in range(4) if progress[i] == 0)
    complete = tuple(i for i in range(4) if progress[i] == 1)
    first = []
    for i in active:
        for j in complete:
            md = directional_coefficients(mean_b,i,j,1,None,work)
            vd = directional_coefficients(var_b,i,j,1,None,work)
            first.append({"direction":[i,j],"degree":7,"domain":"full_simplex",
                          "families":family_rows(md,vd,boxes,work)})
    second = []
    for i,j in combinations(active,2):
        md = directional_coefficients(mean_b,i,j,2,active,work)
        vd = directional_coefficients(var_b,i,j,2,active,work)
        second.append({"direction":[i,j],"degree":6,"domain":"unfinished_face",
                       "families":family_rows(md,vd,boxes,work)})
    first_proved = all(f["proven_nonnegative"] for d in first for f in d["families"])
    second_proved = all(f["proven_nonnegative"] for d in second for f in d["families"])
    return {"progress":list(progress),"symbolic_moment_pins":moments["pins"],
            "mean_coefficients":mean_rows,"mean_upper":str(mean_upper),
            "first":first,"second":second,"completed_transfer_proved":first_proved,
            "unfinished_exchange_convex_proved":second_proved,
            "vertices_global_proved":first_proved and second_proved,
            "candidate_status":"PROVED" if first_proved and second_proved else "UNRESOLVED"}
