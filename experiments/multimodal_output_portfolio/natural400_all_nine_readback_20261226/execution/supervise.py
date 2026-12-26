"""One normal durable-host child; success requires actual exit and complete originals."""
import time
ENTERED = time.monotonic()
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import traceback
import zipfile
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error, write_all, write_bytes, write_json
from outer_support import copy_members, preserve, record, stream_record
from natural400_identity import sources, publication
from selector_store import decode, encode

def read_child(out,sf,ef,commit,source_sha,executor_sha,plan,runtime_job):
    child=out/"science"
    mf=json.loads((child/"FILE_MANIFEST.json").read_bytes())
    if mf.get("inventory_errors")!=[]:raise ValueError("Complete new original inventory")
    files=mf["files"]
    actual={str(p.relative_to(child)) for p in child.rglob("*") if p.is_file()}
    if actual!=set(files)|{"FILE_MANIFEST.json"}:raise ValueError("Exact new original membership")
    for name,wanted in files.items():
        path=child/name
        if not path.resolve(strict=True).is_relative_to(child) or record(path)!=wanted:
            raise ValueError("Every new retained original must match")
    def read(name):return json.loads((child/name).read_bytes())
    result,process,admission=read("RESULT.json"),read("PROCESS.json"),read("ADMISSION.json")
    pure=decode(result["qualification"]);integration=decode(result["integration"])
    counts=read("ACTUAL_COUNTS.json")
    before,after=read("ENVIRONMENT_BEFORE.json"),read("ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json")
    if (result.get("schema")!="all-nine.actual-train-only-readback.result.v1"
        or result.get("passed") is not True or result.get("source_manifest")!=source_sha
        or result.get("executor_manifest")!=executor_sha or result.get("published_commit")!=commit
        or pure.get("passed") is not True or pure.get("actual_counts")!=plan["qualification_counts"]
        or [r["case"] for r in pure["cases"]]!=plan["case_names"]
        or any(r["passed"] is not True for r in pure["cases"])
        or integration.get("passed") is not True or integration.get("new_selector_calls")!=1
        or integration.get("full_checkpoint_word_admissions")!=6
        or any(result.get(k)!=0 for k in ("new_model_calls","bank_reads","eval_metric_or_payload_reads"))
        or result.get("original_RESULT_or_NPZ_changed") is not False
        or result.get("actual_deployment_executed") is not False
        or result.get("training_checkpoint_unchanged") is not True):
        raise ValueError("Complete fixed new parser gates and read-only integration")
    roles={"qualification":1,"integration":1}
    if (process.get("status")!="PASSED" or process.get("error","missing") is not None
        or process.get("finalization_errors")!=[] or process.get("attempted")!=roles
        or process.get("returned")!=roles or counts.get("attempted")!=roles or counts.get("returned")!=roles):
        raise ValueError("Actual complete child finalization")
    stats=result["record_counts"]
    if (counts["records"]!=stats or process["record_counts"]!=stats
        or stats["attempted"]!=stats["completed"] or not 1<=stats["completed"]<=512
        or stats["pending"] is not None or stats["closed"] is not True or stats["bytes"]>48<<20):
        raise ValueError("Every attempted evidence record must be complete")
    if (before!=after or before["identity"]!=plan["environment"] or before["runtime_job_id"]!=runtime_job
        or admission.get("environment")!=before
        or admission.get("role")!="four_parser_groups_then_original_train_only_all_nine"
        or admission.get("source_manifest")!=source_sha or admission.get("executor_manifest")!=executor_sha
        or admission.get("published_commit")!=commit or admission.get("source_files")!=sf
        or admission.get("executor_files")!=ef or admission.get("limits")!=plan["resources"]["child_limits"]
        or read("LIMITS_RETURN_BEFORE_ASSERT.json")["actual"]!=plan["resources"]["child_limits"]
        or read("SOURCE_AFTER.json")!={"source":sf,"executor":ef,"unchanged":True}):
        raise ValueError("Actual source/environment/resource identity")
    labels=Counter();case_rows=[];selector_returns=0;integration_returns=0
    event_names=sorted(name for name in files if name.startswith("records/events/"))
    def refs(value):
        if type(value) is dict:
            if set(value)=={"original_bytes_file","bytes","sha256"}:
                name="records/"+value["original_bytes_file"]
                if files.get(name)!={k:value[k] for k in ("bytes","sha256")}:
                    raise ValueError("Complete raw evidence reference")
            else:
                for item in value.values():refs(item)
        elif type(value) in (tuple,list):
            for item in value:refs(item)
    for ordinal,name in enumerate(event_names,1):
        row=read(name);value=decode(row["value"])
        if (row.get("schema")!="natural400.all-nine.readback-original.v1"
            or row.get("ordinal")!=ordinal or encode(value)!=row["value"]):
            raise ValueError("Canonical complete event originals")
        refs(value);labels[row["label"]]+=1
        if row["label"]=="pure_group_return_before_assert":case_rows.append(value)
        if row["label"]=="selector_return_before_assert":
            if value!=integration["unchanged_selector_return"]:raise ValueError("Saved selector return")
            selector_returns+=1
        if row["label"] in ("complete_readonly_integration_return_before_assert","integration_return_before_assert"):
            if value!=integration:raise ValueError("Saved integration complete return")
            integration_returns+=1
        if row["label"] in ("pure_qualification_return_before_assert","qualification_return_before_assert"):
            if value!=pure:raise ValueError("Saved pure qualification complete return")
    if (dict(labels)!=stats["labels"] or len(event_names)!=stats["completed"]
        or tuple(case_rows)!=pure["cases"]
        or selector_returns!=1 or integration_returns!=2):
        raise ValueError("Every new complete return must remain in originals")
    selected=integration["unchanged_selector_return"]
    if (result["selected_index"]!=selected["selected_index"] or result["selected_owner"]!=selected["selected_owner"]
        or selected["ndu_delta_from_old_submenu"]<0 or selected["exact_reported_F64_CE_feasible"] is not True):
        raise ValueError("Original finite-menu selection conclusion")
    receipt=json.loads((out/"science.RECEIPT.json").read_bytes());archive=out/"science.original.zip"
    if (receipt.get("passed") is not True or receipt.get("finalization_errors")!=[]
        or receipt.get("process")!=process or receipt["archive"].get("preservation_passed") is not True
        or receipt["archive"].get("within_fixed_cap") is not True or receipt["archive"].get("errors")!=[]
        or receipt["archive"].get("archive_record")!=record(archive)
        or record(archive)["bytes"]>plan["resources"]["child_archive_bytes"]):
        raise ValueError("Complete new child original archive")
    with zipfile.ZipFile(archive) as saved:
        names=saved.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(files)|{"FILE_MANIFEST.json"}:
            raise ValueError("Unique complete new ZIP membership")
        for name in names:
            with saved.open(name) as member:
                if stream_record(member)!=record(child/name):raise ValueError("Every new original SHA/EOF CRC")
    return {"passed":True,"source_manifest":source_sha,"executor_manifest":executor_sha,
        "published_commit":commit,"qualification_counts":pure["actual_counts"],
        "complete_evidence_events":stats["completed"],"selected_index":selected["selected_index"],
        "selected_owner":selected["selected_owner"],"new_selector_calls":1,"original_checkpoint_reads":6,
        "archive":record(archive),"full_new_payload_sha_and_crc":True,
        "actual_child_success_checked_by_parent":True,"new_models":0,"eval_metric_or_payload_reads":0,
        "qualification_or_selector_replay":False}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit",required=True)
    parser.add_argument("--executor-manifest",required=True)
    parser.add_argument("--publication",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--binding",type=Path,required=True)
    parser.add_argument("--binding-bytes",type=int,required=True)
    parser.add_argument("--binding-sha256",required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    base = here.parent
    source = base/"source"
    out = args.output.resolve()
    if out.parent != base or out.name != "first_readback_q1":
        raise ValueError("The one fixed readback output directory is required")
    os.umask(0o077)
    out.mkdir(exist_ok=False)
    process = None
    child_exit = None
    timed_out = False
    passed = False
    failure = None
    errors = []
    launched = False
    plan = None
    archive = None
    source_sha = None
    runtime_job = os.environ.get("HEPTA_RUNTIME_JOB_ID")
    try:
        if (type(runtime_job) is not str
                or re.fullmatch("[0-9a-f]{1,32}-[0-9a-f]{1,8}-[0-9a-f]{1,16}",runtime_job) is None):
            raise ValueError("Only the existing normal durable h_process_start contract")
        ef = sources(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        plan = json.loads((here/"PLAN_FIXED.json").read_bytes())
        if plan.get("schema") != "all-nine.actual-train-only-readback.execution.v1":
            raise ValueError("Frozen execution plan")
        source_sha = plan["source_manifest"]
        sf = sources(source,"SOURCE_MANIFEST.json",source_sha)
        publication_record = publication(args.publication,args.commit,source_sha,args.executor_manifest,
                                         source,here,sf,ef)
        if (str(Path(sys.executable).resolve()) != plan["environment"]["python"]["path"]
                or record(Path(sys.executable).resolve()) !=
                    {k:plan["environment"]["python"][k] for k in ("bytes","sha256")}
                or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
                or os.environ.get("PYTHONDONTWRITEBYTECODE") != "1"
                or any(os.environ.get(k) != "1" for k in plan["thread_variables"])
                or os.getpriority(os.PRIO_PROCESS,0) != 15):
            raise ValueError("Frozen actual parent executable and isolated resource profile")
        requested = plan["resources"]["outer_limits"]
        for name,value in requested.items():
            resource.setrlimit(getattr(resource,name),tuple(value))
        limits = {name:list(resource.getrlimit(getattr(resource,name))) for name in requested}
        write_json(out/"LIMITS_RETURN_BEFORE_ASSERT.json",{"requested":requested,"actual":limits})
        if limits != requested:
            raise ValueError("Actual outer limits differ")
        copy_members(source,out/"source",sf,"SOURCE_MANIFEST.json")
        copy_members(here,out/"executor",ef,"EXECUTOR_MANIFEST.json")
        write_bytes(out/"PUBLICATION.json",args.publication.read_bytes())
        if (sources(out/"source","SOURCE_MANIFEST.json",source_sha) != sf
                or sources(out/"executor","EXECUTOR_MANIFEST.json",args.executor_manifest) != ef):
            raise ValueError("Executed immutable source snapshots differ")
        binding_record={"bytes":args.binding_bytes,"sha256":args.binding_sha256}
        if (type(args.binding_bytes) is not int or not 0<args.binding_bytes<=262144
                or record(args.binding)!=binding_record):
            raise ValueError("Root-authored original-input binding identity")
        write_bytes(out/"INPUT_BINDING.original.json",args.binding.read_bytes())
        write_json(out/"INPUT_BINDING_RECORD.json",binding_record)
        command = [sys.executable,"-I","-S","-B",str(out/"executor"/"run_readback.py"),
                   "--source-root",str(out/"source"),"--source-manifest",source_sha,
                   "--executor-manifest",args.executor_manifest,"--commit",args.commit,
                   "--output",str(out/"science"),"--binding",str(args.binding),
                   "--binding-bytes",str(args.binding_bytes),"--binding-sha256",args.binding_sha256]
        write_json(out/"INTENT.json",{"command":command,"cwd":str(out/"executor"),
            "runtime_job_id":runtime_job,"commit":args.commit,"source_manifest":source_sha,
            "executor_manifest":args.executor_manifest,"publication_record":publication_record,
            "role":"four_parser_groups_then_original_train_only_all_nine","environment_variables":{k:os.environ[k]
                for k in [*plan["thread_variables"],"PYTHONDONTWRITEBYTECODE"]},
            "child_wait_seconds":plan["resources"]["child_wait_seconds"],
            "outer_deadline_seconds":plan["resources"]["outer_deadline_seconds"],
            "automatic_retry":False,"one_logical_child_only":True})
        with (out/"stdout.raw").open("xb",buffering=0) as stdout, (out/"stderr.raw").open("xb",buffering=0) as stderr:
            remaining = ENTERED+plan["resources"]["outer_deadline_seconds"]-time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Outer deadline before child launch")
            process = subprocess.Popen(command,cwd=out/"executor",env=os.environ.copy(),
                                       stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                                       start_new_session=True)
            launched = True
            try:
                process.wait(timeout=min(plan["resources"]["child_wait_seconds"],remaining))
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid,signal.SIGKILL)
                process.wait(timeout=3)
            finally:
                child_exit = process.poll()
                os.fsync(stdout.fileno())
                os.fsync(stderr.fileno())
        write_json(out/"CHILD_TERMINAL_RETURN_BEFORE_ASSERT.json",
                   {"launched":launched,"returncode":child_exit,"timed_out":timed_out,
                    "stdout":record(out/"stdout.raw"),"stderr":record(out/"stderr.raw")})
        if timed_out or child_exit != 0:
            raise RuntimeError("The unique child did not finish with exit zero")
        checked = read_child(out,sf,ef,args.commit,source_sha,args.executor_manifest,plan,runtime_job)
        write_json(out/"CHILD_READBACK_RETURN_BEFORE_ASSERT.json",checked)
        passed = True
    except BaseException as caught:
        passed = False
        failure = {"type":type(caught).__name__,"message":str(caught),
                   "traceback":traceback.format_exc(),"child_launched":launched,
                   "child_returncode":child_exit,"timed_out":timed_out}
        try: write_json(out/"OUTER_FAILURE.json",failure)
        except BaseException as e: report_error(errors,"outer_failure_record",e)
        try: write_all(2,(failure["traceback"]+"\n").encode())
        except BaseException as e: report_error(errors,"outer_failure_stderr",e)
    finally:
        if process is not None:
            try:
                if process.poll() is None:
                    os.killpg(process.pid,signal.SIGKILL)
                    process.wait(timeout=3)
                child_exit = process.returncode
            except BaseException as e: report_error(errors,"child_group_finalization",e)
        try:
            write_json(out/"EXECUTION.json",{"passed_before_archive":passed,
                "source_manifest":source_sha,"executor_manifest":args.executor_manifest,
                "published_commit":args.commit,"runtime_job_id":runtime_job,
                "child_launched":launched,"child_exit_code":child_exit,
                "child_timed_out":timed_out,"error":failure,"finalization_errors":list(errors),
                "wall_before_archive":time.monotonic()-ENTERED,
                "automatic_retry":False,"normal_h_terminal_remains_authoritative":True})
        except BaseException as e: report_error(errors,"outer_execution_record",e)
        try:
            archive = preserve(out,base/(out.name+".original.zip"),128<<20)
            errors.extend(archive["errors"])
        except BaseException as e:
            report_error(errors,"outer_archive",e)
            archive = {"preservation_passed":False,"within_fixed_cap":False}
        passed = (passed and failure is None and not errors and child_exit == 0
                  and not timed_out and archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt = {"passed":passed,"published_commit":args.commit,"source_manifest":source_sha,
                   "executor_manifest":args.executor_manifest,"runtime_job_id":runtime_job,
                   "child_exit_code":child_exit,"child_timed_out":timed_out,
                   "archive":archive,"finalization_errors":list(errors),
                   "total_wall":time.monotonic()-ENTERED,
                   "actual_normal_h_exit_and_durable_logs_required":True}
        try: write_json(base/(out.name+".RECEIPT.json"),receipt)
        except BaseException as e: report_error(errors,"outer_receipt",e);passed=False
        try: write_all(1,(json.dumps(receipt,sort_keys=True)+"\n").encode())
        except BaseException as e: report_error(errors,"outer_completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__ == "__main__":
    sys.exit(main())
