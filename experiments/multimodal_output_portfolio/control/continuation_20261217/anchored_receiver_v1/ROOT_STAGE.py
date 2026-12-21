"""Exclusive byte staging for the reviewed anchored data receiver; no source execution."""
import hashlib,json,os,resource,signal,stat,sys,time
from pathlib import Path
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
signal.alarm(25)
def need(ok,why):
    if not ok: raise ValueError(why)
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()}
raw=sys.stdin.buffer.read((1<<20)+1)
need(len(raw)<=1<<20 and hashlib.sha256(raw).hexdigest()==sys.argv[1],"complete ROOT stage envelope")
request=json.loads(raw)
need(request["schema"]=="ROOT-exclusive-anchored-receiver-byte-stage.v1","fixed byte-only stage")
root=Path(request["root"])
need(str(root)=="/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-anchored-feedback-receiver-v1" and root.is_absolute() and root.resolve()==root,"exclusive reviewed task root")
wanted={"source/receive_anchored.py","source/anchored_endpoint_data_core.py","source/anchored_model_data.py","source/anchored_phase_data.py","source/identity_data.py","source/rational_data.py","source/media_data.py","INPUT.json","inputs/FIXED_MENU.json","inputs/WORK_BUDGET.json"}
items=request["files"]
need(len(items)==request["expected_files"]==10 and {x["relative_path"] for x in items}==wanted,"whole ten-file menu")
payload={}
for item in items:
    name=item["relative_path"]
    need(all(p not in ("",".","..") for p in name.split("/")) and not name.startswith("/"),"relative path")
    data=item["content"].encode("utf-8")
    need(len(data)<=131072 and all(pin(data)[k]==item[k] for k in ("bytes","sha256","git_blob")),"whole reviewed source or contract identity")
    payload[name]=data
need(sum(map(len,payload.values()))==request["expected_payload_bytes"]==338170,"whole source and contract byte menu")
configuration=json.loads(payload["INPUT.json"])
need(configuration["output_root"]==str(root/"actual_one"),"fixed separate output")
for item in [configuration["receiver_source"],*configuration["data_modules"].values(),configuration["fixed_menu"],configuration["work_budget"]]:
    name=Path(item["path"]).relative_to(root).as_posix()
    need(name in payload and all(pin(payload[name])[k]==item[k] for k in ("bytes","sha256","git_blob")),"staged closure binds actual INPUT")
interpreter=request["interpreter"]
ip=Path(interpreter["path"])
target=ip.resolve(strict=True)
before=target.stat()
need(stat.S_ISREG(before.st_mode) and before.st_size==interpreter["bytes"]==8014048,"known ordinary Python interpreter")
ib=target.read_bytes()
after=target.stat()
stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
need(stamp(before)==stamp(after) and len(ib)==interpreter["bytes"] and hashlib.sha256(ib).hexdigest()==interpreter["sha256"],"same complete interpreter bytes")
del ib
root.mkdir(parents=False,exist_ok=False)
for name in ("source","inputs","tmp"): (root/name).mkdir(exist_ok=False)
receipts=[]
for name,data in payload.items():
    path=root/name
    with path.open("xb") as handle:
        need(handle.write(data)==len(data),"complete exclusive write")
        handle.flush();os.fsync(handle.fileno())
    os.chmod(path,0o600)
    need(path.read_bytes()==data and path.stat().st_nlink==1 and not path.is_symlink(),"complete postimage")
    receipts.append({"relative_path":name,**pin(data)})
need(not (root/"actual_one").exists() and list((root/"tmp").iterdir())==[],"fresh output and empty temp")
result={"schema":"ROOT-exclusive-anchored-receiver-byte-stage-result.v1","normal":True,"source_or_receiver_imports":0,"scientific_calls":0,"files":receipts,"file_count":len(receipts),"payload_bytes":sum(x["bytes"] for x in receipts),"envelope_sha256":hashlib.sha256(raw).hexdigest(),"interpreter":interpreter,"interpreter_target":str(target),"output_created":False,"tmp_created_empty":True,"cpu_seconds":time.process_time(),"wall_seconds":time.monotonic()-START}
out=(json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode("ascii")
with (root/"ROOT_STAGE_RESULT.json").open("xb") as handle:
    need(handle.write(out)==len(out),"complete stage receipt");handle.flush();os.fsync(handle.fileno())
need((root/"ROOT_STAGE_RESULT.json").read_bytes()==out,"stage receipt postimage")
print(json.dumps({"normal":True,"stage_result":pin(out),"file_count":10,"payload_bytes":338170,"receiver_executed":False},sort_keys=True,separators=(",",":")),flush=True)
