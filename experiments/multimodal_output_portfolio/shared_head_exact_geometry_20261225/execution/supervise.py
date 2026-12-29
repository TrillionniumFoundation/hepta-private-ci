"""Actual bounded one-shot executor. Source publication and each role are separately admitted."""
import time
ENTERED=time.monotonic()
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error,write_all,write_bytes,write_json
from outer_support import checked_manifest,copy_members,preserve,record


def hex_id(value,n):
    if type(value) is not str or re.fullmatch("[0-9a-f]{"+str(n)+"}",value) is None:
        raise ValueError("Actual complete immutable identity required")


def source_publication(path,commit,source_sha,executor_sha,source,here,sf,ef):
    value=json.loads(path.read_bytes())
    wanted_source={**sf,"SOURCE_MANIFEST.json":record(source/"SOURCE_MANIFEST.json")}
    wanted_executor={**ef,"EXECUTOR_MANIFEST.json":record(here/"EXECUTOR_MANIFEST.json")}
    if (value.get("repository")!="TrillionniumFoundation/hepta-private-ci"
            or value.get("commit")!=commit or value.get("publication_verified") is not True
            or value.get("science")!={"manifest_sha256":source_sha,"files":wanted_source}
            or value.get("executor")!={"manifest_sha256":executor_sha,"files":wanted_executor}):
        raise ValueError("Full actual immutable publication differs")
    return record(path)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--role",choices=("qualify","diagnose"),required=True)
    parser.add_argument("--commit",required=True)
    parser.add_argument("--executor-manifest",required=True)
    parser.add_argument("--publication",type=Path,required=True)
    parser.add_argument("--assembly-root",type=Path)
    parser.add_argument("--oracle-archive",type=Path)
    parser.add_argument("--qualification-root",type=Path)
    parser.add_argument("--qualification-manifest")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    os.umask(0o077);root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    child=None;plan=None;policy=None;failure=None;errors=[];passed=False;archive=None
    execution={"child_started":False,"child_terminal":True,"child_returncode":None,
               "timed_out":False,"new_numerical_counts_if_not_returned":None}
    try:
        hex_id(args.commit,40);hex_id(args.executor_manifest,64)
        here=Path(__file__).resolve().parent;source=here.parent
        ef=checked_manifest(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        plan=json.loads((here/"PLAN_FIXED.json").read_bytes())
        sf=checked_manifest(source,"SOURCE_MANIFEST.json",plan["source_manifest"])
        policy=plan["roles"][args.role]
        if args.role=="qualify":
            if any(v is not None for v in (args.assembly_root,args.oracle_archive,
                                          args.qualification_root,args.qualification_manifest)):
                raise ValueError("Pure qualification cannot receive old input paths")
        elif any(v is None for v in (args.assembly_root,args.oracle_archive,
                                     args.qualification_root,args.qualification_manifest)):
            raise ValueError("Selected assembly originals, oracle ZIP and admitted qualification are required")
        pub=source_publication(args.publication,args.commit,plan["source_manifest"],
            args.executor_manifest,source,here,sf,ef)
        write_bytes(root/"PUBLICATION.original.json",args.publication.read_bytes())
        snapshot=copy_members(source,root/"source",sf,"SOURCE_MANIFEST.json")
        copy_members(here,root/"executor",ef,"EXECUTOR_MANIFEST.json")
        command=[plan["python"],"-I","-S","-B",str(snapshot/"run_geometry.py"),
            "--role",args.role,"--source-manifest",plan["source_manifest"],
            "--published-commit",args.commit,"--output",str(root/"science")]
        input_records={}
        if args.role=="diagnose":
            directory=root/"inputs";directory.mkdir()
            assembly=directory/"assembly";assembly.mkdir()
            for name,wanted in plan["inputs"]["assembly_members"].items():
                path=args.assembly_root/name
                if path.is_symlink() or not path.is_file() or path.stat().st_size!=wanted["bytes"]:
                    raise ValueError("Pinned selected assembly ordinary file")
                raw=path.read_bytes()
                import hashlib
                actual={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
                if actual!=wanted:raise ValueError("Fixed assembly original differs: "+name)
                target=assembly/name;target.parent.mkdir(parents=True,exist_ok=True)
                write_bytes(target,raw);input_records[name]=actual
            if args.oracle_archive.is_symlink() or not args.oracle_archive.is_file():
                raise ValueError("Ordinary complete oracle archive")
            actual=record(args.oracle_archive)
            if actual!=plan["inputs"]["oracle_archive"]:raise ValueError("Fixed original oracle ZIP differs")
            target=directory/"oracle_archive.original.zip"
            write_bytes(target,args.oracle_archive.read_bytes());input_records["oracle_archive"]=actual
            command+=["--assembly-root",str(assembly),"--oracle-archive",str(target)]
            hex_id(args.qualification_manifest,64)
            original=args.qualification_root.resolve()
            members=checked_manifest(original,"FILE_MANIFEST.json",args.qualification_manifest)
            if sum(row["bytes"] for row in members.values())>plan["qualification_input_raw_cap"]:
                raise ValueError("Qualification input exceeds fixed raw-byte cap")
            qualified=copy_members(original,root/"qualification_input",members,"FILE_MANIFEST.json")
            command+=["--qualification-root",str(qualified),
                      "--qualification-manifest",args.qualification_manifest]
        env=dict(os.environ)
        for key in plan["thread_variables"]:env[key]="1"
        env["PYTHONDONTWRITEBYTECODE"]="1"
        deadline=ENTERED+policy["outer_deadline_seconds"]
        write_json(root/"OUTER_ADMISSION.json",{"role":args.role,"published_commit":args.commit,
            "source_manifest":plan["source_manifest"],"executor_manifest":args.executor_manifest,
            "publication":pub,"command":command,"inputs":input_records,
            "qualification_manifest":args.qualification_manifest,"policy":policy,
            "source_snapshot_preimport_verified":True,"entry_monotonic":ENTERED,
            "deadline_monotonic":deadline,"automatic_retry":False,
            "execution_profile":"authorized ROG CPU, not a cloud claim"})
        with (root/"stdout.raw").open("xb",buffering=0) as out,(root/"stderr.raw").open("xb",buffering=0) as err:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError("Outer admission budget exhausted before launch")
            child=subprocess.Popen(command,cwd=snapshot,env=env,stdout=out,stderr=err,start_new_session=True)
            launched=time.monotonic()
            execution.update(child_started=True,child_terminal=False,pid=child.pid,launched_monotonic=launched)
            write_json(root/"CHILD_STARTED.json",execution)
            try:child.wait(timeout=min(policy["child_wait_seconds"],max(.001,deadline-time.monotonic())))
            except subprocess.TimeoutExpired:
                execution["timed_out"]=True
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                child.wait(timeout=3)
            execution.update(child_terminal=child.poll() is not None,child_returncode=child.poll(),
                             child_wait_seconds=time.monotonic()-launched)
            out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
        if child.returncode!=0 or execution["timed_out"]:
            raise RuntimeError("First child failed/timed out; no automatic retry")
        sm=record(root/"science/FILE_MANIFEST.json")
        checked_manifest(root/"science","FILE_MANIFEST.json",sm["sha256"])
        result=json.loads((root/"science/data/RESULT.json").read_bytes())
        process=json.loads((root/"science/PROCESS.json").read_bytes())
        admission=json.loads((root/"science/ADMISSION.json").read_bytes())
        manifest=json.loads((root/"science/FILE_MANIFEST.json").read_bytes())
        write_json(root/"CHILD_READBACK_BEFORE_ASSERT.json",
                   {"result":result,"process":process,"admission":admission,"manifest":sm})
        if (result.get("passed") is not True or result.get("role")!=args.role
                or result.get("published_commit")!=args.commit
                or result.get("source_manifest")!=plan["source_manifest"]
                or admission.get("published_commit")!=args.commit
                or admission.get("source_manifest")!=plan["source_manifest"]
                or admission.get("requested_limits")!=policy["child_limits"]
                or admission.get("actual_limits")!=policy["child_limits"]
                or len(admission.get("affinity",[]))!=1 or process.get("status")!="PASSED"
                or process.get("error","missing") is not None or process.get("finalization_errors")!=[]
                or manifest.get("finalization_errors")!=[] or (root/"science/FAILURE.json").exists()):
            raise ValueError("Actual complete outcome/source/limits binding differs")
        if args.role=="qualify":
            if (result.get("fixed_cases")!=20 or result.get("passed_names")!=plan["case_names"]
                    or any(result.get(k)!=0 for k in ("new_coefficient_calls","new_model_calls",
                        "new_oracle_solves","old_input_archive_reads","new_data","new_parameter_updates"))):
                raise ValueError("Fixed pure qualification outcome differs")
        elif (result.get("qualification_manifest")!=args.qualification_manifest
                or result.get("retained_terminal_results_reused")!=18
                or result.get("target_columns")!=104 or result.get("log_requests")!=384
                or result.get("new_model_calls")!=0 or result.get("new_oracle_solves")!=0
                or result.get("historical_old_training_not_replayed") is not True):
            raise ValueError("Fixed diagnostic counts/identity differ")
        execution.update(science_manifest=sm,new_numerical_counts_if_not_returned=result["work_counts"])
        passed=True
    except BaseException as caught:
        passed=False
        failure={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc()}
        try:write_json(root/"OUTER_FAILURE.json",failure)
        except BaseException as e:report_error(errors,"outer_failure",e)
    finally:
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
            except BaseException as e:report_error(errors,"child_stop",e)
        execution.update(child_terminal=child is None or child.poll() is not None,
            child_returncode=None if child is None else child.poll(),role=args.role,
            science_passed=passed,error=failure,automatic_retry=False,
            wall_before_archive_seconds=time.monotonic()-ENTERED,
            parent_IO_and_scheduling_not_hard_realtime=True)
        try:write_json(root/"EXECUTION.json",execution)
        except BaseException as e:report_error(errors,"execution_record",e)
        try:
            cap=(128<<20) if policy is None else policy["archive_cap_bytes"]
            archive=preserve(root,root.parent/(root.name+".original.zip"),cap)
            errors.extend({"stage":"archive/"+x["stage"],"type":x["type"],"message":x["message"]}
                          for x in archive["errors"])
        except BaseException as e:
            report_error(errors,"archive_unexpected",e)
            archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=(passed and failure is None and execution["child_terminal"] and not errors
                and archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt={"passed":passed,"execution":execution,"archive":archive,
                 "finalization_errors":list(errors),"total_wall_seconds":time.monotonic()-ENTERED,
                 "actual_process_exit_still_authoritative":True}
        try:write_json(root.parent/(root.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt_record",e);passed=False
        try:write_all(1,(json.dumps({"passed":passed,"role":args.role,"archive":archive,
            "errors":errors,"total_wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1


if __name__=="__main__":
    sys.exit(main())
