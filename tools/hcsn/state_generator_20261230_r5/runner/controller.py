"""One frozen scientific child; this module is embedded by build_payload.py."""
import hashlib
import json
import os
import pathlib
import resource
import signal
import subprocess
import sys
import time
import traceback
import uuid
import zipfile
from datetime import datetime, timezone

STARTED=time.perf_counter()
ROOT=pathlib.Path.cwd()/("hcsn_ctmc_"+SOURCE_COMMIT[:12]+"_v1")
REPO,OUT=ROOT/"source",ROOT/"science"
WRAPPER={"schema":"hepta.hcsn.ctmc-cloud-wrapper.v1",
    "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
    "source_commit":SOURCE_COMMIT,"request_id":REQUEST_ID,
    "provider":os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
    "provider_identity_authority":"External HeptaRuntime dispatch/collection receipt",
    "status":"preparing","accepted":False,"child_attempts":0,"child_processes_started":0,
    "parent_resource_start":{"status":"not_observed"},
    "memory_scope":"1 GiB is the child address-space limit, not total parent-plus-child memory. External provider/cgroup policy is a separate dispatch receipt.",
    "child_timeout_seconds":240,"scientific_budget_seconds":180,
    "new_gaussian_evaluations":0,"new_reference_evaluations":0,"saved_reference_rows":39,
    "child_soft_timeout_seconds":225,
    "source_progress":[],"artifact_reads":[],"source_sha256":{},
    "provider_release":"Not observable inside payload; controller must inspect/collect original request",
    "durability_scope":"Phase journal is flushed/fsynced; arrays remain in RAM until normal/finally archive. OS hard kill cannot establish retention of unarchived arrays; only persisted files are evidence."}

def parent_resources():
    try:
        return {"status":"observed","pid":os.getpid(),
            "affinity":sorted(os.sched_getaffinity(0)),
            "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
            "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    except Exception as error:
        return {"status":"unavailable","error_type":type(error).__name__,"error":str(error)}

def dump(path,value):
    temporary=path.with_suffix(path.suffix+".new")
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    temporary.replace(path)

def sha(path):
    digest=hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk=handle.read(1<<20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

def read_result(path):
    record={"path":str(path.relative_to(ROOT)),"status":"started"}
    WRAPPER["artifact_reads"].append(record)
    if not path.exists():
        record["status"]="missing"
        return None
    try:
        record.update(bytes=path.stat().st_size,sha256=sha(path))
        value=json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value,dict):
            raise ValueError("A result object is required")
        record["status"]="completed"
        return value
    except Exception as error:
        record.update(status="unreadable",error_type=type(error).__name__,error=str(error))
        return None

def terminate_and_reap(process,reason,grace_seconds=0):
    """Signal only the owned child session; never start a replacement."""
    record={"reason":reason,"needed":process is not None and process.poll() is None}
    WRAPPER.setdefault("termination_attempts",[]).append(record)
    if process is None:
        record["confirmed"]=True
        return
    if process.poll() is None and grace_seconds > 0:
        record["term_grace_seconds"]=grace_seconds
        try:
            os.killpg(process.pid,signal.SIGTERM)
            record["term_sent"]=True
            process.wait(timeout=grace_seconds)
        except subprocess.TimeoutExpired:
            record["term_grace_expired"]=True
        except ProcessLookupError:
            record["term_result"]="process group already absent"
        except Exception as error:
            record["term_error"]=repr(error)
    if process.poll() is None:
        record["kill_sent"]=True
        try:
            os.killpg(process.pid,signal.SIGKILL)
        except ProcessLookupError:
            record["kill_result"]="process group already absent"
        except Exception as error:
            record["kill_error"]=repr(error)
    try:
        process.wait(timeout=15)
        record.update(confirmed=True,returncode=process.returncode)
    except Exception as error:
        record.update(confirmed=False,error_type=type(error).__name__,error=str(error))

# A repeated payload must not overwrite an earlier result or start another child.
if any((pathlib.Path.cwd()/name).exists() for name in
       ("CTMC_CLOUD_RESULTS.zip","CTMC_CLOUD_RECEIPT.json")):
    print(json.dumps({"status":"rejected_existing_artifacts","request_id":REQUEST_ID,
        "source_commit":SOURCE_COMMIT,"child_attempts":0}),flush=True)
    raise SystemExit(2)
try:
    ROOT.mkdir(exist_ok=False)
except FileExistsError:
    print(json.dumps({"status":"rejected_existing_run","request_id":REQUEST_ID,
        "source_commit":SOURCE_COMMIT,"child_attempts":0,
        "instruction":"Inspect/collect the original request; do not rerun this payload."}),flush=True)
    raise SystemExit(2)

child=None
child_started=None
science=receipt=limits=None
inner_verified=False
try:
    REPO.mkdir()
    WRAPPER["parent_resource_start"]=parent_resources()
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
    if set(FILES)!=set(FILE_SHA256):
        raise ValueError("Embedded source/hash path sets differ")
    actual_bytes=0
    for name,content in FILES.items():
        relative=pathlib.Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Invalid frozen source path")
        record={"path":name,"status":"started"}
        WRAPPER["source_progress"].append(record)
        data=content.encode("utf-8")
        digest=hashlib.sha256(data).hexdigest()
        if digest!=FILE_SHA256[name]:
            raise ValueError("Embedded source identity mismatch: "+name)
        path=REPO/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
        if path.read_bytes()!=data:
            raise RuntimeError("Materialized source bytes changed: "+name)
        actual_bytes+=len(data)
        WRAPPER["source_sha256"][name]=digest
        record.update(status="completed",bytes=len(data),sha256=digest)
    if actual_bytes!=DECLARED_SOURCE_BYTES:
        raise ValueError("Frozen source byte count mismatch")
    manifest_path=REPO/"tools/hcsn/state_generator_20261230_r5/SOURCE_MANIFEST.json"
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    for item in manifest["files"]:
        if item["path"] not in FILE_SHA256 or sha(REPO/item["path"])!=item["sha256"]:
            raise RuntimeError("Manifest mismatch: "+item["path"])
    child_path=ROOT/"child.py"
    child_path.write_text(CHILD_CODE,encoding="utf-8")
    if sha(child_path)!=CHILD_SHA256:
        raise RuntimeError("Child wrapper identity mismatch")
    WRAPPER.update(source_identity_verified=True,source_bytes=actual_bytes,
                   child_source_sha256=CHILD_SHA256,
                   preparation_seconds=time.perf_counter()-STARTED,
                   status="child_starting",child_attempts=1)
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
    env=dict(os.environ)
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[name]="1"
    env["PYTHONDONTWRITEBYTECODE"]="1"
    env["HCSN_EXECUTION_PROVIDER"]=WRAPPER["provider"]+"; "+REQUEST_ID
    child_started=time.perf_counter()
    with (ROOT/"STDOUT.log").open("wb") as stdout,(ROOT/"STDERR.log").open("wb") as stderr:
        child=subprocess.Popen([sys.executable,"-B",str(child_path),str(ROOT),
            str(REPO),str(OUT),SOURCE_COMMIT],cwd=REPO,env=env,
            stdout=stdout,stderr=stderr,start_new_session=True)
        WRAPPER.update(status="child_running",child_pid=child.pid,child_processes_started=1)
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        WRAPPER["soft_timeout_triggered"]=False
        WRAPPER["hard_timeout_triggered"]=False
        try:
            child.wait(timeout=225)
        except subprocess.TimeoutExpired:
            WRAPPER["soft_timeout_triggered"]=True
            remaining=max(0.,240-(time.perf_counter()-child_started))
            terminate_and_reap(child,"225-second TERM with hard limit at 240",remaining)
            WRAPPER["hard_timeout_triggered"]=any(
                item.get("kill_sent") is True for item in WRAPPER.get("termination_attempts",[]))
    WRAPPER.update(child_seconds=time.perf_counter()-child_started,
        child_returncode=child.returncode,status="child_terminal" if child.poll() is not None else "child_unknown")
except BaseException as error:
    if WRAPPER["source_progress"] and WRAPPER["source_progress"][-1]["status"]=="started":
        WRAPPER["source_progress"][-1].update(status="failed",
            error_type=type(error).__name__,error=str(error))
    WRAPPER.update(status="wrapper_failed",accepted=False,error_type=type(error).__name__,
        error=str(error),traceback=traceback.format_exc())
finally:
    if child is not None and child.poll() is None:
        terminate_and_reap(child,"supervisor exception/finalization cleanup")
    WRAPPER["child_termination_confirmed"]=child is None or child.poll() is not None
    if child is not None:
        WRAPPER["child_returncode"]=child.returncode
    if child_started is not None:
        WRAPPER["child_seconds"]=time.perf_counter()-child_started

try:
    limits=read_result(ROOT/"RESOURCE_LIMITS.json")
    science=read_result(OUT/"RESULTS.json")
    receipt=read_result(OUT/"EXECUTION_RECEIPT.json")
    progress=read_result(OUT/"PROGRESS.json")
    WRAPPER["resource_limits"]=limits
    WRAPPER["science_status"]=science.get("status") if science is not None else "unknown"
    WRAPPER["science_acceptance"]=science.get("acceptance") if science is not None else None
    WRAPPER["science_execution_id"]=science.get("execution_id") if science is not None else None
    WRAPPER["final_science_receipt"]=receipt
    WRAPPER["last_saved_progress_status"]=progress.get("status") if progress is not None else "unavailable"
    limits_ok=(limits is not None and limits.get("status")=="completed"
        and limits.get("set_before_numpy_import") is True
        and limits.get("numpy_already_loaded") is False
        and len(limits.get("affinity_actual",[]))==1
        and limits.get("rlimit_as_actual")==[1<<30,1<<30]
        and limits.get("rounding_mode_before")==0
        and limits.get("post_status")=="completed"
        and limits.get("rounding_mode_after")==0
        and limits.get("affinity_after")==limits.get("affinity_actual")
        and limits.get("rlimit_as_after")==[1<<30,1<<30]
        and limits.get("numpy_distribution_version")=="2.3.5"
        and limits.get("numpy_imported_version")=="2.3.5")
    identities_ok=(science is not None and receipt is not None
        and science.get("source_commit")==SOURCE_COMMIT
        and receipt.get("source_commit")==SOURCE_COMMIT
        and science.get("execution_id")==receipt.get("execution_id")
        and bool(science.get("execution_id"))
        and science.get("request_id")==REQUEST_ID and receipt.get("request_id")==REQUEST_ID)
    spec_ok=False
    if science is not None:
        models=science.get("models",{})
        cases=science.get("cases",{})
        counts=science.get("budget",{}).get("counts",{})
        abi=science.get("gradual_underflow_abi",{})
        expected_counts={"weight_table":24,"exp_series_term":1176,"exp_square":216,
            "poisson_update":8472,"generator":6,"generator_row":1704,
            "power_step":2112,"power_components":691968,"cdf_query":240,
            "weighted_terms":84720,"component_count":72,"checkpoint":36}
        spec_ok=(len(models)==6 and {m.get("dimension") for m in models.values()}=={188,380}
            and len(cases)==12 and sum(len(c.get("checkpoints",[])) for c in cases.values())==36
            and len(science.get("weights",{}))==24 and counts==expected_counts
            and science.get("reference_rows_read")==39
            and all(science.get(k)==0 for k in ("new_financial_evaluations",
                "new_gaussian_evaluations","new_reference_evaluations",
                "new_stochastic_paths","new_lp_solves","new_optimizations"))
            and science.get("full_spatial_weak_bound_available") is False
            and science.get("environment",{}).get("numpy")=="2.3.5"
            and len(abi)==4 and all(x is True for x in abi.values()))
    inner=OUT/"CTMC_RESULTS.zip"
    if inner.exists():
        WRAPPER["inner_archive"]={"bytes":inner.stat().st_size,"sha256":sha(inner)}
        inner_verified=(receipt is not None and receipt.get("archive_error") is None
            and receipt.get("archive_sha256")==WRAPPER["inner_archive"]["sha256"]
            and receipt.get("archive_bytes")==WRAPPER["inner_archive"]["bytes"])
    WRAPPER.update(resource_contract_verified=limits_ok,
        result_identities_verified=identities_ok,frozen_panel_shape_verified=spec_ok,
        inner_archive_verified=inner_verified)
    WRAPPER["accepted"]=(WRAPPER.get("status")=="child_terminal"
        and child is not None and child.returncode==0
        and WRAPPER.get("hard_timeout_triggered") is False
        and WRAPPER.get("soft_timeout_triggered") is False
        and WRAPPER.get("child_termination_confirmed") is True
        and WRAPPER.get("source_identity_verified") is True
        and limits_ok and identities_ok and spec_ok and inner_verified
        and science.get("acceptance") is True and receipt.get("acceptance") is True)
except BaseException as error:
    WRAPPER.update(accepted=False,evidence_read_error_type=type(error).__name__,
        evidence_read_error=str(error),evidence_read_traceback=traceback.format_exc())

WRAPPER["before_archive_seconds"]=time.perf_counter()-STARTED
try:
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
except BaseException as error:
    WRAPPER.update(accepted=False,wrapper_save_error_type=type(error).__name__,
                   wrapper_save_error=str(error))

archive=pathlib.Path.cwd()/"CTMC_CLOUD_RESULTS.zip"
receipt_path=pathlib.Path.cwd()/"CTMC_CLOUD_RECEIPT.json"
archive_started=time.perf_counter()
archive_error=None
archive_hash=None
archive_bytes=None
try:
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as packed:
        for path in sorted(ROOT.iterdir()):
            if path.is_file():
                packed.write(path,path.name)
        if inner_verified:
            packed.write(OUT/"CTMC_RESULTS.zip","science/CTMC_RESULTS.zip",
                         compress_type=zipfile.ZIP_STORED)
            for name in ("EXECUTION_RECEIPT.json","ARCHIVE_FAILURE.json"):
                path=OUT/name
                if path.exists():
                    packed.write(path,"science/"+name)
        elif OUT.exists():
            # An unverified/partially written ZIP is not substituted for raw evidence.
            # It stays at its original provider path; all available raw files are kept.
            for path in sorted(OUT.rglob("*")):
                if path.is_file() and path!=OUT/"CTMC_RESULTS.zip":
                    packed.write(path,"science/"+str(path.relative_to(OUT)))
    archive_hash,archive_bytes=sha(archive),archive.stat().st_size
except BaseException as error:
    archive_error={"type":type(error).__name__,"message":str(error),
                   "traceback":traceback.format_exc()}
    try:
        dump(ROOT/"OUTER_ARCHIVE_FAILURE.json",{"wrapper":WRAPPER,"failure":archive_error})
    except BaseException as recording_error:
        archive_error["recording_error"]=repr(recording_error)

parent_final=parent_resources()
child_peak=limits.get("peak_rss_after_bytes") if limits is not None else None
size_ok=archive_bytes is not None and archive_bytes<=33554432
final={"schema":"hepta.hcsn.ctmc-cloud-receipt.v1",
    "request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,"wrapper":WRAPPER,
    "archive_sha256":archive_hash,"archive_bytes":archive_bytes,
    "archive_size_within_32_mib_profile":size_ok,"archive_error":archive_error,
    "external_archive_seconds":time.perf_counter()-archive_started,
    "parent_resource_final":parent_final,"owned_child_peak_rss_bytes":child_peak,
    "conservative_parent_child_peak_sum_bytes":parent_final["peak_rss_bytes"]+child_peak if child_peak is not None and parent_final.get("peak_rss_bytes") is not None else None,
    "peak_sum_note":"Sum of separately observed historical peaks; conservative, not a simultaneous measured peak. Parent AS may be unlimited; never label total memory 1 GiB.",
    "external_total_seconds_before_receipt_write":time.perf_counter()-STARTED,
    "acceptance":WRAPPER["accepted"] and archive_error is None and size_ok,
    "provider_release":"Pending external original-request inspect/collect confirmation"}
try:
    with receipt_path.open("x",encoding="utf-8") as handle:
        json.dump(final,handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write("\n")
except BaseException as error:
    final.update(acceptance=False,receipt_save_error_type=type(error).__name__,
                 receipt_save_error=str(error))
print(json.dumps(final,ensure_ascii=False,allow_nan=False),flush=True)
