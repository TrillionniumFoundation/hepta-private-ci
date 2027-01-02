"""One bounded v2 qualification; reuse sealed references, never run their solvers."""
import argparse
from dataclasses import asdict
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import platform
import time


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def exact_read(path,pin):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular pinned file required: "+path.name)
    raw=path.read_bytes()
    if identity(raw)!={k:pin[k] for k in ("bytes","sha256")}:
        raise ValueError("pinned identity mismatch: "+path.name)
    return raw


def rational(value):
    return F(int(value["numerator"]),int(value["denominator"]))


def display(value):
    with localcontext() as context:
        context.prec=80
        return str(Decimal(value.numerator)/Decimal(value.denominator))


def interval(row):
    return F(row["lower"]),F(row["upper"])


def certificate_checks(row):
    """Read back reported endpoint/error relations with exact rational arithmetic."""
    c=row["certificate"]
    assert row["interval_certified"] is True and c["accepted"] is True
    assert row["formal_direction_feasibility_not_certified"] is True
    for output,box,error,tol,factor in (
        ("value","root_interval","value_error_upper","value_tolerance_lower",F(1,2**45)),
        ("jvp","jvp_interval","jvp_error_upper","jvp_tolerance_lower",F(1,2**42))):
        x=F.from_float(row[output]);lo,hi=interval(c[box])
        assert lo<=hi
        measured=max(abs(x-lo),abs(x-hi))
        assert measured<=F(c[error])<=F(c[tol])<=factor*(1+abs(x))
    assert F(c["root_interval"]["upper"])<=0
    assert F(c["denominator_interval"]["lower"])>0


def point_euler(api,p,d,values,dvalues,tr,work):
    return api.euler_mark_jvp(p,d,values,dvalues,tr["source"],tr["destinations"],
        tr["rates"],tr["rate_direction"],tr["fees"],tr["fee_direction"],work=work)


def evaluate_case(api,case,work):
    p,d=api.Profile(**case["profile"]),api.Direction(**case["direction"])
    if case["kind"]=="finite":
        result=api.finite_law_jvp(p,d,case["atoms"],case["atom_direction"],
            case["weights"],case["weight_direction"],work=work)
    elif case["kind"]=="euler":
        result=point_euler(api,p,d,case["values"],case["value_direction"],case,work)
    else:
        assert case["kind"]=="recursive"
        values,dvalues=case["terminal"],case["terminal_direction"]
        path=[]
        for stage in reversed(range(len(case["steps"]))):
            p=api.Profile(**dict(case["profile"],h=case["steps"][stage]))
            d=api.Direction(**dict(case["direction"],h=case["step_direction"][stage]))
            nodes=[point_euler(api,p,d,values,dvalues,tr,work) for tr in case["transitions"]]
            for node in nodes:
                certificate_checks(node)
            path.append({"stage":stage,"h":p.h,"dh":d.h,"nodes":nodes})
            values,dvalues=[r["value"] for r in nodes],[r["jvp"] for r in nodes]
        result=dict(path[-1]["nodes"][0],backward_path=path,
            physical_total_horizon=sum(case["steps"]),horizon_jvp=sum(case["step_direction"]),
            certificate_scope="each_node_for_its_given_F64_inputs_only",
            upstream_rounding_error_propagation_certified=False,
            whole_chain_reference_is_finite_diagnostic_only=True)
    certificate_checks(result)
    return result


class QualificationDeadline(BaseException):
    pass


def main():
    import signal
    parser=argparse.ArgumentParser()
    for key in ("freeze-sha256","historical-reference","rigorous-reference","output"):
        parser.add_argument("--"+key,required=True)
    args=parser.parse_args();here=Path(__file__).resolve().parent
    if not __debug__:
        raise ValueError("qualification assertions must be enabled")
    freeze_raw=(here/"SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(freeze_raw).hexdigest()!=args.freeze_sha256:
        raise ValueError("explicit v2 source freeze")
    freeze=json.loads(freeze_raw)
    expected={"directed_decimal.py","exact_law.py","unscaled_jvp_v2.py","qualify_v2.py",
        "BASIS_PINS.json","V2_PROTOCOL_ZH.md"}
    if (freeze["schema"]!="hepta.unscaled-exact-law-guarded-jvp.source.v2"
            or set(freeze["files"])!=expected):
        raise ValueError("closed v2 source member set")
    before={name:identity(exact_read(here/name,pin)) for name,pin in freeze["files"].items()}
    pins=json.loads((here/"BASIS_PINS.json").read_bytes())
    reference_paths={"historical_reference":Path(args.historical_reference),
                     "rigorous_reference":Path(args.rigorous_reference)}
    old_raw=exact_read(reference_paths["historical_reference"],pins["historical_qualification"])
    strict_raw=exact_read(reference_paths["rigorous_reference"],pins["rigorous_bounds"])
    old,strict=json.loads(old_raw),json.loads(strict_raw)
    if old["schema"]!="hepta.unscaled-finite-law-full-jvp.qualification.v1" or len(old["scalar_cases"])!=5:
        raise ValueError("sealed original five-case reference")
    reference_before={"historical_reference":identity(old_raw),"rigorous_reference":identity(strict_raw)}
    output=Path(args.output)
    descriptor=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    started=time.perf_counter();rows=[];all_work=[];interface=[];fatal=None;api=None

    def deadline(signum,frame):
        raise QualificationDeadline("60-second qualification deadline; no retry")

    signal.signal(signal.SIGALRM,deadline)
    signal.alarm(60)
    try:
        import unscaled_jvp_v2 as api
        jobs=[(r["fixture"],"historical",r) for r in old["scalar_cases"]]
        jobs += [(case,"rigorous",strict["large_profile"][i] if i<2 else strict["underflow"])
                 for i,case in enumerate(numerical_cases())]
        jobs += [(case,"expected_numerical_decline",None) for case in decline_cases()]
        for case,kind,reference in jobs:
            work=api.Work()
            row={"name":case["name"],"kind":kind,"fixture":case,"passed":False}
            rows.append(row);all_work.append(work)
            try:
                actual=evaluate_case(api,case,work)
                row["actual"]=actual
                if kind=="historical":
                    row["comparison"]=compare_historical(actual,reference)
                elif kind=="rigorous":
                    row["comparison"]=compare_rigorous(actual,reference,
                        "beta_jvp_enclosure" if case["name"]=="v1_probability_underflow" else "rho_jvp_enclosure")
                    if case["name"]=="v1_probability_underflow":
                        assert rational(actual["exact_moments"]["variance"])==rational(strict["underflow"]["exact_variance"])
                        assert actual["diagnostic_probability_underflow_indices"]==[1]
                row["passed"]=kind!="expected_numerical_decline" and row["comparison"]["passed"]
            except api.NumericalBound as error:
                row.update(numerically_declined=True,error_type=type(error).__name__,reason=error.reason,
                    guard_decisions=error.last_guard,work_at_error=error.work_after,
                    passed=kind=="expected_numerical_decline" and work.root_attempts==1
                           and work.rejected_roots==1 and work.accepted_roots==0)
            except Exception as error:
                row.update(passed=False,error_type=type(error).__name__,error=str(error))
            finally:
                row["work"]=asdict(work)
        interface=interface_cases(api)
    except BaseException as error:
        fatal={"type":type(error).__name__,"error":str(error)}
    finally:
        signal.alarm(0)
        source_recheck_error=None;after={};reference_after={}
        try:
            after={name:identity((here/name).read_bytes()) for name in freeze["files"]}
            reference_after={name:identity(path.read_bytes()) for name,path in reference_paths.items()}
        except Exception as error:
            source_recheck_error={"type":type(error).__name__,"error":str(error)}
        work_rows=[asdict(work) for work in all_work]+[row["work"] for row in interface]
        totals={} if api is None else {k:sum(row[k] for row in work_rows) for k in asdict(api.Work())}
        passed=(fatal is None and source_recheck_error is None and len(rows)==10 and len(interface)==9
            and all(r["passed"] for r in rows+interface)
            and totals["root_attempts"]==15 and totals["accepted_roots"]==13 and totals["rejected_roots"]==2
            and before==after and reference_before==reference_after)
        report=dict(schema="hepta.unscaled-exact-law-guarded-jvp.qualification.v2",passed=passed,
            source_freeze_sha256=args.freeze_sha256,source_before=before,source_after=after,
            reference_before=reference_before,reference_after=reference_after,source_recheck_error=source_recheck_error,
            historical_180_roots_not_rerun=True,new_reference_inverse_solves=0,
            environment=dict(python=platform.python_version(),platform=platform.platform()),
            scalar_cases=rows,interface_rejections=interface,work=totals,fatal=fatal,
            unfinished_root_attempts=(None if api is None else totals["root_attempts"]
                -totals["accepted_roots"]-totals["rejected_roots"]),
            model_calls=0,native_calls=0,torch_calls=0,owner_calls=0,hia_calls=0,
            conditional_law_calibration_claimed=False,global_optimality_claimed=False,
            whole_recursive_chain_certificate_claimed=False,
            deadline_seconds=60,elapsed_seconds=time.perf_counter()-started,automatic_retry=False)
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with os.fdopen(descriptor,"wb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
    print(json.dumps(dict(passed=passed,work=totals,elapsed_seconds=report["elapsed_seconds"],
        result_identity=identity(raw),cases=[dict(name=r["name"],passed=r["passed"],
        numerically_declined=r.get("numerically_declined",False)) for r in rows]),sort_keys=True))
    if not passed:
        raise SystemExit(1)


def compare_historical(actual,old):
    value_error=abs(F.from_float(actual["value"])-F(old["reference_value"]))
    errors=[];rows=[]
    for item in old["central_differences"]:
        error=abs(F(item["central_jvp"])-F.from_float(actual["jvp"]))
        errors.append(error)
        rows.append({"step_power":item["step_power"],"absolute_error":display(error),
            "sealed_central_jvp":item["central_jvp"]})
    assert len(errors)==8
    ratios=[None if errors[i+1]==0 else errors[i]/errors[i+1] for i in range(4)]
    checks={"same_original_forward_tolerance":value_error<F("2e-14"),
        "same_original_last_three_jvp_tolerance":min(errors[-3:])<F("2e-11")*(1+abs(F.from_float(actual["jvp"]))),
        "same_original_error_reduction":min(errors[-3:])<errors[0]/500,
        "same_original_first_four_ratios":all((errors[i]>0 if r is None else r>10) for i,r in enumerate(ratios))}
    return {"reference_value":old["reference_value"],"base_absolute_error":display(value_error),
        "central_differences":rows,"first_four_error_reduction_factors":[None if r is None else display(r) for r in ratios],
        "checks":checks,"passed":all(checks.values())}


def compare_rigorous(actual,reference,jvp_key):
    checks={};rows={}
    for output,key,certificate_key,factor in (
        ("value","value_enclosure","root_interval",F(1,2**45)),
        ("jvp",jvp_key,"jvp_interval",F(1,2**42))):
        box=reference[key];lo,hi=rational(box["lower"]),rational(box["upper"])
        x=F.from_float(actual[output]);distance=max(abs(x-lo),abs(x-hi))
        c_lo,c_hi=interval(actual["certificate"][certificate_key])
        checks[output+"_strict_reference_tolerance"]=distance<=factor*(1+abs(x))
        checks[output+"_independent_intervals_intersect"]=max(lo,c_lo)<=min(hi,c_hi)
        rows[output]={"reference_decimal_lower":box["decimal_lower"],"reference_decimal_upper":box["decimal_upper"],
            "reference_distance_upper":display(distance),"comparison_uses_exact_rational_endpoints":True}
    return {"comparisons":rows,"checks":checks,"passed":all(checks.values())}


def numerical_cases():
    base={"kind":"finite","atom_direction":[0.0],"weights":[1.0],"weight_direction":[0.0]}
    rows=[]
    for power,atom in ((50,-780414347069245.9),(53,-6243315841907183.0)):
        rows.append(dict(base,name="v1_profile_cancellation_2power"+str(power),
            profile=dict(h=1.,rho=2.**power,lam=2.**power,beta=0.,c=0.),
            direction=dict(h=0.,rho=1.,lam=0.,beta=0.,c=0.),atoms=[atom]))
    rows.append(dict(name="v1_probability_underflow",kind="finite",
        profile=dict(h=1.,rho=1.,lam=0.,beta=1.,c=0.),
        direction=dict(h=0.,rho=0.,lam=0.,beta=1.,c=0.),
        atoms=[0.,-2.**1000],atom_direction=[0.,0.],
        weights=[2.**1000,2.**-1000],weight_direction=[0.,0.]))
    return rows


def decline_cases():
    return [dict(name="unrepresentable_exact_root",kind="finite",
        profile=dict(h=2.**1023,rho=0.,lam=0.,beta=0.,c=2.**1023),
        direction=dict(h=0.,rho=0.,lam=0.,beta=0.,c=0.),atoms=[0.],
        atom_direction=[0.],weights=[1.],weight_direction=[0.]),
        dict(name="fixed_precision_cancellation_unresolved",kind="finite",
        profile=dict(h=1.,rho=0.,lam=0.,beta=0.,c=0.),
        direction=dict(h=0.,rho=2.**1000,lam=0.,beta=0.,c=0.),
        atoms=[0.,-2.**1000],atom_direction=[0.,0.],
        weights=[2.**-1000,2.**-1000],weight_direction=[-1.,1.])]


def interface_cases(api):
    p,d=api.Profile(.4,.7,.25,.35,.04),api.Direction()
    common=dict(profile=p,direction=d,atoms=[-.5],atom_direction=[0.],weights=[1.],weight_direction=[0.])
    rows=[]
    specs=[("zero_mass",dict(weights=[0.])),("negative_weight",dict(weights=[-1.])),
        ("wrong_tangent_shape",dict(atom_direction=[0.,0.])),
        ("boolean_profile",dict(profile=api.Profile(True,.7,.25,.35,.04))),
        ("nonfinite_tangent",dict(direction=api.Direction(h=float("nan"))))]
    for name,change in specs:
        rows.append((name,api.finite_law_jvp,dict(common,**change)))
    euler=dict(profile=p,direction=d,values=[-.5],value_direction=[0.],source=0,
        destinations=[0],rates=[.1],rate_direction=[0.],fees=[.1],fee_direction=[0.])
    for name,change in (("boolean_source",dict(source=False)),("float_source",dict(source=0.)),
        ("boolean_destination",dict(destinations=[False])),("out_of_range_destination",dict(destinations=[1]))):
        rows.append((name,api.euler_mark_jvp,dict(euler,**change)))
    result=[]
    for name,function,args in rows:
        work=api.Work()
        try:
            output=function(**args,work=work)
        except ValueError as error:
            row={"name":name,"rejected":True,"error_type":type(error).__name__,"error":str(error)}
        except Exception as error:
            row={"name":name,"rejected":False,"error_type":type(error).__name__,"error":str(error)}
        else:
            row={"name":name,"rejected":False,"unexpected_output":output}
        row.update(work=asdict(work),passed=row["rejected"] and work.root_attempts==0)
        result.append(row)
    return result


if __name__=="__main__":
    main()

