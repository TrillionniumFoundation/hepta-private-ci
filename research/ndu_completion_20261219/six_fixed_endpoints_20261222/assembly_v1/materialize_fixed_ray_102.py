"""Create-only source assembly; copies original pinned files, imports no candidate."""
import hashlib, json, os, stat, sys, time
from pathlib import Path
START = time.monotonic()
BASE = Path("/home/qian-qi/.cache/ndu-e96-ray-fixed-endpoint-source-282018167c22-v1")
TARGET = Path("/home/qian-qi/.cache/ndu-e96-ray-fixed-endpoint-runtime-282018167c22-v1")
OLD = Path("/home/qian-qi/.cache/ndu-usps-train-external-evaluation-runtime-282018167c22-v1/frozen_v1")
PAYLOAD = BASE / "MATERIALIZATION_PAYLOAD_102.json"
RESULT = BASE / "MATERIALIZATION_RESULT_102.json"
IO = {"read_bytes":0,"write_bytes":0,"reads":0,"writes":0}
state = {"schema":"ndu.fixed-ray.materialization-result.v1","passed":False,"first_error":None,
         "created":[],"verified_existing":[],"inputs_before":{},"inputs_after":{},"targets":{},
         "candidate_imports":0,"model_calls":0,"AD_calls":0}
def need(ok, message):
    if not ok: raise RuntimeError(message)
def checkpoint():
    need(time.monotonic()-START < 75, "materialization_deadline")
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def stamp(st):
    return (st.st_dev,st.st_ino,st.st_mode,st.st_uid,st.st_gid,st.st_nlink,
            st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def read(path, pin):
    checkpoint()
    need(path.is_absolute() and path.resolve(strict=True)==path,"canonical_source")
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==pin["bytes"]
         and before.st_size<=8<<20,"single_complete_input")
    need(IO["read_bytes"]+before.st_size+1<=64<<20 and IO["reads"]<2048,"source_read_budget")
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(before),"opened_source_identity")
        raw=stream.read(before.st_size+1)
        IO["reads"]+=1; IO["read_bytes"]+=len(raw)
        need(stamp(os.fstat(stream.fileno()))==stamp(before),"closed_source_identity")
    need(stamp(path.lstat())==stamp(before) and identity(raw)==pin,"whole_source_bytes")
    return raw
def parents(path, anchor):
    need(path.is_relative_to(anchor) and anchor.resolve(strict=True)==anchor,"fixed_write_anchor")
    cur=anchor
    for part in path.parent.relative_to(anchor).parts:
        need(part not in ("",".",".."),"ordinary_parent")
        cur=cur/part; cur.mkdir(mode=0o700,exist_ok=True)
        need(stat.S_ISDIR(cur.lstat().st_mode) and cur.resolve(strict=True)==cur,"unlinked_parent")
def write(path, raw, anchor):
    checkpoint(); parents(path,anchor)
    pin=identity(raw)
    if path.exists() or path.is_symlink():
        read(path,pin); state["verified_existing"].append(str(path)); return pin
    need(IO["write_bytes"]+len(raw)<=8<<20 and IO["writes"]<384,"source_write_budget")
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),"wb") as stream:
        got=stream.write(raw); IO["writes"]+=1; IO["write_bytes"]+=got
        need(got==len(raw),"complete_create_only_write"); stream.flush(); os.fsync(stream.fileno())
    state["created"].append(str(path)); read(path,pin); return pin
try:
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==1 and sys.dont_write_bytecode,"fixed_flags")
    raw=read(PAYLOAD,{"bytes":462302,"sha256":sys.argv[1]})
    plan=json.loads(raw)
    need(plan["schema"]=="ndu.fixed-ray.materialization.v1" and len(plan["maps"])==2
         and len(plan["new_payloads"])==29 and len(plan["source_plans"])==2,"complete_plan")
    read(Path(plan["interpreter"]["path"]),{k:plan["interpreter"][k] for k in ("bytes","sha256")})
    TARGET.mkdir(mode=0o700,exist_ok=True)
    need(TARGET.resolve(strict=True)==TARGET and BASE.resolve(strict=True)==BASE,"fixed_roots")
    staging=BASE/"assembly_payload_v1"
    for row in plan["new_payloads"]:
        path=Path(row["path"]); data=row["text"].encode()
        need(path.is_relative_to(staging) and identity(data)=={k:row[k] for k in ("bytes","sha256")},"new_blob_bytes")
        write(path,data,BASE)
    sources={}
    for m in plan["maps"]:
        root=TARGET/m["profile"]/"frozen_v1"
        need(m["profile"] in ("old","sharp_quarter") and m["target_root"]==str(root)
             and len(m["entries"])==172,"two_exact_runtime_trees")
        for row in m["entries"]:
            source=Path(row["source_path"]); target=Path(row["target_path"])
            need(target==root/row["target_relative"] and target.is_relative_to(root)
                 and all(v not in ("",".","..") for v in Path(row["target_relative"]).parts)
                 and (source.is_relative_to(OLD) or source.is_relative_to(staging)),"exact_source_target")
            pin={k:row[k] for k in ("bytes","sha256")}
            data=read(source,pin); state["inputs_before"][str(source)]=pin; sources[str(source)]=pin
            state["targets"][str(target)]=write(target,data,TARGET)
    for row in plan["source_plans"]:
        path=Path(row["path"]); data=row["text"].encode()
        need(path.name=="SOURCE_PLAN.json" and path.parent in (TARGET/"old",TARGET/"sharp_quarter")
             and identity(data)=={k:row[k] for k in ("bytes","sha256")},"outside_frozen_plan")
        state["targets"][str(path)]=write(path,data,TARGET)
    need(len(state["targets"])==346 and len(sources)==175,"complete_copy_counts")
    for path,pin in sources.items():
        read(Path(path),pin); state["inputs_after"][path]=pin
    for path,pin in state["targets"].items(): read(Path(path),pin)
    need(state["inputs_before"]==state["inputs_after"],"original_inputs_unchanged")
    checkpoint(); state["passed"]=True
except BaseException as exc:
    state["first_error"]={"type":type(exc).__name__,"message":str(exc)}
state["IO_before_result"]=dict(IO)
state["elapsed_seconds_before_result"]=time.monotonic()-START
out=(json.dumps(state,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
need(len(out)<=512<<10 and time.monotonic()-START<85,"bounded_final_result")
with os.fdopen(os.open(RESULT,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),"wb") as stream:
    need(stream.write(out)==len(out),"complete_result_write"); stream.flush(); os.fsync(stream.fileno())
need(read(RESULT,identity(out))==out,"complete_result_readback")
print(json.dumps({"passed":state["passed"],"created":len(state["created"]),"targets":len(state["targets"]),
                  "first_error":state["first_error"],"result":identity(out)},sort_keys=True),flush=True)
sys.exit(0 if state["passed"] else 1)
