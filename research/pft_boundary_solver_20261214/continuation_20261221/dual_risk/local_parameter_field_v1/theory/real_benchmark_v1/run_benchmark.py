"""One frozen same-process Newton/monotone coefficient comparison."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import traceback

ENTRY_WALL = time.monotonic()
ENTRY_CPU = time.process_time()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False)
        stream.write("\n")


def module(path, name):
    spec = importlib.util.spec_from_file_location(name,path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--family",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--manifest-sha256",required=True)
    args=parser.parse_args()
    here=Path(__file__).resolve().parent
    manifest_path=here/"SOURCE_MANIFEST.json"
    if sha(manifest_path)!=args.manifest_sha256:
        raise ValueError("external manifest mismatch")
    manifest=json.loads(manifest_path.read_text())
    for name,expected in manifest["source_sha256"].items():
        if sha(here/name)!=expected:
            raise ValueError("runner source mismatch: "+name)
    protocol=json.loads((here/"PROTOCOL.json").read_text())
    args.output.mkdir(parents=True,exist_ok=False)
    bound={}
    before_sources={n:sha(here/n) for n in manifest["source_sha256"]}
    state={"schema":"pft.local-field.paired-coefficient-benchmark.v1",
           "completed":False,"failure":None,"methods":[],
           "manifest_sha256":sha(manifest_path),"protocol_sha256":sha(here/"PROTOCOL.json"),
           "backbone_evaluations":0,"model_parameter_writes":0,
           "new_panel_reads":0,"autograd_gradient_calls":0,
           "scientific_candidate_changed":False,
           "scope":"One fixed-order solve per method. Historical SLSQP results are cross-run context only; no model or full-network BP comparison."}
    points={}
    try:
        for relative,expected in protocol["frozen_sha256"].items():
            path=args.family/relative
            if sha(path)!=expected:
                raise ValueError("frozen identity mismatch: "+relative)
            bound[relative]=(path,expected)
        for key in protocol["thread_environment"]:
            os.environ[key]="1"
        import_wall,import_cpu=time.monotonic(),time.process_time()
        import numpy as np
        import scipy
        from scipy.special import expit
        try:
            from threadpoolctl import threadpool_limits,threadpool_info
        except ModuleNotFoundError:
            pool_guard=None
            pool_info=None
        else:
            pool_guard=threadpool_limits(limits=1)
            pool_info=threadpool_info()
            if any(x["num_threads"]!=1 for x in pool_info):
                raise ValueError("observed numerical thread pool is not single-thread")
        field=module(args.family/"field.py","paired_frozen_field")
        newton=module(args.family/"theory/safeguarded_newton_v1/safeguarded_newton.py",
                      "paired_frozen_newton")
        previous=module(args.family/"solver_comparison_v1/benchmark.py","paired_frozen_assessor")
        state["imports_and_thread_setup_wall_seconds"]=time.monotonic()-import_wall
        state["imports_and_thread_setup_cpu_seconds"]=time.process_time()-import_cpu
        state["software"]={"python":platform.python_version(),"numpy":np.__version__,
                           "scipy":scipy.__version__,"machine":platform.machine(),
                           "dtype":"float64","thread_environment":{k:os.environ[k] for k in protocol["thread_environment"]},
                           "threadpool_info":pool_info,
                           "thread_control":"threadpoolctl plus environment" if pool_guard is not None else "environment only"}
        prep_wall,prep_cpu=time.monotonic(),time.process_time()
        archive=args.family/"cloud_fit_v1/run_v1/FIELD.npz"
        fit=args.family/"cloud_fit_v1/run_v1/RESULTS.json"
        with np.load(archive,allow_pickle=False) as pack:
            q=np.array(pack["norms2"],dtype=np.float64)
            s=np.array(pack["margins"],dtype=np.float64)
        alpha=float(json.loads(fit.read_text())["alpha"])
        d=np.sqrt(q)
        if (q.shape!=(33,) or s.shape!=(33,) or not np.all(np.isfinite(q)) or
            not np.all(q>0) or not np.all(np.isfinite(s)) or not math.isfinite(alpha) or alpha<=0):
            raise ValueError("fixed 33-dimensional input contract")
        for a in (q,s,d):
            a.setflags(write=False)
        array_hash=lambda a:hashlib.sha256(a.tobytes(order="C")).hexdigest()
        before_arrays={n:array_hash(a) for n,a in (("q",q),("s",s),("d",d))}
        historical=json.loads((args.family/"solver_comparison_v1/run_v1/RESULTS.json").read_text())
        old_protocol=json.loads((args.family/"solver_comparison_v1/PROTOCOL.json").read_text())
        if old_protocol["quality"]!=protocol["quality"] or historical["inputs"]["alpha"]!=alpha:
            raise ValueError("historical objective or quality mismatch")
        state["inputs"]={"dimension":33,"alpha":alpha,"read_members":["norms2","margins"],
                         "frozen_sha256":protocol["frozen_sha256"],"array_sha256":before_arrays}
        state["input_preparation_wall_seconds"]=time.monotonic()-prep_wall
        state["input_preparation_cpu_seconds"]=time.process_time()-prep_cpu
        state["historical_software"]=historical["software"]
        state["historical_slsqp_cross_run_only"]=[
            x for x in historical["methods"] if x["method"] in ("slsqp_analytic","slsqp_autograd")]
        if len(state["historical_slsqp_cross_run_only"])!=2:
            raise ValueError("historical two SLSQP records missing")
        for name in protocol["method_order"]:
            record={"method":name,"attempt":1,"completed":False,"failure":None}
            point=None
            lam=None
            start_wall,start_cpu=time.monotonic(),time.process_time()
            try:
                if name=="safeguarded_newton":
                    answer=newton.solve(s,q,alpha)
                    record["raw_solver_result"]=answer
                    record["implementation_success"]=bool(answer["accepted"])
                    record["algorithm_counters"]=answer["counters"]
                    if answer["scaled_coefficients_b"] is not None:
                        point=np.asarray(answer["scaled_coefficients_b"],dtype=np.float64)
                        lam=float(answer["assessment"]["multiplier"])
                elif name=="monotone_dual":
                    amplitudes,lam,counts=field.solve_boundary(s,q,alpha,80,80)
                    point=amplitudes/d
                    record["implementation_success"]=True
                    record["algorithm_counters"]=counts
                else:
                    raise ValueError("unexpected method")
                record["completed"]=True
            except Exception as exc:
                record["failure"]={"type":type(exc).__name__,"message":str(exc),
                                   "traceback":traceback.format_exc()}
                record["implementation_success"]=False
            record["solver_wall_seconds"]=time.monotonic()-start_wall
            record["solver_cpu_seconds"]=time.process_time()-start_cpu
            try:
                if point is not None:
                    check_wall,check_cpu=time.monotonic(),time.process_time()
                    independent=previous.assess(point,s,d,alpha,protocol["quality"],np,expit,lam)
                    record["independent_assessment"]=independent
                    record["scaled_coefficients_b"]=point.tolist()
                    points[name]=point.copy()
                    agreement=True
                    if name=="safeguarded_newton":
                        native=record["raw_solver_result"]["assessment"]
                        fields=("energy","loss","loss_minus_alpha","multiplier","stationarity_inf",
                                "floating_dual_lower","floating_primal_dual_gap","floating_relative_gap")
                        differences={key:abs(native[key]-independent[key]) for key in fields}
                        booleans=("strict_loss_feasible","quality_pass","finite")
                        agreement=(all(native[key]==independent[key] for key in booleans) and
                                   native["checks"]==independent["checks"] and
                                   max(differences.values())<=protocol["assessment_difference_max"])
                        record["assessment_absolute_differences"]=differences
                    record["assessment_agreement"]=agreement
                    record["independent_strict_and_quality_pass"]=bool(
                        independent.get("finite",False) and independent.get("quality_pass",False)
                        and independent.get("strict_loss_feasible",False))
                    record["joint_acceptance"]=bool(record["implementation_success"] and agreement
                                                  and record["independent_strict_and_quality_pass"])
                    record["validation_wall_seconds"]=time.monotonic()-check_wall
                    record["validation_cpu_seconds"]=time.process_time()-check_cpu
                else:
                    record["joint_acceptance"]=False
            except Exception as exc:
                record["validation_failure"]={"type":type(exc).__name__,"message":str(exc),
                                               "traceback":traceback.format_exc()}
                record["joint_acceptance"]=False
            record["autograd_gradient_calls"]=0
            state["methods"].append(record)
            save(args.output/(name+".json"),record)
        state["attempted_coefficient_solver_calls"]=len(state["methods"])
        state["completed"]=(len(state["methods"])==2 and all(x["completed"] for x in state["methods"]))
        state["array_inputs_unchanged"]={
            n:array_hash(a)==before_arrays[n] for n,a in (("q",q),("s",s),("d",d))}
        if set(points)=={"safeguarded_newton","monotone_dual"}:
            first,second=state["methods"]
            x,y=points["safeguarded_newton"],points["monotone_dual"]
            ea=first["independent_assessment"]["energy"]
            eb=second["independent_assessment"]["energy"]
            state["paired_comparison"]={
                "maximum_coefficient_difference":float(np.max(np.abs(x-y))),
                "energy_difference_newton_minus_monotone":ea-eb,
                "relative_energy_difference":abs(ea-eb)/max(abs(eb),1e-30),
                "loss_difference_newton_minus_monotone":
                    first["independent_assessment"]["loss"]-second["independent_assessment"]["loss"],
                "observed_monotone_wall_divided_by_newton_wall":
                    second["solver_wall_seconds"]/first["solver_wall_seconds"],
                "scope":"One fixed-order paired observation, not a statistical acceleration claim; achieved stationarity and strict feasibility must be read alongside timing."}
    except Exception as exc:
        state["failure"]={"type":type(exc).__name__,"message":str(exc),
                          "traceback":traceback.format_exc()}
    finally:
        state["frozen_files_unchanged"]={
            key:sha(path)==expected for key,(path,expected) in bound.items()}
        state["runner_sources_unchanged"]={
            n:sha(here/n)==h for n,h in before_sources.items()}
        state["all_current_methods_jointly_passed"]=(state["completed"] and
            all(x.get("joint_acceptance",False) for x in state["methods"]) and
            all(state["frozen_files_unchanged"].values()) and
            all(state["runner_sources_unchanged"].values()) and
            all(state.get("array_inputs_unchanged",{"not_prepared":False}).values()) and
            state["failure"] is None)
        state["total_entry_window_wall_seconds"]=time.monotonic()-ENTRY_WALL
        state["total_entry_window_cpu_seconds"]=time.process_time()-ENTRY_CPU
        state["entry_window_scope"]="After stdlib imports, before argument parsing; excludes final JSON save/print and interpreter startup."
        save(args.output/"RESULTS.json",state)
    print(json.dumps({"completed":state["completed"],
                      "all_current_methods_jointly_passed":state["all_current_methods_jointly_passed"],
                      "results_sha256":sha(args.output/"RESULTS.json"),
                      "attempted_coefficient_solver_calls":state.get("attempted_coefficient_solver_calls",len(state["methods"])),
                      "backbone_evaluations":0,"scientific_candidate_changed":False},sort_keys=True))
    return 0 if state["all_current_methods_jointly_passed"] else 2


if __name__=="__main__":
    sys.exit(main())
