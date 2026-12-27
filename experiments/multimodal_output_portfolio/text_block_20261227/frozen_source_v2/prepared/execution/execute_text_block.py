"""One normal durable job, one child, and complete success/failure preservation."""
import time
ENTERED=time.monotonic()
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from actor72_io import read,record,save,write,manifest,copy_members,preserve,write_all,error_row,identity
from tb2_success import validate


def _hex(s,n):
    if type(s) is not str or re.fullmatch("[0-9a-f]{%d}"%n,s) is None:
        raise ValueError("Complete actual lowercase published identity")


def publication(raw,args,protocol):
    p=json.loads(raw)
    required=("source_full_readback_passed","original_owner_success_verified",
        "original_encoder_success_verified","cohort_exposure_and_exclusion_verified",
        "all_public_input_words_staged_verified","target_preparation_io_disclosed",
        "environment_discovery_verified","native_binary_previous_success_verified",
        "strict_actual_hard_acceptance_independent")
    keys={"schema","commit","tree","source_manifest_sha256","executor_manifest_sha256",
        "authorize_once","cohort_binding_sha256","environment_discovery_sha256",
        "new_compile_runs","automatic_retry","automatic_adoption",*required}
    if type(p) is not dict or set(p)!=keys:raise ValueError("Exact new scientific publication schema")
    _hex(p["tree"],40)
    if (p["schema"]!="ndu.text-block.publication.v2" or p["commit"]!=args.published_commit
        or p["source_manifest_sha256"]!=args.source_manifest or p["executor_manifest_sha256"]!=args.executor_manifest
        or p["authorize_once"]!="first_t_block_q1" or p["cohort_binding_sha256"]!=args.cohort_binding_sha256
        or p["environment_discovery_sha256"]!=protocol["environment_discovery_sha256"]
        or any(p[n] is not True for n in required) or p["new_compile_runs"]!=0
        or p["automatic_retry"] is not False or p["automatic_adoption"] is not False):
        raise ValueError("Root-reviewed once-only T source, cohort and scientific authority")
    return p


def main():
    ap=argparse.ArgumentParser()
    for n in ("source","executor","output","publication","cohort-binding"):
        ap.add_argument("--"+n,type=Path,required=True)
    for n in ("source-manifest","executor-manifest","published-commit","publication-sha256","cohort-binding-sha256"):
        ap.add_argument("--"+n,required=True)
    args=ap.parse_args(); source=args.source; executor=args.executor; out=args.output
    root=source.parent; sf=ef=None; created=False; child=None
    errors=[]; failure=None; passed=False; process=receipt=checked=None; policy=None
    try:
        if (not all(p.is_absolute() for p in (source,executor,out,args.publication,args.cohort_binding))
                or source.name!="source" or executor!=root/"execution" or out!=root/"first_t_block_q1"
                or args.publication!=root/"ROOT_ACTUAL_PUBLICATION.json"
                or args.cohort_binding!=root/"ROOT_COHORT_INPUT_BINDING.json"
                or any(p.is_symlink() for p in (source,executor,out,root))):
            raise ValueError("Exact independent create-only profile and fixed output")
        os.umask(0o077); out.mkdir(parents=False,exist_ok=False); created=True
        for value,n in ((args.published_commit,40),(args.source_manifest,64),
                        (args.executor_manifest,64),(args.publication_sha256,64),(args.cohort_binding_sha256,64)): _hex(value,n)
        sf=manifest(source,"SOURCE_MANIFEST.json",args.source_manifest)
        ef=manifest(executor,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        protocol=json.loads(read(source/"PROTOCOL.json",1<<20))
        plan=json.loads(read(executor/"PLAN.json",1<<20)); policy=protocol["resources"]
        if (protocol["schema"]!="ndu.text-block.protocol.v2" or plan["schema"]!="ndu.text-block.execution.v2"
                or plan["source_manifest_sha256"]!=args.source_manifest or plan["profile_root"]!=str(root)
                or plan["resources"]!=policy or plan["science_entry"]!="runner/run_text_block.py"):
            raise ValueError("Published source/execution/resource contract")
        raw=read(args.publication,65536); write(out/"PUBLICATION.original.json",raw)
        if identity(raw)["sha256"]!=args.publication_sha256: raise ValueError("Original publication words")
        pub=publication(raw,args,protocol)
        cohort=read(args.cohort_binding,65536)
        if identity(cohort)["sha256"]!=args.cohort_binding_sha256:
            raise ValueError("Complete root-staged input and private-target commitment binding")
        write(out/"COHORT_BINDING.original.json",cohort)
        cohort_value=json.loads(cohort)
        if cohort_value.get("source_manifest_sha256")!=args.source_manifest:
            raise ValueError("Actual cohort binding belongs to this complete new source")
        prep=cohort_value["operator_preparation"]; prep_pin=prep["record"]
        prep_raw=read(Path(prep_pin["path"]),2<<20,{k:prep_pin[k] for k in ("bytes","sha256")})
        write(out/"OPERATOR_PREPARATION.original.json",prep_raw)
        # Cross-host copying reads targets outside this experiment's scientific
        # gate. The actual operator ledger is retained, never labelled zero.
        if (prep["scope"]!="outside_scientific_target_gate" or prep["target_values_used_for_selection"] is not False
            or type(prep["target_payload_reads"]) is not int or prep["target_payload_reads"]<8
            or type(prep["target_descriptor_reads"]) is not int or prep["target_descriptor_reads"]<2):
            raise ValueError("Explicit and separate original-target staging I/O")
        disk=shutil.disk_usage(out)
        save(out/"OUTER_ADMISSION.json",{"free_bytes":disk.free,"minimum_free_bytes":policy["minimum_free_disk_bytes"],
            "publication":pub,"scientific_child_started":False,"normal_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID")})
        if disk.free<policy["minimum_free_disk_bytes"]: raise ValueError("Fixed4GiB reserve; no automatic retry")
        discovery=json.loads(read(source/"bindings/SCIPY_ENVIRONMENT_DISCOVERY.original.json",2<<20))
        python=discovery["python_executable"]
        if python["path"]!="/usr/bin/python3.14" or record(Path(python["path"]),64<<20)!={k:python[k] for k in ("bytes","sha256")}:
            raise ValueError("Already-installed and discovered ROG interpreter")
        frozen=copy_members(source,out/"source",sf,"SOURCE_MANIFEST.json")
        copy_members(executor,out/"execution",ef,"EXECUTOR_MANIFEST.json")
        origin=json.loads(read(source/"bindings/NATIVE_ORIGIN.json",65536))
        original=origin["binding"]; binary=Path(original["binary_path"])
        pin={"bytes":origin["binary_bytes"],"sha256":original["binary_sha256"]}
        raw_binary=read(binary,16<<20,pin)
        save(out/"NATIVE_ORIGIN_RETURN_BEFORE_ASSERT.json",{"original_binding":original,
            "original_file":record(binary,16<<20),"new_compile_runs":0,"one_source_copy":True})
        native_path=out/"ndu-finite-law-numeric"
        if write(native_path,raw_binary)!=pin: raise ValueError("Complete binary copy identity")
        os.chmod(native_path,0o700)
        if record(native_path,16<<20)!=pin: raise ValueError("Single-link binary after executable permission")
        native=dict(original,binary_path=str(native_path))
        native_pin=save(out/"NATIVE_BINDING.json",native)
        command=[python["path"],"-I","-B",str(frozen/"runner/run_text_block.py"),
            "--source-manifest",args.source_manifest,"--executor-manifest",args.executor_manifest,
            "--published-commit",args.published_commit,"--output",str(out/"science"),
            "--native-binding",str(out/"NATIVE_BINDING.json"),"--native-binding-sha256",native_pin["sha256"],
            "--cohort-binding",str(out/"COHORT_BINDING.original.json"),"--cohort-binding-sha256",args.cohort_binding_sha256]
        env=os.environ.copy()
        thread_names=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")
        for n in thread_names: env[n]="1"
        env["PYTHONDONTWRITEBYTECODE"]="1"
        request={"command":command,"cwd":str(out),"timeout_seconds":policy["child_wait_seconds"],
            "environment":{n:env[n] for n in (*thread_names,"PYTHONDONTWRITEBYTECODE")},
            "one_child_only":True,"automatic_retry":False,"new_compile_runs":0,"publication":pub}
        save(out/"CHILD_REQUEST.original.json",request)
        start=time.monotonic(); timed_out=False
        with (out/"stdout.original").open("xb") as stdout,(out/"stderr.original").open("xb") as stderr:
            child=subprocess.Popen(command,cwd=out,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
            save(out/"CHILD_START.original.json",{"pid":child.pid,"command":command})
            try: code=child.wait(timeout=policy["child_wait_seconds"])
            except subprocess.TimeoutExpired:
                timed_out=True; os.killpg(child.pid,signal.SIGKILL); code=child.wait()
            finally:
                stdout.flush(); stderr.flush(); os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
        process={"exit_code":code,"timed_out":timed_out,"wall_seconds":time.monotonic()-start,
            "stdout":record(out/"stdout.original"),"stderr":record(out/"stderr.original"),
            "actual_normal_complete_durable_exit0_separately_required":True}
        save(out/"CHILD_PROCESS.original.json",process)
        if code!=0 or timed_out: raise RuntimeError("Scientific child did not complete successfully")
        receipt=json.loads(read(out/"science.RECEIPT.json",16<<20))
        if (receipt["passed"] is not True or receipt["error"] is not None or receipt["finalization_errors"]!=[]
                or receipt["archive"]["preservation_passed"] is not True
                or receipt["archive"]["full_member_sha_and_eof_crc_checked"] is not True
                or receipt["archive"]["archive_record"]!=record(out/"science.original.zip",policy["archive_bytes"])):
            raise ValueError("Complete actual science archive and error-free finalization")
        checked=validate(out/"science",sf,args.source_manifest,args.executor_manifest,args.published_commit,protocol,args.cohort_binding_sha256)
        save(out/"SUCCESS_RETURN_BEFORE_ASSERT.json",checked)
        if checked["passed"] is not True: raise ValueError("Independent complete-result gate")
        passed=True
    except BaseException as caught:
        failure={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc()}
        if child is not None and child.poll() is None:
            try: os.killpg(child.pid,signal.SIGKILL); child.wait()
            except BaseException as e: error_row(errors,"stop_started_child",e)
        if created:
            try: save(out/"FAILURE.json",failure)
            except BaseException as e: error_row(errors,"failure_retention",e)
        try: write_all(2,(failure["traceback"]+"\n").encode())
        except BaseException as e: error_row(errors,"stderr",e)
    finally:
        if created:
            try:
                sa=manifest(source,"SOURCE_MANIFEST.json",args.source_manifest)
                ea=manifest(executor,"EXECUTOR_MANIFEST.json",args.executor_manifest)
                save(out/"SOURCE_AFTER.json",{"science":sa,"executor":ea,"unchanged":sf==sa and ef==ea})
                if sa!=sf or ea!=ef: raise ValueError("Frozen whole source/executor changed")
            except BaseException as e: error_row(errors,"source_after",e)
            try: save(out/"OUTER_RESULT.json",{"passed_before_archive":passed,"error":failure,
                "finalization_errors":list(errors),"child":process,"science_receipt":receipt,"success_validation":checked})
            except BaseException as e: error_row(errors,"outer_result",e)
            try: archive=preserve(out,out.with_name(out.name+".original.zip"),2048<<20)
            except BaseException as e:
                error_row(errors,"outer_archive",e); archive={"preservation_passed":False,"within_fixed_cap":False}
            passed=bool(passed and failure is None and not errors and archive["preservation_passed"] and archive["within_fixed_cap"])
            final={"passed":passed,"archive":archive,"error":failure,"finalization_errors":list(errors),
                "total_wall_seconds":time.monotonic()-ENTERED,"automatic_retry":False,"automatic_adoption":False,
                "normal_complete_durable_exit0_separately_required":True}
            try: save(out.with_name(out.name+".OUTER_RECEIPT.json"),final)
            except BaseException as e: error_row(errors,"outer_receipt",e); passed=False
            try: write_all(1,(json.dumps({"passed":passed,"archive":archive.get("archive_record"),
                "total_wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
            except BaseException as e: error_row(errors,"stdout",e); passed=False
    return 0 if passed and not errors else 1


if __name__=="__main__": sys.exit(main())
