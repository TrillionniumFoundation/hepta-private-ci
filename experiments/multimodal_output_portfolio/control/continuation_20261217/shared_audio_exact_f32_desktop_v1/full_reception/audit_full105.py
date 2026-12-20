"""Restore and audit fixed completed desktop artifacts from saved bytes only."""
import hashlib, json, os, pathlib, struct
from fractions import Fraction
BASE=pathlib.Path("/workspace/scratch/722d298732ac/.audit_tmp/fixed55_restoration_v1")
cfg=json.loads((BASE/"FULL105_RESTORATION_INPUT.json").read_bytes())
out=pathlib.Path(cfg["destination"]); out.mkdir(parents=True,exist_ok=False)
checks=0
def need(ok,label):
 global checks
 if not ok: raise ValueError(label)
 checks+=1
def sha(b): return hashlib.sha256(b).hexdigest()
def identity(b,pin):
 need(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"complete file identity")
records=[]
for row in cfg["all45_normal_text_originals"]:
 b=row["text"].encode();identity(b,row)
 need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==row["git_blob"],"Git object")
 p=out/row["name"];p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b)
 records.append({k:row[k] for k in ("name","bytes","sha256","git_blob")} | {"reception":"original normal desktop binary read; Git-restored exact UTF8"})
for row in cfg["reuse"]:
 info=row["remote_info"]
 need(row["host"]=="desktop" and info["path"]==row["remote_path"] and info["size"]==row["bytes"] and info["sha256"]==row["sha256"],"actual desktop whole-file info")
 old=row["old_sources"][0];src=pathlib.Path(cfg["old_sources"][old["archive"]])/old["member"]
 b=src.read_bytes();identity(b,row)
 p=out/row["local_name"];p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b)
 records.append({"name":row["local_name"],"bytes":len(b),"sha256":sha(b),"reception":"fixed old full bytes plus actual new desktop file_info; not fresh download","old_source":str(src),"remote_version":info["version"],"remote_host":"desktop"})
need(len(records)==105 and len({x["name"] for x in records})==105,"105 exact names")
need(sum(x["bytes"] for x in records)==35218320,"105 total bytes")
def data(n): return json.loads((out/n).read_bytes())
manifest=data("run_01/ARTIFACT_MANIFEST.json"); collection=data("carrier/COLLECTION.json")
need(manifest["complete"] is True and len(manifest["files"])==86 and collection["complete"] is True,"87 science complete")
scientific={x["name"]:{"bytes":x["bytes"],"sha256":x["sha256"]} for x in manifest["files"]}
mb=(out/"run_01/ARTIFACT_MANIFEST.json").read_bytes()
scientific["ARTIFACT_MANIFEST.json"]={"bytes":len(mb),"sha256":sha(mb)}
need(scientific==collection["files"],"carrier collection full science identities")
for row in records:
 b=(out/row["name"]).read_bytes();identity(b,row)
 if row["name"].startswith("run_01/"):need(scientific[row["name"][7:]]=={"bytes":len(b),"sha256":sha(b)},"science actual manifest binding")
need(sum(v["bytes"] for v in scientific.values())==35168031,"science byte sum")
needed=sorted(scientific)
need(sorted(p.relative_to(out/"run_01").as_posix() for p in (out/"run_01").rglob("*") if p.is_file())==needed,"physical science inventory")
cp=[(out/("run_01/checkpoints/"+n+".f32le")).read_bytes() for n in ("incumbent","proposed","retained")]
need(cp[0]==cp[1]==cp[2] and sha(cp[0])=="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8","three full checkpoint HOLD")
for off in range(0,len(cp[0]),4):
 w=int.from_bytes(cp[0][off:off+4],"little")
 need((w>>23)&255!=255 and (w&0x7fffffff)<=0x40800000,"finite original parameter box")
need(sha(cp[0][57088:57548])=="dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d","115 policy words")
payload_count=0; tree_count=0; means={}
for cohort in ("train_baseline","train_candidate","retained_dev"):
 cm=[]
 for i in range(8):
  n=f"run_01/{cohort}/tree_{i:02d}"; t=data(n+".json"); b=(out/(n+".payloads.bin")).read_bytes()
  need(len(t["payloads"])==76 and len(t["policy_nodes"])==9 and len(t["leaves"])==73 and len(t["first_branches"])==8,"full tree shape")
  st=t["payload_storage"];need(st["bundle"]["bytes"]==len(b) and st["bundle"]["sha256"]==sha(b),"tree bundle binding")
  cursor=0
  for p,offset in zip(t["payloads"],st["offsets"]):
   need(offset==cursor,"contiguous payload offsets")
   part=b[offset:offset+p["bytes"]];identity(part,p);cursor+=len(part);payload_count+=1
  need(cursor==len(b) and len(st["offsets"])==76,"no bundle tail")
  need(t["integer_total"]==1024 and sum(x["count"] for x in t["leaves"])==1024,"complete integer law")
  row=[]
  for m in range(4):
   q=sum(Fraction(l["count"],1024)*Fraction(*map(int,t["payloads"][l["payload_ids"][m]]["quality"])) for l in t["leaves"])
   row.append(q)
  cm.append(row);tree_count+=1
 means[cohort]=cm
need(tree_count==24 and payload_count==1824,"all fresh trees and payload bytes")
quality=data("run_01/quality_measures.json");floors=quality["fixed_floors"]
need(means["train_baseline"]==means["train_candidate"],"unchanged actual candidate law quality")
floor_margins=[]
for i,row in enumerate(means["train_candidate"]):
 for m,q in enumerate(row):
  threshold=Fraction(*map(int,floors["rows"][i]["policy_law_quality_floor"][m]))
  margin=q-threshold;need(margin>=0,"original32 floor");floor_margins.append(margin)
need(sum(x>0 for x in floor_margins)==8 and sum(x==0 for x in floor_margins)==24,"8 audio margins and24 ties")
verify=data("run_01/verification.json"); decision=data("run_01/decision.json"); query=data("run_01/inverse_queries.json")
need(verify["complete"] is True and verify["program_exit_code"]==0 and verify["committed"] is False and decision["decision"]=="HOLD","completed program preserves HOLD")
need(query["status"]=="UNKNOWN_EXACT_MENU_NOT_REALIZED" and query["applied"] is False and query["bias_restored_on_return_or_exception"] is True,"old exact64 UNKNOWN")
need(query["head_attempts"]==query["head_returns"]==verify["inverse_head_entries"]==verify["inverse_head_returns"]==5320,"5320 actual query entries and returns")
need(len(query["pair_checks"])==64 and sum(p["complete_pair_found"] for p in query["pair_checks"])==55 and query["all_2432000_PCM_words_checked"] is False,"55 coordinate pairs not full PCM realization")
need(decision["realized_pairs"]==0 and decision["requested_pairs"]==64 and decision["method_invariants_passed"] is False and decision["conditional32_floor_passed"] is True,"no renamed acceptance")
need(verify["fresh_head_returns"]==1824 and verify["fresh_initial_returns"]==24 and verify["fresh_policy_returns"]==216 and verify["fresh_advance_returns"]==192,"actual fresh schedule")
need((out/"run_01/train_baseline/interval.json").read_bytes()==(out/"run_01/train_candidate/interval.json").read_bytes(),"same actual old and new interval")
need(verify["strict_CE_passed"] is False and verify["realized_D_min"]==0,"actual strictCE false and Dmin0")
receipt=data("carrier/RECEIPT.json")
need(collection["service_client_exit"]==0 and collection["unit_stopped_observed"] is True and collection["decision"]=="HOLD","carrier normal termination evidence")
resources=data("run_01/runtime_resources.json")
cg=resources["cgroup_initial"];final=data("run_01/cgroup_final.json")
need(cg["memory_max_bytes"]==1073741824 and cg["swap_max_bytes"]==0 and cg["cpu_max"]==["100000","100000"],"actual dedicated scientific cgroup")
need(all(final[k]==cg[k] for k in ("path","memory_max_bytes","swap_max_bytes","cpu_max")),"cgroup final binding")
old44=pathlib.Path(cfg["old_sources"]["recovery44"])
for row in records:
 if row["name"].startswith("run_01/retained_dev/"):
  need((out/row["name"]).read_bytes()==(old44/row["name"][7:]).read_bytes(),"HOLD complete old44 dev original")
report={"schema":"hepta.shared-audio-exact-desktop-full105-saved-data-audit.v1","passed":True,"checks":checks,"actual_host":"desktop","rog_host_used":False,"complete_files":105,"complete_bytes":35218320,"science_files":87,"science_bytes":35168031,"carrier_files":18,"carrier_bytes":50289,"actual_HOLD_preserved":True,"actual_query_status":query["status"],"requested_pairs":64,"realized_pairs":0,"actual_query_heads":5320,"saved_probe_pairs_with_both_flags_true":55,"fresh_trees":24,"payloads_hashed":1824,"full_checkpoint_words_checked":len(cp[0])//4,"old32_floor_margins":[[str(x.numerator),str(x.denominator)] for x in floor_margins],"data_only":True,"codec_or_model_calls":0,"new_exp_log_or_solver_calls":0,"interval_scope":"saved endpoint equality and original reported gate; no exp/log rerun","read_snapshot_atomicity_claimed":False,"reuse_count":60,"original_fresh_text_download_count":45,"reused_bytes_are_not_claimed_new_downloads":True,"prior_partial_history_git":cfg["partial_history_git"],"missing_local_bodies_restored_from_published_Git":True,"source_inventory":records}
raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
(BASE/"FULL105_AUDIT.json").write_bytes(raw)
print(json.dumps({"passed":True,"checks":checks,"complete_files":105,"complete_bytes":35218320,"report_bytes":len(raw),"report_sha256":sha(raw)}))
