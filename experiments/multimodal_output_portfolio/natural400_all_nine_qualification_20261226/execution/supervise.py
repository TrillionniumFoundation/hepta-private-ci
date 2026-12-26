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

LABELS = {"QUALIFICATION_REQUEST":1,"REQUEST":8,"RETURN_BEFORE_ASSERT":5,
          "EXCEPTION_BEFORE_ASSERT":3,"CASE_COMPLETE":8,
          "MATRIX_RETURN_BEFORE_ASSERT":1,"QUALIFICATION_RETURN_BEFORE_ASSERT":1}

def read_child(out, sf, ef, commit, source_sha, executor_sha, plan, runtime_job):
    child = out/"science"
    mf = json.loads((child/"FILE_MANIFEST.json").read_bytes())
    if mf.get("inventory_errors") != []:
        raise ValueError("Complete original inventory required")
    files = mf["files"]
    actual = {str(p.relative_to(child)) for p in child.rglob("*") if p.is_file()}
    if actual != set(files)|{"FILE_MANIFEST.json"}:
        raise ValueError("Exact child original membership")
    for name,wanted in files.items():
        path = child/name
        if not path.resolve(strict=True).is_relative_to(child) or record(path) != wanted:
            raise ValueError("Every retained original must match its manifest")
    def read(name):
        return json.loads((child/name).read_bytes())
    result, process, admission = read("RESULT.json"),read("PROCESS.json"),read("ADMISSION.json")
    qualification = decode(result["qualification"])
    counts = read("ACTUAL_COUNTS.json")
    before, after = read("ENVIRONMENT_BEFORE.json"),read("ENVIRONMENT_AFTER_RETURN_BEFORE_ASSERT.json")
    expected_names = plan["case_names"]
    if (result.get("schema") != "all-nine.pure-qualification.result.v1"
            or result.get("passed") is not True
            or result.get("source_manifest") != source_sha
            or result.get("executor_manifest") != executor_sha
            or result.get("published_commit") != commit
            or qualification.get("counts") != plan["qualification_counts"]
            or qualification.get("expected_counts") != plan["qualification_counts"]
            or qualification.get("case_count") != 8
            or [x["name"] for x in qualification["cases"]] != expected_names
            or any(qualification[k] != 0 for k in ("model_calls","bank_reads","new_metric_evaluations"))
            or any(result[k] != 0 for k in ("model_calls","bank_reads","joint_result_or_eval_reads"))):
        raise ValueError("The entire fixed pure matrix must have returned")
    if (process.get("status") != "PASSED" or process.get("error") is not None
            or process.get("finalization_errors") != []
            or process.get("qualification_attempted") != 1 or process.get("qualification_returned") != 1
            or counts.get("qualification_attempted") != 1 or counts.get("qualification_returned") != 1):
        raise ValueError("Successful complete child finalization required")
    stats = result["record_counts"]
    if (counts["records"] != stats or process["record_counts"] != stats
            or stats["attempted"] != 27 or stats["completed"] != 27
            or stats["labels"] != LABELS or stats["pending"] is not None or stats["closed"] is not True):
        raise ValueError("All attempted records must be completely retained")
    if (before != after or before["identity"] != plan["environment"]
            or before["runtime_job_id"] != runtime_job
            or admission.get("environment") != before
            or admission.get("role") != "eight_pure_selector_fixtures"
            or admission.get("source_manifest") != source_sha
            or admission.get("executor_manifest") != executor_sha
            or admission.get("published_commit") != commit
            or admission.get("source_files") != sf or admission.get("executor_files") != ef
            or admission.get("limits") != plan["resources"]["child_limits"]
            or read("LIMITS_RETURN_BEFORE_ASSERT.json")["actual"] != plan["resources"]["child_limits"]
            or read("SOURCE_AFTER.json") != {"source":sf,"executor":ef,"unchanged":True}):
        raise ValueError("Child source, environment and actual resource binding")
    labels = Counter()
    completed_cases, returned_cases, refused_cases = [],[],[]
    for ordinal,(name,wanted) in enumerate(sorted(stats["files"].items()),1):
        if record(child/"records"/name) != wanted:
            raise ValueError("Typed record manifest identity")
        row = json.loads((child/"records"/name).read_bytes())
        value = decode(row["value"])
        if (row.get("schema") != "all-nine.typed-original.v1"
                or row.get("ordinal") != ordinal or encode(value) != row["value"]):
            raise ValueError("Typed original canonical readback")
        labels[row["label"]] += 1
        if row["label"] == "CASE_COMPLETE": completed_cases.append(value["name"])
        if row["label"] == "RETURN_BEFORE_ASSERT": returned_cases.append(value["case"])
        if row["label"] == "EXCEPTION_BEFORE_ASSERT": refused_cases.append(value["case"])
        if row["label"] in ("MATRIX_RETURN_BEFORE_ASSERT","QUALIFICATION_RETURN_BEFORE_ASSERT"):
            if value != qualification: raise ValueError("Retained complete return differs")
    if (dict(labels) != LABELS or completed_cases != expected_names
            or returned_cases != expected_names[:5] or refused_cases != expected_names[5:]):
        raise ValueError("Every case return or expected refusal must precede completion")
    receipt = json.loads((out/"science.RECEIPT.json").read_bytes())
    archive = out/"science.original.zip"
    if (receipt.get("passed") is not True or receipt.get("finalization_errors") != []
            or receipt.get("process") != process
            or receipt["archive"].get("preservation_passed") is not True
            or receipt["archive"].get("within_fixed_cap") is not True
            or receipt["archive"].get("errors") != []
            or receipt["archive"].get("archive_record") != record(archive)
            or record(archive)["bytes"] > plan["resources"]["child_archive_bytes"]):
        raise ValueError("Successful complete child archive required")
    with zipfile.ZipFile(archive) as saved:
        names = saved.namelist()
        if len(names) != len(set(names)) or set(names) != set(files)|{"FILE_MANIFEST.json"}:
            raise ValueError("Complete unique original ZIP membership")
        for name in names:
            wanted = record(child/name)
            with saved.open(name) as member:
                if stream_record(member) != wanted:
                    raise ValueError("Every ZIP original SHA and EOF CRC must agree")
    return {"passed":True,"source_manifest":source_sha,"executor_manifest":executor_sha,
            "published_commit":commit,"cases":qualification["cases"],
            "counts":qualification["counts"],"complete_original_records":27,
            "complete_payload_members":len(files),"archive":record(archive),
            "full_payload_sha_and_crc":True,"actual_child_success_checked_by_parent":True,
            "model_calls":0,"bank_reads":0,"joint_result_or_eval_reads":0,
            "qualification_or_selector_replay":False}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit",required=True)
    parser.add_argument("--executor-manifest",required=True)
    parser.add_argument("--publication",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    base = here.parent
    source = base/"source"
    out = args.output.resolve()
    if out.parent != base or out.name != "first_qualification_q1":
        raise ValueError("The one new fixed qualification output directory is required")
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
        if plan.get("schema") != "all-nine.pure-qualification.execution.v1":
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
        command = [sys.executable,"-I","-S","-B",str(out/"executor"/"run_qualification.py"),
                   "--source-root",str(out/"source"),"--source-manifest",source_sha,
                   "--executor-manifest",args.executor_manifest,"--commit",args.commit,
                   "--output",str(out/"science")]
        write_json(out/"INTENT.json",{"command":command,"cwd":str(out/"executor"),
            "runtime_job_id":runtime_job,"commit":args.commit,"source_manifest":source_sha,
            "executor_manifest":args.executor_manifest,"publication_record":publication_record,
            "role":"eight_pure_selector_fixtures","environment_variables":{k:os.environ[k]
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
            archive = preserve(out,base/(out.name+".original.zip"),16<<20)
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
