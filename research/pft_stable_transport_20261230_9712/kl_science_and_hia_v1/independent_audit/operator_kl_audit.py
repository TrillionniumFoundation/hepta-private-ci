"""One owned child, bounded wait4 cleanup, create-only records, no retry."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
from audit_common import identity, new_trace, parse, require, sha, write_json
from audit_runtime import (PROFILE, apply_limits, read_small, source_freeze, source_inventory)
from wire_process_cleanup_v2 import cleanup_child, finalize_cost, observe_terminal


def known_child(args, out, result):
    process = None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    record = result["child"]
    command = [sys.executable,"-I","-B",str(BASE/("audit_kl_new.py" if args.mode == "actual" else "test_new_audit.py")),
               "--out",str(out/"child")]
    if args.mode == "actual":
        command += ["--freeze",str(Path(args.freeze).resolve()),"--freeze-sha256",args.freeze_sha256,
                    "--request",str(Path(args.request).resolve()),"--request-sha256",args.request_sha256]
    result["command"] = command
    write_json(out/"DISPATCH.json",{"schema":"pft.kl-independent-audit-dispatch.v1","mode":args.mode,
               "command":command,"attempt":1,"no_retry":True,"profile":PROFILE},65536)
    try:
        with (out/"STDOUT.txt").open("xb") as stdout,(out/"STDERR.txt").open("xb") as stderr:
            record["dispatch_attempted"] = 1
            process = subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                        cwd=str(out),start_new_session=True,preexec_fn=apply_limits,
                        env={"PATH":os.environ.get("PATH","/usr/bin:/bin"),"LANG":"C.UTF-8",
                             "PYTHONDONTWRITEBYTECODE":"1","PYTHONNOUSERSITE":"1",
                             "OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"})
            record.update(dispatch_returned=1,pid=process.pid)
            while True:
                record["wait4_attempted"] += 1
                waited = os.wait4(process.pid,os.WNOHANG)
                record["wait4_returned"] += 1
                elapsed = time.monotonic()-started
                if observe_terminal(process,record,waited,"normal_poll"):
                    if elapsed > PROFILE["wall_seconds"]:
                        record["wall_budget_exhausted"] = True
                        result["errors"].append({"phase":"child","type":"LateObservedTerminal"})
                    break
                if elapsed >= PROFILE["wall_seconds"]:
                    record["wall_budget_exhausted"] = True
                    result["errors"].append({"phase":"child","type":"WallBudgetExhausted"})
                    break
                time.sleep(min(.02,max(0,PROFILE["wall_seconds"]-elapsed)))
    except BaseException as error:
        result["errors"].append({"phase":"dispatch_or_wait","type":type(error).__name__,"message":str(error)[:2048]})
    finally:
        try:
            cleanup_child(process,record)
        except BaseException as error:
            record.setdefault("cleanup_errors",[]).append({"type":type(error).__name__,"message":str(error)[:1024]})
            record["cleanup_completed"] = False
            record["terminal_unknown"] = not bool(record.get("child_terminal_received"))
        try:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            finalize_cost(process,record,before,after,time.monotonic()-started)
            if process is None and record["dispatch_attempted"]:
                record.update(complete_child_cost_available=False,whole_child_tree_cpu_seconds=None,
                              waited_process_peak_rss_kib=None,terminal_unknown=True,
                              partial_child_work_may_be_unknown=True)
        except BaseException as error:
            record.update(complete_child_cost_available=False,whole_child_tree_cpu_seconds=None,
                          waited_process_peak_rss_kib=None)
            result["errors"].append({"phase":"child_cost","type":type(error).__name__,"message":str(error)[:1024]})


def inventory(out, result):
    expected = {"DISPATCH.json":65536,"STDOUT.txt":262144,"STDERR.txt":262144}
    if result["mode"] == "actual":
        expected.update({"child/AUDIT_PRIVATE.json":2*1024**2,"child/AUDIT_PUBLIC.json":262144})
    else:
        expected["child/CONTROLS.json"] = 524288
    result["artifact_reads"] = {"attempted":0,"returned":0,"bytes_returned":0,"validated":0}
    artifacts,values = {},{}
    for name,cap in expected.items():
        result["artifact_reads"]["attempted"] += 1
        path = out/name
        try:
            require(path.is_file() and not path.is_symlink(),"operator_artifact_regular_file")
            with path.open("rb") as stream:
                raw = stream.read(cap+1)
            result["artifact_reads"]["returned"] += 1
            result["artifact_reads"]["bytes_returned"] += len(raw)
            require(len(raw) <= cap and result["artifact_reads"]["bytes_returned"] <= 3*1024**2,
                    "operator_artifact_read_budget")
            artifacts[name] = identity(raw)
            if name.endswith(".json"):
                values[name] = parse(raw)
            result["artifact_reads"]["validated"] += 1
        except BaseException as error:
            result["errors"].append({"phase":"artifact_inventory","path":name,"type":type(error).__name__,
                                     "message":str(error)[:1024]})
    result["artifacts"] = artifacts
    allowed = set(expected)
    observed = {str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()}
    require(observed == set(artifacts) and observed.issubset(allowed),"operator_no_unlisted_or_missing_artifacts")
    return values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("actual","qualification"),required=True)
    for name in ("freeze","freeze-sha256","out"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--request")
    parser.add_argument("--request-sha256")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    started,cpu = time.monotonic(),time.process_time()
    result = {"schema":"pft.kl-independent-array-audit-operator.v1","mode":args.mode,"status":"entered",
              "completed":False,"errors":[],"counts":new_trace(),"profile":PROFILE,
              "child":{"dispatch_attempted":0,"dispatch_returned":0,"wait4_attempted":0,"wait4_returned":0,
                       "child_terminal_received":False,"child_exit_code":None,"wall_budget_exhausted":False},
              "scientific_model_calls":0,"automatic_retry":False}
    freeze = freeze_raw = request_raw = None
    try:
        require((args.mode == "actual" and args.request is not None and sha(args.request_sha256))
                or (args.mode == "qualification" and args.request is None and args.request_sha256 is None),
                "operator_mode_request_separation")
        freeze_raw,freeze = source_freeze(BASE,args.freeze,args.freeze_sha256,result["counts"])
        result["source_freeze"] = identity(freeze_raw)
        result["source_before"],errors = source_inventory(BASE,freeze,result["counts"])
        require(not errors,"operator_source_preflight:"+json.dumps(errors))
        if args.mode == "actual":
            request_raw = read_small(args.request,65536,result["counts"])
            require(identity(request_raw)["sha256"] == args.request_sha256,"operator_request_pin")
            result["request"] = identity(request_raw)
        known_child(args,out,result)
        values = inventory(out,result)
        c = result["child"]
        require(c["child_terminal_received"] is True and c["child_exit_code"] == 0
                and not c["wall_budget_exhausted"] and c.get("cleanup_completed") is True
                and not c.get("cleanup_errors") and c.get("complete_child_cost_available") is True,
                "known_successful_owned_child_required")
        if args.mode == "actual":
            private,public = values["child/AUDIT_PRIVATE.json"],values["child/AUDIT_PUBLIC.json"]
            require(private["schema"] == "pft.kl-independent-array-audit-private.v1"
                    and private["completed"] is True and private["status"] == "passed" and not private["errors"]
                    and private["audit_source_freeze"] == identity(freeze_raw)
                    and private["request_identity"] == identity(request_raw)
                    and private["source_unchanged"] is True and private["inputs_unchanged"] is True
                    and public["completed"] is True and public["status"] == "passed", "actual_audit_record_gate")
            result["candidate_scientific_gates_passed"] = public["candidate_scientific_gates_passed"]
        else:
            controls = values["child/CONTROLS.json"]
            require(controls["schema"] == "pft.kl-new-audit-controls.v1" and controls["completed"] is True
                    and controls["group_count"] == controls["groups_passed"] == 8, "new_only_qualification_gate")
        result["completed"] = True
    except BaseException as error:
        result["errors"].append({"phase":"operator","type":type(error).__name__,"message":str(error)[:2048]})
    finally:
        if freeze is not None:
            result["source_after"],errors = source_inventory(BASE,freeze,result["counts"])
            result["errors"].extend({"phase":"source_after",**e} for e in errors)
            if result.get("source_before") != result["source_after"]:
                result["errors"].append({"phase":"source_after","type":"SourceChanged"})
        try:
            if freeze_raw is not None:
                require(identity(read_small(args.freeze,65536,result["counts"])) == identity(freeze_raw),"operator_freeze_changed")
            if request_raw is not None:
                require(identity(read_small(args.request,65536,result["counts"])) == identity(request_raw),"operator_request_changed")
        except BaseException as error:
            result["errors"].append({"phase":"metadata_after","type":type(error).__name__,"message":str(error)[:1024]})
    result["completed"] = result["completed"] and not result["errors"]
    result["status"] = "passed" if result["completed"] else "failed"
    result["operator_self_cost_before_receipt"] = {"wall_seconds":time.monotonic()-started,
        "cpu_seconds":time.process_time()-cpu,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope":"includes supervision and inventory; complete child cost is separately reported, not added twice"}
    try:
        pin = write_json(out/"OPERATOR_RECEIPT.json",result,524288)
        print(json.dumps({"status":result["status"],"receipt":pin,"child":result["child"]},sort_keys=True))
    except BaseException as error:
        print(json.dumps({"status":"operator_receipt_write_failed","error_type":type(error).__name__,
                          "receipt":result},sort_keys=True,allow_nan=False))
        return 1
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
