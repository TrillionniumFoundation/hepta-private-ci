"""Verify retained raw-F64 experiment receipts without new Gram/native/model work.

This verifies exact returned files and recomputes stored timing arithmetic.
It does not reconstruct missing native allocations or independently rerun oracles.
"""
import argparse,hashlib,json,os,statistics,time
from pathlib import Path
PROTOCOL="57e165464b66594ed71a6f4387d67a20837ea148a0499d8cffe1594044f4f6cb"
PINS={
 "prepare":(2057,"4426d0daf89760474daa67b88865aeb3da8458de464c167e7f9f11d5fb5c84a4","b3bfc63c84d8cf0cc96692d9bb5af0d4254eadd6ea575df5902c0767576ca288"),
 "build":(14261,"5ff37cd19342cc2b6a2343433ec913e947a306a117e6d59fa42ca08bd7cefff8","6dfc232856bd79d03680ce5e005213500c57b63a8a97fb2950d94bee0980385a"),
 "qualify":(68171,"e3d61509d0798c500c48f666a627e93ff303285ddc1a342de32db0e5f8da6734","5645b81a35e37adaa642ea8d2419201d83456f43c51d7a264ccdaf695b04430b"),
 "actual":(36491,"4455b42ef22a6fd5ea49f082d1041474d4c4bf3e0eee5b480fa39a12f03222a0","17123f20aa1a6aabd24a60d1eb5fcffbe94bf48270ccc729195610d4680852d9")}
NATIVE_CALLS_SHA="0100e689c8fdb51a6bd4f4a54339e8247acd19e26c2b527d1cafb1b2cd87387c"
IMAGE_SHA="e4516ff09a2c86171dfed718502428decff1a2df6c432a4a52bf2ab28e254d8b"
EXPECTED_NATIVE={"prepare":0,"build":0,"qualify":72,"actual":10}
def require(value,message):
 if not value:raise ValueError(message)
def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read_json(path,sha=None,size=None):
 raw=path.read_bytes();ident=identity(raw)
 require(sha is None or ident["sha256"]==sha,"file SHA: "+path.name)
 require(size is None or len(raw)==size,"file bytes: "+path.name)
 return json.loads(raw),ident,raw
def run(receipts,frozen):
 cpu=time.process_time_ns();wall=time.perf_counter_ns()
 protocol,pin,_=read_json(frozen/"candidate/protocol.private.json",PROTOCOL,26972)
 source_pins=[]
 for e in protocol["inputs"]:
  raw=(frozen/e["path"]).read_bytes()
  require(identity(raw)=={"bytes":e["bytes"],"sha256":e["sha256"]},"frozen input pin")
  source_pins.append({"name":e["path"],"bytes":len(raw),"sha256":e["sha256"]})
 rows=[];results={}
 for phase,(size,sha,termsha) in PINS.items():
  root=receipts/"phase_originals"/phase
  result,rpin,_=read_json(root/"result.private.json",sha,size)
  terminal,tpin,_=read_json(root/"terminal.private.json",termsha)
  process,ppin,_=read_json(root/"process.private.json")
  cost,cpin,_=read_json(root/"COST.private.json")
  hstatus,_,_=read_json(receipts/"tool_observations"/(phase+".status_parsed.private.json"))
  require(result["phase"]==phase and terminal["phase"]==phase and cost["phase"]==phase,"phase identity")
  require(all(v["protocol_sha256"]==PROTOCOL for v in (result,terminal,cost)),"protocol linkage")
  require(result["process"]==process,"saved child process identity")
  require(terminal["has_result"] is True and terminal["terminal_confirmed"] is True,"inner terminal")
  require(terminal["result_identity"]==rpin and terminal["exit_code"]==terminal["unique_reap_returncode"]==0,"terminal result/exit")
  require(terminal["timed_out"] is False and terminal["remaining_live_owned_members"]==[],"terminated owned group")
  require(terminal["launched_pid"]==process["pid"],"child PID binding")
  require(process["parent_death_signal"]==9 and process["expected_parent_pid"]==process["observed_parent_pid"],"parent guard")
  expected=protocol["phases"][phase]
  require(process["limits"]=={k:expected[k] for k in ("AS","CORE","CPU","FSIZE","NOFILE")},"limits")
  require(process["nice"]==15 and len(process["affinity"])==1,"CPU scheduling")
  require(cost["exit_code"]==0 and cost["supervisor_terminal_confirmed"] is True,"outer cost terminal")
  require(cost["children_cpu_seconds"]["complete_supervisor_cost"] is True,"recursive cost scope")
  require(cost["frozen_driver_sha256"]=="fce5561fb168179809f825a042c144dfddd631719b07dd916ad2989cbc9b9f26","driver binding")
  require(hstatus["state"]=="succeeded" and hstatus["exit_code"]==0,"normal H terminal")
  require(all(hstatus[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed")),"normal H output")
  require(hstatus["timed_out"] is False and hstatus["automatic_retry"] is False,"no timeout/replay")
  require(result["native_invocations"]==EXPECTED_NATIVE[phase],"native accounting")
  require(result["old_unknown_requests_modified"] is False,"old unknown untouched")
  results[phase]=result
  rows.append({"phase":phase,"status":result["status"],"result":rpin,"terminal":tpin,"process":ppin,"outer_cost":cpin,
   "native_invocations":result["native_invocations"],"inner_cpu_seconds":result["cpu_seconds"],"inner_wall_seconds":result["wall_seconds"],
   "outer_recursive_cpu_seconds":cost["children_cpu_seconds"]["total_delta"],"outer_wall_seconds":cost["wall_seconds"],
   "observer_self_cpu_seconds":cost["observer_self_cpu_seconds"],"peak_rss_bytes":result["peak_rss_bytes"],
   "observed_limits":process["limits"],"observed_affinity_count":1,"observed_nice":15,"normal_H_complete_durable_exit0":True,
   "observed_owned_group_terminal":True})
 pre=results["prepare"];qual=results["qualify"];actual=results["actual"];build=results["build"]
 require(pre["valid_cases"]==26 and pre["external_refusals"]==46 and pre["synthetic_direct_bigint_Gram_evaluations"]==26,"prepare roster")
 require(qual["native_invocations"]==72 and qual["valid_native_invocations"]==26 and qual["external_refusals"]==46,"qualification roster")
 require(len(qual["cases"])==72 and all(c["pass"] is True for c in qual["cases"]),"recorded qualification passes")
 require(len(qual["host_refusals"])==20 and all(c["rejected"] is True for c in qual["host_refusals"]),"recorded host refusals")
 for case in qual["cases"]:
  require(case["input_whole_allocation_unchanged"] and case["output_outside_workspace_unchanged"],"recorded allocation guards")
  if case["kind"]=="valid":
   require(case["ABI_status"]==case["Core_status"]==0 and case["canonical_prefix_matches"] is True,"recorded valid status")
  else:
   require(case["output_whole_allocation_unchanged"] is True and (case["ABI_status"]!=0 or case["Core_status"]!=0),"recorded refusal status")
 b=build["build"]
 require(b["ok"] and b["artifact_sha256"]==IMAGE_SHA and b["artifact_bytes"]==54776,"build artifact identity")
 require(b["exports"]==["pft_unit_f64_bytes_gram9"] and b["foreign_buffer_exports"]==[["pft_unit_f64_bytes_gram9",46656]],"sole export")
 require(b["binary_inventory"]["dynamic_exports"]==b["exports"] and b["binary_inventory"]["unresolved_imports"]==["abort"],"ELF inventory")
 require(b["claims"]["self_hosted"] is False and b["claims"]["fallback_used"] is False,"actual compiler scope")
 core=(frozen/"candidate/raw_f64_bank4.core.json").read_bytes()
 canonical=json.dumps(json.loads(core),sort_keys=True,separators=(",",":")).encode()
 require(hashlib.sha256(canonical).hexdigest()==b["core_sha256"]==b["input_sha256"],"exact integer JSON canonical build binding")
 require(core==canonical+b"\n","source differs only by final newline")
 calls,callpin,_=read_json(receipts/"phase_originals/actual/NATIVE_CALLS.private.json",NATIVE_CALLS_SHA)
 require(calls["native_invocations"]==10 and len(calls["calls"])==10,"actual native calls")
 callmap={c["label"]:c for c in calls["calls"]}
 require(len(callmap)==10,"unique actual call labels")
 for c in calls["calls"]:
  require(c["packed_status"]==c["ABI_status"]==c["Core_status"]==0,"full u64 status")
  require(c["input_whole_unchanged"] and c["output_outside_unchanged"] and c["live_backing_allocations_disjoint"],"recorded actual guards")
 require(actual["direct_bigint_Gram_evaluations"]==20 and actual["measured_native_invocations"]==8 and actual["warmup_native_invocations"]==2,"actual count")
 for key in ("new_model_loads","new_model_forwards","new_training_steps","new_HIA_compile_calls"):
  require(actual[key]==0,"zero actual counter: "+key)
 for key in ("old_unknown_requests_modified","old_full48_plus4_and_trigram_R2_repeated","Typed_source_admission_replaced",
             "general124_integers_supported","physical_prior_complete","statistical_significance_claimed",
             "cold_start_or_distributed_training_speedup_claimed"):
  require(actual[key] is False,"scope flag: "+key)
 require(actual["unit_weights_only"] is True and actual["actual_input_is_original_F64_bytes"] is True,"input domain")
 require(actual["native_artifact_sha256"]==IMAGE_SHA,"loaded image metadata")
 parents=[];samples=[];attribution=[]
 for parent,record in zip(actual["parents"],protocol["records"]):
  name=parent["parent"];require(name==record["parent"],"parent order")
  require(parent["input_sha256"]==record["sha256"] and parent["shape"]==[32,32],"actual input identity")
  require({"bytes":parent["output_bytes"],"sha256":parent["output_sha256"]}==record["expected_output_identity"],"historical output identity")
  require(len(parent["samples"])==12 and len(parent["warmups"])==3,"fixed sample counts")
  for rep,order in enumerate(protocol["measured_order"]):
   group=sorted((x for x in parent["samples"] if x["repetition"]==rep),key=lambda x:x["order_index"])
   require([x["algorithm"] for x in group]==order,"frozen measured order")
  require([x["algorithm"] for x in parent["warmups"]]==protocol["warmup_order"],"warmup order")
  medians={}
  for algorithm in protocol["warmup_order"]:
   group=[s for s in parent["samples"] if s["algorithm"]==algorithm]
   require(len(group)==4,"four measured samples")
   medians[algorithm]={field:statistics.median(s[field] for s in group) for field in parent["medians"][algorithm]}
  require(medians==parent["medians"],"stored medians")
  best=min(("python_rowwise","python_columnsum"),key=lambda a:medians[a]["including_serialization_wall_ns"])
  ratio=medians["native_raw_f64_bank4"]["including_serialization_wall_ns"]/medians[best]["including_serialization_wall_ns"]
  require(best==parent["best_predeclared_python_baseline"] and ratio==parent["native_over_best_python_including_serialization"],"stored ratio")
  paired=[]
  for kind,group in (("warmup",parent["warmups"]),("measured",parent["samples"])):
   for s in group:
    require(s["output_sha256"]==parent["output_sha256"],"sample output identity")
    require(s["including_serialization_wall_ns"]==s["path_wall_ns"]+s["serialization_wall_ns"],"wall accounting")
    require(s["including_serialization_cpu_ns"]==s["path_cpu_ns"]+s["serialization_cpu_ns"],"CPU accounting")
    row={"parent":name,"sample_kind":kind,**s}
    if s["algorithm"]=="native_raw_f64_bank4":
     label=("warmup/"+name) if kind=="warmup" else ("measurement/"+name+"/"+str(s["repetition"]))
     c=callmap[label];require(c["input_payload_identity"]=={"bytes":record["bytes"],"sha256":record["sha256"]},"native source binding")
     row["FFI_wall_ns"]=c["native_wall_ns"]
     require(0<=row["FFI_wall_ns"]<=s["path_wall_ns"],"nested timing")
     if kind=="measured":paired.append(row)
    samples.append(row)
  mean=statistics.mean
  total=mean(s["including_serialization_wall_ns"] for s in paired);ffi=mean(s["FFI_wall_ns"] for s in paired)
  serialization=mean(s["serialization_wall_ns"] for s in paired);nonffi=total-ffi
  pythonmean=mean(s["including_serialization_wall_ns"] for s in parent["samples"] if s["algorithm"]==best)
  budget=pythonmean-nonffi
  attribution.append({"parent":name,"native_mean_total_ns":total,"native_mean_FFI_ns":ffi,
   "native_mean_serialization_ns":serialization,"native_mean_other_host_ns":nonffi-serialization,
   "FFI_fraction":ffi/total,"serialization_fraction":serialization/total,"python_best_mean_total_ns":pythonmean,
   "mean_gap_ns":total-pythonmean,"fixed_nonFFI_budget_to_tie_ns":budget,
   "required_FFI_reduction_fraction":1-budget/ffi,"required_FFI_speedup":ffi/budget,
   "counterfactual_not_prediction":True,"component_admission_accumulation_not_separately_timed":True})
  parents.append({k:parent[k] for k in ("parent","shape","input_sha256","output_bytes","output_sha256","medians",
   "best_predeclared_python_baseline","native_over_best_python_including_serialization")})
 return {"schema":"pft.raw-F64-bank4-retained-receipt-review.v1","status":"PASS_RETAINED_RECEIPTS_AND_STORED_TIMING_ARITHMETIC",
  "protocol":pin,"source_and_input_pins":source_pins,"source_pins_verified":len(source_pins),"phase_records":rows,
  "counts":{"native":82,"synthetic_bigint":26,"actual_bigint":20,"official_build":1,"models":0,"forwards":0,"training":0},
  "qualification":{"recorded_valid_passes":26,"recorded_refusal_passes":46,"recorded_host_refusals":20},
  "build":{"image":{"bytes":b["artifact_bytes"],"sha256":b["artifact_sha256"]},"canonical_core_sha256":b["core_sha256"],
   "machine_text":{"bytes":b["machine_text_bytes"],"sha256":b["machine_text_sha256"]},"function_frames":b["function_frames"],
   "exports":b["exports"],"imports":b["binary_inventory"]["unresolved_imports"],"self_hosted":False,
   "parent_death_guarded_linker":b["parent_death_guarded_linker"]},
  "actual_call_metadata":callpin,"parents":parents,"samples":samples,"mean_cost_attribution":attribution,
  "outer_recursive_cpu_seconds_total":sum(x["outer_recursive_cpu_seconds"] for x in rows),
  "limitations":["This review hashes already returned receipts; native allocation binaries and synthetic oracle files are not present.",
   "Reported guard/oracle passes are from the original executed harness, not an independent byte replay.",
   "Four measured samples per method and parent; not statistical inference or full permutation counterbalancing.",
   "FFI contains the wrapper and entire Core. Raw admission, accumulation and finalization are not individually timed.",
   "CPU timer samples include zeros and millisecond-scale granularity; the primary metric is frozen total wall time.",
   "The full remote archival request has unknown terminal state after tunnel loss; no replay was performed.",
   "No full physical prior, Typed source replacement, distributed or training speedup is established."],
  "review_cpu_ns":time.process_time_ns()-cpu,"review_wall_ns":time.perf_counter_ns()-wall,
  "new_native_calls":0,"new_Gram_evaluations":0,"new_model_calls":0}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--receipts",type=Path,required=True);p.add_argument("--frozen",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
 result=run(a.receipts,a.frozen);raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
 with a.output.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 print(json.dumps({"status":result["status"],"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
 "review_cpu_ns":result["review_cpu_ns"],"review_wall_ns":result["review_wall_ns"],"new_native":0,"new_Gram":0}))
