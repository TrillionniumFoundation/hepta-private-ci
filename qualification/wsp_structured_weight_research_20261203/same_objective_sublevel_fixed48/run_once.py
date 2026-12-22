"""Portable source-audited single-child owner for fixed48 objective-sublevel margins.

Only its own successful Popen process group is eligible for cleanup.  No
procfs, foreign-child enumeration, arbitrary-descendant proof, or retry.
Post-child verification/archive wall is an acceptance gate, not a watchdog.
"""
import time
ENTRY_WALL = time.monotonic()
import argparse
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import zipfile

TEACHERS = ("FULL_RAW", "FIXED_B_RAW", "FIXED_B_CALIBRATED")
SOLVERS = ("DIRECT_KKT",)
ARMS = tuple(t+"__"+s for t in TEACHERS for s in SOLVERS)
LABELS = tuple(d+"_"+f"{i:03}" for d in ("IID", "OOD") for i in range(8))
NS = (803,510,399,334,557,819,801,503,508,409,381,684,394,422,239,925)
TRAIN = tuple(d+"_"+f"{i:03}" for d in ("IID", "OOD") for i in range(6))


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def finite_nonnegative(v):
    return type(v) in (int, float) and math.isfinite(v) and v >= 0


def pin(path):
    path = Path(path)
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while True:
            block = stream.read(1024*1024)
            if not block:
                break
            size += len(block)
            h.update(block)
    return {"path": str(path), "bytes": size, "sha256": h.hexdigest()}


def read(spec):
    need(set(spec) == {"path", "bytes", "sha256"}, "complete file specification")
    need(pin(spec["path"]) == spec, "complete file hash")
    return Path(spec["path"]).read_bytes()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def exact_record(value):
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"}, "exact fraction record")
    need(type(value["numerator_hex"]) is str and type(value["denominator_hex"]) is str and
         int(value["denominator_hex"],16) > 0, "nonzero positive fraction denominator")


def own_artifacts(result, directory):
    artifacts = result["artifacts"]
    need(type(artifacts) is dict, "complete result artifact table")
    root = directory.resolve()
    for spec in artifacts.values():
        path = Path(spec["path"])
        need(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root), "owned regular artifact")
        need(spec["bytes"] <= 64*1024*1024 and pin(path) == spec, "bounded complete artifact")
    need(len({v["path"] for v in artifacts.values()}) == len(artifacts), "no alias artifact entries")
    return artifacts


def verify_sublevel(result,p,directory):
    artifacts=own_artifacts(result,directory)
    need(result["status"]=="COMPLETE_FIXED48_SUBLEVEL_MARGIN_CLASSIFICATION" and result["error"] is None,
         "complete fixed48 margin classification including inconclusive margins")
    need(result["fit_binding"]==p["fit_binding"] and result["validation_binding"]==p["validation_binding"] and
         len(artifacts)==105 and tuple(a["arm"] for a in result["arms"])==ARMS,"all three fixed direct endpoints")
    work=result["work"]
    fixed={"original_archive_member_hashes":544,"H_domain_rows_checked":8688,"complete_model_admissions":4,
        "surrogate_affine_rows":13248,"surrogate_affine_scalar_products":649152,"exact_gradient_integer_products":649152,
        "independent_objective_certificates":3,"boolean_reachability_passes":48,"boolean_reachability_state_visits":26064,
        "worlds_checked":48,"new_production_neural_forward":0,"new_RN_rows":0,"new_policy_value_DP":0,
        "new_optimizer_steps":0,"new_candidate_models":0,"new_worlds":0,"entropy_draws":0}
    for k,x in fixed.items():need(work[k]==x,"full sublevel work: "+k)
    dynamic={"boolean_reachability_edges_examined","unique_H_error_envelopes","root_closure_states","legal_comparisons",
        "fixed_terminal_comparisons","variable_Q_comparisons","unpassed_Q_comparisons","certified_worlds"}
    need(set(work)==set(fixed)|dynamic and work["legal_comparisons"]==work["fixed_terminal_comparisons"]+work["variable_Q_comparisons"],
         "all variable work explicitly counted")
    claim=json.loads(read(artifacts["CLAIM"]))
    need(claim["source"]==p["sources"]["program"] and claim["protocol_sha256"]==result["protocol_sha256"] and
         claim["fit_binding"]==p["fit_binding"] and claim["validation_binding"]==p["validation_binding"] and
         tuple(claim["direct_arms"])==ARMS and tuple(claim["all_worlds"])==LABELS and
         claim["same_J_sublevel_only"] is True and claim["new_parameters_emitted"] is False,"complete fixed sublevel claim")
    profile=json.loads(read(artifacts["SOURCE49_ADMISSION"]))
    need(profile["source49"]==p["source49_forward"] and profile["total_RN_operations"]==98 and
         profile["actual_max_dependency_depth"]==11 and profile["bound_used"]=="FIXED_GAMMA98_NO_ADAPTIVE_TIGHTENING" and
         profile["uniform_intermediate_bound_less_than_148"] is True,"fixed conservative rounding profile")
    domain=json.loads(read(artifacts["INPUT_DOMAIN"]))
    need(domain["original_model"]==p["original_model"] and domain["fixed_H_rows"]==8688 and
         all(domain[k] is True for k in ("original_Q_norm_less_than_2","original_radius_less_than_1",
          "all_H_absolute_values_at_most_1","all_bias_words_exact_positive_one","all_complete_candidate_B_and_non_Q_typed_trees_unchanged")),
         "complete fixed universal input domain")
    totals={"states":0,"fixed":0,"variable":0,"failed":0,"certified":0}
    for arm in result["arms"]:
        aid=arm["arm"]
        need(arm["model"]==p["models"][aid] and json.loads(read(artifacts[aid+"_RESULT"]))==arm and
             arm["rebuilt_certificate"]==artifacts[aid+"_CERTIFICATE"] and arm["all48_signs_preserved_no_selection"] is True and
             tuple(w["world"] for w in arm["worlds"])==LABELS,"whole three-by-sixteen evidence")
        certificate=json.loads(gzip.decompress(read(arm["rebuilt_certificate"])))
        need(certificate["model"]==arm["model"] and certificate["original_certificate"]==p["certificates"][aid] and
             len(certificate["gradient"])==len(certificate["lagrangian_residual"])==147 and len(certificate["integer_groups"])==12 and
             certificate["all_J_nonincreasing_points_within_rho_of_stored_direct"] is True and
             certificate["same_stored_J_definition_only"] is True,"full independent exact training certificate")
        for label,n,row in zip(LABELS,NS,arm["worlds"]):
            prefix=aid+"_"+label
            need(row["world"]==label and row["states"]==n and row["arm"]==aid and row["model"]==arm["model"] and
                 row["larger_ball_or_changed_objective_claim"] is False and row["all_root_signs_included"] is True,
                 "complete original48 world scope")
            need(json.loads(read(artifacts[prefix+"_RESULT"]))==row and
                 row["full_margin_evidence"]==artifacts[prefix+"_MARGINS"],"full margin file binding")
            private=json.loads(gzip.decompress(read(row["full_margin_evidence"])))
            states=private["all_root_closure_states"]
            need(private["summary"]=={k:v for k,v in row.items() if k!="full_margin_evidence"} and
                 len(states)==row["root_closure_size"] and [s["state"] for s in states]==sorted({s["state"] for s in states}) and
                 row["root"] in {s["state"] for s in states},"full stored root closure")
            failures=[];fixed_count=variable_count=0
            for state in states:
                chosen=state["chosen_action"];mask=state["mask"];comparisons=state["comparisons"]
                need(len(mask)==6 and all(type(v) is bool for v in mask) and mask[chosen] and
                     [x["competitor"] for x in comparisons]==[b for b in range(6) if b!=chosen and mask[b]],
                     "all and only legal competitors retained")
                for comparison in comparisons:
                    need(type(comparison["pass"]) is bool,"explicit exact gate disposition")
                    if comparison["type"]=="FIXED_TERMINAL_COMPARISON":
                        need(comparison["pass"] is True,"fixed terminal ordering preserved");fixed_count+=1
                    else:
                        need(comparison["type"]=="VARIABLE_Q_COMPARISON","known margin gate type");variable_count+=1
                        if not comparison["pass"]:failures.append({"state":state["state"],"chosen":chosen,"competitor":comparison["competitor"]})
            certified=not failures
            need(failures==row["unpassed_comparisons"] and fixed_count==row["fixed_terminal_comparisons"] and
                 variable_count==row["variable_Q_comparisons"] and
                 row["certified_root_value_constant_on_same_J_nonincreasing_sublevel"] is certified and
                 row["certified_negative_root_cannot_be_repaired_by_same_J_nonincrease"] is (certified and row["root_gain_sign"]=="NEGATIVE") and
                 row["status"]==("CERTIFIED_FIXED_ROOT_VALUE" if certified else "INCONCLUSIVE_MARGIN"),
                 "complete successful and inconclusive margin dispositions")
            totals["states"]+=len(states);totals["fixed"]+=fixed_count;totals["variable"]+=variable_count
            totals["failed"]+=len(failures);totals["certified"]+=int(certified)
    for key,wkey in (("states","root_closure_states"),("fixed","fixed_terminal_comparisons"),
                     ("variable","variable_Q_comparisons"),("failed","unpassed_Q_comparisons"),("certified","certified_worlds")):
        need(totals[key]==work[wkey],"complete detailed counters")
    need(result["all_previously_seen_worlds"] is True and result["no_candidate_or_objective_selection"] is True,
         "no holdout or fitted selection claim")


def stop_and_reap(process):
    record = {"attempted":True, "scope":"only own successful Popen process group and direct child"}
    try:
        os.killpg(process.pid,signal.SIGKILL)
    except ProcessLookupError:
        pass
    except BaseException as exc:
        record["kill_error"] = {"type":type(exc).__name__,"message":str(exc)}
    try:
        process.wait(timeout=5)
    except BaseException as exc:
        record["wait_error"] = {"type":type(exc).__name__,"message":str(exc)}
    record["direct_child_reaped"] = process.returncode is not None
    return record


def main():
    need(sys.flags.optimize == 0, "ordinary unoptimized owner")
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol",required=True)
    parser.add_argument("--protocol-sha256",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == args.protocol_sha256, "frozen whole protocol hash")
    p = json.loads(raw)
    need(p["review_status"] == "APPROVED_FIXED_METHOD" and p["phase"] == "VERIFY_FIXED48_OBJECTIVE_SUBLEVEL", "approved fixed48 sublevel only")
    expected_budget={"complete_CPU_seconds":20,"complete_wall_seconds":30,
                     "child_internal_CPU_seconds":16,"child_internal_wall_seconds":23,
                     "child_CPU_soft":17,"child_CPU_hard":18,"child_wait_wall_seconds":24,
                     "cleanup_wall_seconds":5}
    need(p["budgets"] == expected_budget, "fixed complete resource contract")
    need(pin(__file__) == p["sources"]["owner"], "exact owner source")
    need(p["minimum_workspace_free_bytes"] == 2*1024**3 and
         p["emergency_receipt_reserve_bytes"] == 1024**2 and
         p["required_work_storage_root"] == "/home/agent/wsp-20a6-storage" and
         p["required_storage_st_dev"] == 41, "fixed independent work disk capacity contract")
    out = Path(args.output)
    storage = None
    try:
        parent = out.parent.resolve()
        root = Path(p["required_work_storage_root"]).resolve()
        storage = {"output_parent_resolved":str(parent),"output_st_dev":parent.stat().st_dev,
                   "storage_reference_st_dev":root.stat().st_dev,"tmp_st_dev":Path("/tmp").stat().st_dev,
                   "free_bytes_before_reserve":shutil.disk_usage(parent).free}
        need(parent.is_relative_to(root) and storage["output_st_dev"] == storage["storage_reference_st_dev"] == 41 and
             storage["output_st_dev"] != storage["tmp_st_dev"] and
             storage["free_bytes_before_reserve"] >= p["minimum_workspace_free_bytes"],
             "admitted work device with at least2GiB free before output or child")
    except BaseException as exc:
        own = resource.getrusage(resource.RUSAGE_SELF)
        print(json.dumps({"status":"PRELAUNCH_STORAGE_ADMISSION_FAILED","accepted_complete":False,
            "protocol_sha256":args.protocol_sha256,"storage_preflight":storage,
            "error":{"type":type(exc).__name__,"message":str(exc)},"launch_attempts":0,
            "automatic_retries":0,"whole_owner_CPU_seconds":own.ru_utime+own.ru_stime,
            "owner_entry_wall_seconds":time.monotonic()-ENTRY_WALL,"output_directory_created":False},
            sort_keys=True,allow_nan=False),flush=True)
        return 2
    science, logs = out/"scientific", out/"logs"
    out_owned = False
    try:
        out.mkdir(exist_ok=False)
        out_owned = True
        logs.mkdir(exist_ok=False)
        (out/"PROTOCOL_FROZEN_COPY.json").write_bytes(raw)
        need((out/"PROTOCOL_FROZEN_COPY.json").read_bytes() == raw,"complete initial protocol copy")
    except BaseException as exc:
        own = resource.getrusage(resource.RUSAGE_SELF)
        receipt = {"schema":"hepta-fixed48-sublevel-portable-owner-v1","phase":p["phase"],
            "status":"PRELAUNCH_OUTPUT_INITIALIZATION_FAILED","accepted_complete":False,
            "source":p["sources"]["owner"],"scientific_source":p["sources"]["program"],
            "protocol_sha256":args.protocol_sha256,"storage_preflight":storage,
            "error":{"type":type(exc).__name__,"message":str(exc)},"output_directory_owned":out_owned,
            "launch_attempts":0,"automatic_retries":0,"waited_child_CPU_seconds":0,
            "whole_owner_CPU_seconds":own.ru_utime+own.ru_stime,"whole_CPU_seconds":own.ru_utime+own.ru_stime,
            "owner_entry_wall_seconds":time.monotonic()-ENTRY_WALL,
            "scope":"Prelaunch only; no scientific child. An existing output directory is never written.",
            "snapshot_exclusions":"This bounded failure receipt serialization/write/readback/print/exit."}
        payload = canonical(receipt)
        if out_owned:
            try:
                with (out/"EXTERNAL_COST.json").open("xb") as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(stream.fileno())
                need((out/"EXTERNAL_COST.json").read_bytes() == payload,"complete initialization-failure receipt")
            except BaseException as write_error:
                print(json.dumps({"status":"PRELAUNCH_FAILURE_RECEIPT_WRITE_FAILED",
                    "write_error":{"type":type(write_error).__name__,"message":str(write_error)},
                    "unwritten_owner_receipt":receipt},sort_keys=True,allow_nan=False),flush=True)
                return 3
        print(payload.decode(),end="",flush=True)
        return 2
    reserve_path = out/"EMERGENCY_RECEIPT_RESERVE.bin"
    reserve, reserve_created, reserve_release_error = None, False, None
    process, launched, launch_error, cleanup, evidence_error, archive_error = None,None,None,None,None,None
    checks, result_spec, cost_spec, archive_spec = {"workspace_device_and_capacity_preflight":True},None,None,None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_key = "program"
    try:
        need(out.resolve().stat().st_dev == storage["output_st_dev"],"output remains on admitted work disk")
        reserve_bytes = hashlib.shake_256(b"hepta-fixed-one-MiB-emergency-receipt-reserve-v1").digest(1024**2)
        with reserve_path.open("xb") as stream:
            reserve_created = True
            stream.write(reserve_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        reserve = pin(reserve_path)
        need(reserve["bytes"] == 1024**2 and reserve_path.read_bytes() == reserve_bytes,"complete reserve readback")
        checks["emergency_reserve_created_before_child"] = True
        for spec in p["sources"].values():
            read(spec)
        for spec in p["bound_inputs"]:
            read(spec)
        source_dir = out/"frozen_sources"
        source_dir.mkdir(exist_ok=False)
        for key,spec in p["sources"].items():
            (source_dir/(key+".py")).write_bytes(read(spec))
        for key in ("method_note",):
            (source_dir/(key+".md")).write_bytes(read(p[key]))
        env = dict(os.environ)
        for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            env[name] = "1"
        env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONHASHSEED="0")
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU,(p["budgets"]["child_CPU_soft"],p["budgets"]["child_CPU_hard"]))
            resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
        remaining = p["budgets"]["complete_wall_seconds"]-(time.monotonic()-ENTRY_WALL)-6
        need(remaining>0, "no child launch after setup budget")
        with (logs/"STDOUT.raw").open("xb") as stdout,(logs/"STDERR.raw").open("xb") as stderr:
            launched = time.monotonic()
            process = subprocess.Popen([sys.executable,"-B",p["sources"][child_key]["path"],
                         "--protocol",str(Path(args.protocol).resolve()),"--output",str(science)],
                         stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                         cwd=Path(p["sources"][child_key]["path"]).parent,env=env,
                         start_new_session=True,preexec_fn=limits)
            process.wait(timeout=min(p["budgets"]["child_wait_wall_seconds"],remaining))
    except BaseException as exc:
        launch_error = {"type":type(exc).__name__,"message":str(exc)}
    finally:
        if process is not None and process.poll() is None:
            cleanup = stop_and_reap(process)
    reaped = process is not None and process.returncode is not None
    waited_wall = time.monotonic()-launched if launched is not None and reaped else None
    checks["child_clean_exit"] = reaped and process.returncode == 0 and launch_error is None and cleanup is None
    try:
        result_spec, cost_spec = pin(science/"RESULT.json"), pin(science/"COMPLETE_COST.json")
        result, cost = json.loads(read(result_spec)),json.loads(read(cost_spec))
        need(result["source"] == cost["source"] == p["sources"][child_key] and
             result["protocol_sha256"] == cost["protocol_sha256"] == args.protocol_sha256,
             "actual result/source/protocol binding")
        need(cost["result"] == result_spec and result["work"] == cost["work"] and result["status"] == cost["status"],
             "complete status/work/result cost receipt")
        need(all(finite_nonnegative(cost[k]) for k in
                 ("whole_child_CPU_seconds","child_entry_wall_seconds","maxrss_KiB")),"finite child complete cost")
        need(all(type(v) is int and v>=0 for v in result["work"].values()), "integer actual work")
        verify_sublevel(result,p,science)
        checks["complete_evidence"] = True
    except BaseException as exc:
        checks["complete_evidence"] = False
        evidence_error = {"type":type(exc).__name__,"message":str(exc)}
    try:
        checks["sources_still_bound"] = all(pin(s["path"]) == s for s in p["sources"].values())
        checks["original_inputs_still_bound"] = all(pin(s["path"]) == s for s in p["bound_inputs"])
        if reaped and science.is_dir():
            files = sorted(x for x in science.rglob("*") if x.is_file())
            need(files and all(not x.is_symlink() and x.resolve().is_relative_to(science.resolve()) for x in files),
                 "owned regular scientific evidence only")
            total = sum(x.stat().st_size for x in files)
            need(total <= 256*1024*1024,"fixed total evidence size cap")
            manifest = {"files":[pin(x) for x in files],"bytes":total,
                        "sources":p["sources"],"bound_inputs":p["bound_inputs"],
                        "input_persistence":p["input_persistence"],"protocol_sha256":args.protocol_sha256}
            (out/"RETAINED_MANIFEST.json").write_bytes(canonical(manifest))
            archive = out/"COMPLETE_OR_FAILED_PRIVATE.zip"
            with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for file in files:
                    z.write(file,"scientific/"+str(file.relative_to(science)))
                for file in sorted(logs.iterdir()):
                    z.write(file,"logs/"+file.name)
                for file in sorted((out/"frozen_sources").iterdir()):
                    z.write(file,"frozen_sources/"+file.name)
                z.write(out/"PROTOCOL_FROZEN_COPY.json","PROTOCOL_FROZEN_COPY.json")
                z.write(out/"RETAINED_MANIFEST.json","RETAINED_MANIFEST.json")
            archive_spec = pin(archive)
            checks["complete_or_failed_evidence_archived"] = archive_spec["bytes"] <= 256*1024*1024
        else:
            checks["complete_or_failed_evidence_archived"] = False
    except BaseException as exc:
        archive_error = {"type":type(exc).__name__,"message":str(exc)}
        checks["complete_or_failed_evidence_archived"] = False
    # Retain the emergency space through every potentially large archive write.
    try:
        if reserve_created:
            if reserve is not None:
                need(pin(reserve_path) == reserve,"owned reserve unchanged")
            reserve_path.unlink()
        checks["emergency_reserve_released_for_final_receipt"] = reserve_created and not reserve_path.exists()
    except BaseException as exc:
        checks["emergency_reserve_released_for_final_receipt"] = False
        reserve_release_error = {"type":type(exc).__name__,"message":str(exc)}
    after, own = resource.getrusage(resource.RUSAGE_CHILDREN),resource.getrusage(resource.RUSAGE_SELF)
    child_cpu = (after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime)
    owner_cpu = own.ru_utime+own.ru_stime
    wall = time.monotonic()-ENTRY_WALL
    checks["complete_CPU_wall_gate"] = (all(finite_nonnegative(v) for v in (child_cpu,owner_cpu,wall,waited_wall)) and
        child_cpu+owner_cpu <= p["budgets"]["complete_CPU_seconds"] and wall <= p["budgets"]["complete_wall_seconds"] and
        waited_wall <= p["budgets"]["child_wait_wall_seconds"] and child_cpu <= p["budgets"]["child_CPU_hard"])
    accepted = all(checks.values())
    receipt = {"schema":"hepta-fixed48-sublevel-portable-owner-v1","phase":p["phase"],
        "accepted_complete":accepted,"status":"COMPLETE_WITHIN_BUDGET" if accepted else "FAILED_OR_INCOMPLETE_RETAINED",
        "source":p["sources"]["owner"],"scientific_source":p["sources"][child_key],
        "protocol_sha256":args.protocol_sha256,"launch_attempts":1 if launched is not None else 0,"automatic_retries":0,
        "result":result_spec,"complete_cost":cost_spec,"archive":archive_spec,"checks":checks,
        "execution_error":launch_error,"cleanup":cleanup,"evidence_error":evidence_error,"archive_error":archive_error,
        "storage_preflight":storage,"emergency_reserve":reserve,"reserve_release_error":reserve_release_error,
        "child_reaped":reaped,"child_exit":process.returncode if process is not None else None,
        "waited_child_CPU_seconds":child_cpu,"whole_owner_CPU_seconds":owner_cpu,
        "whole_CPU_seconds":child_cpu+owner_cpu,"owner_entry_wall_seconds":wall,
        "child_launch_to_reap_wall_seconds":waited_wall,"cost_partial_if_child_not_reaped":not reaped,
        "scope":"Complete source-audited fixed direct child and owner; unknown descendants are not runtime-attested. Post-child hashing/archive wall is an acceptance gate, not an asynchronous watchdog.",
        "snapshot_exclusions":"Only this final small receipt serialization/write/readback/print/exit. All source/input/output hashing, full sublevel receipt checks, logs, reserve and archive are included."}
    payload = canonical(receipt)
    need(len(payload) <= 128*1024,"small emergency-compatible final receipt")
    try:
        with (out/"EXTERNAL_COST.json").open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        need((out/"EXTERNAL_COST.json").read_bytes() == payload,"complete owner receipt readback")
    except BaseException as exc:
        print(json.dumps({"status":"OWNER_RECEIPT_WRITE_FAILED",
            "error":{"type":type(exc).__name__,"message":str(exc)},"unwritten_owner_receipt":receipt},
            sort_keys=True,allow_nan=False),flush=True)
        return 3
    print(payload.decode(),end="",flush=True)
    return 0 if accepted else 2


if __name__ == "__main__":
    sys.exit(main())
