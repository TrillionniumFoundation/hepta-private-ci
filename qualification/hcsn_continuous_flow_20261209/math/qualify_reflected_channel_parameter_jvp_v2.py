"""Independent 80-digit qualification of the reflected-channel parameter chain."""
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time

import mpmath as mp
import numpy as np

from reflected_channel_parameter_jvp_v2 import (
    CHANNELS, PARAMETERS, Parameters, compile_boundary, evaluate, evaluate_age,
    mass_readout_jvp,
)

ROOT=Path(__file__).resolve().parent
mp.mp.dps=80
ROSTER=(
    (1.,.3,1.,1.,.9,1.755,0.),
    (.07,1.2,2.,1.4,1.,.13,-.2),
    (2.,.015,2.,1.5,.7,.35,-.4),
    (.6,1e-8,1.3,1.2,.8,.27,-.1),
    (.001,2.,1.7,1.5,1.,.7,-.3),
    (.4,.03,4.,4.,3.5,.2,2.),
    (.6,1e-8,.5,1.,.8,.27,0.),
    (.3,.7,1.,1.,1e-7,.23,0.),
    (1.,1.,1.,1.,.8,.4,0.),
)
ACTIVE_FRACTIONS=(0.,1e-10,.07,.5,.93,1.)
AGE_FRACTIONS=(0.,.25,.8,1.)


def mp_parameters(p):
    return {name:mp.mpf(getattr(p,name)) for name in PARAMETERS}


def oracle_active(p,b,coordinate,semantic):
    y=coordinate if semantic=="physical" else (1-coordinate)*b+coordinate*p["L"]
    D,r,c,L,a,d=(p[name] for name in PARAMETERS)
    k=mp.sqrt(r/D)
    Z=L-b
    H=k*Z/2
    def value(z):
        return (z-c)/r+mp.sinh(k*(L-z-Z/2))/(r*k*mp.cosh(H))
    def hit(z):
        return mp.cosh(k*(L-z))/mp.cosh(k*Z)
    U=value(y);Ub=value(b);Ua=value(a);h=hit(y);ha=hit(a)
    s=mp.exp(-r*d)
    rho=1-s*ha
    return dict(U=U,C=U-Ub,h=h,N=h/rho,K=s*Ua-Ub,
                renewal_denominator=rho,U_at_b=Ub,U_at_a=Ua,h_at_a=ha)


def oracle_age(p,b,coordinate,semantic):
    u=coordinate if semantic=="remaining" else p["d"]-coordinate
    at_reset=oracle_active(p,b,p["a"],"physical")
    discount=mp.exp(-p["r"]*u)
    return dict(U=discount*at_reset["U"],
                C=discount*at_reset["U"]-at_reset["U_at_b"],
                h=discount*at_reset["h"],N=discount*at_reset["N"],
                K=at_reset["K"],renewal_denominator=at_reset["renewal_denominator"])


def errors(actual,reference):
    actual=mp.mpf(float(np.asarray(actual)))
    difference=abs(actual-reference)
    normalized=difference/(1+abs(reference))
    relative=None if reference==0 else difference/abs(reference)
    relative_gated=abs(reference)>=mp.mpf("1e-26")
    passed=normalized<=mp.mpf("2e-8")
    if relative_gated:
        passed=passed and relative<=mp.mpf("2e-7")
    return dict(absolute=float(difference),normalized=float(normalized),
                relative=None if relative is None else float(relative),
                relative_gated=bool(relative_gated),passed=bool(passed))


def comparison(actual,reference,normalized_only=False):
    result=dict(actual=float(np.asarray(actual)),reference_80digits=mp.nstr(reference,75))
    result["error"]=errors(actual,reference)
    if normalized_only:
        result["error"]["passed"]=result["error"]["normalized"]<=2e-8
    return result


def derivative_reference(oracle,p,b,coordinate,semantic,index,channel):
    if index<6:
        name=PARAMETERS[index]
        def function(value):
            updated=dict(p);updated[name]=value
            return oracle(updated,b,coordinate,semantic)[channel]
        point=p[name]
    elif index==6:
        function=lambda value:oracle(p,value,coordinate,semantic)[channel]
        point=b
    else:
        function=lambda value:oracle(p,b,value,semantic)[channel]
        point=coordinate
    return mp.diff(function,point)


def json_default(value):
    if isinstance(value,np.ndarray):
        return value.tolist()
    if isinstance(value,np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def run():
    output=ROOT/"reflected_channel_parameter_jvp_v2_results.json"
    if output.exists():
        raise FileExistsError("Create-only result already exists")
    began=time.monotonic()
    prior_path=ROOT/"reflected_channel_parameter_jvp_results.json"
    prior=json.loads(prior_path.read_text())
    for name,digest in prior["source_sha256"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError("Frozen reflected v1 dependency changed: "+name)
    original_path=(ROOT/"history/hcsn_tangent_renewal_20261208/theory/"
                   "dual_channel_closed_form/analytic_channels.py")
    spec=importlib.util.spec_from_file_location("legacy_reflected_channels",original_path)
    legacy=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=legacy
    spec.loader.exec_module(legacy)
    rows=[];cost_rows=[];release_rows=[];chain_rows=[];readout_rows=[];negative_rows=[]
    for case_index,raw in enumerate(ROSTER):
        p=Parameters(*raw[:6]);b=raw[6]
        hp=mp_parameters(p);hb=mp.mpf(b)
        for semantic in ("physical","ale"):
            for fraction in ACTIVE_FRACTIONS:
                coordinate=(1-fraction)*b+fraction*p.L if semantic=="physical" else fraction
                result=(evaluate(b,p,physical_y=coordinate) if semantic=="physical"
                        else evaluate(b,p,reference_x=coordinate))
                hc=mp.mpf(coordinate)
                reference=oracle_active(hp,hb,hc,semantic)
                values={name:comparison(result[name],reference[name]) for name in CHANNELS}
                derivatives=[]
                for index,name in enumerate(PARAMETERS+("b","coordinate")):
                    for channel in CHANNELS:
                        target=derivative_reference(
                            oracle_active,hp,hb,hc,semantic,index,channel)
                        derivatives.append(dict(variable=name,channel=channel,
                            **comparison(result["jacobian"][channel][index],target)))
                lp=legacy.Parameters(**asdict(p))
                old=(legacy.evaluate(b,coordinate,lp) if semantic=="physical"
                     else legacy.evaluate_ale(b,coordinate,lp))
                old_errors={name:comparison(old[name],reference[name]) for name in CHANNELS}
                rows.append(dict(kind="active",case_index=case_index,parameters=asdict(p),
                    boundary=b,semantic=semantic,fraction=fraction,input=coordinate,
                    values=values,derivatives=derivatives,legacy_values=old_errors))
        for semantic in ("remaining","elapsed"):
            for fraction in AGE_FRACTIONS:
                coordinate=fraction*p.d
                result=(evaluate_age(b,p,remaining_time=coordinate) if semantic=="remaining"
                        else evaluate_age(b,p,elapsed_age=coordinate))
                hc=mp.mpf(coordinate)
                reference=oracle_age(hp,hb,hc,semantic)
                values={name:comparison(result[name],reference[name]) for name in CHANNELS}
                derivatives=[]
                for index,name in enumerate(PARAMETERS+("b","coordinate")):
                    for channel in CHANNELS:
                        target=derivative_reference(oracle_age,hp,hb,hc,semantic,index,channel)
                        derivatives.append(dict(variable=name,channel=channel,
                            **comparison(result["jacobian"][channel][index],target)))
                rows.append(dict(kind="age",case_index=case_index,parameters=asdict(p),
                    boundary=b,semantic=semantic,fraction=fraction,input=coordinate,
                    values=values,derivatives=derivatives))
        compiled=compile_boundary(b,p)
        cost_reference=oracle_active(hp,hb,hp["a"],"physical")["K"]
        cost_gradients=[]
        for index,name in enumerate(PARAMETERS+("b",)):
            target=derivative_reference(oracle_active,hp,hb,hp["a"],"physical",index,"K")
            # K is independent of the queried y; its internal reset point is a.
            cost_gradients.append(dict(variable=name,
                **comparison(compiled["jacobian"]["K"][index],target)))
        cost_rows.append(dict(case_index=case_index,
                              value=comparison(compiled["K"],cost_reference),
                              derivatives=cost_gradients))
        # Release traces: fixed y=a must gain F_y(a) in the reset-a direction.
        active_reset=evaluate(b,p,physical_y=p.a)
        remaining_release=evaluate_age(b,p,remaining_time=0.)
        elapsed_release=evaluate_age(b,p,elapsed_age=p.d)
        lower=evaluate(b,p,physical_y=b)
        firing=evaluate_age(b,p,remaining_time=p.d)
        for channel in CHANNELS:
            release_rows.append(dict(case_index=case_index,channel=channel,check="release_value",
                **comparison(remaining_release[channel],mp.mpf(float(active_reset[channel])),True)))
            for index,name in enumerate(PARAMETERS+("b",)):
                target=float(active_reset["jacobian"][channel][index])
                if name=="a":
                    target+=float(active_reset["dinput"][channel])
                release_rows.append(dict(case_index=case_index,channel=channel,
                    check="remaining_release_"+name,
                    **comparison(remaining_release["jacobian"][channel][index],mp.mpf(target),True)))
                elapsed=float(elapsed_release["jacobian"][channel][index])
                if name=="d":
                    elapsed+=float(elapsed_release["dinput"][channel])
                release_rows.append(dict(case_index=case_index,channel=channel,
                    check="elapsed_moving_release_"+name,
                    **comparison(elapsed,mp.mpf(target),True)))
        firing_pairs=(
            ("U",float(firing["U"]-compiled["K"]),float(lower["U"])),
            ("C",float(firing["C"]),float(compiled["K"])),
            ("N",float(firing["N"]+1),float(lower["N"])),
        )
        for name,actual,target in firing_pairs:
            release_rows.append(dict(case_index=case_index,channel=name,check="paid_firing_jump",
                **comparison(actual,mp.mpf(target),True)))
        for fraction in ACTIVE_FRACTIONS:
            y=(1-fraction)*b+fraction*p.L
            physical=evaluate(b,p,physical_y=y)
            ale=evaluate(b,p,reference_x=fraction)
            for channel in CHANNELS:
                for name in PARAMETERS+("b","coordinate"):
                    if name=="coordinate":
                        target=(p.L-b)*float(physical["dinput"][channel])
                        actual=ale["dinput"][channel]
                    else:
                        index=(PARAMETERS+("b",)).index(name)
                        target=float(physical["jacobian"][channel][index])
                        if name=="L":
                            target+=fraction*float(physical["dinput"][channel])
                        if name=="b":
                            target+=(1-fraction)*float(physical["dinput"][channel])
                        actual=ale["jacobian"][channel][index]
                    chain_rows.append(dict(case_index=case_index,channel=channel,
                        fraction=fraction,variable=name,
                        **comparison(actual,mp.mpf(target),True)))
        # A wrong fixed-remaining-time derivative is not the elapsed-age d derivative.
        age=.3*p.d
        correct=evaluate_age(b,p,elapsed_age=age)
        wrong=evaluate_age(b,p,remaining_time=p.d-age)
        for channel in CHANNELS:
            truth=float(correct["parameter_gradient"][channel]["d"])
            omitted=float(wrong["parameter_gradient"][channel]["d"])
            negative_rows.append(dict(case_index=case_index,channel=channel,
                correct_elapsed_d=truth,omitted_d_to_remaining_path=omitted,
                absolute_difference=abs(truth-omitted)))
        # Full supplied-state tangent; no missing population tangent is fabricated.
        sites=np.array([.07,.24,.51,.76,.93])
        active_mass=np.array([.10,.13,.11,.09,.07])
        age_fraction=np.array([.1,.3,.6,.9])
        ages=age_fraction*p.d
        age_mass=np.array([.08,.09,.15,.18])
        dp=dict(D=.02*p.D,r=-.015*p.r,c=.01*p.c,L=.005*p.L,a=-.003*p.a,d=.04*p.d)
        db=.004
        dx=np.array([.001,-.002,.003,-.001,.002])
        du=np.array([.003,-.001,.002,-.002])*p.d
        dm=np.array([.01,-.02,.003,.004,.003])
        dn=np.array([.005,.01,-.007,-.008])
        for semantic in ("remaining","elapsed"):
            result=mass_readout_jvp(b,sites,active_mass,ages,age_mass,p,
                age_semantic=semantic,delta_parameters=dp,delta_boundary=db,
                delta_reference_x=dx,delta_active_masses=dm,
                delta_age_coordinates=du,delta_age_masses=dn,channels=CHANNELS)
            for channel_index,channel in enumerate(CHANNELS):
                def scalar(direction):
                    pp={name:hp[name]+direction*mp.mpf(dp[name]) for name in PARAMETERS}
                    bb=hb+direction*mp.mpf(db)
                    total=mp.mpf(0)
                    for x,m,vx,vm in zip(sites,active_mass,dx,dm):
                        xx=mp.mpf(float(x))+direction*mp.mpf(float(vx))
                        mm=mp.mpf(float(m))+direction*mp.mpf(float(vm))
                        total+=mm*oracle_active(pp,bb,xx,"ale")[channel]
                    for u,m,vu,vm in zip(ages,age_mass,du,dn):
                        uu=mp.mpf(float(u))+direction*mp.mpf(float(vu))
                        mm=mp.mpf(float(m))+direction*mp.mpf(float(vm))
                        total+=mm*oracle_age(pp,bb,uu,semantic)[channel]
                    return total
                target=mp.diff(scalar,mp.mpf(0))
                readout_rows.append(dict(case_index=case_index,channel=channel,
                    age_semantic=semantic,value=comparison(result["value"][channel_index],scalar(0)),
                    jvp=comparison(result["jvp"][channel_index],target,True)))
    value_checks=[item["error"] for row in rows for item in row["values"].values()]
    derivative_checks=[item["error"] for row in rows for item in row["derivatives"]]
    cost_checks=[row["value"]["error"] for row in cost_rows]
    cost_checks.extend(item["error"] for row in cost_rows for item in row["derivatives"])
    release_checks=[item["error"] for item in release_rows]
    chain_checks=[item["error"] for item in chain_rows]
    readout_checks=[item[key]["error"] for item in readout_rows for key in ("value","jvp")]
    all_checks=value_checks+derivative_checks+cost_checks+release_checks+chain_checks+readout_checks
    summary=dict(
        active_cases=sum(row["kind"]=="active" for row in rows),
        age_cases=sum(row["kind"]=="age" for row in rows),
        parameter_coordinate_channel_derivative_comparisons=len(derivative_checks),
        total_gated_comparisons=len(all_checks),passed_comparisons=sum(e["passed"] for e in all_checks),
        max_value_normalized_error=max(e["normalized"] for e in value_checks),
        max_derivative_normalized_error=max(e["normalized"] for e in derivative_checks),
        max_gated_value_relative_error=max(e["relative"] for e in value_checks if e["relative_gated"]),
        max_gated_derivative_relative_error=max(e["relative"] for e in derivative_checks if e["relative_gated"]),
        max_cost_normalized_error=max(e["normalized"] for e in cost_checks),
        max_release_normalized_error=max(e["normalized"] for e in release_checks),
        max_coordinate_chain_normalized_error=max(e["normalized"] for e in chain_checks),
        max_readout_jvp_normalized_error=max(item["jvp"]["error"]["normalized"] for item in readout_rows),
        negative_control_max_absolute_difference=max(item["absolute_difference"] for item in negative_rows),
        wall_seconds=time.monotonic()-began,
    )
    source_names=("REFLECTED_CHANNEL_PARAMETER_JVP_PROTOCOL.md",
                  "reflected_channel_parameter_jvp_theory.md",
                  "reflected_channel_parameter_jvp_v2.py",
                  "qualify_reflected_channel_parameter_jvp_v2.py",
                  "REFLECTED_CHANNEL_PARAMETER_JVP_V2_PROTOCOL.md")
    result=dict(
        model="zero-drift reflected-upper-wall matched-cost reset family",
        scope="six physical parameters plus b and physical/ALE/age coordinate; readout only",
        summary=summary,rows=rows,cost_rows=cost_rows,release_rows=release_rows,
        coordinate_chain_rows=chain_rows,readout_rows=readout_rows,
        negative_control_rows=negative_rows,
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in source_names},
        historical_source_path=str(original_path.relative_to(ROOT)),
        historical_source_sha256=hashlib.sha256(original_path.read_bytes()).hexdigest(),
        environment=dict(python=sys.version,platform=platform.platform(),numpy=np.__version__,mpmath=mp.__version__),
        oracle="80-digit original hyperbolic equations and mpmath.diff; exact binary64 inputs",
        frozen_v1_result_sha256=hashlib.sha256(prior_path.read_bytes()).hexdigest(),
        frozen_v1_source_sha256=prior["source_sha256"],
        original_roster_and_gates_unchanged=True,
        passed=all(e["passed"] for e in all_checks)
               and summary["negative_control_max_absolute_difference"]>1e-6,
    )
    with output.open("x") as handle:
        json.dump(result,handle,indent=2,allow_nan=False,default=json_default)
        handle.write("\n")
    print(json.dumps(dict(summary=summary,passed=result["passed"]),indent=2))
    return 0 if result["passed"] else 2


if __name__=="__main__":
    raise SystemExit(run())
