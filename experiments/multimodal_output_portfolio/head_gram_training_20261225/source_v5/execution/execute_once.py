"""One actual source/publication-admitted child; complete original-prefix preservation."""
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


def exact_hex(value,n):
    if type(value) is not str or re.fullmatch("[0-9a-f]{"+str(n)+"}",value) is None:
        raise ValueError("Actual immutable hexadecimal identity is required")


def publication(path,commit,source_manifest,executor_manifest,sf,ef,source,here):
    value=json.loads(path.read_bytes())
    science={**sf,"SOURCE_MANIFEST.json":record(source/"SOURCE_MANIFEST.json")}
    executor={**ef,"EXECUTOR_MANIFEST.json":record(here/"EXECUTOR_MANIFEST.json")}
    if (value.get("repository")!="TrillionniumFoundation/hepta-private-ci"
            or value.get("commit")!=commit or value.get("publication_verified") is not True
            or value.get("science")!={"manifest_sha256":source_manifest,"files":science}
            or value.get("executor")!={"manifest_sha256":executor_manifest,"files":executor}):
        raise ValueError("Complete actual Git publication readback differs")
    return record(path)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--role",choices=("codec","train"),required=True)
    parser.add_argument("--commit",required=True)
    parser.add_argument("--executor-manifest",required=True)
    parser.add_argument("--publication",type=Path,required=True)
    parser.add_argument("--head-archive",type=Path)
    parser.add_argument("--gram-archive",type=Path)
    parser.add_argument("--prior-serialization-outer",type=Path)
    parser.add_argument("--prior-assembly-outer",type=Path)
    parser.add_argument("--codec-root",type=Path)
    parser.add_argument("--codec-manifest")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    os.umask(0o077)
    root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    process=None;failure=None;errors=[];passed=False;plan=None;preservation=None
    execution={"child_started":False,"child_terminal":True,"child_returncode":None,
               "scientific_counts_when_not_returned":None}
    try:
        exact_hex(args.commit,40);exact_hex(args.executor_manifest,64)
        here=Path(__file__).resolve().parent;source=here.parent
        ef=checked_manifest(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        plan=json.loads((here/"PLAN_FIXED.json").read_bytes())
        sf=checked_manifest(source,"SOURCE_MANIFEST.json",plan["source_manifest"])
        policy=plan["roles"][args.role]
        inherited=json.loads((source/"INHERITED_V3.json").read_bytes())
        if args.role=="codec":
            if any(v is not None for v in (args.head_archive,args.gram_archive,
                    args.prior_serialization_outer,args.prior_assembly_outer,
                    args.codec_root,args.codec_manifest)):
                raise ValueError("Codec qualification reads no previous originals or scientific inputs")
        elif any(v is None for v in (args.head_archive,args.gram_archive,
                args.prior_serialization_outer,args.prior_assembly_outer,
                args.codec_root,args.codec_manifest)):
            raise ValueError("Training requires new codec gate and both pinned v3 originals")
        proof=publication(args.publication,args.commit,plan["source_manifest"],
                          args.executor_manifest,sf,ef,source,here)
        write_bytes(root/"PUBLICATION.original.json",args.publication.read_bytes())
        snapshot=copy_members(source,root/"source",sf,"SOURCE_MANIFEST.json")
        copy_members(here,root/"executor",ef,"EXECUTOR_MANIFEST.json")
        entry="run_gram_codec.py" if args.role=="codec" else "run_gram_training.py"
        flags=["-I","-B"]
        command=[plan["python"],*flags,str(snapshot/entry),
            "--role",args.role,"--output",str(root/"science"),
            "--source-manifest",plan["source_manifest"],"--source-commit",args.commit]
        inherited_readbacks={}
        if args.role=="train":
            inputs=root/"inputs";inputs.mkdir()
            for key,path in (("head_archive",args.head_archive),("gram_archive",args.gram_archive)):
                if record(path)!=plan["inputs"][key]:
                    raise ValueError("The complete retained original archive differs: "+key)
                write_bytes(inputs/(key+".original.zip"),path.read_bytes())
            command+=["--head-archive",str(inputs/"head_archive.original.zip"),
                      "--gram-archive",str(inputs/"gram_archive.original.zip")]
            for role,path,flag in (("serialization",args.prior_serialization_outer,"--prior-serialization-outer"),
                                   ("assembly",args.prior_assembly_outer,"--prior-assembly-outer")):
                previous=path.resolve();wanted=inherited[role]
                old_files=checked_manifest(previous,"FILE_MANIFEST.json",wanted["outer_manifest"])
                copied=copy_members(previous,root/("inherited_v3_"+role),old_files,"FILE_MANIFEST.json")
                inherited_readbacks[role]={"outer_manifest":wanted["outer_manifest"],
                    "science_manifest":wanted["science_manifest"],"payloads":len(old_files)}
                command+=[flag,str(copied)]
            exact_hex(args.codec_manifest,64)
            previous=args.codec_root.resolve()
            qc=checked_manifest(previous,"FILE_MANIFEST.json",args.codec_manifest)
            copied=copy_members(previous,root/"codec_input",qc,"FILE_MANIFEST.json")
            command+=["--codec-root",str(copied),"--codec-manifest",args.codec_manifest]
        environment=dict(os.environ)
        for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            environment[key]="1"
        environment["PYTHONDONTWRITEBYTECODE"]="1"
        deadline=ENTERED+policy["outer_deadline_seconds"]
        write_json(root/"OUTER_ADMISSION.json",{"source_commit":args.commit,
            "source_manifest":plan["source_manifest"],"executor_manifest":args.executor_manifest,
            "role":args.role,"publication":proof,"command":command,
            "source_snapshot_checked":True,"original_inputs":{} if args.role=="codec" else plan["inputs"],
            "codec_qualification_manifest":args.codec_manifest,
            "inherited_v3_inputs":inherited_readbacks,
            "no_old_qualification_replays":True,
            "entry_monotonic":ENTERED,"deadline_monotonic":deadline,"policy":policy,
            "automatic_retry":False,"deployment":"explicit local ROG CPU, not cloud"})
        with (root/"stdout.raw").open("xb",buffering=0) as stdout,(root/"stderr.raw").open("xb",buffering=0) as stderr:
            remaining=deadline-time.monotonic()
            if remaining<=0:
                raise TimeoutError("Admission exhausted the fixed budget; no child was launched")
            process=subprocess.Popen(command,cwd=snapshot,env=environment,
                stdout=stdout,stderr=stderr,start_new_session=True)
            launched=time.monotonic()
            execution.update(child_started=True,child_terminal=False,pid=process.pid,
                             child_started_monotonic=launched,timed_out=False)
            write_json(root/"CHILD_STARTED.json",execution)
            try:
                process.wait(timeout=min(policy["child_wait_seconds"],max(.001,deadline-time.monotonic())))
            except subprocess.TimeoutExpired:
                execution["timed_out"]=True
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.wait(timeout=3)
            execution.update(child_terminal=process.poll() is not None,child_returncode=process.poll(),
                child_wait_wall_seconds=time.monotonic()-launched)
            stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno())
        if process.returncode!=0 or execution["timed_out"]:
            raise RuntimeError("Unique child failed/timed out; this version is not retried")
        manifest_identity=record(root/"science/FILE_MANIFEST.json")
        checked_manifest(root/"science","FILE_MANIFEST.json",manifest_identity["sha256"])
        result=json.loads((root/"science/data/RESULT.json").read_bytes())
        child=json.loads((root/"science/PROCESS.json").read_bytes())
        admission=json.loads((root/"science/ADMISSION.json").read_bytes())
        manifest=json.loads((root/"science/FILE_MANIFEST.json").read_bytes())
        write_json(root/"CHILD_READBACK.json",{"result":result,"process":child,
            "admission":admission,"manifest":manifest_identity})
        if (result.get("passed") is not True or result.get("role")!=args.role
                or result.get("source_manifest")!=plan["source_manifest"]
                or result.get("source_commit")!=args.commit or child.get("status")!="PASSED"
                or child.get("finalization_errors")!=[] or manifest.get("finalization_errors")!=[]
                or admission.get("actual_limits")!=policy["child_limits"]
                or admission.get("requested_limits")!=policy["child_limits"]
                or len(admission.get("affinity",[]))!=1 or (root/"science/FAILURE.json").exists()):
            raise ValueError("The complete successful source/resources/result binding differs")
        if args.role=="codec":
            if (result.get("fixed_cases")!=policy["fixed_cases"]
                    or result.get("passed_names")!=policy["case_names"]
                    or result.get("synthetic_Work_refusal_attempts")!=1
                    or result.get("completed_QP_arithmetic_operations")!=0
                    or result.get("codec_environment")!=admission.get("codec_environment")
                    or any(result.get(k)!=0 for k in ("new_QP_solves","new_model_calls",
                            "old_input_reads","new_parameter_updates","old_qualification_replays"))):
                raise ValueError("Actual fixed codec/IO outcome differs")
            execution["scientific_counts_when_not_returned"]={"codec_cases":policy["fixed_cases"],
                "new_QP_solves":0,"new_model_calls":0,"old_input_reads":0,"old_qualification_replays":0}
        else:
            final_qp=json.loads((root/"science/QP_FINAL_COUNTERS.json").read_bytes())
            write_json(root/"QP_FINAL_READBACK.json",final_qp)
            storage=final_qp.get("qp_frame_storage",{})
            sc=storage.get("counts",{});channels=storage.get("channels",{})
            if (result["qp"]["work_counts"]["columns_completed"]!=1344
                    or result["qp"]["work_counts"]["columns_failed"]!=0
                    or result["qp"]["completed_head_consumers"]!=32
                    or result["qp"]["completed_head_solves"]!=32
                    or result.get("codec_qualification_manifest")!=args.codec_manifest
                    or result.get("previous_qualification_replays")!=0
                    or final_qp.get("work_counts")!=result["qp"]["work_counts"]
                    or final_qp.get("role_log",{}).get("close_succeeded") is not True
                    or final_qp.get("close_errors")!=[] or final_qp.get("storage_integrity_success") is not True
                    or storage.get("poisoned") is not False or storage.get("first_failure") is not None
                    or storage.get("limits")!=plan["qp_frame_limits"]
                    or any(type(sc.get(k)) is not int or sc[k]<0 for k in (
                        "records_attempted","records_completed","logical_bytes_generated",
                        "logical_bytes_completed","physical_bytes_reserved","physical_bytes_verified",
                        "write_bytes_returned"))
                    or sc.get("records_attempted")!=sc.get("records_completed")
                    or sc.get("logical_bytes_generated")!=sc.get("logical_bytes_completed")
                    or sc.get("physical_bytes_reserved")!=sc.get("physical_bytes_verified")
                    or sc.get("write_bytes_returned")!=sc.get("physical_bytes_verified")
                    or len(channels)!=33
                    or any(c.get("close_succeeded") is not True or c.get("close_errors")!=[]
                           or c.get("size_observation_error") is not None
                           or c.get("actual_file_bytes_observed")!=c.get("physical_bytes_verified")
                           for c in channels.values())
                    or result["candidate_forward_evaluations"]!=96):
                raise ValueError("Actual fixed training counts/frame completeness differ")
            execution["scientific_counts_when_not_returned"]={"physics":result["counts"],"qp":final_qp}
        execution["science_manifest"]=manifest_identity
        passed=True
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:write_json(root/"OUTER_FAILURE.json",failure)
        except BaseException as e:report_error(errors,"outer_failure",e)
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=3)
            except BaseException as e:report_error(errors,"child_stop",e)
        execution.update(child_terminal=process is None or process.poll() is not None,
            child_returncode=None if process is None else process.poll(),
            role=args.role,science_passed=passed,error=failure,automatic_retry=False,
            wall_before_archive_seconds=time.monotonic()-ENTERED,
            parent_IO_and_scheduler_not_hard_realtime=True)
        try:write_json(root/"EXECUTION.json",execution)
        except BaseException as e:report_error(errors,"execution_record",e)
        try:
            cap=(512<<20) if plan is None else plan["roles"][args.role]["archive_cap_bytes"]
            preservation=preserve(root,root.parent/(root.name+".original.zip"),cap)
            errors.extend({"stage":"archive/"+e["stage"],"type":e["type"],"message":e["message"]}
                          for e in preservation["errors"])
        except BaseException as e:
            report_error(errors,"archive_unexpected",e)
            preservation={"preservation_passed":False,"within_fixed_cap":False}
        passed=(passed and failure is None and execution["child_terminal"] and not errors
                and preservation["preservation_passed"] and preservation["within_fixed_cap"])
        receipt={"passed":passed,"execution":execution,"archive":preservation,
            "finalization_errors":list(errors),"total_wall_seconds":time.monotonic()-ENTERED,
            "actual_authoritative_exit_zero_required":True}
        try:write_json(root.parent/(root.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt_record",e);passed=False
        try:write_all(1,(json.dumps({"passed":passed,"role":args.role,"archive":preservation,
            "errors":errors,"total_wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1


if __name__=="__main__":
    sys.exit(main())
