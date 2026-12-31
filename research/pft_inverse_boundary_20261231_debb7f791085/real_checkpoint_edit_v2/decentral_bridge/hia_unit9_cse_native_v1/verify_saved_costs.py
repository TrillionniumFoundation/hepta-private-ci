"""Check published stored measurements; no native, Gram, model, or timer rerun."""
import json,math,statistics,sys
from pathlib import Path
def check(path):
 root=Path(path);r=json.loads((root/"RESULTS.json").read_bytes())
 review=json.loads((root/"STORED_COST_REVIEW.json").read_bytes())
 assert r["counts"]=={"synthetic_native_valid":24,"synthetic_native_refusal":42,"host_refusal":20,"actual_native_warmup":2,"actual_native_measured":8,"total_native":76,"synthetic_bigint_Gram":24,"actual_bigint_Gram":20,"total_bigint_Gram":44,"new_HIA_build":1,"new_model_loads":0,"new_model_forwards":0,"new_training_steps":0,"old_science_reruns":0}
 assert len(r["qualification"]["cases"])==66 and all(x["pass"] for x in r["qualification"]["cases"])
 assert len(r["qualification"]["host_refusals"])==20 and all(x["rejected"] for x in r["qualification"]["host_refusals"])
 seen=[]
 for p in r["parents"]:
  old=next(x for x in r["previous_Unit9_reference"]["parents"] if x["parent"]==p["parent"])
  rr=next(x for x in review["parents"] if x["parent"]==p["parent"])
  for k in ("input_sha256","output_sha256","output_bytes"):assert p[k]==old[k]
  for algorithm in ("native_unit9","python_rowwise","python_columnsum"):
   samples=[x for x in p["samples"] if x["algorithm"]==algorithm]
   warmups=[x for x in p["warmups"] if x["algorithm"]==algorithm]
   assert len(samples)==4 and len(warmups)==1
   for x in samples+warmups:
    assert x["output_sha256"]==p["output_sha256"]
    for kind in ("cpu","wall"):
     assert x[f"including_serialization_{kind}_ns"]==x[f"path_{kind}_ns"]+x[f"serialization_{kind}_ns"]
    if x in samples:assert x["pass"]
   for k,v in p["medians"][algorithm].items():
    assert statistics.median(x[k] for x in samples)==v==rr["medians_recomputed_exactly"][algorithm][k]
  med=p["medians"]
  ratio=med["native_unit9"]["including_serialization_wall_ns"]/min(med["python_rowwise"]["including_serialization_wall_ns"],med["python_columnsum"]["including_serialization_wall_ns"])
  assert ratio==p["native_over_best_python_including_serialization"]==rr["ratio_recomputed"]
  seen.append({"parent":p["parent"],"all_stored_medians_exact":True,"ratio":ratio,"input_and_output_equal_previous":True})
 assert len(seen)==2
 for p in r["phase_execution"]:
  assert p["OS_exit_code"]==p["OS_unique_reap_returncode"]==0
  assert p["remaining_live_owned_members"]==0 and p["OS_terminal_confirmed"]
  assert p["normal_H_succeeded"] and p["normal_H_output_durable"] and p["normal_H_terminal_publication_confirmed"]
  assert p["recursive_cost_complete"] and p["affinity_count"]==1 and p["nice"]==15
 assert math.isclose(sum(x["recursive_children_cpu_seconds"] for x in r["phase_execution"]),r["cost_totals"]["recursive_children_cpu_seconds"],rel_tol=0,abs_tol=1e-15)
 return {"schema":"pft.unit9-CSE-public-stored-consistency-check.v1","status":"STORED_PUBLIC_ARITHMETIC_AND_COUNTS_PASSED","parents":seen,"scope":"Checks existing public measurements and declarations; original allocation and OS receipts require their separately archived byte review.","new_native_calls":0,"new_Gram_evaluations":0,"new_model_forwards":0}
if __name__=="__main__":
 print(json.dumps(check(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parent),sort_keys=True,indent=2))
