"""Verify retained immutable artifacts only; no HIA or model execution."""
from pathlib import Path
import base64,hashlib,json,time
ROOT=Path(__file__).resolve().parent
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def save(path,b):
 path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():assert path.read_bytes()==b,path
 else:path.write_bytes(b)
def document(path,x):save(path,(json.dumps(x,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode())
def unwrap(x):
 assert not x.get("isError",False)
 return x.get("structuredContent") or json.loads(x["content"][0]["text"])
def main():
 started=time.process_time();manifest=[]
 protocol_raw=(ROOT/"PROTOCOL_FROZEN.json").read_bytes()
 assert pin(protocol_raw)["sha256"]=="381e925015601a751c9bb8d364b27fa2d4ded245321f620266736f4473e0fb9a"
 for name,identity in json.loads(protocol_raw)["source_pins"].items():assert pin((ROOT/name).read_bytes())==identity,name
 assert pin((ROOT/"TRANSPORT_AMENDMENT_V2.json").read_bytes())["sha256"]=="5bfddbe539fdbcf0b0be94d4ae43e38c8477cfa58838d1e37d751863ed2974cb"
 for path in sorted((ROOT/"retained_downloads").rglob("*.transport.json")):
  packet=json.loads(path.read_bytes())
  assert packet["complete"] and packet["cursor"] is None
  assert len(packet["parts"])==packet["artifact_pages"]
  if packet["encoding"]=="utf8":raw="".join(packet["parts"]).encode()
  else:
   assert packet["encoding"]=="base64"
   raw=b"".join(base64.b64decode(p,validate=True) for p in packet["parts"])
  identity=pin(raw);assert identity["sha256"]==packet["artifact"]["sha256"],path
  rel=path.relative_to(ROOT/"retained_downloads").as_posix().removesuffix(".transport.json")
  name=rel.rsplit("/",1)[-1];ext=".so" if name=="native" else ".o" if name=="object" else "" if name.endswith(".smt2") else ".json"
  target=ROOT/"artifacts"/(rel+ext);save(target,raw)
  manifest.append({"path":target.relative_to(ROOT).as_posix(),**identity,"service_artifact":packet["artifact"],"download_pages":packet["artifact_pages"]})
 assert len(manifest)==40,len(manifest)
 chain=json.loads((ROOT/"RETAINED_CHAIN.private.json").read_bytes())
 common=ROOT/"artifacts/common"
 native=pin((common/"native.so").read_bytes());obj=pin((common/"object.o").read_bytes());core=pin((common/"candidate.json").read_bytes())
 assert json.loads((common/"candidate.json").read_bytes())==json.loads((ROOT/"selector.core.json").read_bytes())
 assert native=={"bytes":13728,"sha256":"a521885ceac64d01315e873cfc9fce2b9a32060c1494a54b0dac1ebbac54eedb"}
 assert core["sha256"]=="8dbb01279e18fea3ad24c518783967da45f092fb129265286297f4941cf13fec"
 assert obj["sha256"]=="51e23d69a52b610b762add0b8393a0e56fc37d4b3fad2dd40a41a13569888cdc"
 summary={"schema":"hepta.wsp.hia-terminal-risk-selector.qualification.v1","kind":"functional_and_scoped_formal_qualification","cases":1258,"native_calls":0,"reference_VM_calls":0,"mismatches":0,"model_forward_calls":0,"gradient_steps":0,"production_adoptions":0,"native":native,"object":obj,"canonical_core":core,"parts":{},"whole_model_quality_improvement_proved":False,"net_optimization_benefit_proved":False,"new_analytic_control_capacity":True}
 allcases=[]
 for i,count in enumerate((400,400,400,58)):
  part="part"+str(i);directory=ROOT/"artifacts"/part
  measurements=json.loads((directory/"measurements.json").read_bytes())
  cost=json.loads((directory/"cost_ledger.json").read_bytes())
  proof=json.loads((directory/"independent_validation_report.json").read_bytes())
  workload=json.loads((ROOT/("selector.workload.chunk"+str(i)+".json")).read_bytes())
  cases=workload["cases"];assert len(cases)==count;allcases+=cases
  jobs={}
  for operation,event in chain["parts"][part].items():
   completed=event["completed"];assert completed["complete"] and completed["response"]["status"]=="completed"
   assert completed["catalog_sha256"]==chain["manifest"]["catalog_sha256"]
   initial=unwrap(event["initial"]);assert initial["status"]=="accepted"
   original_job=initial["operation"]["job_id"]
   terminal=[unwrap(x) for x in event["waits"] if not x.get("isError",False)][-1]
   assert terminal["job_id"]==original_job and terminal["state"]=="succeeded" and terminal["exit_code"]==0
   assert terminal["output_durable"] and terminal["output_complete"] and terminal["terminal_publication_confirmed"]
   jobs[operation]=original_job
  evaluation=chain["parts"][part]["evaluate"]["completed"]["response"]["result"]
  assert not evaluation["adopted"] and evaluation["planned_workload_complete"] and evaluation["report_complete"] and evaluation["termination_confirmed"]
  assert measurements["outcome"]=="unchanged" and measurements["planned_workload_complete"]
  assert measurements["planned_cases"]==len(measurements["observations"])==count
  assert measurements["baseline_artifact"]["sha256"]==measurements["candidate_artifact"]["sha256"]==native["sha256"]
  runs={}
  for role in ("baseline","candidate"):
   nr=measurements["native_runs"][role]["normal"];vr=measurements["reference_runs"][role]
   for r in (nr,vr):
    assert r["termination_confirmed"] and r["returncode"]==0 and r["report"]["complete"]
    assert r["report"]["completed_cases"]==r["report"]["planned_cases"]==len(r["report"]["observations"])==count
   assert nr["report"]["measured_calls"]==count and nr["report"]["warmup"]==0 and not measurements["native_runs"][role]["traps"]
   assert all(o["status"]=="returned" and o["mismatch"] is False for o in nr["report"]["observations"])
   assert all(o["status"]=="returned" for o in vr["report"]["observations"])
   runs[role]={"native_calls":count,"VM_calls":count,"native_elapsed_ns_including_FFI":nr["report"]["total_native_ns"],"native_child_wall_ns":nr["wall_ns"],"VM_child_wall_ns":vr["wall_ns"]}
   summary["native_calls"]+=count;summary["reference_VM_calls"]+=count
  for index,o in enumerate(measurements["observations"]):
   assert o["index"]==index and o["arguments"]==cases[index]["arguments"]
   for role in ("baseline_native","baseline_vm","candidate_native","candidate_vm"):
    assert o[role]["status"]=="returned" and o[role]["values"]==cases[index]["expected"]["values"]
  assert proof["outcome"]=="proved" and proof["deadline_met"]
  v=proof["validation"];assert v["complete"] and v["ok"] and not v["checker"]["producer_reemission_used"]
  assert v["core_sha256"]==core["sha256"] and v["image_binding"]["final_image_sha256"]==native["sha256"] and v["image_binding"]["object_sha256"]==obj["sha256"]
  assert len(proof["queries"])==len(v["obligations"])==5
  for q,o in zip(proof["queries"],v["obligations"]):
   assert q["name"]==o["query_file"]
   digest=pin((common/q["name"]).read_bytes())["sha256"]
   assert digest==q["sha256"]==q["artifact"]["sha256"]==o["query_sha256"]
   assert o["result"]==o["expected"]==("sat" if o["name"]=="caller_contract_nonvacuous" else "unsat")
  context_id=cost["context"]["id"]
  assert measurements["context"]==cost["context"]==proof["proof_binding"]["subject"]["context"]
  own=[e for e in cost["entries"] if e["context_id"]==context_id]
  scoped={k:x for k,x in cost.items() if k not in ("entries","unattributed_discovery_artifact_read_wall_ns")}
  scoped.update(entries=own,excluded_other_or_unscoped_entries=len(cost["entries"])-len(own),scope_note="Only exact context-bound records. Full historical ledger remains private. External discovery/model costs are unknown; later artifact recovery is outside the evaluation prefix.")
  document(directory/"context_cost_summary.json",scoped)
  summary["parts"][part]={"cases":count,"jobs":jobs,"runs":runs,"context":cost["context"],"independent_validation_seconds":v["elapsed_seconds"],"model_counts":v["model_counts"],"scoped_claims":v["claims"],"context_tool_wall_ns_before_evaluation":cost["context_tool_wall_ns_before_evaluation"],"evaluation_wall_ns_through_report":cost["evaluation_wall_ns_through_report"],"native_child_wall_ns":cost["native_child_wall_ns"],"external_costs_complete":cost["external_costs_complete"],"full_search_cost_complete":cost["full_search_cost_complete"],"future_execution_count":cost["future_execution_count"],"metric":measurements["metric"],"improvement_ratio":measurements["improvement_ratio"]}
 assert allcases==json.loads((ROOT/"selector.workload.json").read_bytes())["cases"]
 assert summary["native_calls"]==summary["reference_VM_calls"]==2516
 summary["postprocessing_CPU_seconds_before_summary"]=time.process_time()-started
 summary["postprocessing_scope"]="hash, bytes, parsed observations and retained receipt checks only; no model, VM, native or proof rerun"
 document(ROOT/"ARTIFACT_MANIFEST.json",manifest)
 existing=ROOT/"QUALIFICATION_SUMMARY.json"
 if existing.exists():
  previous=json.loads(existing.read_bytes());current_cpu=summary["postprocessing_CPU_seconds_before_summary"]
  summary["postprocessing_CPU_seconds_before_summary"]=previous["postprocessing_CPU_seconds_before_summary"]
  assert summary==previous,"immutable conclusions changed"
  print(json.dumps({"retained_data_recheck_passed":True,"immutable_first_summary_preserved":True,"this_recheck_CPU_seconds_before_print":current_cpu}))
 else:
  document(existing,summary);print(json.dumps(summary,indent=2,ensure_ascii=False))
if __name__=="__main__":main()
