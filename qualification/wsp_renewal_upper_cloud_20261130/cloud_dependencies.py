"""Whole pinned NumPy wheel preparation inside the original scientific budget."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import stat
import sys
import sysconfig
import time
import traceback
import urllib.request
import zipfile


def digest(raw):return hashlib.sha256(raw).hexdigest()
def pin(raw):return dict(bytes=len(raw),sha256=digest(raw))
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def cpu():
    a,b=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime+a.ru_stime+b.ru_utime+b.ru_stime


def sync(directory):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def save(path,raw):
    if len(raw)>1<<20:raise ValueError("bounded dependency metadata")
    used=sum(p.stat().st_size for p in path.parent.glob("*.json") if p.is_file())
    if used+len(raw)>2<<20:raise ValueError("aggregate dependency metadata cap")
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    sync(path.parent)
    allocated=path.parent.stat().st_blocks*512+sum(p.stat().st_blocks*512 for p in path.parent.glob("*.json"))
    if allocated>2<<20:raise ValueError("allocated dependency metadata cap")
    return pin(raw)


def select(manifest,identity):
    if (identity["implementation"]!="cpython" or identity["platform"]!="linux"
            or identity["machine"]!="x86_64" or identity["gil_disabled"]
            or identity["libc"][0]!="glibc" or list(map(int,identity["libc"][1].split(".")[:2]))<manifest["minimum_glibc"]):
        raise ValueError("unsupported exact dependency platform")
    row=manifest["records"].get(identity["cache_tag"])
    if row is None or row["soabi"]!=identity["soabi"]:raise ValueError("exact cache_tag/SOABI differs")
    return row


def download(row,path,manifest,work,budget):
    work["downloads_attempted"]=work.get("downloads_attempted",0)+1;budget()
    request=urllib.request.Request(row["url"],headers={"Accept-Encoding":"identity"})
    h=hashlib.sha256();size=0
    with path.open("xb") as out,urllib.request.urlopen(request,timeout=30) as response:
        if response.status!=200 or response.geturl()!=row["url"]:raise ValueError("frozen wheel HTTP identity")
        while True:
            budget();block=response.read(1<<20)
            if not block:break
            size+=len(block);work["download_bytes_observed"]=size
            if size>manifest["maximum_download_bytes"]:raise ValueError("wheel byte cap")
            out.write(block);h.update(block)
        out.flush();os.fsync(out.fileno())
    sync(path.parent);work["wheel_allocated_bytes"]=path.stat().st_blocks*512
    if work["wheel_allocated_bytes"]>manifest["maximum_download_bytes"]:raise ValueError("wheel allocation cap")
    if h.hexdigest()!=row["sha256"]:raise ValueError("complete official wheel SHA differs")
    work["whole_wheels_authenticated"]=1;budget()
    return dict(bytes=size,sha256=h.hexdigest())


def unpack(path,site,manifest,work,budget):
    site.mkdir(mode=0o700,exist_ok=False);records=[];directories={site};total=0
    with zipfile.ZipFile(path) as archive:
        infos=archive.infolist()
        if not 1<=len(infos)<=manifest["maximum_members"]:raise ValueError("bounded whole wheel members")
        names=set()
        for info in infos:
            name=info.filename[:-1] if info.is_dir() else info.filename;p=PurePosixPath(name)
            kind=stat.S_IFMT(info.external_attr>>16)
            if (not name or str(p)!=name or p.is_absolute() or "\\" in name or "\0" in name
                    or ".." in p.parts or name in names or kind not in (0,stat.S_IFREG,stat.S_IFDIR)
                    or (kind and info.is_dir()!=(kind==stat.S_IFDIR))
                    or info.flag_bits&1 or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                    or not 0<=info.file_size<=manifest["maximum_member_bytes"]):
                raise ValueError("unique regular complete wheel member")
            names.add(name);total+=info.file_size
        if total>manifest["maximum_unpacked_bytes"]:raise ValueError("whole installed tree byte cap")
        for info in infos:
            work["members_attempted"]=work.get("members_attempted",0)+1;budget()
            target=site.joinpath(*PurePosixPath(info.filename).parts)
            if info.is_dir():target.mkdir(mode=0o700,parents=True,exist_ok=True);directories.add(target);continue
            target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            current=target.parent
            while current!=site:directories.add(current);current=current.parent
            h=hashlib.sha256();size=0
            with archive.open(info) as stream,target.open("xb") as out:
                while True:
                    budget();block=stream.read(1<<20)
                    if not block:break
                    size+=len(block);work["member_bytes_observed"]=work.get("member_bytes_observed",0)+len(block)
                    if size>info.file_size:raise ValueError("member expanded beyond original length")
                    out.write(block);h.update(block)
                out.flush();os.fsync(out.fileno())
            if size!=info.file_size:raise ValueError("complete member length")
            records.append(dict(path=info.filename,bytes=size,sha256=h.hexdigest()))
            work["members_completed"]=work.get("members_completed",0)+1
    for directory in sorted(directories,key=lambda p:len(p.parts),reverse=True):sync(directory)
    allocated=sum(p.stat().st_blocks*512 for p in [site,*site.rglob("*")])
    if allocated>manifest["maximum_installed_allocated_bytes"]:raise ValueError("installed allocation cap")
    budget();return records,dict(unpacked_bytes=total,allocated_bytes=allocated,members=len(infos))


def prepare(source,job,origin):
    source=Path(source).resolve();root=Path("dependencies");owned=False;work={};record={}
    def budget():
        if origin["pid"]!=os.getpid() or cpu()>480 or time.monotonic()-origin["monotonic"]>540:
            raise TimeoutError("same scientific480CPU/540wall budget")
    try:
        budget();raw=(source/"CLOUD_PROTOCOL.json").read_bytes();p=json.loads(raw)
        if digest(raw)!=job["protocol_sha256"] or p["status"]!="FROZEN_FOR_ONE_STUDY":
            raise ValueError("frozen scientific source required before dependency preparation")
        for name in ("cloud_dependencies.py","WHEELS.json"):
            if pin((source/name).read_bytes())!=p["files"][name]:raise ValueError("frozen dependency source")
        if any(k=="numpy" or k.startswith("numpy.") for k in sys.modules):raise ValueError("no preloaded NumPy")
        if not sys.dont_write_bytecode:raise ValueError("no dependency bytecode mutation")
        identity=dict(implementation=sys.implementation.name,cache_tag=sys.implementation.cache_tag,
            soabi=sysconfig.get_config_var("SOABI"),platform=sys.platform,machine=platform.machine(),
            libc=list(platform.libc_ver()),gil_disabled=bool(sysconfig.get_config_var("Py_GIL_DISABLED")))
        manifest=json.loads((source/"WHEELS.json").read_bytes());row=select(manifest,identity)
        root.mkdir(mode=0o700,exist_ok=False);owned=True;sync(root.parent)
        record=dict(schema="hepta-upper-owned-dependency-v1",stage="PREPARE_STARTED",identity=identity,
            source_sha256=p["files"]["cloud_dependencies.py"]["sha256"],manifest_sha256=p["files"]["WHEELS.json"]["sha256"],
            protocol_sha256=job["protocol_sha256"],origin=origin,wheel=row,work=work,
            setup_in_original_scientific_budget=True,whole_wheel_removed_before_science=True,
            source_download_retry=False,neural_model_calls=0,graph_builds=0)
        save(root/"INTENT.json",canonical(record))
        record["wheel_bytes"]=download(row,root/"numpy.whl",manifest,work,budget)
        members,space=unpack(root/"numpy.whl",root/"site",manifest,work,budget)
        record["members_manifest"]=save(root/"MEMBERS.json",canonical(members));record["storage"]=space
        extension="numpy/_core/_multiarray_umath."+identity["soabi"]+".so"
        found=[r for r in members if r["path"]==extension]
        if len(found)!=1:raise ValueError("unique original ABI-specific NumPy extension")
        record["numpy_extension"]=found[0]
        record["site_relative"]="dependencies/site";record["stage"]="INSTALLATION_DURABLE"
        record["installation_cost_prefix"]=dict(cpu_seconds=cpu(),wall_seconds=time.monotonic()-origin["monotonic"])
        record["installation_seal"]=save(root/"INSTALLED.json",canonical(record))
        work["wheel_unlinks_attempted"]=1;budget()
        (root/"numpy.whl").unlink();sync(root);work["wheel_unlinks_completed"]=1
        if (root/"numpy.whl").exists():raise ValueError("wheel must be absent before scientific admission")
        record["stage"]="WHOLE_WHEEL_DURABLY_PREPARED"
        record["cost_prefix"]=dict(cpu_seconds=cpu(),wall_seconds=time.monotonic()-origin["monotonic"])
        receipt=save(root/"RECEIPT.json",canonical(record));budget()
        sys.path.insert(0,str((root/"site").resolve()))
        return dict(record=record,receipt=receipt)
    except BaseException:
        record.update(stage="FAILED_OR_UNKNOWN",error=traceback.format_exc()[-8192:],work=work,
            observed_cost_prefix=dict(cpu_seconds=cpu(),wall_seconds=time.monotonic()-origin["monotonic"]))
        if owned:
            try:save(root/"FAILURE.json",canonical(record))
            except BaseException:record["failure_ack_unknown"]=True
        print(json.dumps({"dependency_failure_prefix":record},sort_keys=True,allow_nan=False),file=sys.stderr)
        raise


def verify(prepared,protocol,origin):
    """Same-process installed source provenance; no provider authority."""
    record=prepared["record"];raw=(Path("dependencies")/"RECEIPT.json").read_bytes()
    if (pin(raw)!=prepared["receipt"] or json.loads(raw)!=record
            or record["stage"]!="WHOLE_WHEEL_DURABLY_PREPARED" or record["origin"]!=origin
            or record["source_sha256"]!=protocol["files"]["cloud_dependencies.py"]["sha256"]
            or record["manifest_sha256"]!=protocol["files"]["WHEELS.json"]["sha256"]):
        raise ValueError("original completed dependency receipt differs")
    installed=(Path("dependencies")/"INSTALLED.json").read_bytes()
    if (pin(installed)!=record["installation_seal"] or (Path("dependencies")/"numpy.whl").exists()
            or record["work"]["wheel_unlinks_completed"]!=1):
        raise ValueError("durable installation and wheel-removal stage differ")
    site=Path("dependencies/site").resolve();np=sys.modules["numpy"]
    extension=Path(np._core._multiarray_umath.__file__).resolve()
    if (np.__version__!="2.3.5" or Path(np.__file__).resolve()!=site/"numpy/__init__.py"
            or extension!=site/record["numpy_extension"]["path"]
            or pin(extension.read_bytes())!={k:record["numpy_extension"][k] for k in ("bytes","sha256")}):
        raise ValueError("actual NumPy import differs from complete owned wheel")
    return record
