"""Create-only, local-wheel-only codec venv. No media, model, cloud or package GET."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import time
import traceback
import zipfile

IO_SHA="cea1eaa283138a7c9ab484730b1b1c0b71fdd79a48beb88e1dac6072dd272ca4"
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def desc(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def parse(raw):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out:raise ValueError("Duplicate JSON key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def read(path,cap):
    p=Path(path)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):
        raise ValueError("Absolute nonsymlink file")
    with p.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:
            raise ValueError("Bounded regular file")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    key=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    if key(a)!=key(b) or len(raw)!=a.st_size:raise ValueError("File changed while reading")
    return raw
def admit(a):
    root=Path(a.source);mf=read(root/"SOURCE_MANIFEST.json",65536)
    if desc(mf)["sha256"]!=a.source_manifest_sha256:raise ValueError("Frozen source manifest")
    m=parse(mf)
    if m["schema"]!="natural400.minimal-codec-source.v1":raise ValueError("Exact source profile")
    if set(x.name for x in root.iterdir())!=set(m["members"])|{"SOURCE_MANIFEST.json"}:
        raise ValueError("Exact source members")
    files={}
    for name,pin in m["members"].items():
        if not re.fullmatch(r"[A-Za-z0-9_]+[.][A-Za-z0-9_]+",name):raise ValueError("Canonical source member")
        raw=read(root/name,1024*1024)
        if desc(raw)!=pin:raise ValueError("Source changed: "+name)
        files[name]=raw
    files["SOURCE_MANIFEST.json"]=mf
    if sum(map(len,files.values()))>2*1024*1024 or not 5<=len(m["members"])<=12:
        raise ValueError("Bounded complete source closure")
    if Path(__file__).resolve()!=root/"build_codec_environment.py":raise ValueError("Admitted build entry")
    if desc(files["fresh_io.py"])["sha256"]!=IO_SHA:raise ValueError("Original checked I/O helper")
    pub_raw=read(a.publication,262144)
    if desc(pub_raw)["sha256"]!=a.publication_sha256:raise ValueError("Actual publication pin")
    pub=parse(pub_raw)
    if (pub.get("schema")!="natural400.minimal-codec-publication.v1"
        or pub.get("repository")!="TrillionniumFoundation/hepta-private-ci"
        or not re.fullmatch("[0-9a-f]{40}",a.published_commit)
        or pub.get("commit")!=a.published_commit or not re.fullmatch("[0-9a-f]{40}",pub.get("tree",""))
        or pub.get("source_manifest_sha256")!=a.source_manifest_sha256
        or pub.get("all_source_paths_verified") is not True
        or pub.get("source_files")!={n:desc(v) for n,v in files.items()}):
        raise ValueError("Actual root source publication")
    spec=importlib.util.spec_from_file_location("fresh_io",root/"fresh_io.py")
    io=importlib.util.module_from_spec(spec);spec.loader.exec_module(io)
    plan=parse(files["CODEC_INSTALL_PLAN.json"])
    if plan["schema"]!="natural400.minimal-codec-install-plan.v1":raise ValueError("Frozen local installer plan")
    if (platform.python_version()!=plan["base_python"]["version"] or
        sys.executable!=plan["base_python"]["path"] or sys.implementation.name!="cpython"):
        raise ValueError("Pinned base CPython")
    for pin in (plan["base_python"],plan["venv_module"]):
        actual=desc(read(pin["path"],32*1024*1024))
        if actual!={k:pin[k] for k in ("bytes","sha256")}:raise ValueError("Base interpreter/venv module changed")
    return files,pub_raw,pub,plan,io

def run_child(root,label,command,seconds,io,env):
    request={"role":label,"command":command,"timeout_seconds":seconds,"env":env,"new_network_allowed":False}
    io.write(root/(label+"_REQUEST.json"),canonical(request))
    started=time.monotonic();timed_out=False;p=None;failure=None;code=None
    out_name=root/(label+"_stdout.original");err_name=root/(label+"_stderr.original")
    try:
        with out_name.open("xb") as out,err_name.open("xb") as err:
            p=subprocess.Popen(command,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err)
            try:code=p.wait(timeout=seconds)
            except subprocess.TimeoutExpired:
                timed_out=True;p.kill();code=p.wait()
            finally:
                out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
    except BaseException as exc:failure=exc
    finally:
        result={"role":label,"command":command,"pid":None if p is None else p.pid,
            "exit_code":code,"timed_out":timed_out,"wall_seconds":time.monotonic()-started,
            "stdout":None if not out_name.exists() else desc(read(out_name,16*1024*1024)),
            "stderr":None if not err_name.exists() else desc(read(err_name,16*1024*1024)),
            "error":None if failure is None else {"class":type(failure).__name__,"message":str(failure)}}
        try:io.write(root/(label+"_PROCESS.json"),canonical(result))
        except BaseException as exc:
            if failure is None:failure=exc
            else:failure.add_note("Additional process receipt: "+repr(exc))
    if failure is not None:raise failure
    if code!=0 or timed_out:raise RuntimeError("First "+label+" process failed; no retry")
    return result

def complete_archive(root,io):
    files={};links={};total=0
    for p in sorted(root.rglob("*")):
        name=p.relative_to(root).as_posix()
        if p.is_symlink():
            if name!="venv/lib64" or os.readlink(p)!="lib":raise ValueError("Only standard venv lib64 link")
            links[name]="lib";continue
        if p.is_dir():continue
        raw=read(p,128*1024*1024);files[name]=desc(raw);total+=len(raw)
        if len(files)>14000 or total>512*1024*1024:raise ValueError("Complete environment archive bound")
    mf=canonical({"schema":"natural400.codec-environment-archive.v1","members":files,"symlinks":links})
    io.write(root/"FILE_MANIFEST.json",mf);files["FILE_MANIFEST.json"]=desc(mf)
    target=Path(str(root)+".original.zip")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for name in sorted(files):z.writestr(name,read(root/name,128*1024*1024))
        for name,value in sorted(links.items()):
            item=zipfile.ZipInfo(name);item.create_system=3;item.external_attr=(stat.S_IFLNK|0o777)<<16
            z.writestr(item,value.encode())
    if target.stat().st_size>256*1024*1024:raise ValueError("Bounded complete environment ZIP")
    with zipfile.ZipFile(target) as z:
        if len(z.infolist())!=len(files)+len(links) or set(z.namelist())!=set(files)|set(links):
            raise ValueError("Full original ZIP membership")
        for name,pin in files.items():
            if desc(z.read(name))!=pin:raise ValueError("ZIP SHA/CRC/EOF mismatch")
        for name,value in links.items():
            info=z.getinfo(name)
            if not stat.S_ISLNK(info.external_attr>>16) or z.read(name)!=value.encode():
                raise ValueError("Preserved symlink identity")
    h=hashlib.sha256();n=0
    with target.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b);n+=len(b)
    return {"path":str(target),"bytes":n,"sha256":h.hexdigest(),
        "file_members":len(files),"symlink_members":len(links),"all_member_SHA_CRC_EOF":True}

def main():
    ap=argparse.ArgumentParser()
    for name in ("source","source-manifest-sha256","publication","publication-sha256","published-commit","output"):
        ap.add_argument("--"+name,required=True)
    a=ap.parse_args();files,pub_raw,pub,plan,io=admit(a)
    root=Path(a.output)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError("Canonical new owned output")
    if shutil.disk_usage(root.parent).free<1024**3:raise ValueError("One GiB preservation space")
    root.mkdir(mode=0o700)
    error=None;processes=[];environment=None;archive=None
    started=time.monotonic()
    # No ambient authentication/index configuration is propagated to the installer.
    env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8",
         "PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1",
         "MKL_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1","PIP_CONFIG_FILE":"/dev/null"}
    try:
        (root/"source").mkdir(mode=0o700)
        for name,raw in files.items():io.write(root/"source"/name,raw)
        io.write(root/"PUBLICATION.original.json",pub_raw)
        wheelhouse=root/"wheelhouse";wheelhouse.mkdir(mode=0o700)
        metadata=[]
        for pin in plan["wheels"]:
            raw=read(pin["path"],64*1024*1024)
            if desc(raw)!={k:pin[k] for k in ("bytes","sha256")}:raise ValueError("Original local wheel identity")
            local=wheelhouse/pin["filename"];io.write(local,raw)
            with zipfile.ZipFile(local) as z:
                names=z.namelist()
                if len(names)!=len(set(names)) or any(n.startswith("/") or ".." in n.split("/") for n in names):
                    raise ValueError("Canonical wheel members")
                if z.testzip() is not None:raise ValueError("Full wheel CRC")
                candidates=[n for n in names if n.endswith(".dist-info/METADATA")]
                if len(candidates)!=1:raise ValueError("One wheel distribution")
                text=z.read(candidates[0]).decode("utf8")
                if "Name: "+pin["name"] not in text.splitlines() or "Version: "+pin["version"] not in text.splitlines():
                    raise ValueError("Wheel name/version identity")
                metadata.append({"pin":pin,"metadata":text,
                    "wheel":z.read(candidates[0].replace("METADATA","WHEEL")).decode("utf8"),
                    "members":len(names),"full_CRC":True})
        io.write(root/"WHEELS.original.json",canonical(metadata))
        req="".join(f'{p["name"]}=={p["version"]} --hash=sha256:{p["sha256"]}\n' for p in plan["wheels"])
        io.write(root/"requirements.txt",req.encode())
        venv=root/"venv"
        processes.append(run_child(root,"venv",[plan["base_python"]["path"],"-I","-S","-B","-m","venv",
            "--without-pip","--copies",str(venv)],60,io,env))
        python=venv/"bin"/"python3.12"
        # Invoke the pinned OS-distribution pip wheel by its normal __main__ entry.
        bootstrap=("import runpy,sys\n"
            "def deny(event,args):\n"
            " if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.sendto','urllib.Request'):\n"
            "  raise PermissionError('Frozen offline codec install forbids network')\n"
            "sys.addaudithook(deny)\n"
            "sys.path.insert(0,sys.argv.pop(1))\n"
            "runpy.run_module('pip',run_name='__main__')\n")
        io.write(root/"PIP_BOOTSTRAP.py",bootstrap.encode())
        command=[str(python),"-I","-B",str(root/"PIP_BOOTSTRAP.py"),
            str(wheelhouse/"pip-24.0-py3-none-any.whl"),"--isolated","--disable-pip-version-check",
            "--no-input","--no-cache-dir","--require-virtualenv","install","--no-index","--no-deps",
            "--no-compile","--only-binary=:all:","--require-hashes","--find-links",str(wheelhouse),
            "--requirement",str(root/"requirements.txt")]
        processes.append(run_child(root,"pip",command,180,io,env))
        command=[str(python),"-I","-B",str(root/"source"/"codec_probe.py"),
            "--plan",str(root/"source"/"CODEC_INSTALL_PLAN.json"),
            "--plan-sha256",desc(files["CODEC_INSTALL_PLAN.json"])["sha256"],
            "--source-manifest-sha256",a.source_manifest_sha256,"--venv",str(venv),
            "--output",str(root/"probe")]
        processes.append(run_child(root,"probe",command,60,io,env))
        raw=read(root/"probe"/"ENVIRONMENT.json",8*1024*1024)
        environment=parse(raw)
        # The complete probe return is copied before derived success assertions.
        io.write(root/"ENVIRONMENT.original.json",raw)
        if (environment.get("schema")!="natural400.minimal-codec-environment.v1" or
            environment.get("complete") is not True or environment.get("packages")!=plan["packages"] or
            environment.get("source_manifest_sha256")!=a.source_manifest_sha256):
            raise ValueError("Complete exact codec environment probe")
        io.write(root/"ENVIRONMENT_BINDING.json",canonical({
            "schema":"natural400.minimal-codec-environment-binding.v1",
            "environment":{"path":str(root/"ENVIRONMENT.original.json"),**desc(raw)},
            "source_manifest_sha256":a.source_manifest_sha256,"source_commit":a.published_commit,
            "install_plan_sha256":desc(files["CODEC_INSTALL_PLAN.json"])["sha256"],
            "actual_normal_exit0_complete_durable_still_required":True,
            "venv":str(venv),"invoked_python":str(python),"no_media_execution":True}))
    except BaseException as exc:
        error=exc
        try:io.write(root/"FAILURE.json",canonical({"type":type(exc).__name__,"message":str(exc),
            "traceback":traceback.format_exc(),"complete_environment_returned":environment is not None}))
        except BaseException as other:exc.add_note("Additional failure retention: "+repr(other))
    finally:
        try:
            for name,raw in files.items():
                if desc(read(Path(a.source)/name,1024*1024))!=desc(raw):raise ValueError("Frozen source changed")
            io.write(root/"RESULT.json",canonical({"schema":"natural400.minimal-codec-build-result.v1",
                "passed":error is None,"processes":processes,"complete_environment_returned":environment is not None,
                "source_manifest_sha256":a.source_manifest_sha256,"source_commit":a.published_commit,
                "environment_file":None if environment is None else desc(read(root/"ENVIRONMENT.original.json",8*1024*1024)),
                "error":None if error is None else {"type":type(error).__name__,"message":str(error)},
                "wall_seconds":time.monotonic()-started,"new_network_calls":0,"media_GETs":0,"media_decode_calls":0,
                "archive_and_normal_terminal_still_required":True}))
        except BaseException as exc:
            if error is None:error=exc
            else:error.add_note("Additional result/source retention: "+repr(exc))
        try:
            archive=complete_archive(root,io);io.write(root/"ARCHIVE_RECEIPT.json",canonical(archive))
        except BaseException as exc:
            if error is None:error=exc
            else:error.add_note("Additional full archive failure: "+repr(exc))
            try:io.write(root/"FINALIZATION_FAILURE.json",canonical({"error":repr(exc)}))
            except BaseException:pass
    if error is not None:raise error
    print(json.dumps({"complete_codec_environment":True,"packages":plan["packages"],
        "environment":str(root/"ENVIRONMENT.original.json"),"archive":archive},sort_keys=True))
    return 0
if __name__=="__main__":raise SystemExit(main())
