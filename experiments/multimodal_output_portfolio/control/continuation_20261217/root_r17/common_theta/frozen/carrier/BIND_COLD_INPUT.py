"""ROOT-only final cold metadata binding; no numerical source import or scientific job."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
os.umask(0o077)
ROOT = "/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-common-theta-family-cold-v1"
WARM = "/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-common-theta-family-v1"
TEMPLATE = (20093,"ac36c997705b12c21a40653b0730175c937681811dc15164c1ab2ed886c567a3")
WARM_INPUT = (19964,"31ab4cb2aff3930330a7e06c01a6463b7594d0d0560631782f1444e6ee1115e7")
def need(ok,reason):
    if not ok: raise ValueError(reason)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def unique(pairs):
    result={}
    for key,value in pairs:
        need(key not in result,"duplicate JSON key")
        result[key]=value
    return result
def parse(raw):
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
def read(path,size,digest):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path and 0<=size<=8<<20,"canonical bounded input")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==size,
             "whole regular single-link input")
        raw=stream.read(size+1)
        after=os.fstat(stream.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(before)==stamp(after) and len(raw)==size and sha(raw)==digest,"complete stable input")
    return raw
need(len(sys.argv)==3 and sys.argv[1].isdecimal() and len(sys.argv[2])==64,"bound bundle identity")
raw=sys.stdin.buffer.read(262145)
need(len(raw)==int(sys.argv[1])<=262144 and sha(raw)==sys.argv[2],"whole original two-file bundle")
data=parse(raw)
need(data["schema"]=="terminal-common-theta-cold-input-binding.v1" and data["root"]==ROOT
     and data["scientific_dispatches"]==data["source_mutations"]==0,"metadata-only cold bind")
root=Path(ROOT)
need(root.is_dir() and root.resolve()==root and stat.S_IMODE(root.stat().st_mode)==0o700
     and root.stat().st_uid==os.geteuid(),"existing private cold metadata root")
need(all(not (root/n).exists() for n in ("actual_one","ROOT_BOOTSTRAP.json","tmp",
     "INPUT.json","inputs/WARM_NATIVE_TERMINAL.json","COLD_BINDING_RECEIPT.json")),
     "unstarted and never-bound cold task")
template_raw=read(root/"INPUT.template.json",*TEMPLATE)
template=parse(template_raw)
need((data["template_pin"]["bytes"],data["template_pin"]["sha256"])==TEMPLATE
     and data["warm_input_sha256"]==WARM_INPUT[1],"exact template and original warm input")
need(type(data["files"]) is list and [r["name"] for r in data["files"]]==
     ["INPUT.json","inputs/WARM_NATIVE_TERMINAL.json"],"closed two-file append-only set")
bodies={}
for row in data["files"]:
    body=row["content"].encode("utf-8")
    need(len(body)==row["bytes"] and sha(body)==row["sha256"] and len(body)<=131072,"whole bound payload")
    need(hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest()==row["git_blob"],
         "normal Git payload identity")
    bodies[row["name"]]=body
cfg=parse(bodies["INPUT.json"])
unbound=dict(cfg);unbound["warm_run"]=None
need(unbound==template and cfg["warm_run"] is not None,"only warm_run may change from original template")
run=cfg["warm_run"]
need(set(run)=={"output_root","input","result","manifest","native_terminal","native_job_id","native_launch_nonce"}
     and run["output_root"]==WARM+"/actual_one","closed original warm identity")
terminal=parse(bodies["inputs/WARM_NATIVE_TERMINAL.json"])
need(run["native_terminal"]["path"]==ROOT+"/inputs/WARM_NATIVE_TERMINAL.json"
     and run["native_terminal"]["bytes"]==len(bodies["inputs/WARM_NATIVE_TERMINAL.json"])
     and run["native_terminal"]["sha256"]==sha(bodies["inputs/WARM_NATIVE_TERMINAL.json"]),
     "entire original native terminal payload")
need(terminal["job_id"]==run["native_job_id"] and terminal["launch_nonce"]==run["native_launch_nonce"]
     and terminal["exit_code"]==0 and terminal["timed_out"] is False and terminal["cancelled"] is False
     and terminal["output_complete"] is True and terminal["output_durable"] is True
     and terminal["terminal_publication_protocol"]==1,"original warm native completion")
need(all(terminal["log_synced"][n] is True and terminal["log_truncated"][n] is False
         and terminal["log_errors"][n] is None for n in ("stdout","stderr")),
     "complete durable original raw logs")
originals={}
for role,expected_path in (("input",WARM+"/INPUT.json"),
                          ("result",WARM+"/actual_one/RESULT.json"),
                          ("manifest",WARM+"/actual_one/MANIFEST.json")):
    pin=run[role];need(pin["path"]==expected_path,"exact original warm path")
    body=read(pin["path"],pin["bytes"],pin["sha256"])
    originals[role]=parse(body)
    if role=="input":
        need((len(body),sha(body))==WARM_INPUT,"fixed original warm INPUT")
result,manifest=originals["result"],originals["manifest"]
need(result["status"]=="complete" and result["exit_code"]==0 and result["input_sha256"]==WARM_INPUT[1]
     and manifest["functional_complete"] is True and manifest["original_exit_code"]==0,
     "whole completed warm family")
family=result["result"]
need(family["status"]=="complete" and family["seed_sha256"]==cfg["seed_checkpoint"]["sha256"]
     and family["exact_work"]["LP_calls"]==2 and family["exact_work"]["native_VJP"]==0
     and family["exact_work"]["forward_graphs"]==0
     and family["exact_work"]["inherited_terminal_VJP"]==72
     and family["exact_work"]["consumed_terminal_vectors"]==51
     and family["exact_work"]["analytic_resource_zero_controls"]==1
     and family["exact_work"]["warm_trees"]==72
     and len(family["candidates"])==9 and family["selection"] is None,"complete2LP9role menu")
need(result["schema"]==cfg["schema"]+".result" and manifest["schema"]==cfg["schema"]+".manifest"
     and manifest["result"]["bytes"]==run["result"]["bytes"]
     and manifest["result"]["sha256"]==run["result"]["sha256"]
     and len({r["name"] for r in manifest["files"]})==len(manifest["files"]),
     "closed current manifest and original complete result")
for role,pin in cfg["terminal_evidence"]["files"].items():
    original=originals["input"]["terminal_evidence"]["files"][role]
    need((pin["bytes"],pin["sha256"])==(original["bytes"],original["sha256"]),
         "unchanged original terminal evidence")
need(len(cfg["sources"])==21 and set(cfg["sources"])==set(originals["input"]["sources"]),
     "same complete source closure")
for name,pin in cfg["sources"].items():
    need(pin["path"]==ROOT+"/source/"+name
         and (pin["bytes"],pin["sha256"])==
         (originals["input"]["sources"][name]["bytes"],originals["input"]["sources"][name]["sha256"]),
         "unchanged cold numerical source")
    read(pin["path"],pin["bytes"],pin["sha256"])
completed=[]
for row in data["files"]:
    path=root/row["name"];need(path.parent.resolve()==path.parent,"private existing parent")
    with path.open("xb") as stream:
        stream.write(bodies[row["name"]]);stream.flush();os.fsync(stream.fileno())
    need(path.read_bytes()==bodies[row["name"]],"whole binding readback")
    completed.append({k:row[k] for k in ("name","bytes","sha256","git_blob")})
receipt=dict(schema="terminal-common-theta-cold-input-binding-receipt.v1",status="complete",
             root=ROOT,files=completed,original_warm_job=run["native_job_id"],
             original_warm_launch_nonce=run["native_launch_nonce"],source_mutations=0,
             scientific_dispatches=0,model_calls=0,solver_calls=0,private_tmp_created=False)
out=(json.dumps(receipt,sort_keys=True)+"\n").encode()
with (root/"COLD_BINDING_RECEIPT.json").open("xb") as stream:
    stream.write(out);stream.flush();os.fsync(stream.fileno())
need((root/"COLD_BINDING_RECEIPT.json").read_bytes()==out,"complete binding receipt")
print(out.decode(),end="",flush=True)
