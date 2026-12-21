"""One full Actor/value run of three already-generated endpoints."""
import math, struct, time, traceback, types
from pathlib import Path
from value_io import need, checked_file
from durability import DurableEvidence
from actual_actor import load_actor, bind_actor_arrays
from contract import KEY, ARMS, LAWS, PAIRS, NON_B_COLUMNS, ROW_FIELDS, EXPECTED, WATCH_EXPECTED, load_models, load_inputs
from capture_observer import ObservingNumpy
from forward_storage import ForwardWriter
from numeric_environment import bind_profile, rounding_check
from summary_stats import difference_summary, action_matrix, pair_name, aggregate
ROW=struct.Struct("<50d")

def run(np,p,protocol_pin,guard,denied):
 wall0=time.monotonic();cpu0=time.process_time()
 out=DurableEvidence(p["scientific_output_root"],p["limits"]["child_output_bytes"],p["limits"]["file_bytes"])
 counts={k:0 for k in EXPECTED};reports=[];errors=[];stages=[];inp=None;writer=None
 active=None;complete=False;partial={};before=None;summary=None;hwriter=None
 watch={k:0 for k in WATCH_EXPECTED}
 def budget():
  need(time.process_time()<p["limits"]["worker_process_cpu_stop_seconds"],"whole worker CPU bound")
  need(time.monotonic()-wall0<p["limits"]["worker_wall_stop_seconds"],"whole worker wall bound")
 def stage(name,c,w,ok):
  stages.append({"name":name,"CPU_seconds":time.process_time()-c,"wall_seconds":time.monotonic()-w,
                 "completed":ok,"failure_prefix_in_total_cost":True})
 try:
  out.json("INTENT.json",{"scientific_key":KEY,"protocol":protocol_pin,"scientific_calls_before_intent":0,
    "existing_endpoints_only":True,"original_B49_rejections_retained":True,"new_deployment_admission":False})
  before=bind_profile(np,p);out.json("NUMERIC_PROFILE_BEFORE.json",before)
  inp,binding,cases=load_inputs(p);models=load_models(p,counts)
  raw_sources={name:inp.raw(binding["original_sources"][name]["name"])
               for name in ("legacy_task.py","joint_task.py","joint_deploy.py")}
  observer=ObservingNumpy(np,watch)
  BaselineActor=load_actor(observer,raw_sources,counts)
  Actor=load_actor(np,raw_sources,counts);actors={}
  for arm in ARMS:
   klass=BaselineActor if arm=="baseline" else Actor
   actors[arm]=klass(models[arm]);counts["actual_Actor_instances"]+=1
   bind_actor_arrays(np,actors[arm],models[arm],counts)
  core=types.ModuleType("fixed_original_value_core")
  exec(compile(inp.raw(binding["original_sources"]["frozen_value_core.py"]["name"]),
               "frozen_value_core.py","exec"),core.__dict__)
  counts["original_exact_value_core_loads"]=1
  out.json("INPUT_QUALIFICATION.json",{"guard":guard,"identity":p["identity_result"],
   "archive_members_byte_verified":len(inp.pins),"original_bundle_path":p["original_binding_bundle_path"],
   "transported_bundle_path":p["input_bundle"]["path"],"transport_changes_archive_bytes":False,
   "original_Actor_definitions_unchanged":True,"saved_historical_forward_or_values_semantically_decoded":False,
   "all_nonB49_model_fields_fixed":True,"same_profile_three_arms":True,
   "baseline_H48_from_original_tanh_return":True,"extra_Actor_or_head_calls_for_H48":0,
   "baseline_transient_Z48_snapshots_saved":False})
  for ordinal,rec in enumerate(cases):
   budget();rounding_check();n=rec["states"]
   active={"ordinal":ordinal,"case_id":rec["case_id"],"phase":"world_load","completed_rows":0}
   raw=inp.obj(rec["world"]["name"])
   need(set(raw)=={"masks","public","raw_laws","root","states"} and len(raw["states"])==n
        and len(raw["masks"])==n and raw["root"]==rec["root"]
        and set(raw["raw_laws"])==set(LAWS),"complete original world axes")
   masks=np.asarray(raw["masks"],dtype=bool);need(masks.shape==(n,6),"six legal-action columns")
   prefix="cases/%03d_%s"%(ordinal,rec["case_id"])
   out.event({"kind":"CASE_BEGIN","ordinal":ordinal,"case_id":rec["case_id"],"states":n,"world":rec["world"]})
   arrays={};actions={};forward_pins={};action_pins={};hpin=None
   for arm in ARMS:
    c=time.process_time();w=time.monotonic();ok=False
    active.update(phase="full_Actor",arm=arm,completed_rows=0)
    writer=ForwardWriter(out,prefix+"/"+arm+"_FORWARD.f64le.gz");buffer=bytearray()
    if arm=="baseline":hwriter=ForwardWriter(out,prefix+"/baseline_H48.f64le.gz",384)
    try:
     for j,state in enumerate(raw["states"]):
      if j%64==0:
       budget();out.event({"kind":"ACTOR_BLOCK_BEGIN","ordinal":ordinal,"arm":arm,
        "first_state":j,"maximum_rows":min(64,n-j),"Actor_completed_before":counts["Actor_completed"]})
      need(counts["Actor_started"]<230952,"no excess Actor call")
      if arm=="baseline":observer.begin_row({"ordinal":ordinal,"state_index":j})
      counts["Actor_started"]+=1;pred=actors[arm].predict(raw["public"],state);counts["Actor_returned"]+=1
      need(set(pred)=={"q","belief","logit","mass","bank"} and len(pred["q"])==6
           and len(pred["mass"])==33 and len(pred["bank"])==9,"complete original prediction")
      words=list(pred["q"])+[pred["belief"],pred["logit"]]+list(pred["mass"])+list(pred["bank"])
      need(len(words)==50 and all(type(x) in (int,float) and math.isfinite(x) for x in words)
           and words[0]==0 and 0<=words[6]<=1,"fifty finite original words")
      row=ROW.pack(*words);writer.append(row);buffer.extend(row)
      if arm=="baseline":
       hidden,(transient_z,hbytes)=observer.finish_row()
       need(len(transient_z)==len(hbytes)==384,"complete same-call hidden observation")
       hwriter.append(hbytes);counts["baseline_observed_H48_rows"]+=1;counts["baseline_observed_H48_bytes"]+=384
      counts["Actor_completed"]+=1;active["completed_rows"]=j+1
      if (j+1)%64==0 or j+1==n:
       writer.checkpoint()
       if hwriter is not None:hwriter.checkpoint()
       out.event({"kind":"ACTOR_PREFIX_DURABLE","ordinal":ordinal,"arm":arm,
        "completed_rows":j+1,"Actor_started":counts["Actor_started"],"Actor_completed":counts["Actor_completed"],
        "uncompressed_bytes":len(buffer),"compressed_bytes":out.streams[writer.name]["bytes"],
        "baseline_H48_rows":counts["baseline_observed_H48_rows"],"baseline_H48_bytes":counts["baseline_observed_H48_bytes"]})
     forward_pins[arm]=writer.finish();writer=None
     if hwriter is not None:hpin=hwriter.finish();hwriter=None
     need(len(buffer)==400*n,"complete full prediction extent")
     arr=np.frombuffer(bytes(buffer),dtype="<f8").reshape(n,50);arrays[arm]=arr
     if arm!="baseline":
      different=arr.view("<u8")[:,NON_B_COLUMNS]!=arrays["baseline"].view("<u8")[:,NON_B_COLUMNS]
      bad=int(np.count_nonzero(different));counts["fixed_nonB_output_word_comparisons"]+=46*n
      counts["fixed_nonB_output_word_mismatches"]+=bad
      out.json(prefix+"/"+arm+"_NONB_WORD_CHECK.json",{"words":46*n,"different_words":bad,
        "columns":list(NON_B_COLUMNS),"reference":"same-run baseline"})
      need(bad==0,"all non-B49 outputs unchanged at bit level")
     active["phase"]="masked_first_argmax"
     out.event({"kind":"ARGMAX_BEGIN","ordinal":ordinal,"arm":arm,"rows":n})
     aa=np.where(masks,arr[:,:6],-np.inf).argmax(axis=1)
     counts["actual_argmax_calls"]+=1;counts["actual_argmax_rows"]+=n
     actions[arm]=[int(a) for a in aa]
     need(all(raw["masks"][i][a] for i,a in enumerate(actions[arm])),"all selected actions legal")
     action_pins[arm]=out.save(prefix+"/"+arm+"_ACTIONS.u8",bytes(actions[arm]));ok=True
    finally:stage("case_%03d_%s_Actor_storage_argmax"%(ordinal,arm),c,w,ok)
   action_changes={pair_name(a,b):action_matrix(actions[a],actions[b]) for a,b in PAIRS}
   active["phase"]="prepare_original_fixed_laws";laws={}
   for law in LAWS:
    budget();laws[law]=core.prepare_law(raw["raw_laws"][law],raw["states"],raw["masks"],counts)
   values_report={};value_pins={}
   for law in LAWS:
    vals={};value_pins[law]={}
    for arm in ARMS:
     budget();rounding_check();c=time.process_time();w=time.monotonic();ok=False
     active.update(phase="exact_DP",arm=arm,law=law)
     out.event({"kind":"DP_BEGIN","ordinal":ordinal,"law":law,"arm":arm,"states":n,
                "DP_completed_before":counts["DP_completed"]})
     try:
      counts["DP_started"]+=1
      vals[arm]=core.evaluate(laws[law],actions[arm],counts,1062,461904)
      counts["DP_completed"]+=1
      value_pins[law][arm]=out.json(prefix+"/"+arm+"_"+law+"_VALUES.json.gz",
        {"case_id":rec["case_id"],"arm":arm,"law":law,"root":rec["root"],
         "values_exact":[str(v) for v in vals[arm]]},True)
      out.event({"kind":"DP_COMPLETE","ordinal":ordinal,"law":law,"arm":arm,
                 "value_pin":value_pins[law][arm],"DP_completed":counts["DP_completed"]});ok=True
     finally:stage("case_%03d_%s_%s_DP_storage"%(ordinal,law,arm),c,w,ok)
    values_report[law]={"roots_exact":{a:str(vals[a][rec["root"]]) for a in ARMS},
       "pairs":{pair_name(a,b):difference_summary(vals[a],vals[b],rec["root"],counts) for a,b in PAIRS}}
   report={"ordinal":ordinal,"case_id":rec["case_id"],"states":n,"root":rec["root"],
    "source_group_key":"/".join(rec[k] for k in ("cohort","source_group","stratum")),
    "world_input":rec["world"],"forward":forward_pins,"actions":action_pins,"baseline_H48":hpin,
    "value_artifacts":value_pins,"values":values_report,"action_changes":action_changes}
   out.json(prefix+"/CASE_SUMMARY.json",report);reports.append(report)
   out.event({"kind":"CASE_COMPLETE","ordinal":ordinal,"completed_worlds":len(reports),"counts":counts})
   budget();rounding_check()
   del raw,masks,arrays,actions,buffer,arr,different,aa,laws,vals
  for key,value in EXPECTED.items():need(counts[key]==value,"full frozen work count: "+key)
  need(len(reports)==177,"all worlds complete")
  need(watch==WATCH_EXPECTED,"baseline-only original observed operation counts")
  out.json("BASELINE_OBSERVED_OPERATIONS.json",watch)
  summary=aggregate(reports);out.json("ALL_CASE_COMPARISONS.json",reports)
  out.json("STRATIFIED_VALUE_SUMMARY.json",summary)
  after=bind_profile(np,p);need(after==before,"unchanged numerical environment")
  out.json("NUMERIC_PROFILE_AFTER.json",after);rounding_check()
  checked_file(protocol_pin)
  for pin in p["source_pins"].values():checked_file(pin)
  for pin in p["all_input_pins"]:checked_file(pin)
  complete=True
 except BaseException as e:
  errors.append({"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
 finally:
  if writer is not None and not writer.closed:
   try:
    pin=writer.finish();partial["partial_Actor_forward"]={"pin":pin,"active":active,"scientific_block_complete":False}
   except BaseException as e:errors.append({"phase":"partial_forward_retention","error":repr(e)})
  if hwriter is not None and not hwriter.closed:
   try:
    pin=hwriter.finish();partial["partial_baseline_H48"]={"pin":pin,"active":active,"scientific_block_complete":False}
   except BaseException as e:errors.append({"phase":"partial_H48_retention","error":repr(e)})
  if inp is not None:inp.close()
  try:
   out.event({"kind":"TERMINAL","completed":complete,"counts":counts,"completed_worlds":len(reports),
    "errors":errors,"denied_events":list(denied)});out.finish("EVENTS.jsonl")
  except BaseException as e:errors.append({"phase":"terminal_event","error":repr(e)})
  partial.update(out.close_open())
 ok=complete and not errors and not denied and not partial
 result={"schema":"wsp.existing-b49-three-arm.fixed177.actual-value.v1","scientific_key":KEY,"protocol":protocol_pin,
  "status":"COMPLETE_EXISTING_THREE_ARM_FIXED177_COMPARISON" if ok else "FAILED_OR_INCOMPLETE_COMPARISON",
  "scientific_completed":ok,"counts":counts,"completed_worlds":len(reports),"active":active,"errors":errors,
  "partial_streams":partial,"denied_events":list(denied),"stage_costs":stages,
  "worker_cpu_increment_seconds":time.process_time()-cpu0,"worker_process_cpu_total_seconds":time.process_time(),
  "worker_wall_seconds":time.monotonic()-wall0,"parent_wait4_cost_required":True,
  "all_worlds_already_exposed":True,"Fresh6_read":False,"historical_B49_rejections_retained":True,
  "new_deployment_admission":False,"evaluation_law_claimed_candidate_own":False,
  "raw_forward_record_bytes":400,"raw_forward_fields":ROW_FIELDS,"automatic_retry":False,
  "baseline_observer_counts":watch,"baseline_H48_record_bytes":384,"extra_Actor_or_head_calls_for_H48":0}
 if summary is not None:result["stratified_summary"]=summary
 out.json("RESULT.json",result)
 out.json("OUTPUT_MANIFEST.json",{"files":list(out.records.values()),"manifest_excludes_itself":True,
  "total_recorded_bytes":out.total,"partial_streams":partial})
 return result
