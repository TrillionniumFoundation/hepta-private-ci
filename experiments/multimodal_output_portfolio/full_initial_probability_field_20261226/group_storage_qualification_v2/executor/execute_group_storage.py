"""Stdlib supervisor for exactly ten group storage cases under the revised harness; zero model calls."""
import time
ENTERED=time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import write_bytes,write_json,write_all,report_error
from outer_support import copy_members,preserve,record
from natural400_identity import sources,publication,hex_id
from group_storage_success import validate

def main():
    parser=argparse.ArgumentParser()
    for name in ("source","executor","publication","input-binding","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    for name in ("source-manifest","executor-manifest","published-commit",
                 "publication-sha256","input-binding-sha256"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args();source=args.source.resolve();executor=args.executor.resolve()
    out=args.output.resolve();errors=[];error=None;child=None;process=None;science_receipt=None
    validation=None;sf=ef=None;policy=None;created=False;passed=False
    try:
        if out.parent!=source.parent or executor.parent!=source.parent or out in (source,executor):
            raise ValueError("Owned new source/executor/sibling run layout")
        os.umask(0o077);out.mkdir(parents=False,exist_ok=False);created=True
        for pin,n in ((args.published_commit,40),(args.publication_sha256,64),
                      (args.input_binding_sha256,64)):hex_id(pin,n)
        sf=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
        ef=sources(executor,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        plan=json.loads((executor/"EXECUTION_PLAN.json").read_bytes())
        protocol=json.loads((source/"PROTOCOL.json").read_bytes());policy=protocol["resources"]
        if (plan.get("schema")!="hepta.initial-law.group-storage-execution.v2"
            or plan.get("source_manifest_sha256")!=args.source_manifest
            or plan.get("resources")!=policy
            or protocol.get("schema")!="hepta.initial-law.group-storage-protocol.v2"
            or plan.get("science_entry")!="run_group_storage.py"):
            raise ValueError("Same new profile, complete plan and resource identity")
        raw=args.publication.read_bytes()
        write_bytes(out/"PUBLICATION.original.json",raw)
        if len(raw)>262144 or hashlib.sha256(raw).hexdigest()!=args.publication_sha256:
            raise ValueError("Actual publication original")
        pub=publication(out/"PUBLICATION.original.json",args.published_commit,
                        args.source_manifest,args.executor_manifest,source,executor,sf,ef)
        raw=args.input_binding.read_bytes()
        write_bytes(out/"INPUT_BINDING.original.json",raw)
        if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=args.input_binding_sha256:
            raise ValueError("Actual root input binding")
        binding=json.loads(raw)
        if (binding.get("schema")!="hepta.initial-law.group-storage-input.v2"
            or binding.get("source_manifest_sha256")!=args.source_manifest
            or binding.get("source_commit")!=args.published_commit
            or binding.get("execution_authorized") is not True):
            raise ValueError("Root-authorized exact new profile")
        environment=json.loads((source/"ENVIRONMENT_INPUT.json").read_bytes())
        raw_env=Path(environment["environment"]["environment"]["path"]).read_bytes()
        if (len(raw_env)!=environment["environment"]["environment"]["bytes"]
            or hashlib.sha256(raw_env).hexdigest()!=environment["environment"]["environment"]["sha256"]):
            raise ValueError("Previously retained interpreter environment identity")
        python=json.loads(raw_env)["invoked_python"]
        if python!=plan["python"]:raise ValueError("Fixed existing minimal environment interpreter")
        frozen=copy_members(source,out/"source",sf,"SOURCE_MANIFEST.json")
        copy_members(executor,out/"executor",ef,"EXECUTOR_MANIFEST.json")
        command=[python,"-I","-B",str(frozen/"run_group_storage.py"),
            "--source-manifest",args.source_manifest,"--published-commit",args.published_commit,
            "--input-binding",str(out/"INPUT_BINDING.original.json"),
            "--input-binding-sha256",args.input_binding_sha256,"--output",str(out/"science")]
        env=os.environ.copy()
        for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            env[name]="1"
        env["PYTHONDONTWRITEBYTECODE"]="1"
        request={"command":command,"cwd":str(out),"timeout_seconds":policy["child_timeout_seconds"],
            "fixed_env":{k:env[k] for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS",
                "MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","PYTHONDONTWRITEBYTECODE")},
            "actual_publication":pub,"input_binding":record(out/"INPUT_BINDING.original.json"),
            "one_child_only":True,"automatic_retry":False}
        write_json(out/"CHILD_REQUEST.original.json",request)
        timed_out=False;start=time.monotonic()
        with (out/"stdout.original").open("xb") as stdout,(out/"stderr.original").open("xb") as stderr:
            child=subprocess.Popen(command,cwd=out,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
            write_json(out/"CHILD_START.original.json",{"pid":child.pid,"command":command})
            try:exit_code=child.wait(timeout=policy["child_timeout_seconds"])
            except subprocess.TimeoutExpired:
                timed_out=True;os.killpg(child.pid,signal.SIGKILL);exit_code=child.wait()
            finally:
                stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
        process={"exit_code":exit_code,"timed_out":timed_out,"wall_seconds":time.monotonic()-start,
                 "stdout":record(out/"stdout.original"),"stderr":record(out/"stderr.original"),
                 "normal_operator_complete_exit0_separately_required":True}
        write_json(out/"CHILD_PROCESS.original.json",process)
        if exit_code!=0 or timed_out:raise RuntimeError("Original child did not exit successfully")
        science_receipt=json.loads((out/"science.RECEIPT.json").read_bytes())
        archive=science_receipt.get("archive",{})
        if (science_receipt.get("passed") is not True or science_receipt.get("finalization_errors")!=[]
            or archive.get("preservation_passed") is not True or archive.get("within_fixed_cap") is not True
            or archive.get("full_member_sha_and_eof_crc_checked") is not True
            or archive.get("archive_record")!=record(out/"science.original.zip")):
            raise ValueError("Original complete science ZIP and finalization")
        validation=validate(out/"science",protocol,sf,args.source_manifest,args.published_commit,
                            record(out/"INPUT_BINDING.original.json"))
        write_json(out/"READBACK_RETURN_BEFORE_ASSERT.json",validation)
        if validation.get("passed") is not True:raise ValueError("Exact returned qualification gate")
        passed=True
    except BaseException as caught:
        error={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc()}
        if child is not None and child.poll() is None:
            try:os.killpg(child.pid,signal.SIGKILL);child.wait()
            except BaseException as e:report_error(errors,"stop_started_child",e)
        if created:
            try:write_json(out/"FAILURE.json",error)
            except BaseException as e:report_error(errors,"failure_retention",e)
        try:write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e:report_error(errors,"failure_stderr",e)
    finally:
        if created:
            try:
                after_s=sources(source,"SOURCE_MANIFEST.json",args.source_manifest)
                after_e=sources(executor,"EXECUTOR_MANIFEST.json",args.executor_manifest)
                if sf is not None and after_s!=sf:raise ValueError("Published source changed")
                if ef is not None and after_e!=ef:raise ValueError("Published executor changed")
                write_json(out/"SOURCE_AFTER.json",{"science":after_s,"executor":after_e,"unchanged":True})
            except BaseException as e:report_error(errors,"source_after",e)
            try:write_json(out/"OUTER_RESULT.json",{"passed_before_archive":passed,
                "error":error,"finalization_errors":list(errors),"child":process,
                "child_complete_archive":science_receipt,"validation":validation})
            except BaseException as e:report_error(errors,"outer_result",e)
            try:archive=preserve(out,out.parent/(out.name+".original.zip"),256<<20)
            except BaseException as e:
                report_error(errors,"outer_archive",e)
                archive={"preservation_passed":False,"within_fixed_cap":False}
            passed=passed and error is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"]
            receipt={"passed":passed,"archive":archive,"error":error,
                "finalization_errors":list(errors),"total_wall_seconds":time.monotonic()-ENTERED,
                "normal_actual_exit0_complete_durable_logs_separately_required":True}
            try:write_json(out.parent/(out.name+".OUTER_RECEIPT.json"),receipt)
            except BaseException as e:report_error(errors,"outer_receipt",e);passed=False
            try:write_all(1,(json.dumps(receipt,sort_keys=True)+"\n").encode())
            except BaseException as e:report_error(errors,"stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":sys.exit(main())
