"""Metadata-only codec probe: package/native identities, no media or array calculation."""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys
import traceback

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out:raise ValueError("Duplicate JSON key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def identity(path,cap=128*1024*1024):
    from native_identity import LIBC, frozen_libc_identity
    if str(path) == LIBC["path"]:
        return frozen_libc_identity(path, cap)
    p=Path(path)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):
        raise ValueError("Canonical nonsymlink identity file")
    h=hashlib.sha256();n=0
    with p.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:
            raise ValueError("Bounded regular identity")
        for b in iter(lambda:f.read(1048576),b""):
            h.update(b);n+=len(b)
        z=os.fstat(f.fileno())
    token=lambda v:(v.st_dev,v.st_ino,v.st_size,v.st_mtime_ns,v.st_ctime_ns)
    if token(a)!=token(z) or n!=a.st_size:raise ValueError("Identity changed during read")
    return {"path":str(p),"bytes":n,"sha256":h.hexdigest()}
def write(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        v=memoryview(raw)
        while v:
            n=os.write(fd,v)
            if not 0<n<=len(v):raise OSError("Nonprogressing write")
            v=v[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if Path(path).read_bytes()!=raw:raise OSError("Output readback")
def normalize(x):return re.sub(r"[-_.]+","-",x).lower()
def packages():
    out={}
    for d in importlib.metadata.distributions():
        name=normalize(d.metadata["Name"])
        if name in out:raise ValueError("Duplicate distribution")
        out[name]=d.version
    return out
def inventory(root):
    root=Path(root);files={};links={};total=0
    for p in sorted(root.rglob("*")):
        name=p.relative_to(root).as_posix()
        if p.is_symlink():
            if name!="lib64" or os.readlink(p)!="lib":
                raise ValueError("Only the standard venv lib64->lib link is permitted")
            links[name]="lib";continue
        if p.is_dir():continue
        rec=identity(p);total+=rec["bytes"];files[name]={k:rec[k] for k in ("bytes","sha256")}
        if len(files)>14000 or total>512*1024*1024:raise ValueError("Bounded codec environment inventory")
    return {"files":files,"links":links,"total_bytes":total}
def mapped_files():
    raw=Path("/proc/self/maps").read_text()
    paths=set()
    for line in raw.splitlines():
        parts=line.split(None,5)
        if len(parts)==6 and parts[5].startswith("/"):
            value=parts[5]
            if value.endswith(" (deleted)"):raise ValueError("Deleted mapped native identity")
            p=Path(value).resolve()
            if p.is_file():paths.add(str(p))
    if len(paths)>256:raise ValueError("Bounded actual native map")
    records=[identity(path) for path in sorted(paths)]
    if sum(x["bytes"] for x in records)>512*1024*1024:raise ValueError("Native-map byte bound")
    return raw,records
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--plan",required=True);ap.add_argument("--plan-sha256",required=True)
    ap.add_argument("--source-manifest-sha256",required=True)
    ap.add_argument("--venv",required=True);ap.add_argument("--output",required=True)
    a=ap.parse_args();root=Path(a.output);root.mkdir(mode=0o700)
    result=None
    try:
        raw=Path(a.plan).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("Frozen installer plan")
        plan=parse(raw)
        if plan["schema"]!="natural400.minimal-codec-install-plan.v1":raise ValueError("Codec profile")
        venv=Path(a.venv)
        if (not venv.is_absolute() or venv.resolve()!=venv or sys.prefix!=str(venv)
            or sys.base_prefix==sys.prefix or platform.python_version()!="3.12.3"
            or sys.implementation.name!="cpython"):
            raise ValueError("Independent actual CPython3.12.3 venv")
        executable=identity(Path(sys.executable).resolve())
        if (executable["sha256"]!=plan["base_python"]["sha256"]
            or executable["bytes"]!=plan["base_python"]["bytes"]):
            raise ValueError("Copied Python binary identity")
        installed=packages()
        if installed!=plan["packages"]:raise ValueError("Exactly av/NumPy/system-pip; no encoder packages")
        for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            if os.environ.get(name)!="1":raise ValueError("Four single-thread settings")
        # Load the standard transport libraries without opening any network connection.
        import ssl
        import urllib.request
        import http.client
        import email.message
        import fractions
        import resource
        import subprocess
        import zipfile
        import av
        import numpy as np
        if av.__version__!="19.1.0" or np.__version__!="2.4.6":raise ValueError("Fixed codec versions")
        if "torch" in sys.modules or "transformers" in sys.modules:raise ValueError("No model imports")
        modules={}
        for name in ("av","av._bundle","numpy","numpy._core._multiarray_umath"):
            spec=importlib.util.find_spec(name)
            if spec is None or not spec.origin:raise ValueError("Actual codec module origin")
            path=Path(spec.origin).resolve()
            if not path.is_relative_to(venv):raise ValueError("All codec module origins inside owned venv")
            modules[name]=identity(path)
        maps,loaded=mapped_files()
        write(root/"NATIVE_MAPS.original.txt",maps.encode())
        all_files=inventory(venv)
        native_inventory={name:rec for name,rec in all_files["files"].items()
            if ".so" in Path(name).name or name.startswith("bin/python")}
        result={"schema":"natural400.minimal-codec-environment.v1","complete":True,
            "source_manifest_sha256":a.source_manifest_sha256,"install_plan_sha256":a.plan_sha256,
            "python_version":platform.python_version(),"python_implementation":sys.implementation.name,
            "invoked_python":sys.executable,"resolved_python":executable["path"],"python":executable,
            "sys_prefix":sys.prefix,"sys_base_prefix":sys.base_prefix,"platform":platform.platform(),
            "packages":installed,"module_files":modules,"venv_inventory":all_files,
            "native_inventory":native_inventory,"actual_mapped_files":loaded,
            "av_library_versions":{k:list(v) for k,v in av.library_versions.items()},
            "openssl_version":ssl.OPENSSL_VERSION,
            "av_open_doc":av.open.__doc__,"media_opens":0,"codec_decode_calls":0,
            "model_imports":0,"encoder_calls":0,"network_calls":0,
            "scope":"independent minimal codec environment, not full39 encoder restoration"}
        write(root/"ENVIRONMENT.json",canonical(result))
        print(json.dumps({"complete":True,"packages":installed,"files":len(all_files["files"]),
            "native_files":len(native_inventory),"loaded_maps":len(loaded),"media_opens":0},sort_keys=True))
        return 0
    except BaseException as exc:
        try:write(root/"FAILURE.json",canonical({"type":type(exc).__name__,"message":str(exc),
            "traceback":traceback.format_exc(),"environment_returned":result is not None}))
        except BaseException as other:exc.add_note("Additional metadata retention: "+repr(other))
        raise
if __name__=="__main__":raise SystemExit(main())
