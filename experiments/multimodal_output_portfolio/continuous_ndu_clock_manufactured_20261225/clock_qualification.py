"""Fixed scalar/oracle and local-consistency checks; never invoked on import."""
from dataclasses import asdict
from decimal import Decimal, localcontext
import math
from clock_kernel import (A, RHO, KAPPA, GRIDS, STEPS, VARIANTS,
                          ROOT_TOL, Work, coefficients, solve, rhs_from_children)
from manufactured_case import retained_formula


def decimal_root(rhs, a, b):
    """Independent 90-digit bisection on the retained binary64 coefficients."""
    with localcontext() as ctx:
        ctx.prec = 90
        x, aa, bb = map(Decimal.from_float,(abs(rhs),a,b))
        lo, hi = Decimal(0), x/aa
        for _ in range(320):
            mid = (lo+hi)/2
            if (aa+bb*mid*mid)*mid > x:
                hi = mid
            else:
                lo = mid
        return float((lo+hi)/2)*(-1. if rhs < 0 else 1.)


def run_scalar_checks(store, work):
    rows = []
    for variant in VARIANTS:
        for h in STEPS:
            for rhs in (-3., -.3, -1e-6, 0., .3, 3.):
                store.deadline()
                root = solve(rhs,h,variant,work)
                row = {"variant":variant,"h":h,"rhs":rhs,
                       "returned_root":asdict(root),"work":work.snapshot()}
                store.event("scalar_return_before_oracle",**row)
                a,b,_ = coefficients(h,variant)
                oracle = decimal_root(rhs,a,b)
                row.update(reference=oracle,absolute_error=abs(root.value-oracle))
                rows.append(row)
                store.event("scalar_comparison_before_assert",**row)
                if abs(root.value-oracle)>5e-13 or abs(root.residual)>ROOT_TOL*max(1.,abs(rhs)):
                    raise AssertionError("Cubic root reference/residual differs")
    refusals = []
    invalid = (
        ("rhs_nan", float("nan"), STEPS[0], "correct", None),
        ("rhs_inf", float("inf"), STEPS[0], "correct", None),
        ("rhs_range", 8.01, STEPS[0], "correct", None),
        ("rhs_integer", 1, STEPS[0], "correct", None),
        ("h_zero", .3, 0., "correct", None),
        ("h_negative", .3, -.1, "correct", None),
        ("h_other", .3, .01, "correct", None),
        ("h_nan", .3, float("nan"), "correct", None),
        ("variant_unknown", .3, STEPS[0], "other", None),
        ("variant_type", .3, STEPS[0], None, None),
        ("ledger_type", .3, STEPS[0], "correct", "wrong"),
        ("children_nonfinite", .3, STEPS[0], "correct", "children"),
    )
    for name,rhs,h,variant,flag in invalid:
        before=work.snapshot()
        error=None
        try:
            if flag=="children":
                rhs_from_children(float("nan"),.3,STEPS[0],"correct")
            else:
                solve(rhs,h,variant,object() if flag=="wrong" else work)
        except ValueError as exc:
            error=type(exc).__name__
        row={"case":name,"error":error,"before":before,"after":work.snapshot()}
        store.event("refusal_before_assert",**row);refusals.append(row)
        if error!="ValueError" or before!=work.snapshot():
            raise AssertionError("Invalid request reached root computation")
    store.write_json("SCALAR_QUALIFICATION.json",{
        "roots":rows,"refusals":refusals,"oracle_precision":90,
        "oracle_bisections_per_root":320,"oracle_is_not_an_outward_interval_proof":True})
    if len(rows)!=72 or len(refusals)!=12:
        raise AssertionError("Fixed scalar matrix changed")
    return {"roots":72,"refusals":12,"maximum_reference_error":max(x["absolute_error"] for x in rows)}


def run_local_consistency(store, work):
    rows=[]
    for m,h in zip(GRIDS,STEPS):
        left=retained_formula(h,1-1/m,store)[0];right=retained_formula(h,1/m,store)[0]
        value,forcing=retained_formula(0.,0.,store)
        for variant in VARIANTS:
            root=solve(rhs_from_children(left,right,h,variant),h,variant,work)
            store.event("local_return_before_diagnostic",M=m,variant=variant,root=asdict(root))
            rows.append({"M":m,"h":h,"variant":variant,
                "kind":"manufactured_x0","defect_over_h":(root.value+h*forcing-value)/h,
                "root":asdict(root)})
        constant=.3;constant_forcing=RHO*constant+KAPPA*constant**3
        for variant in ("correct","reaction_unscaled"):
            root=solve(constant,h,variant,work)
            store.event("constant_return_before_diagnostic",M=m,variant=variant,root=asdict(root))
            rows.append({"M":m,"h":h,"variant":variant,"kind":"constant_reaction",
                "defect_over_h":(root.value+h*constant_forcing-constant)/h,"root":asdict(root)})
    store.write_json("LOCAL_CONSISTENCY.json",{
        "rows":rows,"risk_omission_limit_at_x0":A*(.2*math.pi)**2,
        "meaning":"Saved local operator defects, not a rigorous libm error enclosure"})
    if len(rows)!=20:
        raise AssertionError("Fixed local consistency matrix changed")
    return rows
