"""Exact rational chart/graph bounds for the saved binary64 coefficients."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def display(value):
    return {"numerator":str(value.numerator),"denominator":str(value.denominator),
            "approximate_display_only":float(value)}


def prove(protocol):
    settings,chart = protocol["known_profile"],protocol["chart"]
    raw = (HERE/"reference/liquidity_field_table_v1.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8":
        raise ValueError("unexpected financial table")
    table = json.loads(raw)
    coefficients = [F(row[0]) for row in table["chebyshev_coefficients"]]
    half = F(table["liquidity_half"])
    variation = sum(n*n*abs(a) for n,a in enumerate(coefficients) if n>=2)
    beta_low,beta_high = (coefficients[1]-variation)/half,(coefficients[1]+variation)/half
    beta_second = sum(F(n*n*(n*n-1),3)*abs(a) for n,a in enumerate(coefficients) if n>=2)/half**2
    L,U = map(F,settings["clock_domain"])
    def q(x):
        return (x-L)*(U-x)/(-L*U)
    def D(x,z):
        return (L+U-2*x)/(-L*U)*(2*x-z)+2*q(x)
    xs,zs = list(map(F,chart["margin"])),list(map(F,chart["adaptation"]))
    Dmin = min(D(x,z) for x in xs for z in zs)
    zmax = max(map(abs,zs))
    bz_min = beta_low*min(map(F,settings["amplitude"]))*(1-zmax*zmax)
    bz_max = beta_high*max(map(F,settings["amplitude"]))
    bzz_max = beta_second*max(map(F,settings["amplitude"]))**2+2*bz_max*zmax
    margin = F(settings["guard_width"])
    il,iu = L+margin,U-margin
    qfloor = margin*(U-L-margin)/(-L*U)
    qmax = q((L+U)/2)
    bmax = sum(map(abs,coefficients))
    messages = bmax/F(settings["message_scale"])
    gmax,omega = map(F,[protocol["adoption_guard"]["gain_max"],protocol["adoption_guard"]["row_l1_max"]])
    force_max = F(1.35)*max(map(F,settings["forcing_amplitudes"]))
    eta_max = max(map(F,settings["eta"]))
    xabs = max(abs(il),abs(iu))
    dxabs = max(abs(il-F(settings["restoring_target"])),abs(iu-F(settings["restoring_target"])))
    rhs_bound = F(5,4)*dxabs+2*gmax+force_max+omega*messages+bz_max*eta_max*(2*xabs+2)
    checks = {"positive_boundary_derivative":beta_low>0,"positive_chart_D":Dmin>0,
              "positive_bz_lower_bound":bz_min>0,"positive_clock_floor":qfloor>0,
              "inward_guard_dominates":F(settings["guard_strength"])>rhs_bound,
              "adaptation_box_contains_twice_margin":F(2)>=2*xabs,
              "liquidity_inside_table":max(map(F,settings["amplitude"]))<half}
    if not all(checks.values()):
        raise ValueError("exact bound failure: "+repr(checks))
    return {"schema":"hcsn-boundary-only-chart-bounds-v1","checks":checks,
            "bounds":{k:display(v) for k,v in {"beta_low":beta_low,"beta_high":beta_high,
                "bz_low":bz_min,"bz_high":bz_max,"bzz_high":bzz_max,"D_min":Dmin,
                "q_floor":qfloor,"q_max":qmax,"message_abs_max":messages,
                "raw_margin_rhs_abs_max":rhs_bound}.items()},
            "inherited_channel_proofs":{
                "A_nonnegative":"reference/chebyshev_structure_v1.json",
                "risk_between_zero_and_one":"reference/chebyshev_risk_shape_v1.json"},
            "scope":"Real arithmetic for the saved approximate field; no floating trajectory enclosure."}


if __name__=="__main__":
    p=json.loads((HERE/"protocol.json").read_text())
    result=prove(p)
    print(json.dumps(result,indent=2))
