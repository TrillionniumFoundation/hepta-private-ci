import os,json,time,stat,pathlib,hashlib,struct,math,subprocess,re
from datetime import datetime,timezone
prior_base={'path': '/home/alex/.local/share/heptatrader/laya-runtime/base/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67/model.safetensors', 'bytes': 643835514, 'mtime_ns': '1791333288314559557', 'sha256': '9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204', 'header_sha256': '22ab94329063133fdd2944997b906bb6076d2cfd3e43eb05d7ea92187e9c3984'}
started=time.time_ns()
ROOT=pathlib.Path("/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533")
GUARD=pathlib.Path("/home/alex/.local/state/heptatrader/neuron-learning/resident-resource-guard-20261008")
SOURCE=pathlib.Path("/home/alex/.local/state/heptatrader/neuron-learning/source-readiness/61995fcedc2993d7ac33d2ed86c9613068c5a3ecd0d1c377e612639cd5a0958f/status.json")
def err(e):return type(e).__name__+":"+str(e)[:180]
def metadata(path):
 p=pathlib.Path(path)
 try:
  s=p.lstat()
  return {"path":str(p),"exists":True,"regular":stat.S_ISREG(s.st_mode),"symlink":stat.S_ISLNK(s.st_mode),"bytes":s.st_size,"mtime_ns":str(s.st_mtime_ns),"inode":str(s.st_ino),"device":str(s.st_dev)}
 except OSError as e:return {"path":str(p),"exists":False,"error":err(e)}
def redact(x,depth=0):
 if depth>5:return "<depth-limit>"
 if isinstance(x,dict):
  return {k:("<redacted>" if re.search("token|password|secret|credential|authorization|cookie|account|order_id",k,re.I) else redact(v,depth+1)) for k,v in list(x.items())[:60]}
 if isinstance(x,list):return [redact(v,depth+1) for v in x[:30]]
 if isinstance(x,str):return x[:800]
 return x
def read_json(path,fields,cap=1048576):
 out=metadata(path)
 if not out.get("regular") or out["bytes"]>cap:return out,None
 try:
  b=pathlib.Path(path).read_bytes();j=json.loads(b);after=metadata(path)
  out.update(sha256=hashlib.sha256(b).hexdigest(),stable_stat=all(out[k]==after[k] for k in ("bytes","mtime_ns","inode","device")),selected={k:redact(j[k]) for k in fields if k in j})
  return out,j
 except Exception as e:out["error"]=err(e);return out,None
def tensor(path,large=False):
 out=metadata(path)
 if not out.get("regular"):return out
 try:
  p=pathlib.Path(path)
  with p.open("rb") as f:
   hlen=struct.unpack("<Q",f.read(8))[0]
   if not 2<=hlen<=1048576:raise ValueError("header extent")
   hbytes=f.read(hlen);header=json.loads(hbytes)
  out.update(header_bytes=hlen,header_sha256=hashlib.sha256(hbytes).hexdigest(),tensor_count=sum(k!="__metadata__" for k in header),tensor_scalar_count=sum(math.prod(v["shape"]) for k,v in header.items() if k!="__metadata__"))
  if large:
   out["metadata_matches_prior"]=bool(prior_base) and out["bytes"]==prior_base.get("bytes") and out["mtime_ns"]==str(prior_base.get("mtime_ns"))
   out["header_matches_prior"]=out["header_sha256"]==prior_base.get("header_sha256")
   out["prior_full_sha256"]=prior_base.get("sha256")
   out["prior_full_sha256_freshly_recomputed"]=False
   out["temperature_tensors"]={k:{"dtype":v["dtype"],"shape":v["shape"]} for k,v in header.items() if k!="__metadata__" and "temperature" in k}
  else:
   if out["bytes"]>131072:raise ValueError("small adapter extent")
   b=p.read_bytes();out["sha256"]=hashlib.sha256(b).hexdigest()
   out["tensors"]={k:{"dtype":v["dtype"],"shape":v["shape"]} for k,v in header.items() if k!="__metadata__"}
  after=metadata(p);out["stable_stat"]=all(out[k]==after[k] for k in ("bytes","mtime_ns","inode","device"))
 except Exception as e:out["error"]=err(e)
 return out
allow_config=["schema","state_root","base_directory","initial_parent_directory","candidate_directory","control_directory","evaluation_directory","runtime_directory","python","training_cadence_ms","max_pending_evaluations","automatic_trading","require_worker_sandbox"]
config_names=[("trainer","b1c42280d39265fc04de8c070377e6aeaa2bad87ce7a4dfbbdb8ca8e35963172.json","ffde1187e1fc0d28c893328920ae0f6a6a70615adad51fadcdfc85287bd54527"),("evaluator","a7ca8696088e344a6e6f8cec7ab7d144119401471bec8c2ab7b981ca342b4583.json","eba10ebcc1abdfa047144bc9cf252c7a9720c9fc4b2f44d99b9d1787fdf59bb1")]
configs=[];trainer=None
for role,name,pin in config_names:
 row,data=read_json(pathlib.Path("/home/alex/.config/heptatrader-laya-resident")/name,allow_config)
 row["role"]=role;row["matches_prior_sha256"]=row.get("sha256")==pin;configs.append(row)
 if role=="trainer":trainer=data
def cfgpath(key,fallback):
 v=(trainer or {}).get(key)
 if isinstance(v,str) and v.startswith("/home/alex/.local/"):return pathlib.Path(v)
 return pathlib.Path(fallback)
control=cfgpath("control_directory",ROOT/"control")
candidates=cfgpath("candidate_directory",ROOT/"candidates")
parent=cfgpath("initial_parent_directory","/home/alex/.local/state/heptatrader/neuron-learning/laya-candidates/resume-real-v3")
base=cfgpath("base_directory","/home/alex/.local/share/heptatrader/laya-runtime/base/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67")
status_fields=["schema","at_ms","published_at_ms","state","status","reason","waiting_stage","job_counts","last_candidate_id","next_training_at_ms","current_blockers","training_data_refresh_performed","source_check_performed","admission_scope","next_eligible_at_ms","next_window_at_ms","period_sha256","pending_evaluations","next_candidate","calendar_eligible_is_worker_admission"]
status,unused=read_json(control/"status.json",status_fields)
eval_status,unused=read_json(cfgpath("evaluation_directory",ROOT/"evaluation")/"status.json",status_fields)
source_fields=["schema","state","status","reason","at_ms","published_at_ms","usable","unusable","counts","reasons","latest_source_quote_ms","latest_quote_age_ms","source_revalidation_pending","last_full_check_at_ms","full_source_check_at_ms","automatic_trial_registration","orders_sent","trading_authority","period_sha256"]
health,unused=read_json(SOURCE,source_fields)
guard=[]
for name in ["manual-hold.json","trainer-admission.json","evaluator-admission.json","trainer-error.json","evaluator-error.json"]:
 item,unused=read_json(GUARD/name,["schema","at_ms","state","status","active","admitted","allowed","reason","reasons","blockers","current_blockers","admission_scope","worker_admission","training_allowed"])
 guard.append(item)
cand=[]
try:
 paths=[]
 for idx,p in enumerate(candidates.iterdir()):
  if idx>=20000:raise ValueError("candidate directory scan cap")
  if p.is_dir() and not p.is_symlink() and (p/"candidate.json").is_file():
   paths.append(((p/"candidate.json").stat().st_mtime_ns,p))
 for _,p in sorted(paths,reverse=True)[:3]:
  row,data=read_json(p/"candidate.json",["schema","candidate_id","id","status","parent_id","parent_candidate_id","base_id","base_sha256","adapter_sha256","created_at_ms","created_ms","at_ms","training_cutoff_ms","trainable_parameters","automatic_cutover","broker_orders_sent"])
  ap=p/"artifact/adapter.safetensors"
  if not ap.exists():ap=p/"adapter.safetensors"
  cand.append({"job_directory":p.name,"record":row,"adapter":tensor(ap)})
 candidate_count=len(paths)
except Exception as e:candidate_count={"error":err(e)}
parent_record,unused=read_json(parent/"candidate.json",["schema","candidate_id","id","status","parent_id","created_at_ms","adapter_sha256"])
service_result={}
units=[]
try:
 cp=subprocess.run(["systemctl","--user","list-units","--type=service","--all","--plain","--no-legend","--no-pager"],capture_output=True,text=True,timeout=4)
 service_result["list_returncode"]=cp.returncode
 if cp.returncode==0:
  for line in cp.stdout.splitlines():
   bits=line.split()
   if bits and ("heptatrader" in bits[0] or "laya" in bits[0]):units.append(bits[0])
  units=sorted(set(units))[:32]
  if units:
   props="Id,ActiveState,SubState,MainPID,NRestarts,ExecMainCode,ExecMainStatus,Result,ActiveEnterTimestamp"
   shown=subprocess.run(["systemctl","--user","show","--no-pager","--property="+props,*units],capture_output=True,text=True,timeout=4)
   service_result.update(show_returncode=shown.returncode,units=units,show=shown.stdout[:16000],stderr=shown.stderr[:500])
 else:service_result["stderr"]=cp.stderr[:500]
except Exception as e:service_result["error"]=err(e)
pids={3298,3209,2111034,3214}
for line in service_result.get("show","").splitlines():
 if line.startswith("MainPID="):
  try:
   pid=int(line.split("=",1)[1])
   if pid:pids.add(pid)
  except ValueError:pass
def proc(pid):
 p=pathlib.Path("/proc")/str(pid);out={"pid":pid}
 try:
  status_map=dict(x.split(":",1) for x in (p/"status").read_text().splitlines() if ":" in x)
  ss=(p/"stat").read_text();a=ss[ss.rfind(")")+2:].split();children=(p/"task"/str(pid)/"children").read_text().strip()
  out.update(name=status_map["Name"].strip(),state=status_map["State"].strip(),ppid=int(status_map["PPid"]),threads=int(status_map["Threads"]),rss=status_map.get("VmRSS","").strip(),utime_ticks=int(a[11]),stime_ticks=int(a[12]),starttime_ticks=str(a[19]),children=[int(v) for v in children.split()],wchan=(p/"wchan").read_text().strip(),cwd=os.readlink(p/"cwd"))
  maps=(p/"maps").read_text();out["torch_or_hip_mapped"]=any(x in maps for x in ["libtorch","libamdhip64","libhsa-runtime64"])
 except Exception as e:out["error"]=err(e)
 return out
processes=[];seen=set();queue=sorted(pids)
while queue and len(seen)<64:
 pid=queue.pop(0)
 if pid in seen:continue
 seen.add(pid);d=proc(pid);processes.append(d);queue.extend(x for x in d.get("children",[]) if x not in seen)
gpu=[]
for path in pathlib.Path("/sys/class/drm").glob("card*/device"):
 row={"path":str(path)}
 for key in ["gpu_busy_percent","mem_info_vram_used","mem_info_gtt_used"]:
  try:row[key]=(path/key).read_text().strip()
  except OSError:pass
 if len(row)>1:gpu.append(row)
sockets=[metadata("/run/user/1000/heptatrader/"+name) for name in ("tools.sock","supervisor.sock")]
out={"schema":"wsp77ebb.pocket4.readonly.state-refresh.v1","started_unix_ns":str(started),"ended_unix_ns":str(time.time_ns()),"utc":datetime.now(timezone.utc).isoformat(),"prior_base_metadata":prior_base,"configs":configs,"services":service_result,"processes":processes,"gpu_instantaneous":gpu,"control_status":status,"evaluation_status":eval_status,"source_readiness":health,"guard_records":guard,"candidate_record_count":candidate_count,"latest_candidate_records_by_mtime":cand,"configured_parent":{"record":parent_record,"adapter":tensor(parent/"adapter.safetensors")},"base_metadata_and_header_only":tensor(base/"model.safetensors",True),"gateway_socket_metadata":sockets,"live_writes":0,"model_forward_or_training_calls":0,"broker_requests":0,"full_base_bytes_hashed":0,"scope":"One read-only instantaneous refresh. Existing prior full base digest is not freshly recomputed; metadata/header comparison is reported explicitly."}
print(json.dumps(out,sort_keys=True))
