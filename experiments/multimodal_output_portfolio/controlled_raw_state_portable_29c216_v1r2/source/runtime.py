"""Single-process fixed-budget execution and complete inert original readback."""
from pathlib import Path
import hashlib
import json
import math
import os
import platform
import resource
import shutil
import signal
import struct
import sys
import time
import traceback
import zipfile

import protocol as P
from records import Store, Vector, json_bytes, make_dir, readback, sha, sync_dir, write_new

ARTIFACT_ZIP="PORTABLE_RAW_STATE_V1.ORIGINALS.zip"
ARTIFACT_RECEIPT="PORTABLE_RAW_STATE_V1.RECEIPT.json"
ARTIFACT_RESULT="PORTABLE_RAW_STATE_V1.RESULT.json"

def project(value):
    if isinstance(value,Vector):
        return {"original_type":"binary64_vector","values":list(value.values)}
    from fractions import Fraction
    if type(value) is Fraction:
        return {"original_type":"Fraction","numerator":str(value.numerator),"denominator":str(value.denominator)}
    if type(value) is tuple:
        return [project(x) for x in value]
    if type(value) is list:
        return [project(x) for x in value]
    if type(value) is dict:
        return {k:project(v) for k,v in value.items()}
    if type(value) is bytes:
        return {"original_type":"bytes","hex":value.hex()}
    if value is None or type(value) in (str,bool,int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise TypeError("Public projection requires finite scalars; typed originals retain exact bytes")

def file_pin(path):
    path=Path(path)
    h=hashlib.sha256()
    length=0
    with path.open("rb") as f:
        while True:
            b=f.read(1024*1024)
            if not b:
                break
            h.update(b)
            length+=len(b)
    return {"path":str(path),"bytes":length,"sha256":h.hexdigest()}

def source_inventory(source_root,expected,entry):
    source_root=Path(source_root)
    rows=[]
    for item in expected["members"]:
        name=item["name"]
        if "/" in name or "\\" in name or not name.endswith(".py"):
            raise ValueError("Fixed runtime source member name")
        path=source_root/name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing or nonregular runtime source")
        pin=file_pin(path)
        if pin["bytes"]!=item["bytes"] or pin["sha256"]!=item["sha256"]:
            raise ValueError("Complete runtime source byte identity")
        rows.append({"name":name,**pin})
    actual={p.name for p in source_root.iterdir() if p.is_file()}
    if actual!={x["name"] for x in expected["members"]}:
        raise ValueError("Unexpected runtime source member")
    return {"expected_runtime_manifest":expected,"members":rows,"entry":file_pin(entry)}

def _alarm(_signum,_frame):
    raise TimeoutError("Fixed execution phase wall limit")

def set_alarm(seconds):
    signal.setitimer(signal.ITIMER_REAL,max(0.001,seconds))

def limits():
    resource.setrlimit(resource.RLIMIT_CPU,P.CPU_LIMIT)
    resource.setrlimit(resource.RLIMIT_AS,(P.AS_LIMIT,P.AS_LIMIT))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024**2,32*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    return {"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
            "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "CORE":list(resource.getrlimit(resource.RLIMIT_CORE))}

def environment(actual_limits):
    return {"python":sys.version,"executable":sys.executable,"implementation":platform.python_implementation(),
            "platform":platform.platform(),"pid":os.getpid(),"limits":actual_limits,
            "float_radix":sys.float_info.radix,"float_mantissa":sys.float_info.mant_dig,
            "float_bytes":struct.calcsize("d"),"byteorder":sys.byteorder,
            "pid_count_in_candidate":1,"network_model_native_calls":0,
            "cloud_owner_admission":"external root responsibility; not inferred from this process"}

def archive_all(root,path):
    root,path=Path(root),Path(path)
    rows=[]
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("Original evidence must not contain symlinks")
        if p.is_file():
            rel=p.relative_to(root).as_posix()
            if len(rel.encode("utf-8"))>192:
                raise ValueError("Fixed archive member-name bound")
            rows.append({"name":rel,**file_pin(p)})
    if len(rows)>128 or sum(x["bytes"] for x in rows)>P.TOTAL_EVIDENCE_CAP:
        raise ValueError("Complete original evidence exceeds fixed member/byte cap")
    bound=sum(x["bytes"]+512+2*len(x["name"].encode("utf-8")) for x in rows)+65536
    if bound>P.ARCHIVE_CAP:
        raise ValueError("Uncompressed full-archive bound exceeds frozen cap")
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for item in rows:
            z.write(root/item["name"],arcname=item["name"])
    with path.open("rb") as f:
        os.fsync(f.fileno())
    sync_dir(path.parent)
    if path.stat().st_size>P.ARCHIVE_CAP:
        raise ValueError("Actual original archive byte cap")
    checked=[]
    with zipfile.ZipFile(path,"r") as z:
        infos=z.infolist()
        if [i.filename for i in infos]!=[r["name"] for r in rows]:
            raise ValueError("Complete archive inventory mismatch")
        for info,item in zip(infos,rows):
            h=hashlib.sha256()
            count=0
            with z.open(info) as stream:
                while True:
                    b=stream.read(1024*1024)
                    if not b:
                        break
                    h.update(b)
                    count+=len(b)
            if count!=item["bytes"] or info.file_size!=count or h.hexdigest()!=item["sha256"]:
                raise ValueError("Full archive original member identity mismatch")
            checked.append({"name":item["name"],"bytes":count,"sha256":h.hexdigest(),"CRC_and_EOF_checked":True})
    return {"archive":file_pin(path),"members":checked,"members_count":len(checked),
            "complete_member_sha_and_CRC_EOF":True,"predeclared_uncompressed_bound":bound}

class ClosingBudget:
    """One absolute cutoff for every closing operation, including the receipt.

    Deadline termination deliberately bypasses Python exception unwinding:
    ZipFile.__exit__, finally blocks and entry fallback cannot do more IO.
    Only the already durable prefix and external normal failure remain.
    """
    def __init__(self,deadline):
        self.deadline=deadline
        self.events=[]
        signal.signal(signal.SIGALRM,self._alarm)
        remaining=self.deadline-time.monotonic()
        if remaining<=0.0:
            os._exit(124)
        # Arm once. Guards never reset or extend this original cutoff.
        signal.setitimer(signal.ITIMER_REAL,remaining)
        self.guard()

    def _alarm(self,_signum,_frame):
        os._exit(124)

    def guard(self):
        if time.monotonic()>=self.deadline:
            os._exit(124)

    def stage(self,name,fn,errors):
        self.guard()
        started=time.monotonic()
        try:
            value=fn()
            self.guard()
        except BaseException as exc:
            # Ordinary failures may be retained only before the same cutoff.
            # A deadline cannot reach this handler because it uses os._exit.
            self.guard()
            errors.append({"stage":name,"type":type(exc).__name__,"message":str(exc),
                           "deadline_expired":False})
            self.events.append({"stage":name,"state":"failed","seconds":time.monotonic()-started,
                                "deadline_expired":False})
            self.guard()
            return None
        self.events.append({"stage":name,"state":"completed","seconds":time.monotonic()-started})
        self.guard()
        return value

def run(work_root,source_root,expected,entry,entry_started):
    work_root=Path(work_root)
    final_deadline=entry_started+P.TOTAL_SECONDS
    out=make_dir(work_root/"portable_raw_state_v1_originals")
    actual_limits=limits()
    signal.signal(signal.SIGALRM,_alarm)
    set_alarm(min(P.MATH_SECONDS,final_deadline-time.monotonic()))
    store=None
    primary=None
    close_errors=[]
    result=None
    result_ref=None
    source_before=None
    source_before_pin=None
    source_after_pin=None
    result_pin=None
    result_payload=None
    before_time=time.monotonic()
    phase_report=None
    source_after=None
    typed_report=None
    archival=None
    try:
        if shutil.disk_usage(work_root).free<64*1024**2:
            raise OSError("Fixed 64 MiB free-disk gate")
        source_before=source_inventory(source_root,expected,entry)
        source_before_pin=write_new(out/"SOURCE_BEFORE.json",json_bytes(source_before))
        original_sources=make_dir(out/"source")
        for item in source_before["members"]:
            write_new(original_sources/item["name"],Path(item["path"]).read_bytes())
        write_new(original_sources/"ENTRY.original.py",Path(entry).read_bytes())
        env=environment(actual_limits)
        write_new(out/"ENVIRONMENT.json",json_bytes(env))
        if sys.version_info<(3,10) or env["float_radix"]!=2 or env["float_mantissa"]!=53 or env["float_bytes"]!=8:
            raise RuntimeError("This explicit finite qualification requires binary64 Python floats")
        write_new(out/"PROTOCOL.original.json",json_bytes(project(P.declaration())))
        store=Store(out/"records")
        import experiment
        result,result_ref=experiment.run(store)
        payload=json_bytes(project(result))
        if len(payload)>P.META_CAP:
            raise RuntimeError("Complete result projection cap")
        result_payload=payload
        result_pin=write_new(out/"RESULT.json",payload)
    except BaseException as exc:
        primary={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    finally:
        math_end=time.monotonic()
        closing=ClosingBudget(min(final_deadline,math_end+60.0))
        if primary is not None:
            closing.stage("save_primary",lambda:write_new(out/"PRIMARY_FAILURE.json",json_bytes(primary)),close_errors)

        def keep_store_close():
            value=store.close()
            write_new(out/"STORE_CLOSE.json",json_bytes(value))
            return value

        def keep_typed_readback():
            value=readback(out/"records")
            write_new(out/"FULL_TYPED_READBACK.json",json_bytes(value))
            if not value["passed"]:
                close_errors.append({"stage":"full_readback","type":"IncompleteReturnStream",
                                     "message":"A failed or open mathematical call remains"})
            if (value["calls"]!=P.EXPECTED_CAPTURE_CALLS
                or value["frames"]!=P.EXPECTED_CAPTURE_FRAMES
                or value["return_labels"]!=P.EXPECTED_RETURN_LABELS):
                close_errors.append({"stage":"fixed_capture_matrix","type":"CountMismatch",
                                     "message":"Original complete call labels/counts differ from protocol"})
            return value

        def keep_source_after():
            nonlocal source_after,source_after_pin
            source_after=source_inventory(source_root,expected,entry)
            source_after_pin=write_new(out/"SOURCE_AFTER.json",json_bytes(source_after))
            if source_before is not None and source_after!=source_before:
                raise RuntimeError("Source changed during the original execution")
            return source_after_pin

        def keep_public_result():
            # The full projection was already created during mathematics.
            data=result_payload if result_payload is not None else json_bytes(
                {"passed":False,"primary_error":primary})
            if len(data)>P.META_CAP:
                raise RuntimeError("Public result byte cap")
            return write_new(work_root/ARTIFACT_RESULT,data)

        def keep_process():
            usage=resource.getrusage(resource.RUSAGE_SELF)
            process={"math_wall_seconds":math_end-before_time,
                     "elapsed_before_archive":time.monotonic()-entry_started,
                     "cpu_user":usage.ru_utime,"cpu_system":usage.ru_stime,"maxrss":usage.ru_maxrss,
                     "maxrss_unit":"KiB on the required Linux host","primary_error":primary,
                     "closing_errors_before_archive":close_errors,"closing_events_before_archive":closing.events,
                     "closing_deadline_seconds_from_entry":closing.deadline-entry_started,
                     "original_total_deadline_seconds":P.TOTAL_SECONDS,"automatic_retry":False}
            return write_new(out/"PROCESS.json",json_bytes(process))

        if store is not None:
            phase_report=closing.stage("store_close",keep_store_close,close_errors)
            typed_report=closing.stage("full_readback",keep_typed_readback,close_errors)
        closing.stage("source_after",keep_source_after,close_errors)
        public_result_pin=closing.stage("public_result",keep_public_result,close_errors)
        closing.stage("process_original",keep_process,close_errors)
        archival=closing.stage("full_archive",lambda:archive_all(out,work_root/ARTIFACT_ZIP),close_errors)

        # Receipt encoding, file/fsync/readback and final stdout all share
        # min(entry+540, math_end+60). There is no receipt grace period.
        closing.guard()
        passed=(primary is None and not close_errors
                and result is not None and result.get("passed") is True
                and typed_report is not None and typed_report.get("passed") is True
                and archival is not None and archival["complete_member_sha_and_CRC_EOF"] is True
                and public_result_pin is not None)
        receipt={"schema":"ndu.portable-controlled-raw-state.execution-receipt.v1","profile":P.PROFILE,
                 "execution_revision":"v1r2","key":P.KEY,"passed":passed,"primary_error":primary,
                 "closing_errors":close_errors,"closing_events":closing.events,
                 "closing_deadline_seconds_from_entry":closing.deadline-entry_started,
                 "closing_deadline_expired":False,
                 "deadline_failure_semantics":"exit124; durable prefix only; no post-deadline receipt or archive",
                 "complete_original_result":result_pin,"public_result":public_result_pin,
                 "result_original_record":result_ref,"archive":archival,"store_close":phase_report,
                 "typed_readback":typed_report,"elapsed_seconds":time.monotonic()-entry_started,
                 "source_before":source_before_pin,"source_after":source_after_pin,
                 "no_automatic_retry":True,"root_owned_cloud_normal_admission_required":True}
        closing.guard()
        try:
            receipt_data=json_bytes(receipt)
            if len(receipt_data)>P.META_CAP:
                raise RuntimeError("Execution receipt byte cap")
            closing.guard()
            write_new(work_root/ARTIFACT_RECEIPT,receipt_data)
            closing.guard()
        except BaseException as exc:
            closing.guard()
            receipt_write_error={"stage":"termination_receipt","type":type(exc).__name__,"message":str(exc)}
            exit_code=1
        else:
            receipt_write_error=None
            exit_code=0 if receipt["passed"] else 1

    # Keep the same hard alarm armed through the final bounded summary. Exit
    # without interpreter/finalizer IO; all successful originals were fsynced.
    closing.guard()
    print(json.dumps({"profile":P.PROFILE,"execution_revision":"v1r2",
                      "passed":exit_code==0,"artifact":ARTIFACT_ZIP,"receipt":ARTIFACT_RECEIPT,
                      "seconds":time.monotonic()-entry_started,"receipt_error":receipt_write_error},
                     sort_keys=True),flush=True)
    closing.guard()
    os._exit(exit_code)
