"""Frozen mathematical qualification for the stationary endogenous reset operator."""
import argparse
import hashlib
import json
import math
import platform
import time
from pathlib import Path
import numpy as np
import scipy
from scipy.integrate import quad
from scipy.optimize import brentq
import stationary_reset_qvi as operator

def identity(path):
    data=path.read_bytes()
    return {"name":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}

def save_json(path,value):
    with path.open("x",encoding="utf-8") as out:
        json.dump(value,out,ensure_ascii=False,indent=2,allow_nan=False)
        out.write("\n")

def save_npz(path,values):
    with path.open("xb") as out:
        np.savez_compressed(out,**values)

def numeric_state(q):
    return {name:value for name,value in q.items() if name!="parameters"}

def output_vector(q,x,events):
    o=operator.evaluate(x,q)
    f=operator.first_passage(events,q)
    value=np.concatenate(([q["boundary"],q["lambda"],q["y"]],
       o["surplus"],o["smooth_risk"],o["value"],
       f["discounted_first_event"],f["discounted_count"]))
    jacobian=np.vstack((q["boundary_jacobian"],q["lambda_jacobian"],q["y_jacobian"],
       o["surplus_parameter_jacobian"],o["risk_parameter_jacobian"],
       o["value_parameter_jacobian"],f["first_event_parameter_jacobian"],
       f["count_parameter_jacobian"]))
    return value,jacobian

def qualify(spec,protocol,folder):
    started=time.perf_counter()
    folder.mkdir()
    parameters={name:spec[name] for name in operator.PARAMETERS}
    base=operator.boundary(parameters)
    checks=[]
    def check(name,passed,**details):
        checks.append({"check":name,"passed":bool(passed),**details})
    margins=np.asarray(protocol["qvi_margins"])
    states=base["boundary"]+margins
    smooth=operator.evaluate(states,base)
    diag=operator.diagnostics(states,base)
    save_npz(folder/"base.npz",{
        "parameters":np.asarray([parameters[n] for n in operator.PARAMETERS]),
        **{"boundary_"+n:v for n,v in numeric_state(base).items()},
        **{"output_"+n:v for n,v in smooth.items()},
        **{"diagnostic_"+n:v for n,v in diag.items()}})
    independent_y,root_info=brentq(
       lambda y:y+base["q"]*math.exp(-y)-base["chi"],0.,base["chi"],
       xtol=2e-14,rtol=1e-14,full_output=True)
    root_error=abs(independent_y-base["y"])
    root_limit=protocol["root_absolute_tolerance"]*(1+abs(independent_y))
    check("principal_branch_matches_bracketed_root",root_info.converged and root_error<=root_limit,
          error=root_error,limit=root_limit,iterations=int(root_info.iterations))
    check("dimensionless_boundary_equation",abs(base["root_residual"])<=protocol["algebra_absolute_tolerance"],
          residual=base["root_residual"])
    check("value_matching",abs(diag["value_matching_residual"])<=protocol["qvi_absolute_tolerance"],
          residual=diag["value_matching_residual"])
    qvi_error=float(np.max(abs(diag["qvi_residual"])))
    check("qvi_active_and_action_regions",qvi_error<=protocol["qvi_absolute_tolerance"],
          maximum_absolute_residual=qvi_error)
    check("strict_reset_gap",base["reset_gap"]>0,reset_gap=base["reset_gap"])
    check("derived_action_generator_is_negative",diag["action_generator_limit"]<0,
          action_generator_limit=diag["action_generator_limit"])

    # Independent state finite differences use only returned values.
    xs=base["boundary"]+np.asarray(protocol["ode_state_margins"])
    h=protocol["ode_state_step"]
    vm=operator.evaluate(xs-h,base)["value"]
    v=operator.evaluate(xs,base)["value"]
    vp=operator.evaluate(xs+h,base)["value"]
    first=(vp-vm)/(2*h)
    second=(vp-2*v+vm)/(h*h)
    ode=(parameters["drift"]*first+.5*parameters["diffusion"]**2*second
         -parameters["discount"]*v+parameters["reward_slope"]*(xs-parameters["reward_center"]))
    save_npz(folder/"independent_ode.npz",
       {"state":xs,"value_minus":vm,"value":v,"value_plus":vp,
        "state_step":np.asarray(h),"first_difference":first,
        "second_difference":second,"ode_residual":ode})
    check("independent_value_ode",np.max(abs(ode))<=protocol["ode_absolute_tolerance"],
          maximum_absolute_residual=float(np.max(abs(ode))))

    # The positive-part readouts are C1. Their near-boundary errors have analytic bounds.
    eps=np.asarray(protocol["c1_probes"])
    near=operator.evaluate(base["boundary"]+eps,base)
    left=operator.evaluate(base["boundary"]-eps,base)
    at=operator.evaluate([base["boundary"]],base)
    a,rho,lam=parameters["reward_slope"],parameters["discount"],base["lambda"]
    bounds={"surplus":a*lam*eps**2/(2*rho),
            "risk_deficit":lam*lam*eps**2/2,
            "surplus_state_derivative":a*lam*eps/rho,
            "risk_state_derivative":lam*lam*eps}
    rounding=protocol["c1_roundoff_absolute_allowance"]
    c1_pass=(np.all(near["surplus"]>=-rounding)
        and np.all(near["surplus"]<=bounds["surplus"]+rounding)
        and np.all(1-near["smooth_risk"]>=-rounding)
        and np.all(1-near["smooth_risk"]<=bounds["risk_deficit"]+rounding)
        and np.all(abs(near["surplus_state_derivative"])<=bounds["surplus_state_derivative"]+rounding)
        and np.all(abs(near["risk_state_derivative"])<=bounds["risk_state_derivative"]+rounding)
        and np.array_equal(left["surplus"],np.zeros_like(eps))
        and np.array_equal(left["smooth_risk"],np.ones_like(eps))
        and at["surplus"][0]==0 and at["smooth_risk"][0]==1
        and np.max(abs(at["surplus_parameter_jacobian"]))==0
        and np.max(abs(at["risk_parameter_jacobian"]))==0)
    save_npz(folder/"c1_readouts.npz",{"eps":eps,
       **{"right_"+n:v for n,v in near.items()},
       **{"left_"+n:v for n,v in left.items()},
       **{"at_"+n:v for n,v in at.items()},
       **{"bound_"+n:v for n,v in bounds.items()}})
    check("c1_value_and_smooth_risk_bounds",c1_pass,
          roundoff_allowance=rounding)

    x=base["boundary"]+np.asarray(protocol["gradient_margins"])
    event_x=base["boundary"]+np.asarray(protocol["event_margins"])
    values,jacobian=output_vector(base,x,event_x)
    save_npz(folder/"analytic_derivatives.npz",
       {"fixed_state":x,"fixed_event_state":event_x,"value_vector":values,
        "parameter_jacobian":jacobian})
    for column,name in enumerate(operator.PARAMETERS):
        for index,relative in enumerate(protocol["fd_relative_steps"]):
            step=relative*max(1.,abs(parameters[name]))
            pp,pm=dict(parameters),dict(parameters)
            pp[name]+=step
            pm[name]-=step
            bp,bm=operator.boundary(pp),operator.boundary(pm)
            vp,_=output_vector(bp,x,event_x)
            vm,_=output_vector(bm,x,event_x)
            finite=(vp-vm)/(2*step)
            analytic=jacobian[:,column]
            error=abs(finite-analytic)
            allowed=(protocol["fd_absolute_tolerance"]
                     +protocol["fd_relative_tolerance"]*abs(analytic))
            tag=name+"_step_"+str(index)
            save_npz(folder/("fd_"+tag+".npz"),
               {"parameter_index":np.asarray(column),"step":np.asarray(step),
                "value_plus":vp,"value_minus":vm,"finite_difference":finite,
                "analytic_derivative":analytic,"absolute_error":error,
                "allowed_error":allowed,
                **{"plus_boundary_"+n:v for n,v in numeric_state(bp).items()},
                **{"minus_boundary_"+n:v for n,v in numeric_state(bm).items()}})
            check("parameter_derivative_"+tag,np.all(error<=allowed),
                  maximum_absolute_error=float(np.max(error)),
                  maximum_error_fraction=float(np.max(error/allowed)),step=step)

    exact=operator.first_passage(event_x,base)
    event_values=operator.evaluate(event_x,base)
    cost_column=operator.PARAMETERS.index("event_cost")
    value_cost=event_values["value_parameter_jacobian"][:,cost_column]
    surplus_cost=event_values["surplus_parameter_jacobian"][:,cost_column]
    count=exact["discounted_count"]
    surplus_expected=(1-exact["discounted_first_event"])/base["renewal_denominator"]
    boundary_cost_expected=-parameters["discount"]/(parameters["reward_slope"]*base["renewal_denominator"])
    envelope_error=max(float(np.max(abs(value_cost+count))),
        float(np.max(abs(surplus_cost-surplus_expected))),
        abs(base["boundary_jacobian"][cost_column]-boundary_cost_expected))
    save_npz(folder/"reset_cost_envelope.npz",
       {"state":event_x,"value_cost_derivative":value_cost,"discounted_event_count":count,
        "surplus_cost_derivative":surplus_cost,"surplus_cost_expected":surplus_expected,
        "boundary_cost_derivative":np.asarray(base["boundary_jacobian"][cost_column]),
        "boundary_cost_expected":np.asarray(boundary_cost_expected)})
    check("reset_cost_envelope_identities",
          envelope_error<=protocol["envelope_absolute_tolerance"],
          maximum_absolute_error=envelope_error)
    for index,distance in enumerate(protocol["event_margins"]):
        mu,sigma,rho=parameters["drift"],parameters["diffusion"],parameters["discount"]
        def density_discounted(t):
            if t<=0: return 0.
            exponent=(math.log(distance)-math.log(sigma)-.5*math.log(2*math.pi)
              -1.5*math.log(t)-(distance+mu*t)**2/(2*sigma*sigma*t)-rho*t)
            return math.exp(exponent)
        result=quad(density_discounted,0.,np.inf,
                    epsabs=protocol["quadrature_absolute_tolerance"],
                    epsrel=protocol["quadrature_absolute_tolerance"],
                    limit=protocol["quadrature_limit"],full_output=1)
        integral,error,info=result[:3]
        length=int(info["last"])
        work={key:np.asarray(info[key])[:length]
              for key in ("alist","blist","rlist","elist","iord") if key in info}
        save_npz(folder/("first_passage_integral_"+str(index)+".npz"),
          {"distance":np.asarray(distance),"integral":np.asarray(integral),
           "reported_error":np.asarray(error),"analytic":np.asarray(exact["discounted_first_event"][index]),
           "last":np.asarray(length),"neval":np.asarray(info["neval"]),**work})
        mismatch=abs(integral-exact["discounted_first_event"][index])
        check("independent_first_passage_integral_"+str(index),
              len(result)==3 and mismatch<=protocol["quadrature_comparison_tolerance"],
              difference=float(mismatch),reported_error=float(error),
              evaluations=int(info["neval"]),message=result[3] if len(result)>3 else None)
    summary={"case":spec["id"],"parameters":parameters,"boundary":base["boundary"],
             "reset_gap":base["reset_gap"],"lambda":base["lambda"],"q":base["q"],
             "regime_margin":base["regime_margin"],
             "renewal_denominator":base["renewal_denominator"],
             "checks":checks,"passed":bool(all(row["passed"] for row in checks)),
             "elapsed_before_summary_seconds":time.perf_counter()-started}
    save_json(folder/"summary.json",summary)
    return summary

def verify_sources(directory,expected_manifest):
    manifest_path=directory/"SOURCE_FREEZE.json"
    data=manifest_path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected_manifest:
        raise ValueError("Published source manifest SHA256 differs")
    manifest=json.loads(data)
    identities=[]
    for item in manifest["files"]:
        actual=identity(directory/item["name"])
        if actual!=item:
            raise ValueError("Frozen source differs: "+item["name"])
        identities.append(actual)
    return identities

def run(output,manifest_sha256):
    source=Path(__file__).resolve().parent
    before=verify_sources(source,manifest_sha256)
    protocol=json.loads((source/"protocol.json").read_text())
    if tuple(protocol["parameters"])!=operator.PARAMETERS:
        raise ValueError("Parameter order differs from protocol")
    if (protocol["source_minimum_denominator"]!=operator.MINIMUM_RENEWAL_DENOMINATOR or
        protocol["source_minimum_dimensionless_gap"]!=operator.MINIMUM_DIMENSIONLESS_GAP):
        raise ValueError("Numerical domain differs from protocol")
    output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    save_json(output/"started.json",
      {"schema":"hcsn.stationary-reset-qvi.execution.v1","sources":before,
       "source_manifest_sha256":manifest_sha256,"python":platform.python_version(),
       "numpy":np.__version__,"scipy":scipy.__version__,"training":False,
       "scope":protocol["scope"]})
    save_json(output/"protocol.json",protocol)
    results,failures=[],[]
    for spec in protocol["positive_cases"]:
        try:
            results.append(qualify(spec,protocol,output/spec["id"]))
        except Exception as exc:
            record={"case":spec["id"],"type":type(exc).__name__,"message":str(exc)}
            failures.append(record)
            save_json(output/(spec["id"]+"_failure.json"),record)
    controls=[]
    specifications={row["id"]:row for row in protocol["positive_cases"]}
    for spec in protocol["domain_controls"]:
        varied=dict(specifications[spec["base"]]);varied.update(spec["changes"])
        try:
            operator.boundary(varied)
            record={"case":spec["id"],"passed":False,"reason":"Unexpected accepted domain"}
        except operator.DomainError as exc:
            record={"case":spec["id"],"passed":spec["expected_reason"] in str(exc),
                    "reason":str(exc)}
        controls.append(record)
    anchor=operator.boundary(specifications["positive_drift"])
    try:
        operator.first_passage([anchor["boundary"]],anchor)
        api={"case":"exact_event_api_at_boundary","passed":False,"reason":"Unexpected acceptance"}
    except operator.DomainError as exc:
        api={"case":"exact_event_api_at_boundary","passed":True,"reason":str(exc)}
    save_json(output/"domain_controls.json",{"controls":controls,"exact_api":api})
    after=verify_sources(source,manifest_sha256)
    counts=(len(results)==protocol["expected_positive_cases"]
            and len(controls)==protocol["expected_domain_rejections"]
            and protocol["expected_exact_api_rejections"]==1)
    passed=bool(not failures and counts and all(r["passed"] for r in results)
                and all(r["passed"] for r in controls) and api["passed"] and before==after)
    files=[{**identity(path),"path":str(path.relative_to(output))}
           for path in sorted(output.rglob("*")) if path.is_file()]
    summary={"schema":"hcsn.stationary-reset-qvi.results.v1","passed":passed,
             "positive_cases":results,"domain_controls":controls,"exact_api":api,
             "failures":failures,"sources_unchanged":before==after,
             "source_manifest_sha256":manifest_sha256,
             "files_before_summary":files,
             "elapsed_before_summary_seconds":time.perf_counter()-started,
             "training":False,"scope":protocol["scope"]}
    save_json(output/"summary.json",summary)
    print(json.dumps({"passed":passed,"positive_cases":[{"case":v["case"],"passed":v["passed"],
      "boundary":v["boundary"],"reset_gap":v["reset_gap"]} for v in results],
      "controls":controls,"exact_api":api,"failures":failures,
      "elapsed_after_summary_seconds":time.perf_counter()-started},allow_nan=False))
    return 0 if passed else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--manifest-sha256",required=True)
    args=parser.parse_args()
    raise SystemExit(run(args.output,args.manifest_sha256))
