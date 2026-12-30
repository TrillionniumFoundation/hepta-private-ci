import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]); r=root/"public_review"; qpath=r/"results/QUALIFICATION.json";raw=qpath.read_bytes();q=json.loads(raw);run=json.loads((r/"RUN_RECEIPT.json").read_text())
small={k:v for k,v in q.items() if k not in ("normal","crash","resumed","planned_path","objective","fresh_weight_files","child_runs","decoder_mutants","failed_setup","comparison")}
small["planned_path"]=q["planned_path"]
for name in ("normal","crash","resumed"):
 v=q[name];o=v.get("owner",{}); c=v.get("controller",v.get("committed_controller",{}))
 small[name]=dict(keys=list(v),controller_keys=list(c),controller={k:c.get(k) for k in ("phase","slot","progress","tail_mode","closed","setup_paid_ticks","cleanup_paid_ticks","plan_digest","input_digest","native_work")},
   owner_keys=list(o),run=o.get("run"),processes=o.get("processes"),
   operation_count=len(o.get("operations",[])),first_operation=(o.get("operations") or [None])[0],
   meter_count=len(v.get("meter",[])),meter_first=(dict(list(v["meter"].items())[:2]) if isinstance(v.get("meter"),dict) else v.get("meter",[])[:2]),meter_shape=type(v.get("meter")).__name__,
   physical_work=v.get("physical_work"),observed_segment_work=v.get("observed_segment_work"),
   logical_output_bytes=v.get("logical_output_bytes"),selected_modalities=v.get("selected_modalities"),
   completed_modalities=v.get("completed_modalities"),raw_attempts=v.get("raw_attempts"),
   raw_returns=v.get("raw_returns"),raw_files_absent=v.get("raw_files_absent"),native_launches=v.get("native_launches"),
   restore_observation=v.get("restore_observation"),pid=v.get("pid"),local_controller_slot=v.get("local_controller_slot"),
   bridge_returned=v.get("bridge_returned"),tensor_snapshot_written=v.get("tensor_snapshot_written"))
small["failed_setup"]={k:v for k,v in q["failed_setup"].items() if k!="owner"}
small["failed_owner"]=q["failed_setup"]["owner"]["run"]
small["comparison"]=q["comparison"]
small["decoder_mutants"]={k:v for k,v in q["decoder_mutants"].items() if k!="records"}
small["decoder_mutant_records"]=q["decoder_mutants"]["records"][:1]
small["child_runs"]=q["child_runs"]
small["run"]={k:v for k,v in run.items() if k not in ("source_before","input_before","prerequisite_before")}
small["source_count"]=len(run["source_before"]);small["model_input_count"]=len(run["input_before"]);small["prerequisite_count"]=len(run["prerequisite_before"])
out=dict(qualification=dict(path=str(qpath),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),data=small)
s=json.dumps(out,ensure_ascii=False,sort_keys=True)
print(s)
