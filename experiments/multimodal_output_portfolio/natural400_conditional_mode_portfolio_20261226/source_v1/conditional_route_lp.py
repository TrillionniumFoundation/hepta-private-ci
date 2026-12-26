"""Source-only exact two-mode routing prototype; no exp, model, bank or file I/O.

Coefficients and visible classes are declarations, not authenticated real
reports. A separate frozen reader must verify their source and interpretation.
"""
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import product

MAX_ROWS, INPUT_BITS, RESULT_BITS = 8, 512, 32768
ZERO, ONE = Q(), Q(1)

@dataclass(frozen=True)
class Point:
    loss: Q
    external: Q

@dataclass(frozen=True)
class Row:
    identity: str
    visible_class: str
    weight: Q
    static: object
    dynamic: object

@dataclass(frozen=True)
class Problem:
    owner_identity: str
    contract_identity: str
    ceiling: Q
    rows: tuple

def _label(value):
    if type(value) is not str or not 1 <= len(value) <= 128:
        raise ValueError("Explicit bounded declaration label required")

def _bound(value):
    if type(value) is not Q or max(value.numerator.bit_length(), value.denominator.bit_length()) > RESULT_BITS:
        raise ArithmeticError("Exact arithmetic domain exhausted; no infeasibility conclusion")
    return value

def _positive(value):
    if (type(value) is not Q or value <= 0
            or max(value.numerator.bit_length(), value.denominator.bit_length()) > INPUT_BITS):
        raise ValueError("Positive bounded exact rational coefficient required")

def _add(a,b): return _bound(a+b)
def _sub(a,b): return _bound(a-b)
def _mul(a,b): return _bound(a*b)
def _div(a,b):
    if b == 0: raise ArithmeticError("Zero divisor")
    return _bound(a/b)
def _total(values):
    value = ZERO
    for item in values: value = _add(value,item)
    return value

def compile_problem(problem):
    if type(problem) is not Problem:
        raise ValueError("Explicit Problem declaration")
    _label(problem.owner_identity); _label(problem.contract_identity)
    _positive(problem.ceiling)
    if type(problem.rows) is not tuple or not 1 <= len(problem.rows) <= MAX_ROWS:
        raise ValueError("One to eight declared positive-weight rows")
    groups, identities = {}, set()
    for row in problem.rows:
        if type(row) is not Row: raise ValueError("Exact Row declaration")
        _label(row.identity); _label(row.visible_class); _positive(row.weight)
        if row.identity in identities: raise ValueError("Distinct context-slot identity")
        identities.add(row.identity)
        for point in (row.static,row.dynamic):
            if point is not None:
                if type(point) is not Point: raise ValueError("Point or absent legal mode")
                _positive(point.loss); _positive(point.external)
        groups.setdefault(row.visible_class,[]).append(row)
    if _total(row.weight for row in problem.rows) != ONE:
        raise ValueError("Complete exact context prior")
    a0, e0, fixed_a, fixed_e = ZERO,ZERO,ZERO,ZERO
    free, mapping = [],[]
    for key,rows in groups.items():
        points=[]
        for name in ("static","dynamic"):
            if all(getattr(row,name) is not None for row in rows):
                points.append(Point(
                    _total(_mul(row.weight,getattr(row,name).loss) for row in rows),
                    _total(_mul(row.weight,getattr(row,name).external) for row in rows)))
            else: points.append(None)
        legal=tuple(i for i,p in enumerate(points) if p is not None)
        if not legal: raise ValueError("A visible class has no commonly legal complete mode")
        row_ids=tuple(row.identity for row in rows)
        if len(legal)==1:
            mode=legal[0]; point=points[mode]
            a0=_add(a0,point.loss);e0=_add(e0,point.external)
            fixed_a=_add(fixed_a,point.loss);fixed_e=_add(fixed_e,point.external)
            mapping.append({"visible_class":key,"rows":row_ids,"fixed":Q(mode),"free_index":None})
        else:
            s,d=points
            a0=_add(a0,s.loss);e0=_add(e0,s.external)
            free.append({"visible_class":key,"rows":row_ids,
                         "a":_sub(d.loss,s.loss),"b":_sub(d.external,s.external),
                         "static":(s.loss,s.external),"dynamic":(d.loss,d.external)})
            mapping.append({"visible_class":key,"rows":row_ids,"fixed":None,"free_index":len(free)-1})
    return {"A0":a0,"E0":e0,"A_fixed":fixed_a,"E_fixed":fixed_e,
            "free":tuple(free),"mapping":tuple(mapping),"ceiling":problem.ceiling}

def _value(compiled,q,key,base):
    return _add(compiled[base],_total(_mul(row[key],x) for row,x in zip(compiled["free"],q)))

def _minimum(compiled):
    return _add(compiled["E0"],_total(min(ZERO,row["b"]) for row in compiled["free"]))

def _dual(compiled,price):
    linear=_add(compiled["A0"],_mul(price,_sub(compiled["E0"],compiled["ceiling"])))
    return _add(linear,_total(min(ZERO,_add(row["a"],_mul(price,row["b"])))
                             for row in compiled["free"]))

def _row_probabilities(problem,compiled,q):
    by_id={}
    for item in compiled["mapping"]:
        value=item["fixed"] if item["free_index"] is None else q[item["free_index"]]
        for identity in item["rows"]: by_id[identity]=value
    return tuple((row.identity,by_id[row.identity]) for row in problem.rows)

def _infeasible(problem,c):
    return {"feasible":False,"owner_identity":problem.owner_identity,
            "contract_identity":problem.contract_identity,"compiled":c,
            "minimum_external":_minimum(c),"ceiling":problem.ceiling,
            "scope":"Declared fixed visible-class coefficient table only"}

def solve_relaxed(problem):
    """At most nine dual breakpoints; returns an extreme optimal witness."""
    c=compile_problem(problem)
    if _minimum(c)>problem.ceiling:
        result=_infeasible(problem,c);verify_relaxed(problem,result);return result
    prices={ZERO}
    for row in c["free"]:
        if row["b"] != 0:
            value=_div(-row["a"],row["b"])
            if value>=0: prices.add(value)
    evaluations=tuple((price,_dual(c,price)) for price in sorted(prices))
    price,dual_value=min(evaluations,key=lambda pair:(-pair[1],pair[0]))
    reduced=tuple(_add(row["a"],_mul(price,row["b"])) for row in c["free"])
    q=[ONE if t<0 or (t==0 and row["b"]<0) else ZERO
       for row,t in zip(c["free"],reduced)]
    moment=_value(c,q,"b","E0")
    if moment>problem.ceiling:
        raise ArithmeticError("Dual minimizer has no feasible minimum-moment endpoint")
    if price>0:
        remaining=_sub(problem.ceiling,moment)
        for index,(row,t) in enumerate(zip(c["free"],reduced)):
            if remaining==0: break
            if t!=0 or row["b"]==0: continue
            amount=min(ONE,_div(remaining,abs(row["b"])))
            q[index]=amount if row["b"]>0 else _sub(ONE,amount)
            remaining=_sub(remaining,_mul(abs(row["b"]),amount))
        if remaining!=0:
            raise ArithmeticError("Active moment threshold not reached in tied classes")
    q=tuple(q)
    result={"feasible":True,"owner_identity":problem.owner_identity,
            "contract_identity":problem.contract_identity,"compiled":c,
            "probabilities":q,"row_probabilities":_row_probabilities(problem,c,q),
            "loss":_value(c,q,"a","A0"),"external":_value(c,q,"b","E0"),
            "ceiling":problem.ceiling,"dual_price":price,"dual_value":dual_value,
            "dual_candidates":evaluations,
            "fractional_classes":tuple(i for i,x in enumerate(q) if ZERO<x<ONE),
            "scope":"Exact declared coefficient table; no authenticated media or deployment claim"}
    verify_relaxed(problem,result)
    return result

def verify_relaxed(problem,result):
    """Rebuild the canonical table, then verify primal/dual equations only."""
    c=compile_problem(problem)
    if (type(result) is not dict or result.get("owner_identity")!=problem.owner_identity
            or result.get("contract_identity")!=problem.contract_identity
            or result.get("compiled")!=c or result.get("ceiling")!=problem.ceiling):
        raise ValueError("The declared original problem must be retained")
    if result.get("feasible") is False:
        if result.get("minimum_external")!=_minimum(c) or _minimum(c)<=problem.ceiling:
            raise ValueError("False finite-class infeasibility")
        return True
    if result.get("feasible") is not True: raise ValueError("Explicit feasible status")
    q=result["probabilities"]
    if (type(q) is not tuple or len(q)!=len(c["free"])
            or any(type(x) is not Q or not ZERO<=x<=ONE for x in q)):
        raise ValueError("Complete exact probability tuple")
    for x in q: _bound(x)
    price=result["dual_price"]
    _bound(price)
    if price<0: raise ValueError("Nonnegative dual price")
    loss,moment=_value(c,q,"a","A0"),_value(c,q,"b","E0")
    dual=_dual(c,price)
    reduced=tuple(_add(row["a"],_mul(price,row["b"])) for row in c["free"])
    fractions=tuple(i for i,x in enumerate(q) if ZERO<x<ONE)
    if (moment>problem.ceiling or _mul(price,_sub(problem.ceiling,moment))!=0
            or any((t<0 and x!=ONE) or (t>0 and x!=ZERO) for x,t in zip(q,reduced))
            or loss!=dual or result["loss"]!=loss or result["external"]!=moment
            or result["dual_value"]!=dual or len(fractions)>1
            or result["fractional_classes"]!=fractions
            or result["row_probabilities"]!=_row_probabilities(problem,c,q)):
        raise ValueError("Exact visible-class primal/dual witness differs")
    return True

def solve_deterministic(problem):
    """Retain all at most 256 tables; this is a separate deterministic class."""
    c=compile_problem(problem)
    rows=[]
    for bits in product((0,1),repeat=len(c["free"])):
        q=tuple(Q(bit) for bit in bits)
        loss,moment=_value(c,q,"a","A0"),_value(c,q,"b","E0")
        rows.append({"q":q,"loss":loss,"external":moment,"feasible":moment<=problem.ceiling})
    feasible=tuple(i for i,r in enumerate(rows) if r["feasible"])
    selected=min(feasible,key=lambda i:(rows[i]["loss"],rows[i]["q"])) if feasible else None
    result={"feasible":selected is not None,"owner_identity":problem.owner_identity,
            "contract_identity":problem.contract_identity,"compiled":c,"ceiling":problem.ceiling,
            "tables":tuple(rows),"selected_index":selected,"tables_evaluated":len(rows),
            "scope":"All deterministic tables of this declared visible partition only"}
    if selected is not None:
        result["selected"]=rows[selected]
        result["row_probabilities"]=_row_probabilities(problem,c,rows[selected]["q"])
    else:
        if _minimum(c)<=problem.ceiling:
            raise ArithmeticError("Deterministic feasibility contradicts exact minimum")
        result["minimum_external"]=_minimum(c)
    return result
