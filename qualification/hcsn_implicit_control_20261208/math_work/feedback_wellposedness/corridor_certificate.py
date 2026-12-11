"""Algebraic proof-window certificate for the continuous finite corridor.

No law simulation, trained checkpoint, or FV convergence test is performed.
"""
import hashlib
import json
import math
from pathlib import Path

from certificate import Contract


def constants(p,physical_length=2.):
    z=p.constants()
    L=physical_length
    if not math.isfinite(L) or not L>z["span"]:
        raise ValueError("Corridor length must exceed the full boundary span")
    if not p.boundary_high<p.reset<p.boundary_low+L:
        raise ValueError("Physical reset must be inside every admissible corridor")
    M=z["maximum_wall_speed"]
    def eta(c):
        return 1/L if c==0 else (2*c/p.volatility**2)/(-math.expm1(-2*c*L/p.volatility**2))
    lower=eta(max(p.drift+M,0.))
    upper=eta(max(M-p.drift,0.))
    maximum_call=p.reward/(p.discount*z["kappa"])*(z["kappa"]*L+math.expm1(-z["kappa"]*L))
    return dict(**z,physical_length=L,upper_reset_margin=p.boundary_low+L-p.reset,
                survival_A=2*z["crossing_A"],survival_B=2*z["crossing_B"],
                lower_to_upper_switch=lower,upper_to_lower_switch=upper,
                side_switch=max(lower,upper),active_call_maximum=maximum_call/z["call_scale"])


def bounds(p,h,physical_length=2.):
    if not math.isfinite(h) or not 0<h<p.delay:
        raise ValueError("A proof window must be positive and shorter than delay")
    z=constants(p,physical_length)
    A,B,eta=z["survival_A"],z["survival_B"],z["side_switch"]
    J=A*h+2*B*math.sqrt(h)
    Jminus=J+eta*h
    Kminus=.5*(A+eta)*h*h+4/3*B*h**1.5
    EC=3*z["call_slope"]*h+z["active_call_maximum"]*J
    EC+=z["age_call_maximum"]*Jminus+z["age_call_time_lipschitz"]*Kminus
    ER=3*z["risk_boundary_lipschitz"]*h+J+Jminus+p.discount*Kminus
    return dict(duration=h,call_integrated_lipschitz=EC,risk_integrated_lipschitz=ER,
                survival_integral=J,typed_lower_hit_integral=Jminus,
                typed_lower_hit_double_integral=Kminus)


def certify(p,gain_call,gain_risk,maximum_link_absolute_row_sum,physical_length=2.):
    if not all(math.isfinite(x) and x>=0 for x in
               (gain_call,gain_risk,maximum_link_absolute_row_sum)):
        raise ValueError("Finite nonnegative absolute coefficient bounds required")
    h=p.delay/2
    span=p.boundary_high-p.boundary_low
    for halvings in range(1100):
        if h==0:raise ArithmeticError("Sufficient proof window is not representable")
        z=bounds(p,h,physical_length)
        Q=p.relaxation*(.5*maximum_link_absolute_row_sum*h+span/4*(
            gain_call*z["call_integrated_lipschitz"]+gain_risk*z["risk_integrated_lipschitz"]))
        if math.isfinite(Q) and Q<=.5:
            return dict(gain_call_bound=gain_call,gain_risk_bound=gain_risk,
                        maximum_link_absolute_row_sum=maximum_link_absolute_row_sum,
                        contraction_coefficient=Q,halvings=halvings,**z)
        h/=2
    raise ArithmeticError("No finite sufficient proof window found")


def main():
    p=Contract()
    rows=[certify(p,math.log(2),math.log(2),2.),certify(p,2.,2.,4.),certify(p,10.,10.,20.)]
    root=Path(__file__).parent
    out=dict(schema="hcsn.finite-corridor-feedback-certificate.v1",
             scope="Algebraic sufficient proof-window bounds; no PDE simulation or training result",
             constants=constants(p),illustrative_finite_weight_bounds=rows,
             source_sha256={name:hashlib.sha256((root/name).read_bytes()).hexdigest()
                            for name in ("certificate.py","corridor_certificate.py")})
    dest=root/"CORRIDOR_CERTIFICATE.json"
    if dest.exists():raise FileExistsError("Preserve prior result before rerunning")
    dest.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps({"side_switch_bound":out["constants"]["side_switch"],
         "examples":[{k:r[k] for k in ("gain_call_bound","duration","contraction_coefficient")}
                     for r in rows]},indent=2))


if __name__=="__main__":main()
