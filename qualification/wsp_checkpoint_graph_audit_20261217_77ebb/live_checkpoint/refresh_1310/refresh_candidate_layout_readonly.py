from pathlib import Path
import os,json,time,hashlib,stat,struct,math
from datetime import datetime,timezone
root=Path("/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533/candidates")
def meta(p):
 s=p.lstat();return {"path":str(p),"bytes":s.st_size,"mtime_ns":str(s.st_mtime_ns),"inode":str(s.st_ino),"regular":stat.S_ISREG(s.st_mode),"symlink":stat.S_ISLNK(s.st_mode)}
records=[];kinds={"directory":0,"file":0,"symlink":0};seen=0
for p in root.iterdir():
 seen+=1
 if seen>20000:raise ValueError("directory cap")
 st=p.lstat()
 if stat.S_ISLNK(st.st_mode):kinds["symlink"]+=1;continue
 if stat.S_ISDIR(st.st_mode):
  kinds["directory"]+=1
  for rel in ("candidate.json","artifact/candidate.json"):
   q=p/rel
   if q.is_file() and not q.is_symlink():records.append((q.stat().st_mtime_ns,q));break
 else:kinds["file"]+=1
out=[]
for _,p in sorted(records,reverse=True)[:3]:
 before=meta(p)
 if not before["regular"] or before["bytes"]>1048576:raise ValueError("candidate cap")
 b=p.read_bytes();j=json.loads(b);after=meta(p)
 row={"record":before,"sha256":hashlib.sha256(b).hexdigest(),"stable_stat":before==after,"selected":{k:j[k] for k in ("schema","candidate_id","status","parent_id","adapter_sha256","created_at_ms","training_cutoff_ms","trainable_parameters","automatic_cutover","broker_orders_sent") if k in j}}
 ap=p.parent/"adapter.safetensors";am=meta(ap)
 if not am["regular"] or am["bytes"]>131072:raise ValueError("adapter cap")
 ab=ap.read_bytes();hn=struct.unpack("<Q",ab[:8])[0];head=json.loads(ab[8:8+hn])
 am.update(sha256=hashlib.sha256(ab).hexdigest(),header_sha256=hashlib.sha256(ab[8:8+hn]).hexdigest(),tensor_count=sum(k!="__metadata__" for k in head),tensor_scalar_count=sum(math.prod(v["shape"]) for k,v in head.items() if k!="__metadata__"),tensors={k:{"dtype":v["dtype"],"shape":v["shape"]} for k,v in head.items() if k!="__metadata__"})
 am["stable_stat"]=all(am[k]==meta(ap)[k] for k in ("bytes","mtime_ns","inode"))
 row["adapter"]=am;out.append(row)
print(json.dumps({"schema":"wsp77ebb.pocket4.readonly.candidate-layout-refresh.v1","utc":datetime.now(timezone.utc).isoformat(),"unix_ns":str(time.time_ns()),"scan_root":str(root),"root_entry_count":seen,"root_entry_kinds":kinds,"candidate_record_count_root_or_artifact":len(records),"latest_by_record_mtime":out,"scope_correction":"Earlier refresh looked only at job-root candidate.json; zero from that narrower scan did not mean no checkpoints existed.","live_writes":0,"model_calls":0,"base_full_bytes_hashed":0,"broker_requests":0},sort_keys=True))
