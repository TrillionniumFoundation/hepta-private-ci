"""One owned bounded child for the new KL finite qualification; no scientific dispatch."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

OUTER_SECONDS=75.0
LOG_CAP=1048576
FILE_CAP=262144


def require(value,code):
    if not value:raise ValueError(code)


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def read(path,cap,receipt,stage):
    rec=receipt["reads"].setdefault(stage,{"attempted":0,"returned":0,"bytes_returned":0})
    rec["attempted"]+=1
    p=Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<=cap,"OPERATOR_INPUT_FILE")
    with p.open("rb") as stream:raw=stream.read(cap+1)
    rec["returned"]+=1;rec["bytes_returned"]+=len(raw)
    require(len(raw)<=cap,"OPERATOR_INPUT_CAP")
    return raw


def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:
            require(k not in out,"OPERATOR_DUPLICATE_JSON_KEY");out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:require(False,"OPERATOR_NONFINITE_JSON"))


def snapshot(freeze,receipt,stage):
    result={}
    for path,pin in freeze["files"].items():
        require(Path(path).is_absolute(),"OPERATOR_ABSOLUTE_INPUT")
        result[path]=identity(read(path,FILE_CAP,receipt,stage))
        require(result[path]==pin,"OPERATOR_SOURCE_IDENTITY")
    return result


def main(args):
    started,cpu=time.monotonic(),time.process_time()
    out=Path(args.out);out.mkdir(mode=0o700,parents=True,exist_ok=False)
    receipt={"schema":"pft.kl-finite-qualification-operator.v1","status":"entered","passed":False,
        "process_start_attempted":0,"process_started":0,"child_terminal_received":False,"child_exit_code":None,
        "timed_out":False,"launch_outcome_unknown":False,"errors":[],"reads":{},"source_before":None,
        "source_after":None,"result_record":None,"controlled_scientific_dispatches":0}
    freeze=None;request=None;helper=None;process=None
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    child_started=None
    try:
        os.umask(0o077)
        request_raw=read(args.request,65536,receipt,"request")
        freeze_raw=read(args.freeze,65536,receipt,"freeze")
        require(identity(request_raw)["sha256"]==args.request_sha256,"OPERATOR_REQUEST_SHA")
        require(identity(freeze_raw)["sha256"]==args.freeze_sha256,"OPERATOR_FREEZE_SHA")
        request,freeze=parse(request_raw),parse(freeze_raw)
        require(request["schema"]=="pft.kl-finite-qualification-request.v1"
                and freeze["schema"]=="pft.kl-finite-qualification-freeze.v1","OPERATOR_SCHEMA")
        require(request["freeze_sha256"]==args.freeze_sha256
                and request["outer_wall_seconds"]==OUTER_SECONDS
                and request["execution_out"]==str(out),"OPERATOR_REQUEST_BINDING")
        qualification=Path(request["qualification_root"])
        require(str(Path(__file__).resolve())==str(qualification/"qualification_operator.py"),"OPERATOR_SELF_PATH")
        require(sys.executable==request["local_environment"]["executable"],"OPERATOR_INTERPRETER")
        receipt["request_identity"]=identity(request_raw);receipt["freeze_identity"]=identity(freeze_raw)
        receipt["source_before"]=snapshot(freeze,receipt,"source_before")
        helper_path=Path(request["source_root"])/"wire_process_cleanup_v2.py"
        require(str(helper_path) in freeze["files"],"OPERATOR_HELPER_BOUND")
        spec=importlib.util.spec_from_file_location("pft_kl_qualification_cleanup",helper_path)
        helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
        require(helper.CLEANUP_SECONDS==5.0 and helper.MAX_CLEANUP_POLLS==1000,"OPERATOR_CLEANUP_BOUND")
        command=[sys.executable,"-I","-B",str(qualification/"run_qualification.py"),
            "--request",str(Path(args.request)),"--request-sha256",args.request_sha256,
            "--freeze",str(Path(args.freeze)),"--freeze-sha256",args.freeze_sha256,"--out",str(out/"controls")]
        receipt["command"]=command
        environment={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","OPENBLAS_NUM_THREADS":"1",
                     "OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1"}
        with (out/"STDOUT.private.txt").open("xb") as stdout,(out/"STDERR.private.txt").open("xb") as stderr:
            child_started=time.monotonic();deadline=child_started+60.0
            receipt["child_supervision_seconds"]=60.0
            receipt["process_start_attempted"]+=1
            process=subprocess.Popen(command,cwd=out,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                                     start_new_session=True,env=environment)
            receipt["process_started"]+=1
            receipt["owned_pid"]=process.pid
            while True:
                waited=os.wait4(process.pid,os.WNOHANG)
                now=time.monotonic()
                if helper.observe_terminal(process,receipt,waited,"normal_poll"):
                    receipt["timed_out"]=now>deadline
                    break
                for name in ("STDOUT.private.txt","STDERR.private.txt"):
                    require((out/name).stat().st_size<=LOG_CAP,"OPERATOR_LOG_CAP")
                if now>=deadline:
                    receipt["timed_out"]=True
                    break
                time.sleep(min(.02,deadline-now))
    except BaseException as error:
        raw="".join(traceback.format_exception(type(error),error,error.__traceback__))
        receipt["errors"].append({"type":type(error).__name__,"message":str(error),
                                 "traceback_prefix":raw[:32768],"traceback_truncated":len(raw)>32768})
        if process is None and receipt["process_start_attempted"]:
            receipt["launch_outcome_unknown"]=True
    finally:
        if helper is not None:
            try:helper.cleanup_child(process,receipt)
            except BaseException as error:
                receipt["errors"].append({"stage":"cleanup","type":type(error).__name__,"message":str(error)})
        else:
            receipt.update(cleanup_attempted=False,cleanup_completed=False,cleanup_errors=[],
                           terminal_unknown=False,child_handle_available=False)
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        if helper is not None:
            try:
                helper.finalize_cost(process,receipt,before,after,
                    time.monotonic()-(child_started if child_started is not None else started))
            except BaseException as error:
                receipt["errors"].append({"stage":"cost","type":type(error).__name__,"message":str(error)})
        if receipt["launch_outcome_unknown"] or (process is not None and not receipt["child_terminal_received"]):
            receipt.update(complete_child_cost_available=False,whole_child_tree_cpu_seconds=None,
                waited_process_peak_rss_kib=None,partial_child_work_may_be_unknown=True)
        elif helper is None:
            receipt.update(complete_child_cost_available=True,whole_child_tree_cpu_seconds=0.0,
                           waited_process_peak_rss_kib=0,whole_child_tree_wall_seconds=0.0)
        try:
            p=out/"controls/CONTROLS.private.json"
            if p.is_file():
                raw=read(p,1048576,receipt,"controls_result")
                result=parse(raw);receipt["result_record"]={"path":str(p),**identity(raw)}
                receipt["child_report_status"]=result.get("status")
                controls=result.get("controls") or {}
                receipt["counts"]={k:controls.get(k) for k in ("groups_planned","case_count","cases_passed",
                    "expected_case_count","exact_case_roster","assertions_attempted","assertions_completed")}
                receipt["child_report_passed"]=result.get("passed") is True
                receipt["child_forbidden"]=result.get("forbidden")
                receipt["child_cli_popen_events"]=result.get("allowed_cli_popen_events")
            else:
                receipt["child_report_passed"]=False
                receipt["missing_result"]=True
        except BaseException as error:
            receipt["errors"].append({"stage":"read_result","type":type(error).__name__,"message":str(error)})
        if freeze is not None:
            try:
                receipt["source_after"]=snapshot(freeze,receipt,"source_after")
                require(receipt["source_before"]==receipt["source_after"],"OPERATOR_SOURCE_CHANGED")
            except BaseException as error:
                receipt["errors"].append({"stage":"source_after","type":type(error).__name__,"message":str(error)})
        receipt["logs"]={}
        for name in ("STDOUT.private.txt","STDERR.private.txt"):
            try:
                path=out/name
                if path.is_file():
                    receipt["logs"][name]=identity(read(path,LOG_CAP,receipt,"logs"))
            except BaseException as error:
                receipt["errors"].append({"stage":"logs","name":name,"type":type(error).__name__,"message":str(error)})
        receipt["passed"]=bool(receipt["child_terminal_received"] and receipt["child_exit_code"]==0
            and not receipt["timed_out"] and receipt.get("cleanup_completed")
            and not receipt.get("cleanup_errors") and not receipt["errors"]
            and receipt.get("child_report_passed") and receipt["source_before"]==receipt["source_after"])
        receipt["status"]="completed_passed" if receipt["passed"] else (
            "terminal_unknown" if receipt.get("terminal_unknown") or receipt["launch_outcome_unknown"] else "completed_failed")
        receipt["operator_cost"]={"self_wall_seconds":time.monotonic()-started,"self_cpu_seconds":time.process_time()-cpu,
            "self_peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "scope":"main entry through collection and source readback, before final receipt serialization/print/exit"}
        receipt["scope"]={"new_finite_qualification_only":True,"old_suite_runs":0,"model_instances":0,
            "forwards":0,"original_npz_decodes":0,"network_or_remote_dispatches":0,
            "synthetic_invalid_source_cli_permitted_once":True,"official_colab_runtime_qualified":False,
            "whole_child_cost_includes_its_reaped_synthetic_cli_do_not_add_it_again":True}
        try:
            raw=(json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
            require(len(raw)<=1048576,"OPERATOR_RECEIPT_CAP")
            with (out/"OPERATOR.private.json").open("xb") as stream:
                require(stream.write(raw)==len(raw),"OPERATOR_RECEIPT_SHORT_WRITE");stream.flush()
            print(json.dumps({"status":receipt["status"],"passed":receipt["passed"],"receipt":identity(raw)},sort_keys=True))
        except BaseException as error:
            print(json.dumps({"status":"receipt_write_failed","type":type(error).__name__,"message":str(error)},sort_keys=True),
                  file=sys.stderr)
            receipt["passed"]=False
    return 0 if receipt["passed"] else 1


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("request","request-sha256","freeze","freeze-sha256","out"):p.add_argument("--"+name,required=True)
    raise SystemExit(main(p.parse_args()))

