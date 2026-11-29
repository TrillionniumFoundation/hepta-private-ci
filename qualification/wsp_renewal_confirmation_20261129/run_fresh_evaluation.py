"""Evaluate every sealed routed/raw head on all160 new worlds without reselection."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import numpy as np

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bound(path, digest):
    raw = Path(path).read_bytes()
    if sha(raw) != digest:
        raise ValueError("bound artifact changed: " + str(path))
    return raw


def run(args):
    started, cpu = time.monotonic(), time.process_time()
    p = json.loads((ROOT/"FRESH_EXECUTION_PROTOCOL.json").read_text())
    for name, digest in p["source_sha256"].items():
        bound(ROOT/name, digest)
    design = json.loads(bound(ROOT/"PROTOCOL_DESIGN.json", p["design_sha256"]))
    source = json.loads(bound(ROOT/"SOURCE_CONTRACTS.json", p["source_contracts_sha256"]))
    if args.cohort_sha != p["cohort_sha256"]:
        raise ValueError("the one completed cohort receipt must be pinned before execution")
    cohort = json.loads(bound(args.cohort, args.cohort_sha))
    build = json.loads(bound(args.build_seal, args.build_sha))
    if (build["cohort_sha256"] != args.cohort_sha
            or build["fresh_protocol_sha256"] != sha((ROOT/"FRESH_EXECUTION_PROTOCOL.json").read_bytes())
            or build["status"] != "ALL160_WORLDS_BUILT" or len(build["records"]) != 160
            or cohort["cohort_protocol_sha256"] != p["cohort_protocol_sha256"]
            or cohort["head_archive_sha256"] != p["cohort_head_archive_sha256"]
            or cohort["arms"] != p["arms"] or cohort["fits"] != p["fits"]
            or cohort["confirmation_design_sha256"] != p["design_sha256"]):
        raise ValueError("all scheduled worlds and the original cohort must be sealed first")
    worlds = json.loads(bound(args.build_seal.parent/"WORLDS_FROZEN.json", build["world_manifest_sha256"]))
    expected = {(x["fit"],x["domain"],x["index"]):x["fingerprint"] for x in worlds["cases"]}
    if len(expected) != 160 or len(worlds["cases"]) != 160:
        raise ValueError("unique complete world schedule required")
    for pin in source["required_sources"]:
        bound(args.pinned/pin["path"], pin["sha256"])
    exact_path = ROOT.parent/"wsp_renewal_exact_certificate_20261129/exact_dag_certificate.py"
    bound(exact_path, p["exact_checker_sha256"])
    if (np.__version__ != "2.3.5" or len(os.sched_getaffinity(0)) != 1
            or any(os.environ.get(k) != "1" for k in p["single_thread_env"])):
        raise ValueError("fixed numerical environment required")
    sys.path[:0] = [str(args.pinned), str(exact_path.parent)]
    import study_io as io
    import value_graph as vg
    import data_contract as dc
    import exact_dag_certificate as exact
    from fresh_statistics import summarize
    from fresh_io import write, runtime_record, sync_ancestors, sync_file
    numeric = runtime_record(args.numeric_control, p["numeric_control"]["sha256"])
    for name in ("python_executable_sha256","numpy_extension_sha256","numpy_version","dispatch","mxcsr_mode_bits"):
        if numeric[name] != build["numerical_capsule"][name]:
            raise ValueError("construction/evaluation numerical capsule changed")
    heads_path = args.cohort.parent/cohort["head_archive_filename"]
    bound(heads_path, cohort["head_archive_sha256"])
    with np.load(heads_path,allow_pickle=False) as archive:
        heads = {key:archive[key].copy() for key in archive.files}
    for row in cohort["parents"].values():
        for arm in row["arms"].values():
            for field in ("raw", "routed"):
                key = arm[field+"_key"]
                if key is not None and sha(np.ascontiguousarray(heads[key],dtype="<f8").tobytes()) != arm[field+"_head_sha256"]:
                    raise ValueError("actual head archive identity differs")
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    sync_ancestors(args.output)
    identity = args.output.stat().st_dev,args.output.stat().st_ino
    evaluation_start = time.process_time()
    records, work = [], dict(worlds_started=0, worlds_completed=0, candidate_exact_checks_attempted=0,
                             candidate_exact_checks_completed=0, exact_policy_DPs_completed=0,
                             exact_occupancy_passes_completed=0, byte_identity_reuses=0)
    def budget():
        if time.process_time()-evaluation_start > design["new_worlds"]["evaluation_cpu_ceiling_all_parents"]:
            raise TimeoutError("fixed full evaluation CPU ceiling; no partial aggregation")
    try:
        seen = set()
        for item in build["records"]:
            budget()
            identity_key = item["fit"],item["domain"],item["index"]
            if identity_key in seen or expected.get(identity_key) != item["fingerprint"]:
                raise ValueError("construction differs from the frozen world schedule")
            seen.add(identity_key)
            work["worlds_started"] += 1
            graph = dc.read(io.checked(args.build_seal.parent,item["graph"])["path"])
            with np.load(io.checked(args.build_seal.parent,item["features"])["path"],allow_pickle=False) as archive:
                h = archive["H"]
            if h.shape != (len(graph["states"]),49) or not np.isfinite(h).all() or not np.all(h[:,48] == 1):
                raise ValueError("actual augmented hidden cache profile changed")
            arm_records = cohort["parents"][str(item["fit"])]["arms"]
            keep_key = arm_records["KEEP"]["routed_key"]
            keep_sha = arm_records["KEEP"]["routed_head_sha256"]
            original_scores,_,_ = vg.strict_scores(heads[keep_key],h)
            old, old_detail = vg.evaluate(graph,original_scores)
            raw_arrays = {}
            raw_arrays[keep_sha+"_actions"] = old_detail["actions"]
            raw_arrays[keep_sha+"_occupancy"] = old_detail["occupancy"]
            summaries = {keep_sha:dict(utility=old["utility"],utility_delta=0.,expense_delta=0.,
                action_changes=0,old_occupied_action_changes=0,new_reachable_states=0,occupancy_l1=0.,
                report=old,exact_certificate=None)}
            raw_keys = {row["raw_head_sha256"]:row["raw_key"] for row in arm_records.values() if row["raw_key"] is not None}
            for head_sha, key in sorted(raw_keys.items()):
                if head_sha == keep_sha:
                    work["byte_identity_reuses"] += 1
                    continue
                budget()
                actual_scores,_,_ = vg.strict_scores(heads[key],h)
                report, detail = vg.evaluate(graph,actual_scores,old_detail["occupancy"])
                work["candidate_exact_checks_attempted"] += 1
                certificate = exact.certify(graph,old_detail["actions"].tolist(),detail["actions"].tolist())
                work["candidate_exact_checks_completed"] += 1
                work["exact_policy_DPs_completed"] += 2
                work["exact_occupancy_passes_completed"] += 1
                pair = certificate["initial_delta"]
                exact_delta = float(Fraction(int(pair["numerator"]),int(pair["denominator"])))
                delta = report["utility"]-old["utility"]
                changed = detail["actions"] != old_detail["actions"]
                summaries[head_sha] = dict(utility=report["utility"],utility_delta=delta,
                    expense_delta=report["expected_expense"]-old["expected_expense"],
                    action_changes=int(changed.sum()),
                    old_occupied_action_changes=int(np.sum(changed & (old_detail["occupancy"]>0))),
                    new_reachable_states=int(np.sum((detail["occupancy"]>0)&(old_detail["occupancy"]==0))),
                    occupancy_l1=float(np.sum(np.abs(detail["occupancy"]-old_detail["occupancy"]))),
                    report=report,exact_certificate=certificate,
                    f64_minus_exact_delta=delta-exact_delta)
                raw_arrays[head_sha+"_actions"] = detail["actions"]
                raw_arrays[head_sha+"_occupancy"] = detail["occupancy"]
            directory = args.output/str(item["fit"])/item["domain"]/str(item["index"])
            directory.mkdir(mode=0o700,parents=True)
            arrays = dc.save_arrays(directory/"ACTIONS_OCCUPANCIES.npz",**raw_arrays)
            sync_file(directory/"ACTIONS_OCCUPANCIES.npz")
            sync_ancestors(directory)
            def brief(head_sha):
                result = summaries[head_sha]
                return dict(head_sha256=head_sha, **{key:result[key] for key in (
                    "utility","utility_delta","expense_delta","action_changes",
                    "old_occupied_action_changes","new_reachable_states","occupancy_l1")})
            record = dict(fit=item["fit"],domain=item["domain"],index=item["index"],fingerprint=item["fingerprint"],
                graph_sha256=item["graph"]["sha256"],features_sha256=item["features"]["sha256"],
                bound_actions_occupancies_sha256=arrays["sha256"],distinct_head_summaries=summaries,
                arms={name:brief(row["routed_head_sha256"]) for name,row in arm_records.items()},
                raw_diagnostics={name:None if row["raw_key"] is None else brief(row["raw_head_sha256"])
                                 for name,row in arm_records.items()})
            write(directory/"RESULT.json",record)
            records.append(record)
            work["worlds_completed"] += 1
        budget()
        if seen != set(expected):
            raise ValueError("all frozen worlds must be evaluated")
        # No result-dependent additions or substitutions are permitted before inference.
        raw_manifest = args.output/"WORLD_RESULTS.json"
        write(raw_manifest,records)
        statistics_start = time.process_time()
        summary = summarize(records,p["fits"],p["arms"],design["namespace"],args.cohort_sha)
        work["bootstrap_contrasts"] = 4
        work["bootstrap_resamples_per_contrast"] = 10000
        work["statistics_cpu_seconds"] = time.process_time()-statistics_start
        budget()
        result = dict(schema="hepta-renewal-fresh-confirmation-result-v1",status="ALL160_EVALUATED",
            cohort_sha256=args.cohort_sha,build_seal_sha256=args.build_sha,
            fresh_protocol_sha256=sha((ROOT/"FRESH_EXECUTION_PROTOCOL.json").read_bytes()),
            world_results_sha256=sha(raw_manifest.read_bytes()),summary=summary,
            work=work,numerical_capsule=numeric,original_work=dict(vg.WORK),
            evaluation_cpu_seconds=time.process_time()-evaluation_start,
            driver_cpu_seconds=time.process_time()-cpu,process_cpu_seconds=time.process_time(),
            pre_run_cpu_seconds=cpu,wall_seconds=time.monotonic()-started,
            new_gradients=0,new_candidates=0,reselections=0,production_promotions=0)
        if (args.output.stat().st_dev,args.output.stat().st_ino) != identity:
            raise RuntimeError("owned evaluation directory changed")
        write(args.output/"RESULT.json",result)
        return result
    except Exception:
        if (args.output.stat().st_dev,args.output.stat().st_ino) == identity:
            try:
                write(args.output/"FAILURE.json",dict(error=traceback.format_exc(),work=work,
                    original_work=dict(vg.WORK),complete_world_count=len(records),
                    driver_cpu_seconds=time.process_time()-cpu,process_cpu_seconds=time.process_time(),
                    no_partial_aggregate=True,no_retry=True))
            except Exception:
                pass
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("pinned","cohort","build-seal","numeric-control","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--cohort-sha",required=True)
    parser.add_argument("--build-sha",required=True)
    run(parser.parse_args())
