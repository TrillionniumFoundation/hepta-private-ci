"""Bounded, read-only inventory of the original closed-ACT selection/cache."""
import hashlib,json,math,os,stat,struct,sys,time
from pathlib import Path
START=time.monotonic()
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda v:H(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def read(path,pin,limit):
 p=Path(path)
 if not p.is_absolute() or p.resolve()!=p:raise RuntimeError("PATH_IDENTITY")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
 try:
  a=os.fstat(fd)
  if not stat.S_ISREG(a.st_mode) or a.st_size>limit or a.st_nlink!=1:raise RuntimeError("FILE_TYPE_SIZE")
  raw=b""
  while True:
   z=os.read(fd,1048576)
   if not z:break
   raw+=z
  b=os.fstat(fd);stamp=lambda z:(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
  if stamp(a)!=stamp(b) or stamp(b)!=stamp(p.lstat()):raise RuntimeError("CHANGED_DURING_READ")
  if pin is not None and H(raw)!=pin:raise RuntimeError("SHA")
  def unique(items):
   result={}
   for k,v in items:
    if k in result:raise RuntimeError("DUPLICATE_JSON_KEY")
    result[k]=v
   return result
  value=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(RuntimeError("NONFINITE_JSON")))
  return value,{"sha256":H(raw),"bytes":len(raw)}
 finally:os.close(fd)
c=json.loads(sys.stdin.read())
job,jp=read(c["job"],"6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5",1048576)
candidate,cp=read(c["candidate"],"4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9",1048576)
source,sp=read(job["closed_action_source"],"450f0903302ff5d187d888e32a8aac69bfe8cb00eeaaa8c523cb8c11d1e41e19",2097152)
rows=source["closed_source"]["rows"];by={r["row_id"]:r for r in rows}
if len(rows)!=394 or len(by)!=len(rows):raise RuntimeError("ROWS")
labels={r["row_id"]:max(range(7),key=lambda k:r["frozen_parent_probs"][k])==r["target_class"] for r in rows}
if any(labels[r["row_id"]]!=r["parent_correct"] for r in rows):raise RuntimeError("LABEL")
order=lambda rs:sorted(rs,key=lambda r:(r["anchor_ms"],r["row_id"]))
groups={True:order([r for r in rows if r["parent_correct"]]),False:order([r for r in rows if not r["parent_correct"]])}
minority=True if len(groups[True])<=len(groups[False]) else False
n=min(20,len(groups[minority]));g=groups[minority]
chosen=[g[(len(g)-1)*i//(n-1)] for i in range(n)] if n>1 else [g[-1]]
remaining=list(groups[not minority]);pairs=[]
for row in chosen:
 opposite=min(remaining,key=lambda r:(abs(r["anchor_ms"]-row["anchor_ms"]),r["anchor_ms"],r["row_id"]))
 remaining.remove(opposite)
 pairs.append([row["row_id"],opposite["row_id"]] if minority else [opposite["row_id"],row["row_id"]])
pairs.sort(key=lambda p:by[p[0]]["anchor_ms"])
if pairs!=source["pair_row_ids"]:raise RuntimeError("SELECTION_NOT_REPRODUCED")
selected={k for p in pairs for k in p};cal=source["calibration_row_ids"]
if cal!=[r["row_id"] for r in order(rows) if r["row_id"] in selected]:raise RuntimeError("CALIBRATION_ORDER")
context={"profile":"FROZEN_PARENT_CLOSED_ACT_CALIBRATION_CACHE_V1","parent_id":job["parent_id"],
"parent_manifest_sha256":job["parent_manifest_sha256"],"closed_action_source_id":job["closed_action_source_id"],
"closed_action_source_sha256":job["closed_action_source_sha256"],"closed_action_training_cutoff_ms":job["closed_action_training_cutoff_ms"],
"runtime_inventory_digest":D(job["runtime_sha256"]),"hip_manifest_sha256":job["hip_runtime"]["sha256"],
"input_profile":"ORIGINAL_RAW_QUOTE_INPUT","max_len":1024,"batch_rows":1,"forward_mode":"EVAL_NO_GRAD","logits_dtype":"float32"}
cache_key=D(context);cache_receipt=candidate.get("parent_action_cache")
roles=[]
if isinstance(cache_receipt,dict) and cache_receipt.get("output_file")=="parent-action-cache.json":
 roles.append(("candidate_parent_output",str(Path(c["candidate"]).parent/"parent-action-cache.json"),cache_receipt["output_sha256"]))
item=job.get("parent_action_cache_input")
if item is not None:
 expected=Path(job["control_directory"])/"parent-action-cache"/(cache_key+".json")
 if set(item)!={"path","sha256","key"} or item["path"]!=str(expected) or item["key"]!=cache_key:raise RuntimeError("CACHE_INPUT_BINDING")
 roles.append(("original_job_parent_input",str(expected),item["sha256"]))
reports=[]
for role,path,pin in roles:
 try:value,vp=read(path,pin,262144)
 except FileNotFoundError:
  reports.append({"role":role,"present":False,"expected_sha256":pin});continue
 if value["schema"]!="heptatrader.parent-action-calibration-cache.v1" or value["binding"]!=context or value["cache_key"]!=cache_key:raise RuntimeError("CACHE_CONTEXT")
 if value["record_digest"]!=D({k:v for k,v in value.items() if k!="record_digest"}) or value["row_ids"]!=cal:raise RuntimeError("CACHE_DIGEST_ROWS")
 logits=value["logits"]
 if len(logits)!=40 or any(len(v)!=2 for v in logits):raise RuntimeError("CACHE_LOGIT_SHAPE")
 if any(type(x) not in (int,float) or not math.isfinite(x) or struct.unpack("<f",struct.pack("<f",x))[0]!=x for v in logits for x in v):raise RuntimeError("CACHE_F32")
 packed=b"".join(struct.pack("<f",x) for v in logits for x in v)
 margins=[float(v[0])-float(v[1]) for v in logits]
 reports.append({"role":role,"present":True,**vp,"row_ids_digest":D(cal),"rows":len(cal),
 "logits_shape":[40,2],"logits_dtype":"float32","logits_payload_sha256":H(packed),
 "labels":{"ACT_correct":sum(by[k]["parent_correct"] for k in cal),"ESCALATE_wrong":sum(not by[k]["parent_correct"] for k in cal)},
 "configured_parent_id_matches":True,"original_runtime_inventory_matches":True,
 "historical_backend_record_present":isinstance(value.get("backend"),dict),
 "historical_backend_not_reprobed":True,"full_cache_digest_verified":True,
 "parent_only":True,"source94_ACT_logits_available":False,
 "raw_margin_min":min(margins),"raw_margin_max":max(margins),
 "current_temperature":candidate["action_training_profile"]["action_temperature_training_only"],
 "fields_available":sorted(k for k in value if k not in ("backend","binding")),
 "no_hidden_or_PRICE_dependent_child_input_cache":True})
lo=min(r["anchor_ms"] for r in rows);hi=max(r["anchor_ms"] for r in rows)
bins=[{"bin":i,"all_ACT":0,"all_ESC":0,"selected_ACT":0,"selected_ESC":0} for i in range(10)]
for r in rows:
 b=0 if hi==lo else min(9,((r["anchor_ms"]-lo)*10)//(hi-lo+1))
 lab="ACT" if r["parent_correct"] else "ESC";bins[b]["all_"+lab]+=1
 if r["row_id"] in selected:bins[b]["selected_"+lab]+=1
gaps=sorted(abs(by[a]["anchor_ms"]-by[b]["anchor_ms"]) for a,b in pairs)
print(json.dumps({"schema":"wsp.r22.ACT-selection-and-parent-cache-inventory.v1",
 "observed_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
 "input_pins":{"job":jp,"candidate":cp,"closed_source":sp},
 "source_adapter_sha256":candidate["adapter_sha256"],"parent_id":job["parent_id"],
 "exact_original_pair_selection_reproduced":True,
 "selected_original_calibration_order_exact":True,
 "counts":{"all_rows":len(rows),"all_ACT":len(groups[True]),"all_ESC":len(groups[False]),
 "selected_rows":len(selected),"selected_ACT":sum(by[k]["parent_correct"] for k in selected),
 "selected_ESC":sum(not by[k]["parent_correct"] for k in selected)},
 "selection_is_randomized":False,"selection_positive_support_for_every_closed_row":False,
 "unselected_closed_rows":len(rows)-len(selected),
 "time_bins":{"construction":"10 equal-width anchor-time bins across original394; first/last boundaries not emitted","counts":bins},
 "pair_time_gap_ms":{"min":gaps[0],"median_lower":gaps[9],"median_upper":gaps[10],"max":gaps[-1]},
 "cache_key":cache_key,"candidate_cache_receipt":cache_receipt,"cache_artifacts":reports,
 "new_model_forward_count":0,"new_optimizer_steps":0,"new_quality_comparisons":0,
 "new_holdout_or_stage_read":False,"raw_rows_weights_or_logits_emitted":False,
 "source_files_written":False,"historical_parent_cache_only_not_source94_fit_input":True,
 "seconds":time.monotonic()-START},sort_keys=True,indent=2),flush=True)
