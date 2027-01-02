import os, sys, resource, time
started=time.monotonic()
cpu=min(os.sched_getaffinity(0)); os.sched_setaffinity(0,{cpu})
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CPU,(20,25))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
import json, hashlib, shutil, zipfile, stat, platform, traceback
from pathlib import Path, PurePosixPath
from datetime import datetime, timezone
inp=json.load(sys.stdin)
root=Path(inp["destination"])
report={"schema":"hepta.hcsn.ctmc-v3-artifact-preservation.v1","status":"started","utc":datetime.now(timezone.utc).isoformat(),"scientific_calls":0,"ode_calls":0,"gaussian_calls":0,"cpu":cpu,"affinity":sorted(os.sched_getaffinity(0)),"rlimit_as":resource.getrlimit(resource.RLIMIT_AS),"rlimit_cpu":resource.getrlimit(resource.RLIMIT_CPU),"rlimit_fsize":resource.getrlimit(resource.RLIMIT_FSIZE),"python":platform.python_version(),"source_outputs":inp["outputs"],"operations":[]}
def digest(data):
 return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
def save(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
 if path.read_bytes()!=data: raise ValueError("saved bytes differ "+str(path))
 return dict(path=str(path),**digest(data))
def jdump(x): return (json.dumps(x,ensure_ascii=False,indent=2)+"\n").encode()
def op(name):
 r={"name":name,"status":"started"};report["operations"].append(r);return r
try:
 if root.exists(): raise FileExistsError(str(root))
 parent=root.parent.resolve(strict=True)
 if parent!=root.parent: raise ValueError("noncanonical persistent parent")
 matches=[]
 for line in Path("/proc/self/mountinfo").read_text().splitlines():
  l,r=line.split(" - ",1);fields=l.split();mnt=fields[4].replace("\\040"," ")
  if str(parent)==mnt or str(parent).startswith(mnt.rstrip("/")+"/"):
   matches.append((len(mnt),mnt,r.split()[0]))
 mount=max(matches)
 if mount[2] not in ("ext4","xfs","btrfs"): raise ValueError("persistent mount not admitted: "+repr(mount))
 free=shutil.disk_usage(parent).free
 if free<134217728: raise ValueError("insufficient persistent capacity")
 report["mount"]={"path":mount[1],"filesystem":mount[2]};report["free_bytes_before"]=free
 root.mkdir(mode=0o700)
 save(root/"PROCESSOR_SOURCE.py",inp["processor_source"].encode())
 save(root/"INPUT.json",jdump({k:v for k,v in inp.items() if k!="processor_source"}))
 report["provider_collection"]=save(root/"PROVIDER_COLLECTED.json",inp["collected_raw"].encode())
 copies={}
 for item in inp["outputs"]["files"]:
  event=op("preserve "+item["name"])
  source=Path(item["path"])
  if source.is_symlink() or not source.is_file(): raise ValueError("not regular source")
  data=source.read_bytes()
  if len(data)!=item["bytes"] or hashlib.sha256(data).hexdigest()!=item["sha256"]: raise ValueError("source identity")
  saved=save(root/item["name"],data);copies[item["name"]]=saved
  event.update(status="completed",**saved)
 for name,item in inp["outputs"]["logs"].items():
  event=op("preserve provider "+name)
  data=Path(item["path"]).read_bytes()
  if len(data)!=item["bytes"] or hashlib.sha256(data).hexdigest()!=item["sha256"]: raise ValueError("provider log identity")
  event.update(status="completed",**save(root/("PROVIDER_"+name.upper()+".log"),data))
 manifest=[]
 with zipfile.ZipFile(root/"CTMC_UNIFORM_RESULTS.zip") as z:
  infos=z.infolist()
  if sum(i.file_size for i in infos)>67108864:raise ValueError("archive expanded limit")
  seen=set()
  for info in infos:
   p=PurePosixPath(info.filename)
   if p.is_absolute() or ".." in p.parts or str(p) in seen:raise ValueError("archive path")
   seen.add(str(p))
   if info.is_dir():continue
   if stat.S_ISLNK(info.external_attr>>16) or info.file_size>16777216:raise ValueError("archive member mode/size")
   event=op("extract "+info.filename)
   data=z.read(info)
   item=save(root/"unpacked"/Path(*p.parts),data)
   item["member"]=info.filename;manifest.append(item);event.update(status="completed",**item)
 matches=[x for x in manifest if x["member"].endswith("science/RESULTS.json")]
 if len(matches)!=1:raise ValueError("raw identity not unique")
 rawitem=matches[0];raw=json.loads(Path(rawitem["path"]).read_bytes())
 receipt=json.loads((root/"CTMC_UNIFORM_RECEIPT.json").read_bytes())
 expected=receipt["wrapper"]["final_science_receipt"]
 if rawitem["sha256"]!=expected["results_sha256"] or rawitem["bytes"]!=expected["results_bytes"]:raise ValueError("raw receipt mismatch")
 report["raw_result"]=rawitem
 report["raw_top_keys"]=list(raw)
 report["raw_top_shapes"]={k:({"type":"list","length":len(v),"first_keys":list(v[0]) if v and isinstance(v[0],dict) else None} if isinstance(v,list) else {"type":"dict","keys":list(v)} if isinstance(v,dict) else {"type":type(v).__name__,"value":v}) for k,v in raw.items()}
 report["archive_manifest"]=save(root/"ARCHIVE_MANIFEST.json",jdump({"schema":"hepta.hcsn.ctmc-v3-extracted-manifest.v1","copies":copies,"members":manifest,"raw_result":rawitem}))
 report["status"]="completed"
except BaseException as e:
 report["status"]="failed";report["error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
finally:
 report["elapsed_seconds"]=time.monotonic()-started
 report["maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 if root.exists():
  path=root/"ARTIFACT_PRESERVATION_RECEIPT.json"
  with path.open("xb") as f:f.write(jdump(report));f.flush();os.fsync(f.fileno())
 print(json.dumps({k:v for k,v in report.items() if k not in ("operations","source_outputs")},ensure_ascii=False))
 sys.exit(0 if report["status"]=="completed" else 2)
