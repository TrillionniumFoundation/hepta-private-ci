"""One fixed current-source Dec9 run. Root admission required; no retry."""
from __future__ import annotations
import argparse,collections,hashlib,io,json,os,resource,signal,sys,time
from pathlib import Path
START=time.monotonic()
def timeout_signal(signum,frame):raise TimeoutError("worker deadline or CPU")
signal.signal(signal.SIGALRM,timeout_signal);signal.signal(signal.SIGXCPU,timeout_signal)
signal.setitimer(signal.ITIMER_REAL,480)
resource.setrlimit(resource.RLIMIT_CPU,(960,961))
resource.setrlimit(resource.RLIMIT_AS,(8589934592,8589934592))
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
TASK=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TASK/"source"))
from once_common import (need,sha,wire,descriptor,read_exact,write_new,write_json,
 load_contract,verify_descriptors,RESOURCE,EXECUTION_ID,cgroup_identity)
COUNTS=collections.Counter()
JOURNAL=None

def canonical_state(state):
 h=hashlib.sha256()
 for k in sorted(state):
  a=state[k].detach().cpu().contiguous().numpy()
  h.update(k.encode()+b"\0"+a.dtype.str.encode()+b"\0")
  h.update(",".join(str(x) for x in a.shape).encode()+b"\0"+a.tobytes())
 return h.hexdigest()

def no_external_work(event,args):
 if event in ("subprocess.Popen","os.system","os.fork","os.posix_spawn","socket.connect"):
  raise PermissionError("numerical worker cannot spawn or connect")

def run(args):
 global JOURNAL
 deadline=args.absolute_deadline_ns/1e9
 need(0<deadline-time.monotonic()<=480,"absolute inherited deadline")
 signal.setitimer(signal.ITIMER_REAL,max(0.001,deadline-time.monotonic()))
 c,a,sf,inf,inputs,precheck=load_contract(args.config,args.config_sha,args.admission,args.admission_sha,deadline)
 out=TASK/"execution_once";need(out.is_dir() and not (out/"outputs").exists(),"fresh worker output")
 (out/"outputs").mkdir(mode=0o700)
 write_json(out/"WORKER_START.json",{"execution_id":EXECUTION_ID,"pid":os.getpid(),
  "ppid":os.getppid(),"pgid":os.getpgrp(),"absolute_deadline_ns":args.absolute_deadline_ns})
 journal=(out/"EVENTS.jsonl").open("xb");JOURNAL=journal;os.fchmod(journal.fileno(),0o600)
 def event(value,sync=False):
  value=dict(value);value["elapsed_worker_prefix_s"]=time.monotonic()-START
  journal.write((json.dumps(value,sort_keys=True,allow_nan=False)+"\n").encode());journal.flush()
  if sync:os.fsync(journal.fileno())
 sys.addaudithook(no_external_work)
 need(sys.flags.isolated==1,"scientific child isolated")
 need("torch" not in sys.modules and "numpy" not in sys.modules,"fresh numerical imports")
 import numpy as np
 import torch
 need(torch.__version__=="2.14.1+cpu" and np.__version__=="2.4.6","bound numerical versions")
 torch.set_num_threads(4);torch.set_num_interop_threads(1)
 from original_nodes import assemble
 from idx_adapter import FixedIDX,original_metric_call
 from panel_core import build_case,select_from_saved_validation,state_with_head,validate_source
 nodes=assemble(inf["official_source_root"],torch)
 assembly=write_json(out/"outputs/NODE_ASSEMBLY.json",{"schema":"hepta.diagnosis-repair.node-assembly.v1",
  "original_computation_nodes_unchanged":True,"report":nodes.assembly_report,
  "full_original_modules_imported":0,"new_adapter":True})
 data=FixedIDX(inf["raw_root"],inf["split_manifest"]["path"],torch,np,nodes.original_data_for,COUNTS)
 splits=data.load_train_splits_once()
 cases=[];head_descriptors=[]
 for case in inf["cases"]:
  need(time.monotonic()<deadline,"case deadline")
  cid=str(case["seed"])+"_"+case["variant"]
  COUNTS["checkpoint_decode_attempts"]+=1
  state=torch.load(io.BytesIO(read_exact(case["checkpoint"])),map_location="cpu",weights_only=True)
  COUNTS["checkpoint_decode_returns"]+=1
  validate_source(torch,state);before=canonical_state(state)
  event({"event":"case_intent","case":cid,"source_checkpoint":case["checkpoint"],
         "source_typed_canonical_sha256":before},sync=True)
  def writer(tag,weight,bias,meta):
   need(all(x and x not in (".","..") for x in tag.split("/")) and not tag.startswith("/"),"fixed tag")
   buf=io.BytesIO();np.savez(buf,weight=weight.numpy(),bias=bias.numpy())
   d=write_new(out/"outputs"/"heads"/cid/(tag+".npz"),buf.getvalue())
   md=write_json(out/"outputs"/"heads"/cid/(tag+".json"),{
    "schema":"hepta.diagnosis-repair.persisted-head.v1","case":cid,
    "source_checkpoint":case["checkpoint"],"source_typed_canonical_sha256":before,
    "head":d,"metadata":meta,"hidden_tensor_source":"unchanged fixed original checkpoint"})
   head_descriptors.append(d)
   return d
  built=build_case(torch,nodes,state,splits["repair"],writer,
                   lambda v,sync=False:event(dict(v,case=cid),sync=sync),COUNTS)
  for p in built["proposals"]:
   full=state_with_head(state,p)
   for split in ("repair","validation"):
    event({"event":"metric_intent","case":cid,"tag":p["tag"],"split":split})
    p["metrics"][split]=original_metric_call(torch,nodes.original_metrics,nodes.model_factory,
                                            full,split,splits[split],COUNTS,
                                            lambda raw:write_new(out/"outputs"/"predictions"/cid/(p["tag"]+"."+split+".u1"),raw))
    event({"event":"metric_return","case":cid,"tag":p["tag"],"split":split})
  choices=select_from_saved_validation(built["proposals"])
  need(canonical_state(state)==before,"source state changed during generation or validation")
  case_record={"schema":"hepta.diagnosis-repair.case-validation.v1","case":cid,
   "seed":case["seed"],"variant":case["variant"],"source_checkpoint":case["checkpoint"],
   "source_typed_canonical_sha256":before,"diagnosed_row":built["diagnosed_row"],
   "original_repair_diagnosis_metric":built["original_repair_diagnosis_metric"],
   "ridge_regularizer":built["ridge_regularizer"],"choices":choices,
   "proposals":[{"tag":p["tag"],"metadata":p["metadata"],"artifact":p["artifact"],
                  "metrics":p["metrics"]} for p in built["proposals"]],
   "test_metrics_read":False,"source_parameter_identity_preserved":True}
  vd=write_json(out/"outputs"/"cases"/cid/"VALIDATION.json",case_record)
  cases.append({"id":cid,"definition":case,"state":state,"before":before,
                "built":built,"choices":choices,"validation":vd})
  COUNTS["case_validation_returns"]+=1
  event({"event":"case_validation_sealed","case":cid,"validation":vd},sync=True)
 need(len(cases)==9 and len(head_descriptors)==324,"full fixed panel")
 need(COUNTS["metric_validation_returns"]==324 and COUNTS["metric_repair_returns"]==324,"fixed pretest metrics")
 need(COUNTS["adam_generator_returns"]==18 and COUNTS["adam_epoch_yields"]==18000
      and COUNTS["adam_snapshots_persisted"]==162,"full original Adam trajectories")
 seal=write_json(out/"outputs/GLOBAL_SELECTION_SEAL.json",{
  "schema":"hepta.diagnosis-repair.global-selection-seal.v1",
  "frozen_plan_sha256":inf["plan"]["sha256"],"case_count":9,"proposal_slots":324,
  "validation_metric_returns":324,"all_case_choices_finalized":True,
  "test_evaluation_started":False,"candidate_heads":head_descriptors,
  "case_validation_records":[x["validation"] for x in cases],
  "selection_uses_test":False})
 event({"event":"global_selection_sealed","seal":seal},sync=True)
 event({"event":"test_semantic_decode_intent","seal":seal},sync=True)
 test=data.load_test_once(out,seal,inf["plan"]["sha256"])
 event({"event":"test_semantic_decode_return","rows":10000},sync=True)
 final_cases=[]
 for item in cases:
  cid=item["id"];state=item["state"];built=item["built"]
  for p in built["proposals"]:
   event({"event":"metric_intent","case":cid,"tag":p["tag"],"split":"test"})
   p["metrics"]["test"]=original_metric_call(torch,nodes.original_metrics,nodes.model_factory,
                             state_with_head(state,p),"test",test,COUNTS,
                             lambda raw:write_new(out/"outputs"/"predictions"/cid/(p["tag"]+".test.u1"),raw))
   event({"event":"metric_return","case":cid,"tag":p["tag"],"split":"test"})
  need(canonical_state(state)==item["before"],"source state changed during test")
  record={"case":cid,"seed":item["definition"]["seed"],"variant":item["definition"]["variant"],
   "source_checkpoint":item["definition"]["checkpoint"],"diagnosed_row":built["diagnosed_row"],
   "choices_fixed_before_test":item["choices"],"validation_record":item["validation"],
   "proposals":[{"tag":p["tag"],"metadata":p["metadata"],"artifact":p["artifact"],
                 "metrics":p["metrics"]} for p in built["proposals"]],
   "test_selected_winner":None,"source_parameter_identity_preserved":True}
  d=write_json(out/"outputs"/"cases"/cid/"FINAL.json",record)
  final_cases.append({"case":cid,"result":d,"record":record})
  COUNTS["case_final_returns"]+=1
  event({"event":"case_final_return","case":cid,"result":d},sync=True)
 expected={"checkpoint_decode_returns":9,"activation_returns":9,"diagnose_returns":9,
  "directions_returns":9,"linear_solve_returns_source_inferred":18,"pinv_returns_source_inferred":18,
  "bias_outlier_returns":9,"analytical_grid_returns":18,"analytic_proposals":144,
  "candidate_persist_returns":324,"adam_generator_returns":18,"adam_epoch_yields":18000,
  "training_head_forwards_source_inferred_completed":72000,"backwards_source_inferred_completed":72000,
  "optimizer_steps_source_inferred_completed":72000,"randperm_calls_source_inferred_completed":18000,
  "adam_snapshots_persisted":162,"metric_repair_returns":324,"metric_validation_returns":324,
  "metric_test_returns":324,"metric_repair_qualified_returns":324,"metric_validation_qualified_returns":324,
  "metric_test_qualified_returns":324,"metric_model_factory_returns":972,
  "metric_capture_argmax_returns":5508,"prediction_vectors_persisted":972,
  "prediction_bytes_persisted":5241996,"case_validation_returns":9,"case_final_returns":9,
  "IDX_files_decoded":4,"IDX_payload_bytes_decoded":54950000,"original_data_for_returns":3,
  "selected_train_images":6179,"global_selection_seals_verified":1,"test_semantic_decode_returns":1}
 for k,v in expected.items():need(COUNTS[k]==v,"fixed final count "+k)
 for split,batches in (("repair",324),("validation",1944),("test",3240)):
  need(COUNTS["metric_"+split+"_batch_bodies_returned"]==batches,"metric completed batches")
 postcheck=verify_descriptors(inputs,deadline)
 need(postcheck==precheck,"input closure count drift")
 event({"event":"all_fixed_arms_completed","counts":dict(COUNTS)},sync=True)
 result={
  "schema":"hepta.diagnosis-repair.current-source-result.v1","status":"completed_current_source_adapter",
  "execution_id":EXECUTION_ID,"source_freeze":c["source_freeze"],"input_freeze":c["input_freeze"],
  "independent_review":c["final_review"],"global_selection_seal":seal,"node_assembly":assembly,
  "case_count":9,"fixed_state_slots":324,"counts":dict(COUNTS),"expected_completed_counts":expected,
  "cases":final_cases,"all_fixed_arms_completed":True,
  "source_training_repeated":False,"original_missing_panel_reconstructed":False,
  "current_runtime":{"python":sys.version,"executable":sys.executable,"torch":torch.__version__,
    "numpy":np.__version__,"threads":torch.get_num_threads(),"interop_threads":torch.get_num_interop_threads()},
  "actual_cgroup":cgroup_identity(),"input_precheck":precheck,"input_postcheck":postcheck,
  "complete_historical_panel_replication":False,"missing_historical_files":["panel.py","config.json","selfcheck.py"],
  "same_validation_previously_used_for_source_checkpoint_selection":True,
  "new_unseen_validation_claimed":False,"test_selected_winner":None,"test_used_for_training":False,
  "source_runtime_and_historical_runtime_identical":False,
  "gradient_work":{"present":True,"steps":72000,"accounting":"Source-inferred completed from 18000 original epoch yields; no per-step counter rewrite."},
  "model_constructor_accounting":{"metric_factories_measured":972,"generation_factories_source_inferred":27,
    "total_source_accounting":999,"initialization_rng_draws_unknown":True},
  "capture_accounting":{"additional_argmax_and_finite_check_batches":5508,"additional_forward_calls":0,
    "prediction_vectors":972,"prediction_bytes":5241996,
    "producer_integer_confusions_equal_original_metrics":True,"independent_audit_not_yet_performed":True},
  "environment_binding_scope":"New Colab interpreter and exact distribution metadata; RECORD-derived Torch/NumPy code and shared libraries plus observed loaded stdlib subset. No complete runtime image claim.",
  "statistics_scope":"Three paired source seeds; BASE/BIAS/US1 within each seed are not independent replications.",
  "Hepta_NDU_or_financial_improvement_claimed":False,"production_adoption_count":0,
  "timing":{"worker_elapsed_before_result_fsync_s":time.monotonic()-START,
    "worker_process_cpu_s":time.process_time(),"end_to_end_total_s":None,
    "overlapping_prefixes_not_summed":True,"prior_source_and_data_download_total_s":None}}
 rd=write_json(out/"outputs/RESULT.json",result)
 journal.flush();os.fsync(journal.fileno());journal.close()
 return rd

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--config",required=True);p.add_argument("--config-sha",required=True)
 p.add_argument("--admission",required=True);p.add_argument("--admission-sha",required=True)
 p.add_argument("--absolute-deadline-ns",required=True,type=int)
 args=p.parse_args();error=None;result=None;code=1
 try:
  result=run(args);code=0
 except BaseException as exc:
  error={"type":type(exc).__name__,"message":str(exc)[:4096]}
 finally:
  # A failed batch or epoch is not credited as completed. The counters and
  # original durable prefixes survive; no optimizer or input operation is retried.
  signal.setitimer(signal.ITIMER_REAL,0)
  hard_remaining=args.absolute_deadline_ns/1e9+2-time.monotonic()
  if hard_remaining>0:
   signal.setitimer(signal.ITIMER_REAL,min(2,hard_remaining))
   try:
    if JOURNAL is not None and not JOURNAL.closed:
     JOURNAL.flush();os.fsync(JOURNAL.fileno());JOURNAL.close()
    out=TASK/"execution_once"
    if out.is_dir():
     if error is not None:
      write_json(out/"FAILURE_PREFIX.json",{"schema":"hepta.diagnosis-repair.failure-prefix.v1",
       "execution_id":EXECUTION_ID,"error":error,"counts_completed_lower_bounds":dict(COUNTS),
       "partial_unreturned_batch_or_epoch_work":"UNKNOWN",
       "scientific_retry_allowed":False,"existing_artifacts_preserved":True})
     write_json(out/"WORKER_TERMINAL.json",{
      "schema":"hepta.diagnosis-repair.worker-terminal.v1","execution_id":EXECUTION_ID,
      "status":"completed" if code==0 else "failed","exit_code":code,"result":result,
      "error":error,"counts":dict(COUNTS),"elapsed_before_terminal_fsync_s":time.monotonic()-START,
      "process_cpu_s":time.process_time(),"elapsed_kind":"overlapping_prefix_before_final_fsync",
      "partial_unreturned_work_not_counted_as_zero":True,"production_adoption_count":0})
   except BaseException as final_error:
    code=1
    print(json.dumps({"terminal_write_failed":type(final_error).__name__,"message":str(final_error)[:2048]}),flush=True)
  else:code=1
  signal.setitimer(signal.ITIMER_REAL,0)
 return code
if __name__=="__main__":raise SystemExit(main())
