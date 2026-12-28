"""Frozen log-coordinate qualification; run only after publication/authorization."""
import argparse
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import platform
import re
import time
import traceback

import mpmath
from mpmath import mp
import numpy as np

ROOT=Path(__file__).resolve().parent

def identity(path):
    data=path.read_bytes()
    return {"file":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

class Records:
    def __init__(self,directory):
        self.directory=directory
        self.checks=[]
        self.files=[]
        self.seconds={"artifact_io":0.,"mp_reference_compute_and_format":0.,
                      "library_forward":0.,"library_inverse":0.}
        self.counts={"forward_calls":0,"inverse_calls":0,"mp_lambert_calls":0,
                     "mp_direct_forward_references":0,"forward_fd_comparisons":0,
                     "inverse_fd_comparisons":0,"pairs":0,"switch_points":0,
                     "saved_successful_inverse_point_iterations":0}
        self.chart=None

    def check(self,name,passed,**details):
        self.checks.append({"check":name,"passed":bool(passed),**details})

    def close(self,name,actual,expected,atol,rtol=0.):
        actual,expected=np.asarray(actual),np.asarray(expected)
        valid=actual.shape==expected.shape and np.isfinite(actual).all() and np.isfinite(expected).all()
        error=np.abs(actual-expected) if valid else None
        bound=atol+rtol*np.abs(expected)
        self.check(name,valid and np.all(error<=bound),
            maximum_absolute_error=float(np.max(error)) if valid and error.size else None,
            maximum_error_fraction=float(np.max(error/bound)) if valid and error.size else None)

    def json(self,name,value):
        started=time.perf_counter();path=self.directory/(name+".json")
        with path.open("x",encoding="utf-8") as handle:
            json.dump(value,handle,indent=2,ensure_ascii=False,allow_nan=False);handle.write("\n")
        self.files.append(identity(path))
        self.seconds["artifact_io"]+=time.perf_counter()-started

    def npz(self,name,**values):
        started=time.perf_counter();path=self.directory/(name+".npz")
        arrays={key:np.asarray(value) for key,value in values.items()}
        if any(value.dtype.kind=="O" for value in arrays.values()):
            raise ValueError("Object arrays are forbidden")
        with path.open("xb") as handle: np.savez_compressed(handle,**arrays)
        self.files.append({**identity(path),"array_keys":sorted(arrays)})
        self.seconds["artifact_io"]+=time.perf_counter()-started

    def call(self,name,kind,value,expect_rejection=False):
        self.npz(name+"_input",value=value)
        self.counts[kind+"_calls"]+=1
        started=time.perf_counter();result=None;error=None
        try:
            result=getattr(self.chart,kind)(value)
        except Exception as caught:
            error=caught
            failure={"exception_type":type(caught).__name__,"reason":str(caught),
                     "traceback":traceback.format_exc(),"expected_domain_rejection":expect_rejection}
        self.seconds["library_"+kind]+=time.perf_counter()-started
        if error is not None:
            self.json(name+"_failure",failure)
            self.check(name+"_call",expect_rejection and isinstance(error,self.chart.DomainError),
                       exception_type=type(error).__name__,reason=str(error))
            return None
        self.npz(name+"_output",**result)
        self.check(name+"_call",not expect_rejection,
                   reason="Unexpected acceptance" if expect_rejection else "Completed")
        if kind=="inverse":
            self.counts["saved_successful_inverse_point_iterations"]+=int(np.sum(result["bisection_iterations"]))
        return result

def mp_strings(value,digits):
    if isinstance(value,(tuple,list)):
        return [mp_strings(item,digits) for item in value]
    return mp.nstr(value,digits,min_fixed=0,max_fixed=0,strip_zeros=False)

def mp_primitive(z):
    e=mp.exp(-z);f=z+mp.expm1(-z)
    tail=-mp.expm1(-z)-z*e
    alpha=z*(-mp.expm1(-z))/f;beta=tail/f
    omega=(1+z)*tail/(z*z)
    return {"log_f":mp.log(f),"log_z":mp.log(z),"probability":(1+z)*e,
            "log_g":mp.log(z-mp.log1p(z)),
            "logit":mp.log1p(z)-z-mp.log(tail),
            "alpha":alpha,"beta":beta,"omega":omega,
            "forward_jacobian":[[alpha,beta],[-1/omega,-1/omega]],
            "inverse_jacobian":[[mp.mpf(1),beta*omega],[-mp.mpf(1),-alpha*omega]]}

def mp_forward(coordinates):
    u,v=(mp.mpf(float(value)) for value in coordinates)
    p=mp_primitive(mp.exp(u+v))
    return {"log_channels":[p["log_f"]-v,p["logit"]],
            "jacobian":p["forward_jacobian"],"inverse_jacobian":p["inverse_jacobian"],
            "log_z":u+v}


def build_references(rec,cfg):
    grid=np.asarray([[xi,eta] for xi in cfg["grid"]["xi"] for eta in cfg["grid"]["eta"]],dtype=float)
    rec.npz("declared_grid",targets=grid)
    digits=cfg["reference"]["serialized_significant_digits"]
    roots={};rows=[]
    with mp.workdps(cfg["reference"]["decimal_precision"]):
        for index,eta_value in enumerate(cfg["grid"]["eta"]):
            rec.json(f"oracle_eta_{index:02d}_input",{"eta":eta_value,"decimal_precision":mp.dps,
                     "lambert_branch":cfg["reference"]["lambert_branch"]})
            started=time.perf_counter()
            eta=mp.mpf(eta_value);probability=1/(1+mp.exp(-eta))
            rec.counts["mp_lambert_calls"]+=1
            w=mp.lambertw(-probability/mp.e,cfg["reference"]["lambert_branch"])
            if mp.im(w)!=0: raise ValueError("High-precision lower branch is not real")
            w=mp.re(w);z=-1-w
            if not (z>0 and 0<probability<1): raise ValueError("High-precision root is not interior")
            p=mp_primitive(z)
            roots[eta_value]={"p":p,"z":z,"probability":probability}
            root_record={"eta":eta_value,"working_decimal_precision":mp.dps,
                "serialized_significant_digits":digits,
                "probability":mp_strings(probability,digits),"lambert_w_minus_one":mp_strings(w,digits),
                "z":mp_strings(z,digits),"log_z":mp_strings(p["log_z"],digits),
                "log_f":mp_strings(p["log_f"],digits),"log_g":mp_strings(p["log_g"],digits),
                "alpha":mp_strings(p["alpha"],digits),"beta":mp_strings(p["beta"],digits),
                "omega":mp_strings(p["omega"],digits),
                "lambert_equation_residual":mp_strings(w*mp.exp(w)+probability/mp.e,digits),
                "logit_replay_residual":mp_strings(p["logit"]-eta,digits),
                "log_g_equation_residual":mp_strings(
                    p["log_g"]-mp.log(mp.log1p(mp.exp(-eta))),digits)}
            rec.seconds["mp_reference_compute_and_format"]+=time.perf_counter()-started
            rec.json(f"oracle_eta_{index:02d}",root_record)
        for index,(xi_value,eta_value) in enumerate(grid):
            started=time.perf_counter()
            xi=mp.mpf(float(xi_value));root=roots[eta_value];p=root["p"]
            v=p["log_f"]-xi;u=p["log_z"]-v
            reference_uv=np.asarray([float(u),float(v)])
            direct=mp_forward(reference_uv)
            rec.counts["mp_direct_forward_references"]+=1
            row={"target":[float(xi_value),float(eta_value)],
                 "reference_uv":reference_uv,"inverse_jacobian":np.asarray(p["inverse_jacobian"],dtype=float),
                 "forward_at_rounded_uv":np.asarray(direct["log_channels"],dtype=float),
                 "forward_jacobian_at_rounded_uv":np.asarray(direct["jacobian"],dtype=float),
                 "true_log_z":float(p["log_z"]),"raw_probability":float(root["probability"])}
            rows.append(row)
            record={"point":index,"target":row["target"],
                    "working_decimal_precision":mp.dps,"serialized_significant_digits":digits,
                    "inverse_log_coordinates":mp_strings([u,v],digits),
                    "inverse_jacobian":mp_strings(p["inverse_jacobian"],digits),
                    "rounded_forward_input":reference_uv.tolist(),
                    "forward_at_rounded_input":mp_strings(direct["log_channels"],digits),
                    "forward_jacobian_at_rounded_input":mp_strings(direct["jacobian"],digits),
                    "rounding_note":"Forward oracle is evaluated at these exact binary64 inputs."}
            rec.seconds["mp_reference_compute_and_format"]+=time.perf_counter()-started
            rec.json(f"oracle_point_{index:02d}",record)
    reference={key:np.asarray([row[key] for row in rows]) for key in rows[0]}
    rec.npz("oracle_float_references",**reference)
    rec.check("seven_unique_eta_lambert_references",
              rec.counts["mp_lambert_calls"]==cfg["reference"]["unique_eta_lambert_calls"])
    return reference

def check_inverse_diagnostics(rec,name,result,target,cfg):
    if result is None: return
    required=set(cfg["required_saved_inverse_fields"])
    rec.check(name+"_all_required_fields",required<=set(result))
    rec.check(name+"_fixed_bisection_count",np.all(result["bisection_iterations"]==cfg["library"]["bisection_iterations"]))
    expected_error=result["replayed_log_channels"]-target
    expected_tolerance=cfg["library"]["replay_atol"]+cfg["library"]["replay_rtol"]*abs(target)
    expected_sum=result["log_coordinates"][...,0]+result["log_coordinates"][...,1]-result["log_z"]
    rec.check(name+"_saved_replay_error",np.array_equal(result["replay_error"],expected_error))
    rec.check(name+"_saved_replay_tolerance",np.array_equal(result["replay_tolerance"],expected_tolerance))
    rec.check(name+"_saved_coordinate_sum_error",np.array_equal(result["coordinate_sum_error"],expected_sum))
    rec.check(name+"_actual_replay_gate",np.all(abs(expected_error)<=expected_tolerance))
    rec.check(name+"_actual_coordinate_sum_gate",np.all(abs(expected_sum)<=
        cfg["library"]["replay_atol"]+cfg["library"]["replay_rtol"]*abs(result["log_z"])))
    rec.check(name+"_log_root_residual",np.all(abs(result["log_root_residual"])<=
        cfg["tolerances"]["root_residual_eps_multiplier"]*np.finfo(float).eps*(1+abs(result["log_ell"]))))
    rec.check(name+"_ordered_brackets",np.all(result["initial_lower"]<=result["initial_upper"])
        and np.all(result["final_lower"]<=result["final_upper"]))
    rec.check(name+"_final_brackets_nested",np.all(result["final_lower"]>=result["initial_lower"])
        and np.all(result["final_upper"]<=result["initial_upper"]))


def main_panel(rec,cfg):
    reference=build_references(rec,cfg)
    target=reference["target"];coordinates=reference["reference_uv"]
    tol=cfg["tolerances"]
    inverse=rec.call("inverse_grid","inverse",target)
    forward=rec.call("forward_grid","forward",coordinates)
    if inverse is not None:
        rec.close("inverse_coordinates_mp_reference",inverse["log_coordinates"],coordinates,tol["coordinate_atol"])
        rec.close("inverse_jacobian_mp_reference",inverse["jacobian"],reference["inverse_jacobian"],tol["jacobian_atol"])
        rec.close("inverse_log_z_mp_reference",inverse["log_z"],reference["true_log_z"],tol["coordinate_atol"])
        check_inverse_diagnostics(rec,"inverse_grid",inverse,target,cfg)
        allowance=tol["root_bracket_eps_multiplier"]*np.finfo(float).eps*(1+abs(reference["true_log_z"]))
        rec.check("initial_brackets_contain_mp_log_root_with_roundoff",
            np.all(inverse["initial_lower"]<=reference["true_log_z"]+allowance)
            and np.all(inverse["initial_upper"]>=reference["true_log_z"]-allowance))
        replay=rec.call("forward_of_returned_inverse","forward",inverse["log_coordinates"])
        if replay is not None:
            rec.check("independently_called_forward_matches_saved_replay",
                      np.array_equal(replay["log_channels"],inverse["replayed_log_channels"]))
            rec.close("returned_inverse_forward_roundtrip",replay["log_channels"],target,tol["coordinate_atol"])
    if forward is not None:
        rec.close("forward_mp_reference_at_same_float_inputs",forward["log_channels"],
                  reference["forward_at_rounded_uv"],tol["coordinate_atol"])
        rec.close("forward_jacobian_mp_reference_at_same_float_inputs",forward["jacobian"],
                  reference["forward_jacobian_at_rounded_uv"],tol["jacobian_atol"])
        rec.close("rounded_reference_coordinate_forward_roundtrip",forward["log_channels"],target,tol["coordinate_atol"])
    for mode,source,baseline,key in (
        ("forward",coordinates,forward,"log_channels"),
        ("inverse",target,inverse,"log_coordinates")):
        for column in cfg["finite_differences"]["columns"]:
            for index,step in enumerate(cfg["finite_differences"]["absolute_steps"]):
                name=f"{mode}_column_{column}_step_{index}"
                plus_input=source.copy();minus_input=source.copy()
                plus_input[:,column]+=step;minus_input[:,column]-=step
                plus=rec.call(name+"_plus",mode,plus_input)
                minus=rec.call(name+"_minus",mode,minus_input)
                if mode=="inverse":
                    check_inverse_diagnostics(rec,name+"_plus",plus,plus_input,cfg)
                    check_inverse_diagnostics(rec,name+"_minus",minus,minus_input,cfg)
                if plus is None or minus is None:
                    rec.check(name+"_finite_difference_available",False)
                    continue
                numerical=(plus[key]-minus[key])/(2*step)
                if baseline is None:
                    rec.npz(name+"_numerical_only",numerical=numerical,
                            nominal_step=step,base_input=source,baseline_unavailable=True)
                    rec.check(name+"_analytic_reference_available",False)
                    continue
                analytic=baseline["jacobian"][:,:,column]
                rec.npz(name+"_comparison",base_input=source,plus_input=plus_input,
                        minus_input=minus_input,plus_output=plus[key],minus_output=minus[key],
                        nominal_step=step,actual_plus_increment=plus_input[:,column]-source[:,column],
                        actual_minus_increment=source[:,column]-minus_input[:,column],
                        numerical=numerical,analytic=analytic)
                for point in range(len(source)):
                    rec.close(f"{name}_point_{point:02d}",numerical[point],analytic[point],
                              tol["fd_atol"],tol["fd_rtol"])
                    rec.counts[mode+"_fd_comparisons"]+=1

    raw=reference["raw_probability"]
    rec.npz("raw_probability_saturation",targets=target,raw_probability=raw,
            raw_strictly_interior=(raw>0)&(raw<1))
    controls=cfg["raw_probability_control"]
    negative=target[:,1]==controls["required_extremes"]["negative_eta"]
    positive=target[:,1]==controls["required_extremes"]["positive_eta"]
    rec.check("negative_extreme_raw_probability_zero",np.all(raw[negative]==0))
    rec.check("positive_extreme_raw_probability_one",np.all(raw[positive]==1))
    rec.check("all_frozen_log_targets_have_finite_returned_coordinates",
              inverse is not None and np.isfinite(inverse["log_coordinates"]).all())
    if inverse is not None:
        pairs=np.asarray(list(itertools.combinations(range(len(target)),2)),dtype=np.int64)
        delta_target=target[pairs[:,1]]-target[pairs[:,0]]
        delta_coordinates=inverse["log_coordinates"][pairs[:,1]]-inverse["log_coordinates"][pairs[:,0]]
        target_norms=np.column_stack([np.linalg.norm(delta_target,ord=order,axis=1) for order in (1,2,np.inf)])
        coordinate_norms=np.column_stack([np.linalg.norm(delta_coordinates,ord=order,axis=1) for order in (1,2,np.inf)])
        ratios=coordinate_norms/target_norms
        passed=ratios<=tol["lipschitz_limit"]
        rec.npz("all_pair_lipschitz",pair_indices=pairs,delta_targets=delta_target,
                delta_coordinates=delta_coordinates,target_norms=target_norms,
                coordinate_norms=coordinate_norms,ratios=ratios,passed=passed,
                norm_order=np.asarray(["1","2","inf"]),limit=tol["lipschitz_limit"])
        for index,pair in enumerate(pairs):
            rec.check(f"lipschitz_pair_{index:04d}",np.all(passed[index]),
                      points=pair.tolist(),ratios=ratios[index].tolist())
        rec.counts["pairs"]=len(pairs)


def auxiliary_panel(rec,cfg):
    tol=cfg["tolerances"];digits=cfg["reference"]["serialized_significant_digits"]
    for index,offset in enumerate(cfg["switch_points"]["relative_offsets"]):
        requested_z=cfg["switch_points"]["z_base"]*(1+offset)
        coordinates=np.asarray([math.log(requested_z),cfg["switch_points"]["log_lambda"]])
        rec.npz(f"switch_{index}_declared",requested_z=requested_z,coordinates=coordinates,relative_offset=offset)
        started=time.perf_counter()
        with mp.workdps(cfg["reference"]["decimal_precision"]):
            high=mp_forward(coordinates)
            record={"requested_z":requested_z,"exact_float_input":coordinates.tolist(),
                "working_decimal_precision":mp.dps,"serialized_significant_digits":digits,
                "log_channels":mp_strings(high["log_channels"],digits),
                "forward_jacobian":mp_strings(high["jacobian"],digits),
                "inverse_jacobian":mp_strings(high["inverse_jacobian"],digits),
                "note":"Inverse target is the rounded reference forward output; no extra Lambert-W call."}
            target=np.asarray(high["log_channels"],dtype=float)
            jf=np.asarray(high["jacobian"],dtype=float);ji=np.asarray(high["inverse_jacobian"],dtype=float)
        rec.counts["mp_direct_forward_references"]+=1
        rec.seconds["mp_reference_compute_and_format"]+=time.perf_counter()-started
        rec.json(f"switch_{index}_mp_reference",record)
        rec.npz(f"switch_{index}_float_reference",coordinates=coordinates,targets=target,
                forward_jacobian=jf,inverse_jacobian=ji)
        forward=rec.call(f"switch_{index}_forward","forward",coordinates)
        inverse=rec.call(f"switch_{index}_inverse","inverse",target)
        if forward is not None:
            rec.close(f"switch_{index}_forward_reference",forward["log_channels"],target,tol["coordinate_atol"])
            rec.close(f"switch_{index}_forward_jacobian",forward["jacobian"],jf,tol["jacobian_atol"])
            rec.check(f"switch_{index}_expected_series_side",
                      bool(forward["log_z"]<=rec.chart.SERIES_CUTOFF)==bool(offset<=0))
        if inverse is not None:
            rec.close(f"switch_{index}_inverse_coordinates",inverse["log_coordinates"],coordinates,tol["coordinate_atol"])
            rec.close(f"switch_{index}_inverse_jacobian",inverse["jacobian"],ji,tol["jacobian_atol"])
            check_inverse_diagnostics(rec,f"switch_{index}_inverse",inverse,target,cfg)
        rec.counts["switch_points"]+=1
    tags={"nan":np.nan,"inf":np.inf,"-inf":-np.inf}
    for item in cfg["controls"]:
        value=np.asarray([tags[v] if isinstance(v,str) else v for v in item["value"]],dtype=float)
        rec.call("control_"+item["id"],item["function"],value,expect_rejection=True)

def verify_sources(expected):
    path=ROOT/"SOURCE_FREEZE.json"
    if identity(path)["sha256"]!=expected: raise ValueError("Source manifest identity differs")
    manifest=json.loads(path.read_text());actual=[]
    for entry in manifest["files"]:
        name=entry["file"]
        if Path(name).name!=name: raise ValueError("Manifest entries must be local files")
        observed=identity(ROOT/name)
        if observed!=entry: raise ValueError("Frozen source file differs: "+name)
        actual.append(observed)
    return {"manifest_sha256":expected,"files":actual}


def run(output,manifest_sha256,source_commit):
    output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();rec=Records(output)
    source_before=None;source_after=None;failure=None;cfg=None
    rec.json("started",{"schema":"hcsn.qvi-log-chart.execution.v1",
        "source_commit":source_commit,"manifest_sha256":manifest_sha256,
        "python":platform.python_version(),"numpy":np.__version__,"mpmath":mpmath.__version__,
        "empirical_training":False,"heldout":False,"old_qualification_replay":False})
    try:
        source_before=verify_sources(manifest_sha256)
        cfg=json.loads((ROOT/"protocol.json").read_text())
        if identity(ROOT/cfg["library"]["file"])["sha256"]!=cfg["library"]["sha256"]:
            raise ValueError("Protocol library identity differs")
        if mpmath.__version__!=cfg["reference"]["mpmath_version"]:
            raise ValueError("Frozen mpmath version differs")
        spec=importlib.util.spec_from_file_location("hcsn_frozen_log_chart",ROOT/"log_chart.py")
        chart=importlib.util.module_from_spec(spec);spec.loader.exec_module(chart);rec.chart=chart
        if (chart.BISECTION_ITERATIONS!=cfg["library"]["bisection_iterations"]
            or chart.SERIES_DEGREE!=cfg["library"]["series_degree"]
            or chart.SERIES_CUTOFF!=math.log(cfg["library"]["series_cutoff_z"])
            or chart.REPLAY_ATOL!=cfg["library"]["replay_atol"]
            or chart.REPLAY_RTOL!=cfg["library"]["replay_rtol"]):
            raise ValueError("Library constants differ from the fixed protocol")
        names=[item["id"] for item in cfg["controls"]]
        if len(set(names))!=len(names) or not all(re.fullmatch("[a-z0-9_]+",name) for name in names):
            raise ValueError("Control artifact names must be unique lowercase identifiers")
        if not all(item["function"] in ("forward","inverse") for item in cfg["controls"]):
            raise ValueError("Unknown controlled function")
        main_panel(rec,cfg)
        auxiliary_panel(rec,cfg)
    except Exception as error:
        failure={"exception_type":type(error).__name__,"reason":str(error),"traceback":traceback.format_exc()}
        rec.json("run_failure",failure);rec.check("run_completed_without_unhandled_exception",False,**failure)
    try:
        source_after=verify_sources(manifest_sha256)
        rec.check("all_frozen_sources_unchanged",source_before==source_after)
    except Exception as error:
        rec.check("source_recheck_completed",False,exception_type=type(error).__name__,reason=str(error))
    if cfg is not None:
        expected={"mp_lambert_calls":cfg["reference"]["unique_eta_lambert_calls"],
                  "forward_fd_comparisons":cfg["finite_differences"]["forward_comparisons"],
                  "inverse_fd_comparisons":cfg["finite_differences"]["inverse_comparisons"],
                  "pairs":cfg["pairs"]["count"],
                  "switch_points":len(cfg["switch_points"]["relative_offsets"]),
                  "mp_direct_forward_references":cfg["grid"]["points"]+len(cfg["switch_points"]["relative_offsets"])}
        for name,value in expected.items():
            rec.check("expected_count_"+name,rec.counts[name]==value,observed=rec.counts[name],expected=value)
    failed=[item for item in rec.checks if not item["passed"]]
    elapsed=time.perf_counter()-started
    report={"schema":"hcsn.qvi-log-chart.results.v1","passed":not failed and failure is None,
        "source_commit":source_commit,"manifest_sha256":manifest_sha256,
        "source_identity_before":source_before,"source_identity_after":source_after,
        "checks_total":len(rec.checks),"checks_failed":len(failed),"failed_checks":failed,
        "checks":rec.checks,"counts":dict(rec.counts),"files_before_summary":list(rec.files),
        "phase_seconds_before_summary":dict(rec.seconds),"wall_before_summary_seconds":elapsed,
        "unclassified_before_summary_seconds":elapsed-sum(rec.seconds.values()),
        "cost_accounting":"Phase accumulators do not overlap. All are snapshots before final summary persistence. Stdout includes final summary I/O and total wall.",
        "failed_inverse_iteration_limit":"Saved iteration counts cover successful outputs only; failed calls remain in call counts and timed phases.",
        "training_runs":0,"heldout_loaded":False,"old_qualification_replays":0,
        "scope":"Implementation qualification on the fixed log-coordinate panel; no training, generalization or relative speed claim."}
    rec.json("summary",report)
    answer={"passed":report["passed"],"checks_total":len(rec.checks),"checks_failed":len(failed),
            "counts":dict(rec.counts),"phase_seconds_after_summary":dict(rec.seconds),
            "wall_after_summary_seconds":time.perf_counter()-started}
    print(json.dumps(answer,allow_nan=False))
    return 0 if report["passed"] else 1

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--manifest-sha256",required=True)
    ap.add_argument("--source-commit",required=True)
    args=ap.parse_args()
    if not re.fullmatch("[0-9a-f]{64}",args.manifest_sha256): ap.error("Expected full manifest SHA256")
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit): ap.error("Expected published source commit")
    raise SystemExit(run(args.output,args.manifest_sha256,args.source_commit))





