import os,resource,signal,time
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(20)
os.sched_setaffinity(0,{0})
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CPU,(15,20))
resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
import json,hashlib,base64,zipfile,uuid
from fractions import Fraction as Q
from pathlib import Path
root=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/hcsn-ctmc-signed-refined-r9-20261231-v1")
out=root/"archive_read_v1"
out.mkdir(exist_ok=False)
rec={"schema":"hepta.hcsn.r9.saved-archive-processing.v1","execution_id":str(uuid.uuid4()),"status":"started","accepted":False,"new_model_calls":0,"new_jets":0,"new_transcendentals":0,"original_file_reads":0,"original_bytes_read":0,"archive_member_reads":0,"archive_member_bytes_read":0,"files_written":0,"operations":[],"affinity":sorted(os.sched_getaffinity(0)),"as":list(resource.getrlimit(resource.RLIMIT_AS))}
def save():
 (out/"PROCESSING_RECEIPT.json").write_text(json.dumps(rec,indent=2)+"\n")
def read(path):
 raw=path.read_bytes();rec["original_file_reads"]+=1;rec["original_bytes_read"]+=len(raw);return raw
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def write(name,raw):
 path=out/name;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 rec["files_written"]+=1
 if path.read_bytes()!=raw:raise ValueError("Saved readback")
 return {"path":str(path),**identity(raw)}
def operation(name,fn):
 row={"name":name,"status":"started"};rec["operations"].append(row);save()
 try:ans=fn()
 except BaseException as exc:row.update(status="failed",error=repr(exc));save();raise
 row["status"]="completed";save();return ans
save()
try:
 raw=operation("read complete original RESULTS",lambda:read(root/"science/RESULTS.json"))
 if identity(raw)!={"bytes":4624366,"sha256":"a56cefea86d7c21bb3e9d45b73f08982b003c2cb1b17b8c2c9730c0a542b746f"}:raise ValueError("Raw identity")
 obj=json.loads(raw);wrapper=json.loads(read(root/"WRAPPER_STATUS.json"))
 if obj["execution_id"]!="8e74fdd6-8eae-4e2d-8980-3dddb5b58ebc" or obj["status"]!="joint_bound_rejected" or obj["acceptance"] is not False:raise ValueError("Original result")
 archive=operation("read complete original ZIP",lambda:read(root/"R9_SIGNED_REFINED_V1.zip"))
 if identity(archive)!={"bytes":2833086,"sha256":"4de56952478ca7e561efbcace946747a4b5780f872a785ef1ed41400f8c188cb"}:raise ValueError("ZIP identity")
 inventory=[]
 with zipfile.ZipFile(root/"R9_SIGNED_REFINED_V1.zip") as z:
  if len(z.infolist())!=len(wrapper["archive_members"]):raise ValueError("Archive inventory")
  for pin in wrapper["archive_members"]:
   row={"name":pin["name"],"status":"started"};inventory.append(row)
   data=z.read(pin["name"]);rec["archive_member_reads"]+=1;rec["archive_member_bytes_read"]+=len(data)
   if identity(data)!={k:pin[k] for k in ("bytes","sha256")}:raise ValueError("Archive member identity")
   row.update(identity(data),status="completed")
 compact={"schema":"hepta.hcsn.r9.saved-six-channel-decomposition.v1","source":identity(raw),"execution_id":obj["execution_id"],"status":obj["status"],"acceptance":obj["acceptance"],"science_seconds":obj["science_seconds"],"rows":[],"scope":"Saved exact decimal/rational values copied and compared only; no recomputation of jets or quadrature."}
 for row in obj["rows"]:
  for ch in ("fresh","mixed"):
   cells=row["cells"]
   worst=max(cells,key=lambda c:Q(c["channels"][ch]["uniform_cell_total_upper"]))
   w=worst["channels"][ch]
   compact["rows"].append({"name":row["name"],"mu":row["mu"],"channel":ch,"accepted":row["channel_gates"][ch],"maximum_total_upper":row["maximum_total_upper"][ch],"cells_total":len(cells),"cells_passed":sum(c["channels"][ch]["cell_gate"] is True for c in cells),"maximum_center_absolute_upper":max((c["channels"][ch]["center_absolute_upper"] for c in cells),key=Q),"worst_cell":{"index":worst["index"],"left":worst["left"],"right":worst["right"],"center":worst["center"],**w}})
 compact["channels_passed"]=sum(r["accepted"] is True for r in compact["rows"])
 compact["counts"]={k:obj[k] for k in ("new_transform_jets","new_transform_jet_attempts","new_transform_jet_failed","completed_new_frequency_leaves","completed_time_cells","completed_channel_centers","completed_signed_time_integral_outputs")}
 compact["budget"]={k:v for k,v in obj["budget"].items() if k!="events"}
 rec["compact_file"]=write("SIX_CHANNEL_DECOMPOSITION.json",(json.dumps(compact,indent=2)+"\n").encode())
 rec["archive_inventory"]=write("ARCHIVE_INVENTORY.json",(json.dumps(inventory,indent=2)+"\n").encode())
 sources={"raw":raw.decode("ascii"),"zip_base64":base64.b64encode(archive).decode("ascii")}
 groups=[];chunk_manifest={}
 for label,text in sources.items():
  width=48000 if label=="raw" else 60000
  pins=[];group=[];estimated=1000
  for index,start in enumerate(range(0,len(text),width)):
   piece=text[start:start+width];name="chunks/%s_%05d.txt"%(label,index)
   pin=write(name,piece.encode("ascii"));pins.append(pin)
   cost=len(json.dumps(piece))+1200
   if group and (estimated+cost>220000 or len(group)>=16):
    groups.append(group);group=[];estimated=1000
   group.append(pin["path"]);estimated+=cost
  if group:groups.append(group)
  chunk_manifest[label]={"total_characters":len(text),"full_sha256":hashlib.sha256(text.encode("ascii")).hexdigest(),"parts":pins}
 small={}
 for name in ("WRAPPER_STARTED.json","WRAPPER_BEFORE_LAUNCH.json","WRAPPER_WORKER_CREATED.json","WRAPPER_PRE_ARCHIVE.json","WRAPPER_STATUS.json","STDOUT.log","STDERR.log","science/EXECUTION_RECEIPT.json","science/RESULTS_STARTED.json"):
  small[name]=read(root/name).decode("utf-8")
 rec["small_files"]=write("SMALL_FILES.json",(json.dumps(small,indent=2)+"\n").encode())
 manifest={"schema":"hepta.hcsn.r9.exact-archive-read-parts.v1","original_raw":identity(raw),"original_zip":identity(archive),"chunks":chunk_manifest,"read_groups":groups}
 rec["read_manifest"]=write("READ_MANIFEST.json",(json.dumps(manifest,indent=2)+"\n").encode())
 if read(root/"science/RESULTS.json")!=raw or read(root/"R9_SIGNED_REFINED_V1.zip")!=archive:raise ValueError("Original postflight")
 rec.update(status="completed",accepted=True,channels_passed=compact["channels_passed"],original_scientific_acceptance=False)
 rec["summary"]=[{"mu":r["mu"],"channel":r["channel"],"accepted":r["accepted"],"maximum_total_upper":r["maximum_total_upper"],"cells_passed":r["cells_passed"],"worst_center":r["worst_cell"]["center"]} for r in compact["rows"]]
except BaseException as exc:rec.update(status="failed",accepted=False,error=repr(exc))
finally:
 rec["seconds"]=time.monotonic()-START;rec["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
 save();print(json.dumps(rec,sort_keys=True),flush=True)
raise SystemExit(0 if rec["accepted"] else 2)
