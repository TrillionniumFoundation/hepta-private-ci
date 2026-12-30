"""Read-only public numeric audit; no Torch, model, native or root execution."""
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback

BASE=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
ROOT=BASE/"execution/initial_state_gradient_actual_rog_v1/initial_gradient_work"
HERE=Path(__file__).resolve().parent
EXPECTED=dict(full_forward_entries=71,full_forward_completed=54,stem_entries=54,decoder_entries=54,
 input_projection_entries=106,head_entries=52,completed_block_events=20160,
 completed_dense_macs=192657408,completed_output_tensor_bytes=4322304)
GROUPS=dict(initial_matrix=1,initial_bias=1,input_encoder=2,hcsn_body=12,output_decoder=4)
checks=[];fd_checks=[];mode_summaries=[];identities={}
started=time.monotonic()

def check(label,value,detail=None):
 row=dict(label=label,passed=bool(value))
 if detail is not None:row["detail"]=detail
 checks.append(row)
 return bool(value)

def read_json(path):return json.loads(path.read_text(encoding="utf-8"))

def identity(path):
 b=path.read_bytes()
 return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())

def close(a,b):return math.isfinite(a) and math.isfinite(b) and math.isclose(a,b,rel_tol=5e-14,abs_tol=5e-30)

def group(name):
 if name=="head.weight":return "initial_matrix"
 if name=="head.bias":return "initial_bias"
 if ".input_projection." in name:return "input_encoder"
 if ".decoder." in name:return "output_decoder"
 return "hcsn_body"

def stats(label,item):
 check(label+".present_finite",item["present"] and item["finite"] and item["dtype"]=="torch.float64")
 lo,hi,n=item["max_abs"],item["l2"],math.prod(item["shape"])
 check(label+".norm_order",n>0 and math.isfinite(lo) and math.isfinite(hi) and
       0<=lo<=hi*(1+5e-14) and hi<=math.sqrt(n)*lo*(1+5e-14))
 check(label+".nonzero",item["nonzero"]==(lo>0 and hi>0))

def verify_fd(kind,mode,parameter,row,terminal):
 ad,plus,minus,step=(row[k] for k in ("autodiff","plus","minus","step"))
 label=".".join((kind,mode,parameter,"terminal" if terminal else "local",step.hex()))
 check(label+".finite_step",all(math.isfinite(x) for x in (ad,plus,minus)) and step in (2**-10,2**-12))
 fd=(plus-minus)/(2*step);error=abs(fd-ad);scale=max(abs(fd),abs(ad))
 resolution=64*2**-52*max(1,abs(plus),abs(minus))
 if terminal:resolution=max(resolution,8e-12)
 resolved=abs(plus-minus)>resolution and scale>0
 relative=error/scale if scale else None;tolerance=2e-8+2e-4*scale
 agreement=error<=tolerance and relative is not None and relative<=.002
 status="WEAK_SIGNAL_UNRESOLVED" if not resolved else "RESOLVED_AND_AGREED" if agreement else "DIRECTIONAL_MISMATCH"
 expected=dict(finite_difference=fd,absolute_error=error,absolute_tolerance=tolerance,
  actual_pair_difference=abs(plus-minus),pair_resolution_floor=resolution,relative_error=relative,
  relative_limit=.002,resolved_signal=resolved,numerical_agreement=agreement,
  passed=resolved and agreement,status=status,step_hex=step.hex())
 for key,value in expected.items():check(label+"."+key,row[key]==value)
 check(label+".scope",row["resolution_is_declared_diagnostic_not_rigorous_forward_error_bound"] is True)
 fd_checks.append(dict(kind=kind,mode=mode,parameter=parameter,target="terminal" if terminal else "local",
  source_row=row,recomputed=expected,derivative_equivalent_floor=resolution/(2*step)))
 return resolved and agreement

def verify_mode(kind,mode,r,aggregate):
 label=kind+"."+mode
 check(label+".aggregate_link",r==aggregate)
 check(label+".identity",r["kind"]==kind and r["mode"]==mode and r["status"]=="COMPLETED")
 check(label+".directions",len(r["directions"])==2)
 local=[];terminal=[]
 for index,item in enumerate(r["directions"]):
  name=("head.weight","head.bias")[index]
  check(label+"."+name+".identity",item["parameter"]==name and len(item["steps"])==2)
  check(label+"."+name+".unit",math.isfinite(item["direction_norm"]) and abs(item["direction_norm"]-1)<=1e-12)
  check(label+"."+name+".seed",item["seed"]==({"image":3211,"speech":3221}[kind] if index==0 else None))
  check(label+"."+name+".bias_choice",item["deterministic_bias_direction"]==(None if index==0 else "ones/sqrt128"))
  for k,pair in enumerate(item["steps"]):
   check(label+"."+name+".step"+str(k),pair["step"]==(2**-10,2**-12)[k])
   for target,key,is_terminal,results in (("local","initial",False,local),("terminal","terminal",True,terminal)):
    row=pair[key]
    check(label+"."+name+"."+target+".link"+str(k),row["autodiff"]==item["autodiff_"+target] and row["step"]==pair["step"])
    results.append(verify_fd(kind,mode,name,row,is_terminal))
   for key,summary in pair["actual_tensor_perturbations"].items():stats(label+"."+name+"."+str(k)+"."+key,summary)
 check(label+".flat_fd_links",r["local_direction_checks"]==[p["initial"] for d in r["directions"] for p in d["steps"]]
       and r["terminal_direction_checks"]==[p["terminal"] for d in r["directions"] for p in d["steps"]])
 check(label+".local_gate",r["local_initializer_passed"]==all(local))
 check(label+".terminal_gate",r["terminal_resolution_passed"]==all(terminal))
 check(label+".weak_scope",r["weak_terminal_directions_are_not_promoted_to_pass"] is True)
 chain=r["chain"];names=[t["name"] for t in chain["tensors"]]
 check(label+".chain_thresholds",chain["atol"]==2e-12 and chain["rtol"]==2e-10)
 check(label+".active_names",len(names)==len(set(names))==20)
 check(label+".group_counts",dict(collections.Counter(group(n) for n in names))==GROUPS)
 for item in chain["tensors"]:
  stats(label+".chain."+item["name"],item["difference"])
  check(label+".zero_chain."+item["name"],item["difference"]["l2"]==item["difference"]["max_abs"]==0 and item["passed"])
 for name,count in GROUPS.items():
  check(label+".chain_group."+name,chain["groups"][name]==dict(finite=True,l2_diff=0.,max_abs_diff=0.,tensor_count=count))
 check(label+".chain_gate",chain["passed"] is True and r["chain_passed"] is True)
 params=r["terminal_parameter_gradients"]
 check(label+".parameter_names",set(params["tensors"])==set(names) and params["all_present_finite"])
 for name,item in params["tensors"].items():stats(label+".parameter."+name,item)
 for name,count in GROUPS.items():
  items=[v for k,v in params["tensors"].items() if group(k)==name];g=params["groups"][name]
  check(label+".parameter_group."+name,g["tensor_count"]==count and g["present_finite"] and
        close(g["l2"],math.hypot(*(v["l2"] for v in items))) and g["max_abs"]==max(v["max_abs"] for v in items))
 check(label+".path_count",len(r["terminal_path_gradients"])==17 and len(r["local_gradients"])==7)
 for name,item in r["terminal_path_gradients"].items():stats(label+".path."+name,item)
 for name,item in r["local_gradients"].items():stats(label+".local_path."+name,item)
 flat=r["local_gradients"]["flat_state"]
 check(label+".local_mean_derivative",flat["shape"]==[4,128] and flat["max_abs"]==1/512 and close(flat["l2"],1/math.sqrt(512)))
 y=r["base"]["continuation"];u=r["base"]["utility"]
 check(label+".base_domain",len(y)==4 and all(-4<=v<=0 for v in y) and -4<=u<=0)
 mean=math.fsum(y)/4;variance=math.fsum((v-mean)**2 for v in y)/4
 denominator=1.02+.005*math.tanh(u);s=math.sqrt(1+variance)
 alpha=[.25*(1-.1*(v-mean)/s)/denominator for v in y];formula=r["continuation_formula"]
 check(label+".alpha_count",len(formula["actual"])==len(formula["expected"])==4)
 alpha_error=max(abs(a-b) for a,b in zip(alpha,formula["actual"]))
 check(label+".alpha_formula",formula["passed"] and formula["actual"]==formula["expected"] and alpha_error<=2e-14)
 residual=1.02*u+.005*math.log(math.cosh(u))-mean+.1*(s-1)
 check(label+".recorded_equation_only",abs(residual)<=2e-12)
 for field in ("flags_restored","gradient_presence_finite","head_restored_exact","inactive_grad_buffers_empty",
               "interface_and_graph_passed","model_restored_exact","restored_forward_bitwise"):
  check(label+".reported_"+field,r[field] is True)
 check(label+".backwards",r["backwards"]==dict(implicit_attempts=1,implicit_completed=1,
       chain_attempts=1,chain_completed=1,local_attempts=1,local_completed=1))
 check(label+".no_update",r["optimizer_updates"]==0)
 check(label+".interventions",len(r["interventions"])==(1 if kind=="image" else 2))
 for item in r["interventions"]:
  check(label+".intervention."+item["name"],item["passed"])
  if item["name"]=="padding_only":
   check(label+".padding_output",item["utility_difference"]==0 and all(
       item[k]["l2"]==item[k]["max_abs"]==0 and not item[k]["nonzero"] for k in
       ("initial_difference","reconstruction_difference","latent_difference")))
  else:check(label+".input_intervention",item["initial_difference"]["finite"] and item["initial_difference"]["nonzero"])
 if kind=="speech":
  check(label+".reported_padding_gradients",r["padding_input_output_derivatives_zero"] and r["local_padding_input_derivatives_zero"])
 check(label+".passed_logic",r["passed"]==all((all(local),all(terminal),r["chain_passed"],r["interface_and_graph_passed"])))
 mode_summaries.append(dict(kind=kind,mode=mode,scientific_passed=r["passed"],local_passed=sum(local),
  terminal_passed=sum(terminal),weak_terminal=sum(x["status"]=="WEAK_SIGNAL_UNRESOLVED" for x in r["terminal_direction_checks"]),
  alpha_formula_max_abs_error=alpha_error,recorded_equation_residual=residual,
  terminal_head_weight_l2=params["tensors"]["head.weight"]["l2"],terminal_head_bias_l2=params["tensors"]["head.bias"]["l2"],
  terminal_input_l2=r["terminal_path_gradients"]["input"]["l2"],local_head_weight_l2=r["local_gradients"]["head.weight"]["l2"],
  local_head_bias_l2=r["local_gradients"]["head.bias"]["l2"],local_input_l2=r["local_gradients"]["input"]["l2"],
  continuation_mass=math.fsum(alpha)))

def verify_meter(q,meter,trace):
 counts={k:0 for k in EXPECTED};by_stage=collections.defaultdict(list)
 event_key=dict(full_forward_enter="full_forward_entries",full_forward_complete="full_forward_completed",
  stem_enter="stem_entries",decoder_enter="decoder_entries",input_projection_enter="input_projection_entries",head_enter="head_entries")
 for index,row in enumerate(meter["rows"]):
  check("hook.index."+str(index),row["index"]==index and row["kind"] in ("image","speech"))
  by_stage[row["stage"]].append(row)
  if row["event"] in event_key:counts[event_key[row["event"]]]+=1
  elif row["event"]=="block_complete":counts["completed_block_events"]+=row["events"]
  elif row["event"]=="linear_complete":counts["completed_dense_macs"]+=row["macs"]
  else:check("unknown_hook."+str(index),False,row["event"])
  if row["event"]=="full_forward_complete":counts["completed_output_tensor_bytes"]+=row["output_bytes"]
 check("hook.inventory",len(meter["rows"])==1197 and counts==EXPECTED==meter["counts"]==q["actual_forward_counts"])
 stage_totals=[];positive_stages=[]
 for stage,rows in by_stage.items():
  events=collections.Counter(x["event"] for x in rows);kind=rows[0]["kind"]
  if events["full_forward_complete"]:
   positive_stages.append(stage);original=stage==kind+".original.enter"
   t,dim,out=(28,28,784) if kind=="image" else (64,64,4096)
   sites=collections.Counter(x["site"] for x in rows if x["event"]=="linear_complete")
   wanted={"model.stem.input_projection":1 if original else 2,"model.decoder.0":1,"model.decoder.2":1}
   wanted.update({"model.stem.blocks."+str(k)+"."+a:1 for k in (0,1) for a in ("drive","time","gate","out")})
   if not original:
    heads=[x for x in rows if x["event"]=="head_enter"]
    check(stage+".one_head",len(heads)==1)
    wanted["conditioner."+heads[0]["role"]+".head"]=1
   check(stage+".sites",dict(sites)==wanted)
   macs=0
   for row in rows:
    if row["event"]!="linear_complete":continue
    site=row["site"]
    expected=4*t*dim*32 if site=="model.stem.input_projection" else 4*128*64 if site=="model.decoder.0" else 4*64*out if site=="model.decoder.2" else 4*t*32*128 if site.startswith("conditioner.") else 4*t*32*32
    check(stage+".mac."+site,row["macs"]==expected);macs+=row["macs"]
   check(stage+".body",events["full_forward_enter"]==events["full_forward_complete"]==events["stem_enter"]==events["decoder_enter"]==1 and
         events["block_complete"]==2 and sum(r.get("events",0) for r in rows)==8*t and
         sum(r.get("output_bytes",0) for r in rows)==4*out*8)
   stage_totals.append(dict(stage=stage,kind=kind,completed=True,macs=macs))
  else:
   check(stage+".rejected_entry_only",len(rows)==1 and events=={"full_forward_enter":1})
   stage_totals.append(dict(stage=stage,kind=kind,completed=False,macs=0))
 check("hook.stage_counts",len(positive_stages)==54 and len(stage_totals)==71)
 records=trace["records"];cursor=0
 for stage in positive_stages:
  row=records[cursor];cursor+=1
  check("trace."+stage,row["phase"]=="forward" and row["status"]=="SUCCEEDED" and
        row["atoms"]==4 and row["scalar_iterations"]==80 and math.isfinite(row["residual"]) and 0<=row["residual"]<=2e-12)
  if stage.endswith(".base.enter") and (".initial_only." in stage or ".initial_and_stream." in stage):
   row=records[cursor];cursor+=1;parts=stage.split(".")
   m=next(x for x in mode_summaries if x["kind"]==parts[0] and x["mode"]==parts[1])
   check("backward."+stage,row["phase"]=="backward" and row["status"]=="SUCCEEDED" and row["atoms"]==4 and
         row["scalar_iterations"]==0 and abs(row["continuation_mass"]-m["continuation_mass"])<=2e-14 and
         abs(row["logit_gradient_sum"])<=2e-12)
 check("trace.inventory",cursor==len(records)==58 and sum(r["scalar_iterations"] for r in records)==4320)
 return dict(recomputed_counts=counts,stages=stage_totals,hook_rows=len(meter["rows"]),trace_records=len(records))

def verify_resources(run,entry,env,outer,observation):
 check("execution.one_attempt",run["scientific_execution_attempts"]==outer["science_run_count"]==1 and
       not run["scientific_passed"] and not outer["scientific_passed"] and not outer["automatic_retry"])
 check("execution.negative_is_real_failure",outer["authoritative_status"]["state"]=="failed" and
       outer["authoritative_status"]["exit_code"]==run["supervisor_returncode"]==1 and
       not outer["authoritative_status"]["timed_out"] and entry["status"]=="FAILED" and entry["error_type"]=="AssertionError")
 supervision=run["supervision"]
 check("execution.quiescence",run["whole_tree_quiescent_before_artifact_io"] and supervision["complete_tree_quiescent"] and
       supervision["cleanup"]["complete"] and supervision["subreaper_readback"] and not supervision["scientific_timeout"])
 check("resource.affinity_threads",len(env["affinity"])==1 and env["torch_threads"]==env["interop_threads"]==1)
 check("resource.as",env["per_process_rlimit_as"]==[16*1024**3]*2 and run["resources"]["per_process_rlimit_as"]==[16*1024**3]*2)
 check("resource.deadlines",env["internal_acceptance_seconds"]==180 and env["whole_scientific_tree_seconds"]==240 and
       env["external_H_timeout_seconds"]==600 and supervision["scientific_deadline_seconds"]==240)
 check("resource.request_distinct_from_observation",observation["observed"] and not observation["inference_from_H_request_or_AS"] and
       not observation["science_called_by_observer"] and not run["resources"]["whole_tree_memory_cap_claim"])
 check("resource.live_samples",len(observation["samples"])==12 and observation["errors"]==[])
 job=outer["authoritative_status"]["job_id"];leader=supervision["scientific_leader_pid"]
 for i,s in enumerate(observation["samples"]):
  check("resource.sample."+str(i),s["memory_max"]==str(2*1024**3) and s["cpu_max"]=="100000 100000" and
        s["pid"] in s["cgroup_members"] and s["target_pid_in_group"] and
        s["cgroup"].endswith("/hepta-runtime-job-"+job+".service") and
        s["observed_argument"]==observation["target_exact_source_path"])
 check("resource.science_leader_observed",any(leader in s["cgroup_members"] for s in observation["samples"]))
 check("resource.no_retroactive_cap_claim",run["resources"]["actual_aggregate_enforcement_is_external_receipt_not_inferred_from_request_or_AS"])
 return dict(scientific_status=run["scientific_status"],actual_job=job,exit_code=1,
  scientific_elapsed_seconds=outer["scientific_elapsed_seconds"],supervisor_seconds=outer["supervisor_seconds"],
  outer_transport_seconds=outer["outer_transport_seconds"],affinity=env["affinity"],as_bytes=16*1024**3,
  aggregate_memory_max_observed=2*1024**3,live_samples=len(observation["samples"]),
  observation_is_for_this_initial54_job_only=True)

def dump(name,value):
 data=(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
 with (HERE/"results"/name).open("xb") as f:
  f.write(data);f.flush();os.fsync(f.fileno())
 return dict(path=str(HERE/"results"/name),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())

def audit():
 q=read_json(ROOT/"results/QUALIFICATION.json")
 run=read_json(ROOT/"RUN_RECEIPT.json");entry=read_json(ROOT/"results/ENTRY_RECEIPT.json")
 env=read_json(ROOT/"results/ENVIRONMENT.json")
 outer=read_json(ROOT.parent/"ROG_RUN_RECEIPT.json")
 obs=read_json(BASE/"execution/initial_state_gradient_cgroup_observation_v1/OBSERVATION.json")
 freeze=read_json(ROOT/"metadata/SOURCE_FREEZE_V1.json")
 check("source.freeze_identity",identity(ROOT/"metadata/SOURCE_FREEZE_V1.json")["sha256"]==
       "aed7c763ffbbbb589bd2f47b21e57e364820daacc30a810ed628b611b2e9dcbb" and len(freeze["files"])==24)
 for f in freeze["files"]:
  p=ROOT/"science_repo"/f["relative_path"];actual=identity(p)
  check("source."+f["relative_path"],actual=={k:f[k] for k in ("bytes","sha256")})
  identities[str(p)]=actual
 for stem in ("SOURCE","INPUT","ACTUAL_DEPENDENCIES"):
  check(stem+".before_after",read_json(ROOT/"results"/(stem+"_BEFORE.json"))==read_json(ROOT/"results"/(stem+"_AFTER.json")))
 for report in q["reports"]:
  kind=report["kind"];check(kind+".mode_count",len(report["modes"])==2)
  for aggregate in report["modes"]:
   mode=aggregate["mode"];r=read_json(ROOT/"results"/(kind+"."+mode+".QUALIFICATION.json"))
   verify_mode(kind,mode,r,aggregate)
 check("numeric.fd_count",len(fd_checks)==32)
 check("numeric.local_result",sum(r["recomputed"]["passed"] for r in fd_checks if r["target"]=="local")==16)
 check("numeric.terminal_result",sum(r["recomputed"]["passed"] for r in fd_checks if r["target"]=="terminal")==8 and
       sum(r["recomputed"]["status"]=="WEAK_SIGNAL_UNRESOLVED" for r in fd_checks if r["target"]=="terminal")==8)
 expected_gates=dict(actual_interfaces_and_graphs=True,exact_parameter_input_rng_source_preservation=True,
       explicit_ndu_chain=True,legacy_controls=True,local_initializer_directions=True,negative_interfaces=True,
       observed_work_matches_frozen_inventory=True,terminal_utility_directions=False)
 check("scientific.seven_gates_and_failure",q["gates"]==expected_gates and q["passed"] is False and
       q["status"]=="COMPLETED_WITH_FAILED_GATES" and run["scientific_status"]==q["status"])
 check("scientific.fixed_inventory",q["model_forwards"]==54 and q["autograd_grad_calls"]==14 and
       q["implicit_backward_calls"]==4 and q["implicit_forward_calls"]==54 and q["scalar_iterations"]==4320 and
       q["negative_interface_checks"]==35 and q["initializer_parameter_perturbations"]==32 and
       q["original_model_parameter_perturbations"]==q["native_calls"]==q["training_updates"]==0)
 check("scientific.private_scope",len(q["private_tensor_files"])==104 and not q["initialization_seed_and_direction_selection_adapted"])
 meter=verify_meter(q,read_json(ROOT/"results/FORWARD_METER.json"),read_json(ROOT/"results/IMPLICIT_TRACE.json"))
 resources=verify_resources(run,entry,env,outer,obs)
 return dict(schema="hepta.initial54-independent-public-numeric-review.v1",reviewer="/root/general_ndu_solver",
  scientific_passed=False,original_scientific_status=q["status"],original_scientific_gates=q["gates"],
  mode_summaries=mode_summaries,fd_comparisons=len(fd_checks),meter=meter,resources=resources,
  private_tensor_files_listed=104,private_tensor_deserializations=0,new_model_calls=0,new_root_solves=0,
  new_backward_calls=0,checks=checks,source_and_public_identities=identities,
  scope=["Recomputes public FD arithmetic and original gates, four recorded NDU equation/alpha formulas, reported gradient-group consistency, real hook sums and execution/resource relationships.",
         "Does not load private PT files or independently reproduce Tensor elements, mask entries, model/head restoration or allclose; those are source-audited original-report observations.",
         "Does not rerun a model, NDU root, backward, native program or sample; the source scientific failure remains false.",
         "Real-arithmetic derivative facts and floating diagnostic observations are not full outward rounding guarantees."])

def verify_public_guards(q):
 check("guards.four",q["guards"]==dict(global_rng_unchanged=True,inputs_unchanged=True,
       prerequisites_unchanged=True,sources_unchanged=True))
 for report in q["reports"]:
  label=report["kind"]
  for field in ("original_model_restored_exact","all_heads_restored_exact","parameter_flags_unchanged",
                "inputs_targets_lengths_unchanged","all_parameter_grad_buffers_empty","leaf_input_grad_buffer_empty"):
   check(label+".reported_"+field,report[field] is True)
  legacy=report["legacy_controls"]
  check(label+".legacy_flags",legacy["passed"] and legacy["original_vs_legacy_stream_bitwise"] and
        legacy["legacy_only_initial_half"] and legacy["legacy_stream_initial_half"] and
        legacy["zero_head_initial_only_content_independent"] and legacy["zero_head_initial_input_derivative_exact_zero"])
  stats(label+".legacy_input_gradient",legacy["zero_head_initial_input_derivative"])
  check(label+".legacy_zero_gradient",legacy["zero_head_initial_input_derivative"]["max_abs"]==0 and
        legacy["zero_head_initial_input_derivative"]["l2"]==0)
  negatives=report["negative_interfaces"];expected_count=16 if label=="image" else 19
  check(label+".negative_count",len(negatives["records"])==negatives["actual_count"]==negatives["expected_count"]==expected_count)
  entries=0
  for index,row in enumerate(negatives["records"]):
   expected={key:0 for key in EXPECTED};expected["full_forward_entries"]=row["expected_full_entry_delta"]
   delta={key:row["after"]["meter"][key]-row["before"]["meter"][key] for key in EXPECTED}
   check(label+".negative."+str(index),row["index"]==index and row["passed"] and row["rejected"] and
         delta==row["actual_meter_delta"]==expected and row["call_error"]["type"] in ("TypeError","ValueError") and
         row["expected_error_substring"] in row["call_error"]["message"])
   check(label+".negative_state."+str(index),{k:v for k,v in row["before"].items() if k!="meter"}==
         {k:v for k,v in row["after"].items() if k!="meter"})
   entries+=row["expected_full_entry_delta"]
  check(label+".negative_entries",entries==negatives["expected_full_entry_delta"]==(7 if label=="image" else 10))

def main():
 affinity=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{affinity[0]})
 resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
 (HERE/"results").mkdir(exist_ok=False)
 failure=None;result={}
 pins=read_json(HERE/"INPUT_IDENTITIES.json")
 before={}
 try:
  for f in pins["files"]:
   p=Path(f["path"]);got=identity(p);before[str(p)]=got;identities[str(p)]=got
   check("pinned."+str(p),got=={k:f[k] for k in ("bytes","sha256")})
  if not all(c["passed"] for c in checks):raise ValueError("input identity mismatch")
  result=audit();verify_public_guards(read_json(ROOT/"results/QUALIFICATION.json"))
 except BaseException as error:
  failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
 finally:
  for path,old in identities.items():
   try:check("unmodified."+path,identity(Path(path))==old)
   except BaseException as error:check("unmodified."+path,False,str(error))
 result.update(schema="hepta.initial54-independent-public-numeric-review.v1",checks=checks,
       audit_passed=failure is None and all(c["passed"] for c in checks),
       audit_exception=failure,original_scientific_passed=False,check_count=len(checks),
       fd_checks=len(fd_checks),mode_summaries=mode_summaries,
       private_tensor_deserializations=0,new_model_calls=0,new_root_solves=0,new_backward_calls=0)
 outputs=[dump("REVIEW.json",result),dump("FD_CHECKS.json",fd_checks)]
 receipt=dict(schema="hepta.initial54-readonly-audit-receipt.v1",audit_passed=result["audit_passed"],
   executable=sys.executable,affinity=sorted(os.sched_getaffinity(0)),
   rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),elapsed_seconds=time.monotonic()-started,
   source=identity(Path(__file__)),inputs=identity(HERE/"INPUT_IDENTITIES.json"),outputs=outputs,
   new_scientific_calls=0,tensor_deserializations=0,mutated_originals=0)
 outputs.append(dump("RUN_RECEIPT.json",receipt))
 print(json.dumps(dict(audit_passed=result["audit_passed"],check_count=len(checks),fd_checks=len(fd_checks),
       mode_summaries=mode_summaries,failed_checks=[c for c in checks if not c["passed"]],
       exception=failure,outputs=outputs),sort_keys=True))
 return 0 if result["audit_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
