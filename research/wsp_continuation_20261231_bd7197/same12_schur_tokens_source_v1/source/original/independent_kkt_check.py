"""Independent exact check of supplied primary12 problem/witnesses.
No proposer, Gaussian elimination, model, score, IO, arrays or RNG imports.
A passing algebra record never authenticates the supplied problem's provenance.
"""
from fractions import Fraction

N = 12
MAX_ROWS = 379
INPUT_BITS = 32768
WORK_BITS = 1 << 20

def require(ok, message):
    if not ok:
        raise ValueError(message)

def q(x, work=False):
    require(type(x) is Fraction, "Exact rational required")
    cap = WORK_BITS if work else INPUT_BITS
    require(abs(x.numerator).bit_length() <= cap and x.denominator.bit_length() <= cap,
            "NOT_CHECKED_SIZE_LIMIT")
    return x

def plus(x, y):
    return q(x+y, True)

def times(x, y):
    return q(x*y, True)

def total(values):
    out = Fraction()
    for x in values:
        out = plus(out,x)
    return out

def v12(v, positive=False):
    require(type(v) is tuple and len(v) == N, "12 exact coordinates")
    for x in v:
        q(x); require(not positive or x > 0, "Positive named coefficient")
    return v

def inner(v, w):
    require(len(v) == len(w), "Dot dimensions")
    return total(times(x,y) for x,y in zip(v,w))

def problem(domain):
    require(type(domain) is dict and domain.get("schema") == "hepta.primary12.domain.v1",
            "Frozen problem schema")
    rows=domain.get("rows")
    require(type(rows) is tuple and 1 <= len(rows) <= MAX_ROWS, "Bounded original rows")
    names=set()
    for row in rows:
        require(type(row) is dict and set(row)=={"name","constant","coefficients","origin"},
                "Row schema")
        name=row["name"]
        require(type(name) is str and 0<len(name)<=128 and name not in names,
                "Unique row names")
        names.add(name); q(row["constant"]); v12(row["coefficients"])
    v12(domain.get("cost"),True);v12(domain.get("hessian_diagonal"),True)
    v12(domain.get("a0"))
    return rows

def check_kkt(domain, kind, point, multipliers):
    rows=problem(domain);v12(point)
    require(kind in ("MIN_ORIGINAL_POSTERIOR_L1","MIN_PARENT_POSTERIOR_WEIGHTED_L2"),
            "Frozen objective")
    require(type(multipliers) is dict and len(multipliers)<=N, "Sparse support<=12")
    by_name={r["name"]:r for r in rows}
    for name,l in multipliers.items():
        require(type(name) is str and name in by_name, "Original-row support only")
        q(l);require(l>=0,"Nonnegative multiplier")
    excess={r["name"]:plus(r["constant"],inner(r["coefficients"],point)) for r in rows}
    require(all(s>=0 for s in excess.values()),"Primal original row violated")
    require(all(times(l,excess[name])==0 for name,l in multipliers.items()),
            "Exact complementarity")
    dual_gradient=tuple(total(times(l,by_name[name]["coefficients"][j])
                              for name,l in multipliers.items()) for j in range(N))
    if kind=="MIN_ORIGINAL_POSTERIOR_L1":
        gradient=domain["cost"]
        primal=inner(gradient,point)
        dual=-total(times(l,by_name[name]["constant"]) for name,l in multipliers.items())
        unique=False
    else:
        h=domain["hessian_diagonal"]
        gradient=tuple(times(h[j],point[j]) for j in range(N))
        primal=times(Fraction(1,2),inner(point,gradient))
        # Direct diagonal quadratic dual; no linear-system solver is called.
        dual=plus(-times(Fraction(1,2),total(
                     q(times(x,x)/h[j],True) for j,x in enumerate(dual_gradient))),
                  -total(times(l,by_name[name]["constant"]) for name,l in multipliers.items()))
        unique=True
    require(gradient==dual_gradient, "Exact stationarity")
    require(primal==dual, "Exact primal/dual identity")
    return dict(schema="hepta.primary12.kkt-check.v1",
        continuous_optimality_on_supplied_domain_verified=True,unique_optimum=unique,
        objective=kind,objective_value=primal,dual_value=dual,
        original_rows_checked=len(rows),stationarity_coordinates=N,
        complementary_support_terms=len(multipliers),multipliers=multipliers,
        provenance_authenticated=False,physical_F32_feasibility_claimed=False,
        actual_readout_checked=False,quality_or_NDU_improvement_claimed=False,
        optimizer_calls_in_this_checker=0)

def constant_axis_bound(domain, lower_row_name, upper_row_name):
    """Two prebound original rows only. No search, point or optimizer."""
    rows=problem(domain);named={r["name"]:r for r in rows}
    require(lower_row_name in named and upper_row_name in named
            and lower_row_name!=upper_row_name,"Two original row names")
    left,right=named[lower_row_name],named[upper_row_name]
    gl,gu=total(left["coefficients"]),total(right["coefficients"])
    require(gl>0 and gu<0,"Lower/upper constant-axis orientation")
    wl,wu=-gu,gl
    combined=tuple(plus(times(wl,x),times(wu,y))
                   for x,y in zip(left["coefficients"],right["coefficients"]))
    constant=plus(times(wl,left["constant"]),times(wu,right["constant"]))
    require(total(combined)==0 and constant<0,"Strict original constant-axis conflict")
    delta=-constant
    norm_squared=inner(combined,combined)
    norm_one=total(abs(x) for x in combined)
    require(norm_squared>0 and norm_one>0,
            "Zero normal contradicts known nonempty domain; check provenance")
    return dict(schema="hepta.primary12.constant-axis-bound.v1",
        support=(lower_row_name,upper_row_name),
        nonnegative_weights=(wl,wu),zero_sum_combined_normal=True,
        centered_l2_squared_lower=q(times(delta,delta)/norm_squared,True),
        coefficient_range_lower=q(2*delta/norm_one,True),
        coverage="All supplied feasible coefficients, not a quality bound",
        input_provenance_authenticated=False,model_calls=0,optimizer_calls=0)
