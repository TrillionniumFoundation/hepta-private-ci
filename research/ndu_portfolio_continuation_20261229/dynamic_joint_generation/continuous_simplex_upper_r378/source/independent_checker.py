"""Independent checker: raw moments, homogeneous expansion, formal derivatives."""
from fractions import Fraction as Q
from itertools import combinations
from independent_moments import raw_moments, homogenize, to_bernstein, pin

def linear_combination(first, second, a, b, work):
    result = {}
    for scale,source in ((a,first),(b,second)):
        for monomial,coefficient in source.items():
            updated = work.add(result.get(monomial,Q(0)),work.mul(scale,coefficient))
            if updated:
                result[monomial] = updated
            else:
                result.pop(monomial,None)
    return work.size(result)

def enclosure(poly,boxes,work):
    low = high = Q(0)
    for variables,coefficient in sorted(poly.items()):
        if len(variables) == 0:
            left = right = Q(1)
        elif len(variables) == 1:
            left,right = boxes[variables[0]]
        elif len(variables) == 2:
            a,b = variables
            la,ua = boxes[a]
            lb,ub = boxes[b]
            if not la <= ua <= 0 or not lb <= ub <= 0:
                raise ValueError("independent nonpositive continuation domain")
            # This also handles a==b exactly on the nonpositive interval.
            left = work.mul(ua,ub)
            right = work.mul(la,lb)
        else:
            raise ArithmeticError("independent continuation degree")
        if coefficient >= 0:
            low = work.add(low,work.mul(coefficient,left))
            high = work.add(high,work.mul(coefficient,right))
        else:
            low = work.add(low,work.mul(coefficient,right))
            high = work.add(high,work.mul(coefficient,left))
    return low,high

def enclose(table,boxes,work):
    result = []
    for powers,poly in sorted(table.items()):
        low,high = enclosure(poly,boxes,work)
        if low > high:
            raise ArithmeticError("independent interval orientation")
        result.append({"alpha":list(powers),"lower":str(low),"upper":str(high)})
    return result

def pair_families(mean_table,var_table,boxes,work):
    result = []
    for family,a,b in (("eight",Q(8),Q(-1)),("sixty_four",Q(64),Q(-7))):
        merged = {powers:linear_combination(mean_table[powers],var_table[powers],a,b,work)
                  for powers in mean_table}
        rows = enclose(merged,boxes,work)
        lower = min(Q(item["lower"]) for item in rows)
        result.append({"family":family,"minimum_lower":str(lower),
                       "proven_nonnegative":lower >= 0,"coefficients":rows})
    return result

def expected_state(progress,boxes,work):
    algebra,mean,second,variance = raw_moments(progress,work)
    moment_pins = {"mean":pin(mean),"second":pin(second),"variance":pin(variance)}
    hm = homogenize(mean,8,algebra)
    hv = homogenize(variance,8,algebra)
    mean_rows = enclose(to_bernstein(hm,8,algebra),boxes,work)
    mean_upper = min(Q(0),max(Q(row["upper"]) for row in mean_rows))
    active = tuple(i for i,x in enumerate(progress) if x == 0)
    complete = tuple(i for i,x in enumerate(progress) if x == 1)
    first = []
    for i in active:
        for j in complete:
            dm = algebra.derivative(hm,i,j)
            dv = algebra.derivative(hv,i,j)
            fm = to_bernstein(dm,7,algebra)
            fv = to_bernstein(dv,7,algebra)
            first.append({"direction":[i,j],"degree":7,"domain":"full_simplex",
                          "families":pair_families(fm,fv,boxes,work)})
    second_rows = []
    for i,j in combinations(active,2):
        dm = algebra.derivative(algebra.derivative(hm,i,j),i,j)
        dv = algebra.derivative(algebra.derivative(hv,i,j),i,j)
        fm = to_bernstein(dm,6,algebra,active)
        fv = to_bernstein(dv,6,algebra,active)
        second_rows.append({"direction":[i,j],"degree":6,"domain":"unfinished_face",
                            "families":pair_families(fm,fv,boxes,work)})
    first_proved = all(f["proven_nonnegative"] for d in first for f in d["families"])
    second_proved = all(f["proven_nonnegative"] for d in second_rows for f in d["families"])
    return {"progress":list(progress),"symbolic_moment_pins":moment_pins,
            "mean_coefficients":mean_rows,"mean_upper":str(mean_upper),
            "first":first,"second":second_rows,"completed_transfer_proved":first_proved,
            "unfinished_exchange_convex_proved":second_proved,
            "vertices_global_proved":first_proved and second_proved,
            "candidate_status":"PROVED" if first_proved and second_proved else "UNRESOLVED"}

def first_difference(left,right,path="state"):
    if type(left) is not type(right):
        return path+":type"
    if isinstance(left,dict):
        if set(left) != set(right):
            return path+":keys"
        for key in sorted(left):
            mismatch = first_difference(left[key],right[key],path+"."+key)
            if mismatch:
                return mismatch
    elif isinstance(left,list):
        if len(left) != len(right):
            return path+":length"
        for i,(x,y) in enumerate(zip(left,right)):
            mismatch = first_difference(x,y,path+"["+str(i)+"]")
            if mismatch:
                return mismatch
    elif left != right:
        return path+":value"
    return None

def audit_state(progress,boxes,saved_candidate,work):
    expected = expected_state(progress,boxes,work)
    mismatch = first_difference(expected,saved_candidate)
    if mismatch:
        error = ArithmeticError("independent candidate mismatch at "+mismatch)
        error.independent_state = expected
        raise error
    first_count = sum(len(f["coefficients"]) for d in expected["first"] for f in d["families"])
    second_count = sum(len(f["coefficients"]) for d in expected["second"] for f in d["families"])
    return {"progress":list(progress),"full_record_equal":True,
            "symbolic_moments_compared":3,"first_coefficients_compared":first_count,
            "second_coefficients_compared":second_count,
            "mean_coefficients_compared":len(expected["mean_coefficients"]),
            "vertices_global_proved":expected["vertices_global_proved"]}

def independent_bound(core,saved_state):
    """Only arithmetic on independently reconstructed bounds and saved endpoints."""
    stop = Q(saved_state["stop"])
    mean_ceiling = Q(core["mean_upper"])
    fallback = max(stop,(mean_ceiling-Q(1,64))/2)
    grid_high = Q(saved_state["grid_value"][1])
    policy_low = Q(saved_state["fixed_policy_value"][0])
    optimum_ceiling = min(fallback,grid_high) if core["vertices_global_proved"] else fallback
    if optimum_ceiling < policy_low:
        raise ArithmeticError("independent upper below saved feasible policy")
    return {"progress":core["progress"],"mean_only_upper":str(fallback),
            "new_continuous_upper":str(optimum_ceiling),
            "new_policy_gap_upper":str(optimum_ceiling-policy_low),
            "vertices_global_proved":core["vertices_global_proved"],
            "old_continuous_upper":saved_state["continuous_optimum_upper"],
            "saved_grid_interval":saved_state["grid_value"],
            "saved_policy_interval":saved_state["fixed_policy_value"]}
