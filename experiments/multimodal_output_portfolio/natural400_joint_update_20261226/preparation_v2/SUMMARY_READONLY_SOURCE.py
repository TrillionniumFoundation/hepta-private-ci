import hashlib,json,os,pathlib
p=pathlib.Path("/home/qian-qi/work/ndu-natural400-joint-capacity-audit-29c21622-20261226-v1/RESULT.json")
raw=p.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="131771781c970d88484ec611328c7a3d5f5b003bece5ff4bcab76b145dcbace9"
r=json.loads(raw);groups={}
for key,row in r["groups"].items():
 parts=key.split(":")
 k=":".join((parts[0],parts[1],parts[-1]))
 g=groups.setdefault(k,{x:0 for x in row})
 for x,v in row.items():g[x]=max(g[x],v) if x.startswith("max_") else g[x]+v
summary={k:r[k] for k in ("original_frames","byte_partition","record_payload_by_kind","by_kind","complete_return_count","complete_return_index_compact_bytes_at_failure","max_actual_case_chars","max_actual_phase_chars","max_actual_operation_chars","last_events","read_wall_seconds")}
summary["groups"]=groups
summary["original_result_sha256"]=hashlib.sha256(raw).hexdigest()
summary["source_imports"]=summary["models"]=summary["bank_reads"]=0
summary["process"]={k:v for k,v in r["process_control"].items() if k in ("status","wall_seconds","process_cpu_seconds","user_seconds","system_seconds","finalization_errors")}
out=p.parent/"SUMMARY.json"
data=(json.dumps(summary,sort_keys=True,separators=(",",":"))+"\n").encode()
with out.open("xb") as f:
 n=f.write(data)
 if n!=len(data):raise OSError("short summary")
 f.flush();os.fsync(f.fileno())
assert out.read_bytes()==data
print(json.dumps({"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"path":str(out)}))
