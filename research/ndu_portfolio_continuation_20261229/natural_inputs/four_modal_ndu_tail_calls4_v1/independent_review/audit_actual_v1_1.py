"""Independent read-only Calls4 actual evidence review. No models, graph solves or tensor loads."""
import hashlib,json,math,os,sys,time,traceback,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_fees_v1 import KINDS,AXES,MAX,LIMITS,COST,vec,spent,slot_fee,audit_slots,action
BASE=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
ROOT=BASE/"execution/four_modal_ndu_tail_calls4_actual_rog_v1/public_review"
WORK=ROOT.parent/"four_modal_ndu_tail_calls4_work"
OUT=Path(__file__).resolve().parent
checks=[];summary={};identities={}
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)))
 if not ok:raise AssertionError(name)
def identity(p):
 p=Path(p);h=hashlib.sha256();n=0
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""):h.update(b);n+=len(b)
 return dict(bytes=n,sha256=h.hexdigest())
def project(x):return {k:x[k] for k in ("bytes","sha256")}
def exact(p,want,name):check(name,identity(p)==project(want))
def raw(n):
 b=(ROOT/n).read_bytes();identities[n]=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest());return b
def j(n):return json.loads(raw(n))
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def zero_meter(x):return all(all(v==0 for v in r.values()) for r in x.values())
def native_tables(q,folder,success):
 base="results/"+folder+"/";receipt=j(base+"NATIVE_RECEIPT.json")
 check(folder+"/once",receipt["launch_attempts"]==1 and receipt["process_started"]
   and receipt["external_deadline_seconds"]==45 and not receipt["external_timeout"]
   and receipt["identity"]==q["native_identity"] and not receipt["execution_authority_from_native"])
 for name,row in receipt["files"].items():exact(ROOT/(base+name),row,folder+"/"+name)
 if not success:
  check(folder+"/failed-evidence",receipt["returncode"]==1 and receipt["completed_operations"] is None
    and not receipt["numerical_gate_passed"] and not raw(base+"stdout.tsv"))
  return receipt,None,None
 check(folder+"/success",receipt["returncode"]==0 and receipt["numerical_gate_passed"]
   and receipt["source_and_binary_rechecked"] and receipt["completed_operations"]==656779)
 inp=raw(base+"input.tsv");out=raw(base+"stdout.tsv")
 il=[s.split("\t") for s in inp.decode("ascii").splitlines()]
 ol=[s.split("\t") for s in out.decode("ascii").splitlines()]
 check(folder+"/framing",inp.endswith(b"\n") and out.endswith(b"\n")
   and il[0]==["HEPTA_PROGRESS_TAIL_NDU_V1"] and ol[0]==["HEPTA_PROGRESS_TAIL_NDU_RESULT_V1"]
   and ol[1]==il[1] and ol[2]==["INPUT",hashlib.sha256(inp).hexdigest()]
   and ol[3]==il[2] and ol[4]==["COUNTS","37","121","320"]
   and il[3]==["GRAPH","37","121","320","0","10000000000"]
   and ol[7]==["AUTHORITY","DENY_ALL"])
 root=ol[5]
 check(folder+"/root",len(root)==9 and root[:2]==["ROOT","0"] and root[8]=="1"
   and int(root[7])==656779 and 0<=float(root[6])<=1e-8
   and list(map(float,root[4:6]))==q["normal"]["generation_interval"])
 nodes={};states={};tail_outputs={};at=4
 while at<len(il):
  row=il[at];at+=1;check(folder+"/input-node/"+str(len(nodes)),row[0]=="NODE" and len(row)==4)
  idx,layer,n=map(int,row[1:]);extra=il[at];at+=1
  check(folder+"/input-index/"+str(idx),idx==len(nodes) and 0<=layer<=36
    and extra[0]==("TERMINAL" if layer==36 else "TAIL") and int(extra[1])==idx)
  edges=[]
  for i in range(n):
   edge=il[at];at+=1
   check(folder+"/input-edge/"+str(idx)+"/"+str(i),len(edge)==5 and edge[:3]==["ACTION",str(idx),str(i)])
   edges.append(dict(fee=int(edge[3]),next=int(edge[4])))
  nodes[idx]=dict(layer=layer,extra=extra,edges=edges)
 at=8
 while at<len(ol):
  row=ol[at];at+=1;idx=int(row[1]);node=nodes[idx]
  check(folder+"/output-state/"+str(idx),len(row)==8 and row[:3]==["STATE",str(len(states)),str(node["layer"])])
  nums=list(map(float,row[4:]));check(folder+"/output-bounds/"+str(idx),
    all(math.isfinite(x) for x in nums) and -4<=nums[0]<=nums[1]<=0 and -4<=nums[2]<=nums[3]<=0 and nums[1]>=nums[2])
  for i,edge in enumerate(node["edges"]):
   edgeout=ol[at];at+=1
   check(folder+"/output-edge/"+str(idx)+"/"+str(i),len(edgeout)==5 and edgeout[:3]==["ACTION",str(idx),str(i)])
  if node["layer"]<36:
   tail=ol[at];at+=1
   check(folder+"/output-tail/"+str(idx),len(tail)==7 and tail[:3]==["TAIL",str(idx),str(36-node["layer"])])
   tail_outputs[idx]=tail
  else:
   check(folder+"/output-terminal/"+str(idx),row[3]=="-")
  states[idx]=row
 check(folder+"/counts",len(nodes)==len(states)==121 and sum(len(n["edges"]) for n in nodes.values())==200 and len(tail_outputs)==120)
 p=[0,0,0,0];state_id=0;selected=[]
 for slot in range(4):
  node=nodes[state_id];choice=states[state_id][3]
  remaining=[a-b for a,b in zip(LIMITS,spent(p))]
  legal=[action(k,x) for k,x in zip(KINDS,p) if action(k,x) is not None
     and all(a<=b for a,b in zip(COST[action(k,x)],remaining))]
  ordinal=int(choice);label=legal[ordinal];edge=node["edges"][ordinal]
  check(folder+"/actual-selected/"+str(slot),q["planned_path"]["rows"][slot]["action"]==label
    and edge["fee"]==slot_fee(p,label) and node["layer"]==slot)
  p[KINDS.index(label.split(".")[0])]+=1;selected.append(label);state_id=edge["next"]
 check(folder+"/real-TAIL",p==[0,2,2,0] and states[state_id][3]=="TAIL"
   and nodes[state_id]["layer"]==4 and int(nodes[state_id]["extra"][2])==-11003000000
   and int(nodes[state_id]["extra"][3])==9618104 and int(tail_outputs[state_id][2])==32)
 return receipt,inp,out
def owner_check(view,epochs,used,name):
 check(name+"/owner",view["run"]["used_operations"]==len(view["operations"])==used
   and view["run"]["maximum_operations"]==80 and vec(view["run"]["initial"])==LIMITS)
 check(name+"/members",len(view["processes"])==5 and {r["process_id"] for r in view["processes"]}=={"controller",*KINDS}
   and all(r["epoch"]==epochs and r["pending_operation"] is None for r in view["processes"]))
 check(name+"/sequence",all(x["sequence"]==i+1 for i,x in enumerate(view["events"])))
 check(name+"/operation-ids",len({r["operation_id"] for r in view["operations"]})==used)
 return {r["process_id"]:r for r in view["processes"]}
def equivalent_members(a,b):
 keys=("process_id","actions","binding","revision","status","pending_operation")
 for k in a:
  if any(a[k][n]!=b[k][n] for n in keys):return False
  if k!="controller" and a[k]["state_digest"]!=b[k]["state_digest"]:return False
 return True
def audit_waits(rows,start,check_prefix):
 check(check_prefix+"/count",len(rows)==36-start)
 for slot,row in enumerate(rows,start):
  check(check_prefix+"/"+str(slot),row["slot"]==slot and row["batch_id"]=="four-calls4-ndu-slot-%02d"%slot
   and row["owner_operations_before"]==slot+5 and row["owner_operations_after"]==slot+6
   and row["committed_slot"]==slot+1 and row["remaining_waits"]==35-slot
   and row["progress"]==[0,2,2,0] and row["fee_ticks"]==9618104
   and row["model_counters_unchanged"] and row["model_frontiers_unchanged"] and row["balance_unchanged"]
   and row["tail_after"] and row["tail_before"]==(slot>4) and row["ticket_count"]==1 and row["committed"])
def main_audit():
 q=j("results/QUALIFICATION.json");run=j("RUN_RECEIPT.json");rog=j("ROG_RUN_RECEIPT.json");artifact=j("ARTIFACT_REVIEW.json")
 pins={"results/QUALIFICATION.json":(546956,"86adc51487b948eee636cee2ad12053339f031125aa6141802f3d32133a6155d"),
  "RUN_RECEIPT.json":(26725,"5e3b16f4a00ec6388a3a84c07317d7b7dfaecfb438fa7d27c85faa979bdb1bf9"),
  "ROG_RUN_RECEIPT.json":(2813,"2b8debab6d618a61a4cf916fda047b3a836d36852875cb584f4f6b62a2efc597"),
  "ARTIFACT_REVIEW.json":(24614,"81f04e70da97d8acab5fd5f256f84fea1426795cd0515aa5cf0aa26df7881b84")}
 for name,(size,sha) in pins.items():exact(ROOT/name,dict(bytes=size,sha256=sha),"original/"+name)
 check("scope/actual",q["execution_complete"] and q["core_functional_passed"] and q["coverage_complete"]
  and q["tail_recovery_observed"] and not q["tail_recovery_coverage_missing"] and q["training_updates"]==0
  and not q["full_setup_value_audit_performed"] and not q["new_quality_claim"] and not q["all_modalities_executed_claim"])
 check("scope/limits",tuple(q["hard_limits"])==LIMITS and q["profile"]=="hepta.four-modal-ndu-tail-calls4.v1"
  and q["source_freeze_sha256"]=="a576d2ce9adf34d2b9163000f6be0262c7cc5df5e675b3aaa7cb9b327cb9fb7a")
 before=j("results/SOURCE_BEFORE.json")
 check("source/count",len(before)==57 and before==j("results/SOURCE_AFTER.json") and len(run["source_before"])==72)
 for name,row in run["source_before"].items():exact(ROOT/"sources"/name,row,"source/"+name)
 check("source/subset",all(run["source_before"][k]==v for k,v in before.items()) and run["sources_unchanged"])
 check("inputs/count",len(run["input_before"])==15 and len(run["prerequisite_before"])==7
   and run["inputs_unchanged"] and run["prerequisites_unchanged"])
 for name,row in run["input_before"].items():
  p=WORK/"private_inputs"/row["group"]/name;exact(p,row["identity"],"input/"+name)
  check("input/receipt/"+name,artifact["private_input_checks"][name]["identity"]==row["identity"])
 command=run["command"];dep=Path(command[command.index("--dependency-inputs")+1])
 check("inputs/prerequisite-manifest",identity(dep)["sha256"]==q["dependency_inputs_sha256"])
 for name,row in json.loads(dep.read_bytes())["files"].items():
  exact(row["path"],row,"prerequisite/"+name)
  check("prerequisite/receipt/"+name,run["prerequisite_before"][name]["identity"]==project(row)
    ==artifact["actual_prerequisite_checks"][name]["identity"])
 public=[]
 for group in artifact["archives"]:
  p=Path(group["archive"]["path"]);exact(p,group["archive"],"archive/"+p.name)
  with zipfile.ZipFile(p) as z:
   names=z.namelist();check("archive/central/"+p.name,len(names)==len(set(names))==group["members"]
     and names==group["member_names"])
   if group["visibility"]=="public":
    public=names;check("archive/public-crc",z.testzip() is None)
    for name in names:
     check("archive/member/"+name,raw(name)==z.read(name)
       and Path(name).suffix.lower() not in (".pt",".db",".sqlite",".npz",".u8",".s16le",".zip"))
 check("archive/closed-set",len(public)==119 and {str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file()}
   ==set(public)|{"ROG_RUN_RECEIPT.json","ARTIFACT_REVIEW.json"})
 check("runtime/authority",rog["job_id"]=="1a2c3bc6d48-49c7-1a480" and rog["authoritative_state"]=="succeeded"
   and rog["authoritative_exit_code"]==0 and not rog["cloud_allocation"])
 check("runtime/resource",run["scientific_launch_count"]==1 and run["scientific_exit_code"]==0
   and run["scientific_deadline_seconds"]==240 and not run["scientific_timeout"]
   and run["inherited_per_process_rlimit_as"]==[2147483648,2147483648]
   and len(run["affinity"]) in (1,2)
   and all(run[k]["memory_max_bytes"]==2147483648 and run[k]["driver_present_in_cgroup"]
    for k in ("whole_tree_memory_enforcement","whole_tree_memory_after")))
 check("runtime/tree",run["process_tree_quiescent_before_artifact_io"] and run["supervision"]["all_reaped"]
  and run["supervision"]["complete_tree_quiescent"] and rog["tree_quiescent_before_artifact_review"])
 n,c,r=q["normal"],q["crash"],q["resumed"]
 check("originals/normal",n==j("results/NORMAL_RESULT.json") and c==j("results/crash/CRASH_BOUNDARY.json")
   and r==j("results/resume/RESUME_RESULT.json") and q["planned_path"]==j("results/PLANNED_PATH.json"))
 nr,ni,no=native_tables(q,"native_normal",True);cr,ci,co=native_tables(q,"crash/native",True)
 fr,_,_=native_tables(q,"native_failed",False)
 check("native/declared-graph",q["actual_graph_counts"]["states"]==121 and q["actual_graph_counts"]["services"]==200
   and q["actual_graph_counts"]["tails"]==120 and q["physical_state_map_size"]==93
   and q["actual_graph_counts"]["unreachable_format_padding"]==28 and q["padding_is_not_a_model_state"])
 check("native/exact-reuse",ni==ci and no==co and q["native_launches"]==3
   and q["successful_native_launches"]==2 and q["charged_failed_native_launches"]==1
   and n["native_launches"]==c["native_launches"]==1 and r["native_launches"]==0)
 check("native/immutable-input-plan",n["controller"]["input_digest"]==hashlib.sha256(ni).hexdigest()
   and n["controller"]["plan_digest"]==hashlib.sha256(no).hexdigest()
   and n["controller"]["plan_bytes"]==len(no) and n["controller"]["setup_fee_ticks"]==10000000+656779)
 for name,state in [("normal",n["controller"]),("crash",c["committed_controller"]),("resumed",r["controller"])]:
  result=audit_slots(state,check,name)
  check(name+"/actual-spent",result["spent"]==dict(zip(AXES,(1238528,4,92,19520))))
 check("normal/final",n["controller"]["phase"]=="TERMINAL" and n["controller"]["slot"]==36
   and n["controller"]["slot_fee_ticks"]==490231530 and n["controller"]["terminal_debit_ticks"]==11003000000
   and n["controller"]["cleanup"]["unfinished"]==["text","video"]
   and n["controller"]["cleanup"]["fee_ticks"]==2000000
   and n["selected_modalities"]==n["completed_modalities"]==["image","speech"])
 nm=owner_check(n["owner"],0,45,"normal");cm=owner_check(c["owner"],0,10,"crash");rm=owner_check(r["owner"],1,45,"resumed")
 for name,record in [("normal",n),("resumed",r)]:
  check(name+"/owner-resource",vec(record["physical_work"])==(1238528,4,92,19520)
   and vec(record["owner"]["run"]["remaining"])==(3487744,0,527,49168)
   and all(x["status"]=="stopped" for x in record["owner"]["processes"])
   and tuple(sum(o["ticket"]["cost"][a] for o in record["owner"]["operations"]) for a in AXES)==(1238528,4,92,19520))
 check("normal/observed-hooks",sum(x["dense_macs"] for x in n["meter"].values())==1238528
   and sum(x["neural_calls"] for x in n["meter"].values())==4 and sum(x["events"] for x in n["meter"].values())==92
   and n["meter"]==c["meter"] and len(n["admission_observations"])==len(c["admission_observations"])==4)
 for name,record in [("normal",n),("crash",c)]:
  for slot,ad in enumerate(record["admission_observations"]):
   pp=q["planned_path"]["rows"][slot]["after"]
   check(name+"/root-pending/"+str(slot),ad["batch_id"]=="four-calls4-ndu-slot-%02d"%slot
     and ad["ticket_count"]==2 and ad["used_operations"]==3+2*slot
     and ad["kind"]==q["planned_path"]["rows"][slot]["action"].split(".")[0]
     and vec(ad["remaining"])==tuple(a-b for a,b in zip(LIMITS,spent(pp))))
  check(name+"/raw",record["raw_attempts"]==record["raw_returns"]==dict(text=0,image=1,speech=1,video=0))
 audit_waits(n["wait_observations"],4,"normal/WAIT");audit_waits(r["wait_observations"],5,"resume/WAIT")
 check("crash/committed-before-return",c["exit_code"]==75 and not c["bridge_returned"] and c["local_pending"]
  and c["local_controller_slot"]==4 and not c["local_tail_mode"] and c["local_tail_remaining"]==0
  and c["committed_controller"]["slot"]==5 and c["committed_controller"]["tail_mode"]
  and c["committed_controller"]["tail_remaining"]==31 and c["committed_payload_matches_submitted"]
  and c["returned_frontier_count"]==1 and not c["tensor_snapshot_written"])
 check("crash/actual-child-exit",q["child_runs"]["crash"]["exit_code"]==75 and not q["child_runs"]["crash"]["timed_out"]
  and q["child_runs"]["resume"]["exit_code"]==0 and not q["child_runs"]["resume"]["timed_out"]
  and c["pid"]!=r["pid"] and r["pid"]!=r["parent_pid"]==c["parent_pid"])
 check("crash/no-normal-entry-artifact",not (ROOT/"results/crash/SOURCE_AFTER.json").exists()
  and not (ROOT/"results/crash/ENTRY_RECEIPT.json").exists())
 check("resume/state-from-DB",c["committed_controller"]==r["restored_controller"]
  and r["restore_observation"]["tail_mode"] and r["restore_observation"]["tail_remaining"]==31
  and zero_meter(r["restore_observation"]["meter"]) and len(r["restore_observation"]["frontiers"])==5)
 restored={x["process_id"]:x for x in r["restore_observation"]["frontiers"]}
 check("resume/all-five-fence",equivalent_members(cm,restored) and all(x["epoch"]==1 for x in restored.values()))
 check("resume/zero-physical",zero_meter(r["meter"]) and not r["admission_observations"]
  and r["native_launches"]==r["added_model_work"]==r["forbidden_attempts"]["native"]==0
  and all(v==0 for d in (r["raw_attempts"],r["raw_returns"],r["forbidden_attempts"]["raw"]) for v in d.values()))
 check("resume/31-paid-WAIT",r["segment"]==dict(final_slot=36,initial_slot=5,owner_operations_added=35,
  owner_operations_after=45,owner_operations_before=10,service_actions=[])
  and r["restored_waits_committed"]==31 and n["total_committed_waits"]==r["total_committed_waits"]==32
  and r["controller"]["slot_fee_ticks"]-r["restored_controller"]["slot_fee_ticks"]==31*9618104)
 check("resume/equality",n["controller"]==r["controller"] and n["model_state_digests"]==r["model_state_digests"]
  and equivalent_members(nm,rm) and all(q["comparison"]["payloads_bitwise_equal"].values())
  and q["comparison"]["emissions_bitwise_equal"] and q["comparison"]["accounting_equal"])
 fresh=WORK/"results/fresh_inputs"
 check("resume/raw-absence",set(r["raw_files_absent"])=={"old/text.tokens.u8","old/image.pixels.u8",
  "old/speech.pcm.s16le","old/speech.valid.u32le","video/video.context.u8"}
  and all(not (fresh/name).exists() for name in r["raw_files_absent"]))
 for name,row in q["fresh_weight_files"].items():exact(fresh/name,row,"resume/fresh-weight/"+name)
 check("resume/source-after",j("results/resume/SOURCE_BEFORE.json")==before==j("results/resume/SOURCE_AFTER.json"))
 check("resume/identity-reject",r["wrong_objective_rejection"]["unchanged"]
  and r["wrong_objective_rejection"]["native_identity_field_changed"]=="native_seal_sha256"
  and not r["wrong_objective_rejection"]["returned_native_plan_modified"]
  and r["stale_rejection"]["unchanged"])
 f=q["failed_setup"];fm=owner_check(f["owner"],0,1,"failed")
 check("failure/no-refund",f["reserved_operations_not_refunded"]==1 and fm["controller"]["status"]=="failed"
   and vec(f["owner"]["run"]["remaining"])==LIMITS and f["successful_utility"] is None
   and f["unknown_completed_operations"] is None and f["added_model_work"]==f["added_raw_reads"]==0)
 check("failure/rejections",len(f["rejections"])==2 and all(x["owner_unchanged"] and x["runner_calls"]==1 for x in f["rejections"]))
 mutants=q["decoder_mutants"]
 check("rejects/count",len(mutants["records"])==16 and q["rejection_count"]==20
  and q["original_rejections_retained"]==19 and q["new_objective_restore_rejections"]==1)
 for i,row in enumerate(mutants["records"],1):
  check("rejects/native/"+str(i),row["index"]==i and row["passed"] and row["rejected"] and row["matched_guard"]
   and row["observation_unchanged"] and row["before"]==row["after"] and row["native_or_model_calls_added"]==0)
 partial=[json.loads(x) for x in raw("results/RESULTS.partial.jsonl").splitlines()]
 bystage={x["stage"]:x["value"] for x in partial if x["stage"]!="failure_rejection"}
 check("partial/main",len(partial)==8 and bystage["decoder_mutants"]==mutants
  and bystage["crash_process_exit"]==q["child_runs"]["crash"] and bystage["resume_process_exit"]==q["child_runs"]["resume"]
  and bystage["two_actual_paths_comparison"]==q["comparison"]
  and [x["value"] for x in partial if x["stage"]=="failure_rejection"]==f["rejections"])
 pr=[json.loads(x) for x in raw("results/resume/RESULTS.partial.jsonl").splitlines()]
 check("partial/resume",len(pr)==3 and pr[0]["value"]==r["wrong_objective_rejection"] and pr[1]["value"]==r["stale_rejection"])
 check("combined/counters",q["combined_model_hooks"]==dict(dense_macs=2477056,neural_calls=8,events=184)
   and q["combined_logical_output_bytes"]==39040 and q["actual_model_paths"]==2 and q["actual_model_invocations"]==8)
 summary.update(dict(profile=q["profile"],actual_graph_counts=q["actual_graph_counts"],normal_progress=[0,2,2,0],
  normal_selected_modalities=n["selected_modalities"],normal_completed_modalities=n["completed_modalities"],
  normal_physical_work=n["physical_work"],normal_owner_operations=45,crash_operations=10,resumed_operations=35,
  normal_waits=32,resumed_waits=31,each_wait_fee_ticks=9618104,remaining_wait_fees_ticks=31*9618104,
  first_wait_exit75=True,new_pid_resume=True,five_epoch_fencing=True,fresh_raw_reads=0,fresh_model_calls=0,fresh_native_calls=0,
  native_total=3,successful_native=2,charged_failed_native=1,work_each_success=656779,
  declared_setup_fee_ticks=10656779,generation_interval=n["generation_interval"],generation_gap=n["generation_gap"],
  successful_full_setup_value_not_audited=True,failed_W_and_U_unknown=True,
  raw_native_plan_sha256=n["controller"]["plan_digest"],all_old_full_budget_results_unchanged=True,
  old_full_budget_tail_coverage_not_reclassified=True,private_tensor_payloads_not_deserialized_by_reviewer=True,
  actual_tensor_bitwise_comparison_is_frozen_scientific_evidence=True,scientific_seconds=run["scientific_seconds"],
  transport_seconds=rog["transport_seconds"],actual_affinity=run["affinity"],cgroup_bytes=2147483648))
def main():
 start=time.monotonic();error=None
 try:main_audit()
 except BaseException as e:error=dict(type=type(e).__name__,message=str(e)[:2048],traceback=traceback.format_exc()[-8192:])
 report=dict(schema="hepta.calls4-actual-independent-readonly-audit.v1",all_passed=error is None,
  checks=checks,check_count=len(checks),summary=summary,error=error,source_identity=identity(__file__),
  helper_identity=identity(OUT/"audit_fees_v1.py"),read_public_identities=identities,elapsed_seconds=time.monotonic()-start,
  model_calls=0,native_calls=0,training_updates=0,private_tensor_deserialization=False,original_artifacts_modified=False)
 p=OUT/"ACTUAL_PUBLIC_AUDIT_V1_1.json"
 with p.open("x") as f:json.dump(report,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
 print(json.dumps(dict(path=str(p),identity=identity(p),all_passed=report["all_passed"],checks=len(checks),summary=summary,error=error),sort_keys=True))
 if error:raise SystemExit(1)
if __name__=="__main__":main()
