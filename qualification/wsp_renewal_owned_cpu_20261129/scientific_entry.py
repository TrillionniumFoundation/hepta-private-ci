"""One fresh scientific Python, origin before complete local input staging."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import sys
import time
import traceback
import zipfile

CAP = 32 << 20


def cpu():
    a, b = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime


def bounded(path, sha, size=None):
    if Path(path).is_symlink():
        raise ValueError("regular owned complete input required")
    with Path(path).open("rb") as stream:
        raw = stream.read(CAP + 1)
    if len(raw)>CAP or hashlib.sha256(raw).hexdigest()!=sha or (size is not None and len(raw)!=size):
        raise ValueError("source/input complete bytes differ")
    return raw


def save(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def json_save(path, value):
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    save(path,raw)
    return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def stage(objects, data, source_objects, transport, members, budget, work=None):
    objects.mkdir(mode=0o700, exist_ok=False); data.mkdir(mode=0o700, exist_ok=False)
    expected = {s["path"]:s for s in members}
    if len(members)!=178 or len(expected)!=178:
        raise ValueError("fixed178 source membership")
    source_map = {s["alias"]:s["path"] for s in source_objects}
    pins = {s["path"]:s for s in transport["objects"]}
    aliases = {"hidden_"+str(f)+".npz" for f in (11,23,37,53,71)} | {"OTHER173.zip"}
    if len(source_objects)!=6 or set(source_map)!=aliases or set(pins)!=aliases:
        raise ValueError("six complete original objects")
    if work is None:work={}
    work.update(object_reads=0,object_bytes=0,member_writes=0,member_bytes=0,
        object_reads_attempted=0,member_reads_attempted=0)
    for alias in sorted(aliases):
        budget()
        pin = pins[alias]
        work["object_reads_attempted"]+=1
        raw = bounded(source_map[alias],pin["sha256"],pin["bytes"])
        work["object_reads"]+=1;work["object_bytes"]+=len(raw)
        save(objects/alias,raw)
    hidden = {"inputs/hidden/fit_"+str(f)+".npz":"hidden_"+str(f)+".npz"
        for f in (11,23,37,53,71)}
    with zipfile.ZipFile(objects/"OTHER173.zip") as archive:
        names = archive.namelist()
        if len(names)!=173 or len(set(names))!=173 or set(names)!=set(expected)-set(hidden):
            raise ValueError("exact173 auxiliary members required")
        for relative,pin in expected.items():
            budget()
            work["member_reads_attempted"]+=1
            p=PurePosixPath(relative)
            if p.is_absolute() or ".." in p.parts or p.as_posix()!=relative:
                raise ValueError("unsafe input member")
            if relative in hidden:
                raw=bounded(objects/hidden[relative],pin["sha256"],pin["bytes"])
            else:
                info=archive.getinfo(relative)
                if info.file_size!=pin["bytes"] or info.file_size>CAP:
                    raise ValueError("auxiliary original size differs")
                with archive.open(info) as stream:raw=stream.read(pin["bytes"]+1)
                if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:
                    raise ValueError("auxiliary complete original bytes differ")
            target=data/relative;target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            save(target,raw);work["member_writes"]+=1;work["member_bytes"]+=len(raw)
    budget()
    return work


def main(request_path, request_sha):
    origin=dict(pid=os.getpid(),monotonic=time.monotonic(),cpu_before_download=cpu())
    request=json.loads(bounded(request_path,request_sha))
    root=Path(request["owned_root"]);work=root/"work"
    work.mkdir(mode=0o700,exist_ok=False)
    def budget():
        if cpu()>480 or time.monotonic()-origin["monotonic"]>540:
            raise TimeoutError("complete science staging/execution budget")
    staging={}
    try:
        if request["mode"]!="scientific" or request["entry"]["sha256"]!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest():
            raise ValueError("source-authenticated scientific entry required")
        driver=Path(request["driver"]["path"])
        bounded(driver,request["driver"]["sha256"])
        protocol=json.loads(bounded(driver.parent/"DRIVER_PROTOCOL.json",request["study_protocol_sha256"]))
        if protocol["status"]!="FROZEN_FOR_ONE_STUDY" or protocol["execution_profile"]["kind"]!="rog_owned_cpu":
            raise ValueError("fixed CPU fallback protocol is not frozen")
        manifest=json.loads(bounded(driver.parent/"INPUT_MEMBERS.json",protocol["input_members_sha256"]))
        staging=stage(work/"objects",work/"data",request["source_objects"],
            protocol["transport"],manifest["files"],budget,staging)
        staging_pin=json_save(work/"STAGING_RECEIPT.json",dict(origin=origin,work=staging,cpu=cpu(),
            wall=time.monotonic()-origin["monotonic"],no_model_calls_in_staging=True))
        config=dict(request["config"],data=str(work/"data"),objects=str(work/"objects"),
            artifacts=str(work),output=str(work/"attempt"),job_index=request["job_index"],
            profile_receipt=request["profile"]["path"],staging_receipt=staging_pin)
        budget()
        if "run_cell" in sys.modules:
            raise ValueError("fresh curated scientific process required")
        spec=importlib.util.spec_from_file_location("run_cell",driver)
        module=importlib.util.module_from_spec(spec);sys.modules["run_cell"]=module
        spec.loader.exec_module(module)
        result=module.execute(config,origin,request["study_protocol_sha256"])
        json_save(work/"ENTRY_RETURN.json",dict(status="RETURNED",post_summary=result["post_summary_fsync_cost"],
            cost=dict(cpu=cpu(),wall=time.monotonic()-origin["monotonic"])))
        budget()
    except BaseException:
        try:json_save(work/"ENTRY_FAILURE.json",dict(error=traceback.format_exc(),staging_work=staging,
            cpu=cpu(),wall=time.monotonic()-origin["monotonic"]))
        except BaseException:pass
        raise


if __name__=="__main__":
    main(*sys.argv[1:])
