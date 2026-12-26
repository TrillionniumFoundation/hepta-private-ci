"""Fresh isolated venv from exact retained/resolved wheels; never imports a model."""
from pathlib import Path,PurePosixPath
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import time
import zipfile
from recovery_common import canonical,stable,parse,sha,raw_json,exclusive,full_identity,download,error_record
from prior_inputs import admit
from range_assets import download as range_download

INSPECT= r"""import hashlib,importlib.metadata as m,json,os,platform,sys
from pathlib import Path
site=Path(sys.argv[1]);lock=json.loads(Path(sys.argv[2]).read_bytes())
rows={};duplicates=[]
for d in m.distributions(path=[str(site)]):
 n=d.metadata["Name"].lower().replace("_","-").replace(".","-")
 if n in rows:duplicates.append(n)
 rows[n]=d.version
if duplicates or rows!=lock["packages"] or platform.python_version()!=lock["python"]:raise ValueError("complete declared lock differs")
tf=site/"transformers";sources={}
for name,r in lock["transformers_sources"].items():
 p=tf/name
 if p.is_symlink() or not p.is_file() or p.stat().st_size>262144:raise ValueError("transformer file shape")
 b=p.read_bytes();actual={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
 if actual!=r:raise ValueError("fixed transformer implementation")
 sources[name]=actual
exe=Path(sys.executable).resolve();data=exe.read_bytes()
print(json.dumps({"schema":"hepta.restored-encoder.environment.v1","python":platform.python_version(),"executable":str(exe),"executable_sha256":hashlib.sha256(data).hexdigest(),"packages":rows,"transformers_sources":sources,"model_imports":0,"science_calls":0},sort_keys=True))
"""
def pinned(desc,cap):
    if type(desc) is not dict or set(desc)!={"path","bytes","sha256"}:raise ValueError("pinned exact original")
    raw=stable(desc["path"],cap)
    if len(raw)!=desc["bytes"] or sha(raw)!=desc["sha256"]:raise ValueError("fixed previous original")
    return raw
def admitted_lock(g,previous):
    p=g.auth.get("prior_success")
    if type(p) is not dict or p.get("normal_exit0_full_controls_verified") is not True:
        raise ValueError("root must independently verify original resolver terminal")
    original_auth=parse(stable(previous["root"]/"AUTHORIZATION.original.json",65536))
    if p!=original_auth.get("prior_success"):
        raise ValueError("unchanged root-approved resolver pins")
    base=Path(g.plan["resolver_root"])
    texts={}
    for n in ("RESULT.json","PROCESS.json","CONTROL_MANIFEST.json","RESOLVED_WHEELS.json"):
        desc=p.get(n)
        if not isinstance(desc,dict) or desc.get("path")!=str(base/n):raise ValueError("one original resolver output")
        texts[n]=pinned(desc,1048576)
    result,process,mf=(parse(texts[n]) for n in ("RESULT.json","PROCESS.json","CONTROL_MANIFEST.json"))
    if (result.get("status")!="PASSED" or result.get("role")!="resolve"
        or result.get("source_manifest_sha256")!=g.plan["resolver_source_manifest"]
        or result.get("actual_source_commit")!=g.plan["resolver_source_commit"]
        or process.get("status")!="PASSED" or process.get("error") is not None
        or process.get("finalization_errors") or mf.get("finalization_errors")):
        raise ValueError("complete original resolver success")
    for name,row in mf["members"].items():
        parts=PurePosixPath(name).parts
        if not parts or any(x in ("",".","..") for x in parts) or PurePosixPath(name).is_absolute():raise ValueError("safe prior member")
        b=stable(base/name,16777216)
        if len(b)!=row["bytes"] or sha(b)!=row["sha256"]:raise ValueError("complete prior controls identity")
    for name,raw in texts.items():g.put("prior/"+name,raw)
    answer=parse(texts["RESOLVED_WHEELS.json"])
    old_raw=stable(g.source/"RUNTIME_LOCK.original.json",65536);old=parse(old_raw)
    if answer["schema"]!="hepta.resolved-old-encoder-wheels.v1" or answer["expected_environment_lock_sha256"]!=sha(old_raw):
        raise ValueError("one complete fixed resolver lock")
    rows=answer["wheels"]
    if len(rows)!=39 or {r["name"]:r["version"] for r in rows}!=old["packages"] or len({r["filename"] for r in rows})!=39:
        raise ValueError("all fixed distribution versions")
    for r in rows:
        if (type(r["bytes"]) is not int or not 0<r["bytes"]<=536870912
            or not re.fullmatch(r"[A-Za-z0-9_.+\-]+\.whl",r["filename"])
            or not re.fullmatch("[0-9a-f]{64}",r["sha256"])):raise ValueError("fixed wheel extent/name/hash")
    if sum(r["bytes"] for r in rows)>2147483648:raise ValueError("total-wheel capacity")
    return rows
def command(g,name,argv):
    g.gate();g.event("command_intent",{"name":name,"argv":argv})
    out=g.root/(name+".stdout");err=g.root/(name+".stderr");proc=None;reason=None;failure=None;cleanup=[]
    with out.open("xb",buffering=0) as so,err.open("xb",buffering=0) as se:
        try:
            g.gate() # immediately before spawn, after the preceding durable IO
            proc=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=so,stderr=se,
                 cwd=g.root,start_new_session=True,env=dict(os.environ,PIP_CONFIG_FILE="/dev/null",PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",PYTHONDONTWRITEBYTECODE="1"))
            try:proc.wait(timeout=max(.001,g.deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                reason="work_deadline";os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=2)
                except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=5)
        except BaseException as exc:failure=exc
        finally:
            if proc is not None and proc.poll() is None:
                try:os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=5)
                except BaseException as exc:cleanup.append(error_record(exc))
            for stream in (so,se):
                try:os.fsync(stream.fileno())
                except BaseException as exc:cleanup.append(error_record(exc))
    row={"name":name,"pid":None if proc is None else proc.pid,"exit_code":None if proc is None else proc.returncode,
         "reason":reason,"failure":None if failure is None else error_record(failure),"cleanup_errors":cleanup,
         "stdout":full_identity(out,16777216),"stderr":full_identity(err,16777216)}
    g.put(name+".PROCESS.json",row)
    if failure is not None:raise failure
    if row["exit_code"]!=0 or reason is not None or cleanup:raise RuntimeError("dependency command failed")
    return out
def wheel_extent(path):
    total=0
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>100000 or len({i.filename for i in infos})!=len(infos):raise ValueError("bounded unique wheel members")
        for i in infos:
            name=PurePosixPath(i.filename)
            if name.is_absolute() or any(x in ("",".","..") for x in name.parts) or "\\" in i.filename:raise ValueError("wheel traversal")
            if stat.S_ISLNK(i.external_attr>>16):raise ValueError("wheel symlink")
            total+=i.file_size
    return total
def copy_complete(g,source,dest,expected):
    source=canonical(source);dest=canonical(dest)
    if full_identity(source,expected["bytes"])!=expected:
        raise ValueError("retained complete wheel differs")
    fd=os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);h=hashlib.sha256();count=0
    try:
        with source.open("rb") as src:
            while True:
                g.gate();chunk=src.read(1048576)
                if not chunk:break
                view=memoryview(chunk)
                while view:
                    n=os.write(fd,view)
                    if not 0<n<=len(view):raise OSError("wheel copy made no progress")
                    h.update(view[:n]);count+=n;view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if (count!=expected["bytes"] or h.hexdigest()!=expected["sha256"]
        or full_identity(dest,expected["bytes"])!=expected or full_identity(source,expected["bytes"])!=expected):
        raise ValueError("complete retained wheel copy")
    return {"path":str(dest),**expected}

def run(g):
    previous=admit(g,"environment");rows=admitted_lock(g,previous)
    house=g.root/"wheelhouse";house.mkdir(mode=0o700)
    old=Path(g.plan["original_wheel_root"]);actual={};unpacked=0
    full_gets=0;ranged_assets=0;reused=0;prior_reused=0;prefix_reused=0
    g.range_get_requests=0;g.range_head_requests=0;g.range_transient_retries=0
    prior=previous["complete_wheels"];partial=previous["prefix"]
    by_filename={r["filename"]:r for r in rows}
    for name,d in prior.items():
        if name not in by_filename or {k:d[k] for k in ("bytes","sha256")}!={k:by_filename[name][k] for k in ("bytes","sha256")}:
            raise ValueError("all retained wheels match fixed resolver")
    if (partial["filename"] not in by_filename
        or partial["final_full_bytes"]!=by_filename[partial["filename"]]["bytes"]
        or partial["final_full_sha256"]!=by_filename[partial["filename"]]["sha256"]):
        raise ValueError("partial wheel matches exact resolver member")
    for r in rows:
        g.gate();dest=house/r["filename"];source=old/r["filename"]
        expected={"bytes":r["bytes"],"sha256":r["sha256"]}
        if r["filename"] in prior:
            d=prior[r["filename"]]
            actual[r["name"]]=copy_complete(g,d["path"],dest,expected);prior_reused+=1
            g.event("prior_complete_wheel_copied",{"source":d["path"],**actual[r["name"]]})
        elif r["filename"]==partial["filename"]:
            actual[r["name"]]=range_download(g,r["url"],dest,r["bytes"],
                expected_sha256=r["sha256"],prefix=partial)
            ranged_assets+=1;prefix_reused+=partial["bytes"]
        elif source.exists() or source.is_symlink():
            actual[r["name"]]=copy_complete(g,source,dest,expected);reused+=1
            g.event("old_wheel_copied",actual[r["name"]])
        elif r["bytes"]>g.plan["range"]["threshold_bytes"]:
            actual[r["name"]]=range_download(g,r["url"],dest,r["bytes"],expected_sha256=r["sha256"])
            ranged_assets+=1
        else:
            full_gets+=1;actual[r["name"]]=download(g,r["url"],dest,r["bytes"],expected_sha256=r["sha256"])
        unpacked+=wheel_extent(dest)
        if unpacked>4294967296:raise ValueError("aggregate declared wheel expansion exceeds four GiB")
    if prior_reused!=g.plan["wheel_gate"]["prior_completed_wheels"] or prefix_reused!=partial["bytes"] or len(actual)!=39:
        raise ValueError("complete fixed inherited wheel partition")
    if full_identity(partial["path"],partial["bytes"])!={"bytes":partial["bytes"],"sha256":partial["sha256"]}:
        raise ValueError("old wheel partial changed")
    req=b"".join((str(house/r["filename"])+" --hash=sha256:"+r["sha256"]+"\n").encode() for r in rows)
    exclusive(g.root/"requirements.local.lock",req)
    venv=g.root/"venv"
    command(g,"01_create_venv",[g.plan["base_python"],"-I","-S","-B","-m","venv","--copies","--without-pip",str(venv)])
    py=venv/"bin/python"
    if full_identity(py,67108864)["sha256"]!=g.plan["base_python_sha256"]:raise ValueError("copied venv interpreter identity")
    pip=next(r for r in rows if r["name"]=="pip")
    bootstrap="import sys;sys.path.insert(0,sys.argv[1]);from pip._internal.cli.main import main;raise SystemExit(main(sys.argv[2:]))"
    command(g,"02_install_all",[str(py),"-I","-B","-c",bootstrap,str(house/pip["filename"]),
       "--isolated","--require-virtualenv","--disable-pip-version-check","--no-cache-dir","--retries","0","--timeout","20",
       "install","--no-index","--no-deps","--only-binary=:all:","--require-hashes","--no-compile",
       "--report",str(g.root/"INSTALLATION.original.json"),"-r",str(g.root/"requirements.local.lock")])
    command(g,"03_check",[str(py),"-I","-B","-m","pip","--isolated","--require-virtualenv","--disable-pip-version-check","--no-cache-dir","check"])
    inspector=g.root/"ENVIRONMENT_INSPECTOR.py";exclusive(inspector,INSPECT.encode())
    site=venv/"lib/python3.12/site-packages"
    stdout=command(g,"04_inventory",[str(py),"-I","-S","-B",str(inspector),str(site),str(g.source/"RUNTIME_LOCK.original.json")])
    inventory=parse(stable(stdout,1048576));g.put("ACTUAL_ENVIRONMENT.json",inventory)
    tree={};total=0
    for p in sorted(venv.rglob("*")):
        g.gate();rel=p.relative_to(venv).as_posix()
        if p.is_symlink():tree[rel]={"symlink":os.readlink(p)};continue
        if p.is_file():
            value=full_identity(p,1073741824);tree[rel]=value;total+=value["bytes"]
            if total>4294967296 or len(tree)>100000:raise ValueError("installed full tree capacity")
    tree_record=g.put("VENV_FILE_MANIFEST.json",{"members":tree,"bytes":total})
    return {"schema":"hepta.restored-encoder-environment.v4","python":str(py),"environment":inventory,
       "complete_declared_old_lock_and_ten_transformer_sources_match":True,
       "historical_full_filesystem_identity_claim":False,"wheel_members":actual,
       "new_small_full_get_attempts":full_gets,"ranged_wheels":ranged_assets,
       "range_get_attempts":g.range_get_requests,"range_head_attempts":g.range_head_requests,
       "authorized_transient_retry_decisions":g.range_transient_retries,
       "prior_complete_wheels_reused":prior_reused,"old_wheels_reused":reused,
       "old_partial_bytes_reused":prefix_reused,"new_metadata_requests":0,"resolver_reruns":0,
       "declared_wheel_expansion_bytes":unpacked,
       "installed_tree":tree_record,"encoder_model_imports":0,"science_calls":0}
