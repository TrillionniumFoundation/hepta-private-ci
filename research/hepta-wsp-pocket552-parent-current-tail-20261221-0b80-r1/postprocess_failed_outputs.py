"""Analyze preserved failed-run bytes. No Torch/model/DP/optimizer.
This descriptive report cannot change original FAILED runtime admission.
"""
from pathlib import Path
from collections import Counter
import gzip,hashlib,json,math,struct,time,resource,os
ROOT=Path("/tmp/wsp0b80-pocket-tail-552-v1")
MSHA="51ef51db0023dbe5e846399a2c5a91b5a0823152123099f0280d73214ae7b4c5"
ISHA="11558a6c29e0429c913842f45540055f6027aa50508cc4d4cce8f5acbbcf8a21"
def sha(b):return hashlib.sha256(b).hexdigest()
def jb(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def put(p,b):
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def main():
 wall=time.monotonic();cpu=time.process_time();out=ROOT/"saved_output_analysis";out.mkdir(exist_ok=False)
 proto={"status":"FROZEN_BEFORE_QUALITY_SUMMARY","source_sha256":sha(Path(__file__).read_bytes()),"manifest_sha256":MSHA,"input_sha256":ISHA,
  "method":"Verify every saved output SHA/raw size; recompute PRICE argmax/correctness from preserved F32 words and fixed labels; summarize frozen groups and all saved NOOP metrics. Never change original FAILED status.",
  "all_rows_exposed":True,"new_Torch_import":0,"new_tail":0,"new_fit":0,"new_encoder":0}
 put(out/"PROTOCOL.json",jb(proto))
 mb=(ROOT/"output/OUTPUT_MANIFEST.json").read_bytes();assert sha(mb)==MSHA;m=json.loads(mb);by={e["name"]:e for e in m};assert len(m)==len(by)
 def read(name,raw=False):
  e=by[name];b=(ROOT/"output"/name).read_bytes();assert len(b)==e["bytes"] and sha(b)==e["sha256"]
  if raw:b=gzip.decompress(b);assert len(b)==e["raw_bytes"] and sha(b)==e["raw_sha256"]
  return b
 for e in m:read(e["name"],"raw_bytes" in e)
 orig=json.loads(read("RESULT.json"));assert orig["status"]=="FAILED" and orig["error"]["message"]=="CPU_ONLY_BOUNDARY"
 assert orig["accounting"]["tail_forwards_started"]==orig["accounting"]["tail_forwards_completed"]==1104
 ib=(ROOT/"preparation/INPUT_MANIFEST.json").read_bytes();assert sha(ib)==ISHA;ins=json.loads(ib)["rows"]
 rows=[json.loads(b) for b in read("FAILED_PARTIAL/ROW_RESULTS.jsonl.gz",True).splitlines()];assert len(rows)==len(ins)==552
 for i,(r,x) in enumerate(zip(rows,ins)):
  assert r["ordinal"]==x["ordinal"]==i and all(r[k]==x[k] for k in ("row_id","target_class","group"))
 widths={"scorer3_input":21504,"price_logits":28,"raw_price_probs":28,"act_input":3088,"act2_input":1024,"action_logits":8}
 for arm in ("parent","child"):
  for name,w in widths.items():
   b=read("FAILED_PARTIAL/"+arm+"/"+name+".f32le.gz",True);assert len(b)==552*w and all(math.isfinite(v[0]) for v in struct.iter_unpack("<f",b))
   if name=="price_logits":
    for i,r in enumerate(rows):
     z=struct.unpack_from("<7f",b,i*28);pred=max(range(7),key=lambda k:z[k]);assert pred==r["arms"][arm]["price_prediction"] and (pred==r["target_class"])==r["arms"][arm]["price_correct"]
 groups={}
 for name in ("price_train32","act_protection40","exposed_price480"):
  rs=[r for r in rows if r["group"]==name];g={"rows":len(rs),"arms":{}}
  for arm in ("parent","child"):
   vs=[r["arms"][arm] for r in rs];g["arms"][arm]={"correct":sum(v["price_correct"] for v in vs),"accuracy":sum(v["price_correct"] for v in vs)/len(vs),
    "mean_CE":sum(v["price_cross_entropy_F64_from_F32_logits"] for v in vs)/len(vs),"mean_Brier":sum(v["price_brier_F64_from_F32_probs"] for v in vs)/len(vs),
    "research_recommendations":dict(Counter(v["research_signal"] for v in vs)),
    "mean_own_answer_cost_under_common_child_v2_gate":sum(v["own_answer_cost"] for v in vs)/len(vs)}
  g["child_correctness_wins"]=sum(r["arms"]["child"]["price_correct"] and not r["arms"]["parent"]["price_correct"] for r in rs)
  g["child_correctness_losses"]=sum(r["arms"]["parent"]["price_correct"] and not r["arms"]["child"]["price_correct"] for r in rs)
  g["parent_child_PRICE_argmax_changes"]=sum(r["arms"]["parent"]["price_prediction"]!=r["arms"]["child"]["price_prediction"] for r in rs)
  g["child_NOOP_failed_ordinals"]=[r["ordinal"] for r in rs if not r["child_NOOP"]["passed"]];g["child_NOOP_tensor_summary"]={}
  for t in widths:
   vs=[r["child_NOOP"]["tensors"][t] for r in rs];g["child_NOOP_tensor_summary"][t]={"failed_rows":sum(not v["within_declared_residual"] for v in vs),
    "bitwise_equal_rows":sum(v["exact_F32_word_equality"] for v in vs),"changed_words":sum(v["changed_F32_words"] for v in vs),"max_absolute_drift":max(v["max_absolute_drift"] for v in vs)}
  g["child_NOOP_PRICE_argmax_changes"]=sum(not r["child_NOOP"]["price"]["argmax_equal"] for r in rs)
  g["child_NOOP_v2_recommendation_changes"]=sum(not r["child_NOOP"]["same_v2_recommendation"] for r in rs);groups[name]=g
 hist=[r["historical_parent_metadata_diagnostic"] for r in rows[:72]]
 result={"status":"SAVED_ANALYSIS_COMPLETE_ORIGINAL_RUN_REMAINS_FAILED","original_status":"FAILED","original_failure":"CPU_ONLY_BOUNDARY","runtime_qualification_granted":False,
  "validated_output_files":len(m),"complete552_raw_both_arms":True,"new_Torch_import":0,"new_tail":0,"new_fit":0,"new_encoder":0,"groups":groups,
  "historical_parent72":{"same_top1":sum(h["same_top1"] for h in hist),"same_correctness":sum(h["same_correctness"] for h in hist),"max_probability_abs_diff":max(h["max_probability_abs_diff"] for h in hist)},
  "child_NOOP_all552_passed":all(r["child_NOOP"]["passed"] for r in rows),"original_counts":orig["accounting"],"original_cpu_seconds":orig["cpu_seconds"],"original_wall_seconds":orig["wall_seconds"],
  "scope":"Descriptive same-cache outputs only; no fresh, population calibration, trading eligibility, GPU parity or optimizer attribution.",
  "analysis_cpu_seconds":time.process_time()-cpu,"analysis_wall_seconds":time.monotonic()-wall,"analysis_maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
 put(out/"RESULT.json",jb(result))
 files=[{"name":p.name,"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in sorted(out.iterdir()) if p.is_file()]
 put(out/"OUTPUT_MANIFEST.json",jb(files));print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()

