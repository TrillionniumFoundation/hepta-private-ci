"""Create-only final clock4 publication binding; never install or execute anything."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

MANIFEST_SHA="04b01cbb10ea7a6b2d22ddf51047c2e62f85d11c5a1dc40348a5b1dfeadc509e"
PRODUCTION="4ef693bc37ca94730c9626cc913f6c5f910d0e20"
PREFIX="research/cell_system_review_20261231/linux_cell_clock_qualification_r0"
WORKFLOW=".github/workflows/hepta-linux-cell-clock-r0.yml"

def need(ok,label):
    if not ok:raise ValueError(label)

def pairs(items):
    out={}
    for k,v in items:need(k not in out,"duplicate JSON key");out[k]=v
    return out

def strict(raw):
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))

def encode(x):
    return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()

def pin(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),
        "git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}

def relative(n):
    p=PurePosixPath(n)
    need(type(n) is str and not p.is_absolute() and p.as_posix()==n and all(x not in (".","..","") for x in p.parts),"canonical relative path")
    return p

def read(path,cap=32*1024**2):
    st=path.lstat();need(stat.S_ISREG(st.st_mode) and st.st_size<=cap,"bounded ordinary input")
    fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        with os.fdopen(fd,"rb") as f:
            a=os.fstat(f.fileno());b=f.read(cap+1);z=os.fstat(f.fileno())
        after=path.lstat()
        identity=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(identity(st)==identity(a)==identity(z)==identity(after) and len(b)==st.st_size,"complete same source identity")
        return b
    except BaseException:
        raise

def namespace(root):
    files=set()
    def error(e):raise e
    for here,dirs,names in os.walk(root,followlinks=False,onerror=error):
        for name in dirs:need(stat.S_ISDIR((Path(here)/name).lstat().st_mode),"ordinary parent")
        for name in names:
            p=Path(here)/name;need(stat.S_ISREG(p.lstat().st_mode),"ordinary file");files.add(p.relative_to(root).as_posix())
    return files

def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--reviewed-root",required=True,type=Path)
    ap.add_argument("--output",required=True,type=Path)
    ap.add_argument("--trigger-parent",required=True)
    ap.add_argument("--changed-paths",required=True,type=Path)
    ap.add_argument("--operation-key",required=True)
    a=ap.parse_args();root=a.reviewed_root.resolve(strict=True);out=a.output.absolute()
    need(not out.exists(),"create-only publication output")
    need(len(a.trigger_parent)==40 and all(c in "0123456789abcdef" for c in a.trigger_parent),"actual fresh parent literal")
    need(a.operation_key.startswith("hepta-linux-clock-r0-") and len(a.operation_key)<=160 and all(c.isalnum() or c in "-_" for c in a.operation_key),"new sole key")
    capsule=root/"capsule";raw=read(capsule/"CAPSULE_MANIFEST.json")
    need(pin(raw)["sha256"]==MANIFEST_SHA,"exact reviewed R70 manifest")
    manifest=strict(raw);rows=manifest["files"]
    need(type(rows) is dict and len(rows)==40 and namespace(capsule)==set(rows)|{"CAPSULE_MANIFEST.json"},"complete reviewed capsule namespace")
    files={}
    for n,wanted in rows.items():
        relative(n);b=read(capsule/n);need({k:v for k,v in pin(b).items() if k!="git_blob"}==wanted,"complete reviewed source "+n);files[n]=b
    paths=strict(read(a.changed_paths,2*1024**2))
    need(type(paths) is list and all(type(n) is str for n in paths) and len(paths)==len(set(paths))<=2000,"complete unique changed paths")
    for n in paths:relative(n)
    need({PREFIX+"/"+n for n in rows}|{PREFIX+"/CAPSULE_MANIFEST.json",WORKFLOW}<=set(paths),"whole control publication inside exact changed list")
    binding=strict(files["BINDING.json"]);protocol=strict(files["PROTOCOL.json"])
    need(binding["execution_enabled"] is False and binding["trigger_parent"] is None and binding["operation_key"] is None,"original unbound input")
    need(binding["production_revision"]==PRODUCTION and protocol["binding"]==binding,"original R70 production binding")
    binding.update(execution_enabled=True,status="root-reviewed-bound",
        trigger_parent=a.trigger_parent,operation_key=a.operation_key,trigger_changed_paths=sorted(paths),
        reason="Original user task plus root final review; exact source and single fresh push identity. No execution by this author.")
    protocol["binding"]=binding
    protocol["state"]="FROZEN_PENDING_ORIGINAL_ATTEMPT"
    protocol["publication_binding_author"]={"reviewed_manifest_sha256":MANIFEST_SHA,"source_runtime_changed":False,
        "command_execution_count":0,"qualification_dispatches":0}
    files["BINDING.json"]=encode(binding);files["PROTOCOL.json"]=encode(protocol)
    newmanifest={"schema":manifest["schema"],"files":{n:{k:v for k,v in pin(b).items() if k!="git_blob"} for n,b in sorted(files.items())}}
    newraw=encode(newmanifest);workflow=read(root/"workflow.yml.disabled")
    old=b"if: false && github.run_attempt == 1";new=b"if: github.run_attempt == 1"
    need(workflow.count(old)==1 and workflow.count(b"UNBOUND_REQUIRES_NEW_REVIEWED_MANIFEST")==1,"exact disabled workflow placeholders")
    workflow=workflow.replace(old,new).replace(b"UNBOUND_REQUIRES_NEW_REVIEWED_MANIFEST",pin(newraw)["sha256"].encode())
    out.mkdir()
    for n,b in files.items():write(out/"capsule"/n,b)
    write(out/"capsule/CAPSULE_MANIFEST.json",newraw);write(out/"workflow.yml",workflow)
    for n,b in files.items():
        if n.endswith(".py"):ast.parse(b,filename=n)
    need(namespace(capsule)==set(rows)|{"CAPSULE_MANIFEST.json"},"input namespace unchanged")
    for n,wanted in rows.items():need({k:v for k,v in pin(read(capsule/n)).items() if k!="git_blob"}==wanted,"input source unchanged")
    metadata={"schema":"hepta.clock4.publication-binding-author.r3","production":PRODUCTION,
        "trigger_parent":a.trigger_parent,"changed_paths":sorted(paths),"sole_key":a.operation_key,
        "old_reviewed_manifest":pin(raw),"new_manifest":pin(newraw),"workflow":pin(workflow),
        "changes_only":["BINDING.json","PROTOCOL.json","CAPSULE_MANIFEST.json","workflow enabling condition and manifest literal"],
        "all38_nonbinding_payloads_byte_identical":True,"execution_calls":0,"CI_dispatches":0,
        "scope":"Constructed activated workflow bytes for root review/CAS, no network/subprocess/import of any candidate."}
    write(out/"PUBLICATION_BINDING_RESULT_R3.json",encode(metadata))
    print(json.dumps(metadata,separators=(",",":")))

if __name__=="__main__":main()
