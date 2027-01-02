"""Read retained evidence only: no model, inverse solve, private input or remote call."""
import argparse,hashlib,json,struct
from decimal import Decimal,localcontext
from pathlib import Path
AXES=("dense_macs","neural_calls","events","output_bytes")
def load(p):return json.loads(p.read_text())
def pin(p):return {"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
def verify(root):
 before,after=load(root/"BEFORE.json"),load(root/"AFTER.json")
 assert before==after and len(before["sources"])==113
 assert before["original_inputs"]==before["copied_inputs"] and len(before["original_inputs"])==17
 manifest=load(root/"ARTIFACT_MANIFEST.json")["files"]
 cases={}; full={}; maximum=Decimal(0); checked=0
 for name in ("normal_0","normal_1","recovery"):
  a=load(root/"results"/name/"RESULT.json");full[name]=a;v=a["value"]
  q=json.loads(v["query"]["paid_query_json"]);path=root/"results"/name/"prediction/DECIMAL_ROOTS.json"
  trace=load(path);assert pin(path)==v["numerical"]["roots_artifact"] and len(trace["roots"])==81
  assert v["numerical"]["residual_evaluations"]==22923 and v["setup_fee_ticks"]==1322923
  keys=v["query"]["plan_keys"];assert len(keys)==10 and set(keys)==set(v["decimal_values"])
  points={p["plan_key"]:struct.unpack(">d",bytes.fromhex(p["generation_value_bits"]))[0] for p in v["response"]["predictions"]}
  assert all(float(v["decimal_values"][k])==points[k] for k in keys)
  assert max(keys,key=lambda k:points[k])==v["selected_key"]
  assert q["capture_id"] not in v["law"]["support_captures"]
  with localcontext() as ctx:
   ctx.prec=110;rho=Decimal.from_float(.02);lam=Decimal.from_float(.005)
   for row in trace["roots"]:
    x,arg=Decimal(row["value"]),Decimal(row["argument"]);z=abs(x)
    lc=z+(1+(-2*z).exp()).ln()-Decimal(2).ln()
    residual=abs((1+rho)*x+lam*lc-arg);maximum=max(maximum,residual)
    assert residual<=Decimal("1e-70") and row["iterations"]==280
    checked+=1
   assert abs(Decimal(trace["roots"][-1]["argument"])-(Decimal(v["decimal_values"][v["selected_key"]])-Decimal(1322923)/10**10))<Decimal("1e-85")
   assert trace["roots"][-1]["value"]==v["full_setup_ndu_value"]
  for key,(first,last) in trace["plan_root_offsets"].items():
   assert last-first==8 and trace["roots"][last-1]["value"]==v["decimal_values"][key]
  ops=a["owner"]["operations"];run=a["owner"]["run"]
  total={x:sum(o["ticket"]["cost"][x] for o in ops) for x in AXES}
  assert total==a["actual_physical"] and len(ops)==run["used_operations"]==24
  assert run["remaining"]=={x:run["initial"][x]-total[x] for x in AXES}
  assert all(o["outcome"] in ("succeeded","stopped") for o in ops)
  fees=[]
  for slot in range(8):
   rows=[o for o in ops if o["operation_id"].startswith("conditional.slot"+str(slot)+":")]
   cost=[sum(o["ticket"]["cost"][x] for o in rows) for x in AXES]
   fees.append(sum(x*p for x,p in zip(cost,(10,1000000,10000,10)))+len(rows)*100000)
  tail=[o for o in ops if o["operation_id"].startswith(("conditional.cleanup:","conditional.close:"))]
  assert all(not any(o["ticket"]["cost"].values()) for o in tail)
  fees[-1]+=len(tail)*100000
  assert fees==a["stage_fee_ticks"]==[s["fee_rate_ticks"] for s in v["selected_plan"]["steps"]]
  output=a["output"];assert output["bytes"]==total["output_bytes"]==a["replay_bytes"]
  assert sum(x["bytes"] for x in output["entries"])==output["bytes"]
  for part in ("outputs.bin","replay.bin"):
   assert manifest["results/"+name+"/private/"+part]=={k:output[k] for k in ("bytes","sha256")}
  assert a["replay_new_neural_calls"]==0 and all(x["results"]==[True,False] for x in a["acknowledgements"])
  assert a["storage"]["unacknowledged_emission_bytes"]==0 and a["external_delivery_acknowledged"] is False
  dirs=("crash_admission","resume_admission") if name=="recovery" else ("admission",)
  hooks=[load(p) for d in dirs for p in sorted((root/"results"/name/d).glob("*.json"))]
  assert len(hooks)==10 and all(h["validation_passed"] and h["attempted_root_entry"] for h in hooks)
  assert all(a["prefix_hooks"][x]+a["suffix_hooks"][x]==total[x] for x in AXES[:3])
  if name!="recovery":
   gate=load(root/"results"/name/"BOUNDARY_REJECTIONS.json")
   assert gate["cases"]==18 and gate["model_calls"]==gate["new_roots"]==0 and all(r["rejected"] for r in gate["rows"])
   assert len(a["policy_raw_read_log"])==4 and a["decision_history"][0]["past_query_read_completions"]==2
  cases[name]={"capture":q["capture_id"],"features":q["features"],"support_count":len(v["law"]["support_captures"]),
    "selected_key":v["selected_key"],"generation_value":v["decimal_values"][v["selected_key"]],
    "full_setup_ndu_value":v["full_setup_ndu_value"],"all_decimal_values":v["decimal_values"],
    "setup_fee_ticks":v["setup_fee_ticks"],"generation_fee_ticks":sum(fees),"combined_ticks":sum(fees)+v["setup_fee_ticks"],
    "physical":total,"output":output,"owner_operations":len(ops),"retained_bytes_after_ack":a["storage"]["retained_bytes"],
    "raw_reads":a["policy_raw_read_log"],"predictor_history":a["predictor_history"]}
 a,b=full["normal_0"],full["recovery"]
 for key in ("value","member_state_digests","output","actual_physical","stage_fee_ticks"):assert a[key]==b[key]
 gate=load(root/"results/recovery/RESTORE_GATE.json")
 for name,old in gate["before"].items():
  new=gate["after"][name]
  assert new["epoch"]==old["epoch"]+1
  assert all(new[k]==old[k] for k in ("revision","state_digest","binding","status","pending_operation"))
 assert len(gate["rejections"])==2 and not gate["raw_files_supplied"] and not gate["predictor_available"]
 assert b["predictor_attempts_this_process"]==0 and not any(b["raw_attempts"].values()) and not b["policy_raw_read_log"]
 boundary=load(root/"results/recovery/CRASH_BOUNDARY.json")
 assert boundary["db_slot"]==1 and boundary["local_slot"]==0 and boundary["exit_code"]==77
 assert sum(o["ticket"]["cost"]["output_bytes"] for o in boundary["owner"]["operations"])==0
 q=load(root/"results/QUALIFICATION.json")
 assert q["crash"]["pid"]!=q["resume"]["pid"] and q["crash"]["returncode"]==77 and q["resume"]["returncode"]==0
 assert checked==243==q["completed_roots"]
 return {"schema":"hepta.content-control-independent-readback.v1","passed":True,"cases":cases,
  "residual_rechecks":checked,"maximum_residual_precision110":str(maximum),
  "new_inverse_solves":0,"new_model_calls":0,"new_scientific_runs":0,
  "same_observed_cell":cases["normal_0"]["features"]["cell"]==cases["normal_1"]["features"]["cell"],
  "value_difference_is_capture_self_exclusion":True,"observed_action_change":False,
  "post_generation_law_update_tested":False,"crash_after_emitted_output_tested":False,
  "external_delivery_acknowledged":False,"quality_advantage_tested":False}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--originals",required=True);p.add_argument("--output",required=True);a=p.parse_args()
 report=verify(Path(a.originals));Path(a.output).write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
 print(json.dumps({"passed":True,"residual_rechecks":report["residual_rechecks"],"maximum_residual":report["maximum_residual_precision110"],"new_model_calls":0,"new_inverse_solves":0}))
