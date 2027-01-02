"""Independent Decimal central differences against the binary64 analytic JVP."""
from dataclasses import asdict
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import platform
import time

from qualification_cases import CASES, STEP_EXPONENTS
from unscaled_jvp import Profile, Direction, Work, finite_law_jvp, euler_mark_jvp

D = Decimal.from_float


def affine(x, dx, t):
    return D(float(x)) + t * D(float(dx))


def vector(xs, dxs, t):
    return [affine(x, dx, t) for x, dx in zip(xs, dxs)]


def parameters(case, t, stage=None):
    result = {k:affine(v,case["direction"][k],t) for k,v in case["profile"].items()}
    if stage is not None:
        result["h"] = affine(case["steps"][stage],case["step_direction"][stage],t)
    return result


def reference(profile, atoms, weights, meter):
    """Independent Decimal moments, log/exp and bisection; no JVP call."""
    meter["root_attempts"] += 1
    start = time.perf_counter()
    try:
        total = sum(weights)
        assert total > 0 and min(weights) >= 0
        probabilities = [w/total for w in weights]
        mean = sum(p*y for p,y in zip(probabilities,atoms))
        variance = sum(p*(y-mean)**2 for p,y in zip(probabilities,atoms))
        h,rho,lam,beta,c = (profile[k] for k in ("h","rho","lam","beta","c"))
        assert h>0 and rho>=lam>0 and beta>=0 and c>=0 and max(atoms)<=0
        rhs = mean-beta*((1+variance).sqrt()-1)-h*c
        low,high = rhs/(1+h*(rho-lam)),Decimal(0)

        def residual(u):
            meter["h_residual_evaluations"] += 1
            logcosh = ((u.exp()+(-u).exp())/2).ln()
            return (1+h*rho)*u+h*lam*logcosh-rhs

        assert residual(low)<=0<=residual(high)
        for _ in range(256):
            middle=(low+high)/2
            r=residual(middle)
            if r==0:
                low=high=middle
                break
            if r<0:
                low=middle
            else:
                high=middle
            if high-low < Decimal("1e-62"):
                break
        else:
            raise AssertionError("reference iteration bound")
        meter["completed_roots"] += 1
        return (low+high)/2
    finally:
        meter["root_seconds"] += time.perf_counter()-start


def reference_euler(profile, values, transition, t, meter):
    q=vector(transition["rates"],transition["rate_direction"],t)
    fee=vector(transition["fees"],transition["fee_direction"],t)
    h=profile["h"]
    assert min(q)>=0 and min(fee)>=0 and h*sum(q)<=1
    weights=[1-h*sum(q),*[h*x for x in q]]
    atoms=[values[transition["source"]],
           *[values[j]-k for j,k in zip(transition["destinations"],fee)]]
    return reference(profile,atoms,weights,meter)


def reference_case(case,t,meter):
    if case["kind"]=="finite":
        return reference(parameters(case,t),vector(case["atoms"],case["atom_direction"],t),
            vector(case["weights"],case["weight_direction"],t),meter)
    if case["kind"]=="euler":
        return reference_euler(parameters(case,t),
            vector(case["values"],case["value_direction"],t),case,t,meter)
    values=vector(case["terminal"],case["terminal_direction"],t)
    for stage in reversed(range(len(case["steps"]))):
        profile=parameters(case,t,stage)
        values=[reference_euler(profile,values,tr,t,meter) for tr in case["transitions"]]
    return values[0]


def point_euler(profile,direction,values,dvalues,tr,work):
    return euler_mark_jvp(profile,direction,values,dvalues,tr["source"],
        tr["destinations"],tr["rates"],tr["rate_direction"],tr["fees"],tr["fee_direction"],work=work)


def analytic_case(case,work):
    profile,direction=Profile(**case["profile"]),Direction(**case["direction"])
    if case["kind"]=="finite":
        return finite_law_jvp(profile,direction,case["atoms"],case["atom_direction"],
            case["weights"],case["weight_direction"],work=work)
    if case["kind"]=="euler":
        return point_euler(profile,direction,case["values"],case["value_direction"],case,work)
    values,dvalues=case["terminal"],case["terminal_direction"]
    path=[]
    for stage in reversed(range(len(case["steps"]))):
        p=Profile(**dict(case["profile"],h=case["steps"][stage]))
        d=Direction(**dict(case["direction"],h=case["step_direction"][stage]))
        rows=[point_euler(p,d,values,dvalues,tr,work) for tr in case["transitions"]]
        path.append(dict(stage=stage,h=p.h,dh=d.h,nodes=rows))
        values,dvalues=[r["value"] for r in rows],[r["jvp"] for r in rows]
    return dict(path[-1]["nodes"][0],backward_path=path,
        physical_total_horizon=sum(case["steps"]),horizon_jvp=sum(case["step_direction"]))


def rejections():
    work=Work()
    args=dict(profile=Profile(0.4,0.7,0.25,0.35,0.04),direction=Direction(),
        atoms=[-0.5],atom_direction=[0.0],weights=[1.0],weight_direction=[0.0],work=work)
    cases=[("zero_mass",dict(weights=[0.0])),
        ("negative_weight",dict(weights=[-1.0])),
        ("wrong_tangent_shape",dict(atom_direction=[0.0,0.0])),
        ("boolean_profile",dict(profile=Profile(True,0.7,0.25,0.35,0.04))),
        ("nonfinite_tangent",dict(direction=Direction(h=float("nan"))))]
    result=[]
    for name,changes in cases:
        try:
            finite_law_jvp(**dict(args,**changes))
        except ValueError as error:
            result.append(dict(case=name,rejected=True,error=str(error)))
        else:
            raise AssertionError("invalid interface accepted: "+name)
    assert work.root_attempts==0 and work.completed_roots==0
    return result


def main():
    began=time.perf_counter()
    point=Work()
    ref=dict(root_attempts=0,completed_roots=0,h_residual_evaluations=0,root_seconds=0.0)
    rows=[]
    with localcontext() as context:
        context.prec=80
        for case in CASES:
            actual=analytic_case(case,point)
            base=reference_case(case,Decimal(0),ref)
            value_error=abs(D(actual["value"])-base)
            assert value_error<Decimal("2e-14")
            checks=[]
            for power in STEP_EXPONENTS:
                epsilon=Decimal(2)**(-power)
                plus=reference_case(case,epsilon,ref)
                minus=reference_case(case,-epsilon,ref)
                central=(plus-minus)/(2*epsilon)
                error=abs(central-D(actual["jvp"]))
                checks.append(dict(step=str(epsilon),step_power=power,plus=str(plus),minus=str(minus),
                    central_jvp=str(central),absolute_error=str(error)))
            errors=[Decimal(r["absolute_error"]) for r in checks]
            ratios=[errors[i]/errors[i+1] for i in range(4) if errors[i+1]!=0]
            assert min(errors[-3:])<Decimal("2e-11")*(1+abs(D(actual["jvp"])))
            assert min(errors[-3:])<errors[0]/500
            assert min(ratios)>10
            rows.append(dict(name=case["name"],fixture=case,analytic=actual,reference_value=str(base),
                base_absolute_error=str(value_error),central_differences=checks,
                first_four_error_reduction_factors=[str(x) for x in ratios],passed=True))
    physical=rows[2]["analytic"]
    fee=rows[3]["analytic"]
    ablations=dict(
        physical_h_without_probability_chain=physical["jvp"]-
            (physical["numerator_terms"]["mean"]+physical["numerator_terms"]["variance"])/physical["denominator"],
        physical_h_without_direct_node_term=physical["jvp"]-
            physical["numerator_terms"]["physical_h"]/physical["denominator"],
        random_fee_without_variance_chain=fee["jvp"]-
            fee["numerator_terms"]["variance"]/fee["denominator"])
    assert abs(physical["jvp"]-ablations["physical_h_without_probability_chain"])>1e-4
    assert abs(physical["jvp"]-ablations["physical_h_without_direct_node_term"])>1e-4
    assert abs(fee["jvp"]-ablations["random_fee_without_variance_chain"])>1e-4
    invalid=rejections()
    assert point.completed_roots==10 and ref["completed_roots"]==170
    assert point.root_attempts==10 and ref["root_attempts"]==170
    files={}
    for name in ("unscaled_jvp.py","qualification_cases.py","qualify_jvp.py"):
        raw=(Path(__file__).parent/name).read_bytes()
        files[name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
            source_lines=len(raw.splitlines()))
    report=dict(schema="hepta.unscaled-finite-law-full-jvp.qualification.v1",
        source_files=files,environment=dict(python=platform.python_version(),platform=platform.platform()),
        mathematical_family="unscaled_phi_with_explicit_weight_normalization",
        independent_reference="Decimal80 moments and exp/log bisection; fixed topology; no JVP reuse",
        scalar_cases=rows,ablation_diagnostics=ablations,interface_rejections=invalid,
        point_work=asdict(point),reference_work=ref,
        total_completed_scalar_roots=point.completed_roots+ref["completed_roots"],
        model_calls=0,native_calls=0,torch_calls=0,owner_calls=0,hia_calls=0,
        scientific_experiment_kind="bounded synthetic scalar differentiation qualification",
        uncertainty="point diagnostics and central differences, not an outward interval or a gradient error certificate",
        elapsed_seconds=time.perf_counter()-began,passed=True)
    raw=(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    destination=Path(__file__).parent/"JVP_QUALIFICATION.json"
    with destination.open("xb") as stream:
        stream.write(raw)
    print(json.dumps(dict(passed=True,completed_scalar_roots=report["total_completed_scalar_roots"],
        point_work=asdict(point),reference_work=ref,elapsed_seconds=report["elapsed_seconds"],
        cases=[dict(name=r["name"],jvp=r["analytic"]["jvp"],
            smallest_error=min(float(x["absolute_error"]) for x in r["central_differences"])) for r in rows],
        result_sha256=hashlib.sha256(raw).hexdigest()),sort_keys=True))


if __name__=="__main__":
    main()

