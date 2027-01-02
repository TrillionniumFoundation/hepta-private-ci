"""Single-process, create-only owner for a new finite saved-data repair.
Scientific execution requires Root admission and an actual external owner.
No child is spawned here. A CPython alarm is not an OS hard deadline.
"""
import argparse
import fractions
import itertools
import encodings.cp437
import re
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import threading
import time
import traceback
import types
import zipfile
import zlib

KEY = "wsp-bd719729-same12-f32-finite162-parent-r2"
WORK_SECONDS = 50
ALARM_SECONDS = 52
FILE_CAP = 4 << 20
RUN_CAP = 16 << 20
ZIP_CAP = 4 << 20
MAX_FILES = 64
MAX_RECORDS = 400
SOURCE_CAP = 1 << 20
TASK_MODULES = {"__main__", "finite162_kernel", "finite162_saved_inputs"}


def need(x, message):
    if not x:
        raise ValueError(message)


def jbytes(x):
    return (json.dumps(x, sort_keys=True, separators=(",",":"), ensure_ascii=False,
                       allow_nan=False)+"\n").encode("utf-8")


def read_regular(path, cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
             "REGULAR_BOUNDED_FILE")
        out=[]; total=0
        while True:
            b=os.read(fd,min(65536,cap+1-total))
            if not b: break
            total+=len(b);need(total<=cap,"FILE_READ_CAP");out.append(b)
        after=os.fstat(fd)
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)
             ==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
             "FILE_CHANGED_DURING_READ")
        raw=b"".join(out);need(len(raw)==before.st_size,"FILE_SIZE")
        return raw
    finally: os.close(fd)


def descriptor(path, cap=SOURCE_CAP):
    b=read_regular(path,cap)
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}


def fsync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def inventory(root):
    out=[];total=0
    for p in sorted(root.iterdir(),key=lambda x:x.name):
        need(p.is_file() and not p.is_symlink(),"FLAT_REGULAR_OUTPUT_ONLY")
        d=descriptor(p,FILE_CAP);total+=d["bytes"]
        out.append(dict(path=p.name,**d))
    need(len(out)<=MAX_FILES and total<=RUN_CAP,"FINAL_RUN_CAP")
    return out,total


class Writer:
    def __init__(self, root):
        root.mkdir(mode=0o700,exist_ok=False)
        self.root=root;self.total=0;self.files=0;self.records=0
        self.fd=None;self.journal_bytes=0
        fsync_dir(root.parent)

    def save(self,name,raw):
        need(type(name) is str and "/" not in name and name not in (".",".."),
             "OUTPUT_NAME")
        need(type(raw) is bytes and len(raw)<=FILE_CAP,"OUTPUT_FILE_CAP")
        need(self.total+len(raw)<=RUN_CAP and self.files+1<=MAX_FILES,
             "OUTPUT_TOTAL_CAP")
        fd=os.open(self.root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        self.files+=1
        try:
            view=memoryview(raw)
            while view:
                n=os.write(fd,view);need(n>0,"WRITE_PROGRESS")
                self.total+=n;view=view[n:]
            os.fsync(fd)
        finally:os.close(fd)
        need(read_regular(self.root/name,FILE_CAP)==raw,"OUTPUT_READBACK")
        fsync_dir(self.root)

    def record(self,kind,body):
        raw=jbytes({"ordinal":self.records+1,"kind":kind,"body":body})
        need(self.records<MAX_RECORDS and self.journal_bytes+len(raw)<=FILE_CAP
             and self.total+len(raw)<=RUN_CAP,"DURABLE_RECORD_CAP")
        if self.fd is None:
            need(self.files+1<=MAX_FILES,"RECORD_FILE_COUNT")
            self.fd=os.open(self.root/"RECORDS.private.jsonl",
                            os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            self.files+=1;fsync_dir(self.root)
        v=memoryview(raw)
        while v:
            n=os.write(self.fd,v);need(n>0,"JOURNAL_WRITE_PROGRESS")
            self.total+=n;self.journal_bytes+=n;v=v[n:]
        os.fsync(self.fd);self.records+=1

    def close(self):
        if self.fd is not None:
            os.fsync(self.fd);os.close(self.fd);self.fd=None
        fsync_dir(self.root)


def resources():
    need(sys.flags.isolated==1 and sys.dont_write_bytecode,
         "ISOLATED_NO_BYTECODE_INTERPRETER")
    need(sys.implementation.name=="cpython" and sys.byteorder=="little",
         "ACTUAL_CPYTHON_LITTLE_ENDIAN")
    need(threading.active_count()==1,"ONE_PYTHON_THREAD")
    allowed=os.sched_getaffinity(0);need(bool(allowed),"AFFINITY")
    os.sched_setaffinity(0,{min(allowed)})
    if os.getpriority(os.PRIO_PROCESS,0)<15:
        os.setpriority(os.PRIO_PROCESS,0,15)
    resource.setrlimit(resource.RLIMIT_CPU,(40,42))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_CAP,FILE_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
    signal.signal(signal.SIGALRM,lambda *_:os._exit(124))
    signal.signal(signal.SIGXCPU,lambda *_:os._exit(152))
    signal.signal(signal.SIGTERM,lambda *_:os._exit(143))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
    signal.setitimer(signal.ITIMER_REAL,ALARM_SECONDS)


def runtime():
    forbidden=sorted(k for k in sys.modules if k.split(".")[0] in
                     {"numpy","scipy","torch","jax","tensorflow"})
    need(not forbidden,"NO_NUMERIC_OR_MODEL_LIBRARY")
    files=set();origins={};unknown=[]
    for name,module in sorted(tuple(sys.modules.items())):
        if name in TASK_MODULES:continue
        if name in {"typing.io","typing.re"}:
            # This is an observation, bound to the actual metadata by Root.
            # It does not whitelist arbitrary non-module values.
            owner=sys.modules.get("typing")
            need(type(owner) is types.ModuleType,"TYPING_OWNER")
            body=vars(owner);short=name.split(".")[1];meta=body.get("_DeprecatedType")
            need(type(meta) is type and type(module) is meta
                 and body.get(short) is module,"TYPING_REGISTERED_CLASS")
            attrs=type.__getattribute__(module,"__dict__")
            exports=["IO","TextIO","BinaryIO"] if short=="io" else ["Pattern","Match"]
            need(type.__getattribute__(meta,"__module__")=="typing"
                 and type.__getattribute__(meta,"__name__")=="_DeprecatedType"
                 and type.__getattribute__(module,"__name__")==name
                 and type.__getattribute__(module,"__qualname__")==short
                 and type.__getattribute__(module,"__module__")=="typing"
                 and type.__getattribute__(module,"__mro__")==(module,object)
                 and "__file__" not in attrs and "__spec__" not in attrs
                 and attrs.get("__all__")==exports
                 and all(attrs.get(k) is body.get(k) for k in exports),
                 "EXACT_TYPING_CLASS_ALIAS_SHAPE")
            path=Path(body["__file__"]).resolve(strict=True);files.add(str(path))
            origins[name]={"kind":"TYPING_SOURCE_CLASS_ALIAS","source":str(path),
                           "exports":exports}
            continue
        if type(module) is not types.ModuleType:
            unknown.append(name);continue
        body=vars(module);spec=body.get("__spec__")
        origin=getattr(spec,"origin",None)
        if origin in {"built-in","frozen"}:
            origins[name]=origin;continue
        path=body.get("__file__") or origin
        if type(path) is str and path:
            p=Path(path).resolve(strict=True);need(p.is_file(),"RUNTIME_FILE")
            files.add(str(p));origins[name]=str(p)
        elif spec is not None and getattr(spec,"submodule_search_locations",None) is not None:
            origins[name]={"namespace":True}
        else:unknown.append(name)
    need(not unknown,"NO_UNBOUND_DYNAMIC_MODULE")
    # procfs size is zero by design; its text has an independent explicit bound.
    fd=os.open("/proc/self/maps",os.O_RDONLY|os.O_NOFOLLOW)
    try:
        parts=[];size=0
        while True:
            b=os.read(fd,65536)
            if not b:break
            size+=len(b);need(size<=2<<20,"MAPS_CAP");parts.append(b)
    finally:os.close(fd)
    maps=set()
    for line in b"".join(parts).decode("utf-8","strict").splitlines():
        p=line.split(None,5)
        if len(p)==6 and p[5].startswith("/"):
            need(not p[5].endswith(" (deleted)"),"NO_DELETED_MAPPED_FILE")
            name=str(Path(p[5]).resolve(strict=True));maps.add(name);files.add(name)
    executable=str(Path(sys.executable).resolve(strict=True));files.add(executable)
    need(len(files)<=512,"RUNTIME_FILE_COUNT")
    manifest={};total=0
    for p in sorted(files):
        d=descriptor(p,32<<20 if p==executable else 64<<20)
        total+=d["bytes"];need(total<=256<<20,"RUNTIME_TOTAL_CAP");manifest[p]=d
    return {"python":sys.version,"executable":executable,"implementation":sys.implementation.name,
            "cache_tag":sys.implementation.cache_tag,"byteorder":sys.byteorder,
            "isolated":sys.flags.isolated,"dont_write_bytecode":sys.dont_write_bytecode,
            "observed_files":manifest,"observed_file_bytes":total,"origins":origins,
            "mapped_files":sorted(maps),"unbound_modules":unknown,
            "full_runtime_image_identity_claimed":False}


def sources(package,freeze_sha):
    raw=read_regular(package/"SOURCE_FREEZE.json",SOURCE_CAP)
    need(hashlib.sha256(raw).hexdigest()==freeze_sha,"SOURCE_FREEZE_SHA")
    freeze=json.loads(raw)
    need(freeze["schema"]=="hepta.same12.f32-finite-repair.source-freeze.v1"
         and freeze["execution_id"]==KEY,"SOURCE_FREEZE_SCOPE")
    need(type(freeze["files"]) is dict and 1<=len(freeze["files"])<=64,"SOURCE_FILE_COUNT")
    out={}
    for name,d in freeze["files"].items():
        need(type(name) is str and not name.startswith("/")
             and all(x not in ("",".","..") for x in name.split("/")),"SOURCE_RELATIVE_PATH")
        observed=descriptor(package/name,SOURCE_CAP);need(observed==d,"SOURCE_MEMBER_SHA")
        out[name]=observed
    need("source/run_once.py" in out and
         Path(__file__).resolve(strict=True)==(package/"source/run_once.py").resolve(strict=True),
         "EXACT_ENTRY_IN_SOURCE_FREEZE")
    return freeze,out


def raw_inputs(input_root,binding,checkpoint):
    # Metadata byte checks do not import the scientific adapter.
    out=[];total=0
    for d in binding["files"]:
        checkpoint();b=read_regular(input_root/d["name"],1<<20)
        need(len(b)==d["bytes"] and hashlib.sha256(b).hexdigest()==d["sha256"],
             "FROZEN_PRIVATE_INPUT")
        total+=len(b);need(total<=3<<20,"INPUT_TOTAL_CAP")
        out.append({"name":d["name"],"bytes":len(b),"sha256":d["sha256"]})
    need(len(out)==10,"TEN_FIXED_INPUTS")
    return out


def load_source(package,freeze,name,module_name):
    raw=read_regular(package/name,SOURCE_CAP)
    need({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}==freeze["files"][name],
         "CONSUMED_SOURCE_BYTES")
    module=types.ModuleType(module_name);module.__file__=str(package/name)
    sys.modules[module_name]=module
    exec(compile(raw,str(package/name),"exec"),module.__dict__)
    return module


def file_json(path,expected_sha):
    b=read_regular(path,SOURCE_CAP);need(hashlib.sha256(b).hexdigest()==expected_sha,
                                     "ROOT_CONTROL_FILE_SHA")
    return json.loads(b)


def bundle(writer):
    rows,total=inventory(writer.root)
    writer.save("EVIDENCE_MANIFEST.private.json",jbytes({
        "schema":"hepta.same12.f32-finite-repair.evidence-manifest.v1",
        "members_excluding_self":rows,"bytes_excluding_self":total,
        "external_owner_observation_not_embedded":True}))
    final,total=inventory(writer.root)
    zpath=writer.root.parent/(writer.root.name+".complete.private.zip")
    with zipfile.ZipFile(zpath,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for row in final:
            b=read_regular(writer.root/row["path"],FILE_CAP)
            info=zipfile.ZipInfo(row["path"],(2000,1,1,0,0,0))
            info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
            info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
    fd=os.open(zpath,os.O_RDONLY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    d=descriptor(zpath,ZIP_CAP)
    with zipfile.ZipFile(zpath) as z:
        need(z.testzip() is None,"ZIP_CRC")
        need(len(z.infolist())==len(final),"ZIP_MEMBER_COUNT")
        for row in final:
            need(z.read(row["path"])==read_regular(writer.root/row["path"],FILE_CAP),
                 "ZIP_FULL_BYTE_READBACK")
    fsync_dir(writer.root.parent)
    return dict(path=str(zpath),members=len(final),uncompressed_bytes=total,**d)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("metadata","science"),required=True)
    for key in ("package","input-root","output","freeze-sha"):p.add_argument("--"+key,required=True)
    for key in ("runtime","runtime-sha","review","review-sha","admission","admission-sha"):
        p.add_argument("--"+key)
    args=p.parse_args()
    started=time.monotonic();cpu_started=time.process_time()
    resources()
    package=Path(args.package).resolve(strict=True)
    input_root=Path(args.input_root).resolve(strict=True)
    output=Path(args.output)
    need(output.is_absolute() and not output.exists() and output.parent.is_dir()
         and not output.is_symlink(),"NEW_OUTPUT_NAMESPACE")
    need(output.name==("metadata_once" if args.mode=="metadata" else "actual_once"),
         "FIXED_PHASE_OUTPUT_NAME")
    def checkpoint():
        need(time.monotonic()-started<WORK_SECONDS,"WORK_DEADLINE")
    freeze,source_before=sources(package,args.freeze_sha)
    binding=json.loads(read_regular(package/"INPUT_BINDINGS.json",SOURCE_CAP))
    need(binding["execution_id"]==KEY,"INPUT_BINDING_ID")
    # All authorizations are checked before opening an output namespace or importing a target.
    expected=None
    if args.mode=="science":
        need(all(getattr(args,k) for k in ("runtime","runtime_sha","review","review_sha",
                                          "admission","admission_sha")),"ROOT_BINDINGS_REQUIRED")
        review=file_json(args.review,args.review_sha)
        admission=file_json(args.admission,args.admission_sha)
        metadata=file_json(args.runtime,args.runtime_sha)
        need(review["schema"]=="hepta.same12.f32-finite-repair.source-review.v1"
             and review["review_pass"] is True
             and review["source_freeze_sha256"]==args.freeze_sha,"SOURCE_REVIEW")
        need(admission["schema"]=="hepta.same12.f32-finite-repair.root-admission.v1"
             and admission["execution_id"]==KEY
             and admission["scientific_execution_admitted"] is True
             and admission["automatic_retry"] is False
             and admission["source_freeze_sha256"]==args.freeze_sha
             and admission["review_sha256"]==args.review_sha
             and admission["runtime_sha256"]==args.runtime_sha
             and admission["external_owner"]["success_seconds"]==55
             and admission["external_owner"]["cleanup_seconds"]==1,
             "ROOT_SCIENTIFIC_ADMISSION")
        need(metadata["schema"]=="hepta.same12.f32-finite-repair.metadata-result.v1"
             and metadata["status"]=="PASS" and metadata["execution_id"]==KEY
             and metadata["source_freeze_sha256"]==args.freeze_sha,"SUCCESSFUL_METADATA")
        expected=metadata["runtime"]
    writer=Writer(output);meter=None;completed=False;failure=None;exit_code=1;archive=None
    try:
        writer.save("INTENT.json",jbytes({"execution_id":KEY,"mode":args.mode,
                    "source_freeze_sha256":args.freeze_sha,"source_before":source_before,
                    "candidate_proposals_max":162,"new_solver_calls":0,"consumer_calls":0,
                    "runtime_expected_sha256":args.runtime_sha,"root_review_sha256":args.review_sha,
                    "root_admission_sha256":args.admission_sha,
                    "external_owner_still_requires_actual_terminal":True}))
        runtime_before=runtime()
        writer.save("RUNTIME_BEFORE.private.json",jbytes(runtime_before))
        if expected is not None:need(runtime_before==expected,"ACTUAL_RUNTIME_BEFORE_EQUAL")
        input_before=raw_inputs(input_root,binding,checkpoint)
        writer.save("INPUTS_BEFORE.private.json",jbytes(input_before))
        if args.mode=="science":
            K=load_source(package,freeze,"source/finite_repair.py","finite162_kernel")
            A=load_source(package,freeze,"source/saved_inputs.py","finite162_saved_inputs")
            meter=K.Meter(checkpoint)
            private_raw,input_read=A.read_verified(str(input_root),checkpoint)
            writer.save("INPUT_CONSUMPTION_BEFORE.private.json",jbytes(input_read))
            writer.record("PREPARATION_INTENT",{"rows":379,"dimension":12})
            context,saved_J=A.prepare_kernel(K,private_raw,meter)
            writer.record("PREPARATION_RETURN",{"counts":dict(meter.counts)})
            raw,result=K.repair(context,saved_J,writer.record,checkpoint)
            writer.save("SELECTED.f32le",raw)
            result["input_consumption"]=input_read
            result["owner_wall_seconds_before_postchecks"]=time.monotonic()-started
            result["owner_CPU_seconds_before_postchecks"]=time.process_time()-cpu_started
            writer.save("FINITE_RESULT.private.json",jbytes(result))
            input_after=A.verify_again(str(input_root),private_raw,checkpoint)
            writer.save("INPUT_CONSUMPTION_AFTER.private.json",jbytes(input_after))
        input_after_plain=raw_inputs(input_root,binding,checkpoint)
        writer.save("INPUTS_AFTER.private.json",jbytes(input_after_plain))
        need(input_after_plain==input_before,"INPUTS_BEFORE_AFTER_EQUAL")
        # Persist both after observations and a comparison before any rejecting gate.
        runtime_after=runtime()
        writer.save("RUNTIME_AFTER.private.json",jbytes(runtime_after))
        writer.save("RUNTIME_DIFF.json",jbytes({
            "equal":runtime_before==runtime_after,
            "changed_file_paths":sorted(k for k in set(runtime_before["observed_files"])|
                                        set(runtime_after["observed_files"])
                                 if runtime_before["observed_files"].get(k)!=
                                    runtime_after["observed_files"].get(k)),
            "before_sha256":hashlib.sha256(jbytes(runtime_before)).hexdigest(),
            "after_sha256":hashlib.sha256(jbytes(runtime_after)).hexdigest()}))
        _,source_after=sources(package,args.freeze_sha)
        writer.save("SOURCE_AFTER.json",jbytes(source_after))
        need(source_before==source_after and runtime_before==runtime_after,
             "SOURCE_AND_OBSERVED_RUNTIME_UNCHANGED")
        checkpoint()
        if args.mode=="metadata":
            writer.save("METADATA_RESULT.json",jbytes({
                "schema":"hepta.same12.f32-finite-repair.metadata-result.v1",
                "status":"PASS","execution_id":KEY,"source_freeze_sha256":args.freeze_sha,
                "runtime":runtime_before,"input_files":input_before,
                "source_members":source_before,"target_imports":0,"scientific_calls":0}))
        else:
            writer.save("COUNTS.private.json",jbytes(meter.counts))
        completed=True;exit_code=0
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc)[:4000],
                 "traceback":traceback.format_exc(limit=12),
                 "counts":{} if meter is None else dict(meter.counts),
                 "wall_seconds":time.monotonic()-started,
                 "CPU_seconds":time.process_time()-cpu_started,
                 "incomplete_does_not_publish_a_qualified_candidate":True}
        if time.monotonic()-started<ALARM_SECONDS:
            writer.save("FAILURE.private.json",jbytes(failure))
    finally:
        # A hard exit may leave only the already-fsynced prefix. Never rerun this ID.
        if time.monotonic()-started<ALARM_SECONDS:
            writer.save("TERMINAL.private.json",jbytes({
                "schema":"hepta.same12.f32-finite-repair.internal-terminal.v1",
                "execution_id":KEY,"mode":args.mode,"core_and_postchecks_completed":completed,
                "intended_exit":exit_code,"journal_complete_records":writer.records,
                "wall_seconds_before_finalization":time.monotonic()-started,
                "CPU_seconds_before_finalization":time.process_time()-cpu_started,
                "actual_external_exit_pending":True,
                "internal_terminal_is_not_external_success":True}))
        writer.close()
    try:
        archive=bundle(writer)
    except BaseException as exc:
        exit_code=1
        # Original terminal remains historical; stdout and Root exit override it.
        print(json.dumps({"execution_id":KEY,"status":"FINALIZATION_FAILED",
              "error_type":type(exc).__name__,"error":str(exc)[:1000],
              "completed_before_finalization":completed}),flush=True)
        return exit_code
    need(time.monotonic()-started<ALARM_SECONDS,"FINAL_SUCCESS_TIME_GATE")
    print(json.dumps({"execution_id":KEY,"mode":args.mode,"status":"COMPLETED" if exit_code==0 else "FAILED",
          "archive":archive,"wall_seconds_after_fsync":time.monotonic()-started,
          "CPU_seconds_after_fsync":time.process_time()-cpu_started,
          "intended_exit":exit_code,"external_terminal_required":True}),flush=True)
    return exit_code


if __name__=="__main__":
    raise SystemExit(main())
