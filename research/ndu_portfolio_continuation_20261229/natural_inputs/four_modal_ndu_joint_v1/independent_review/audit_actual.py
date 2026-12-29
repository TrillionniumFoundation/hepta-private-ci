"""Read-only audit of frozen actual metadata; no Torch, native, model or policy solve."""
import hashlib
import itertools
import json
import math
from fractions import Fraction
from pathlib import Path
import struct
import sys

AXES=("dense_macs","neural_calls","events","output_bytes")
KINDS=("text","image","speech","video")
MAX=(32,2,2,8)
FULL=(4726272,28,619,68688)
PRICE=(100,1000000,100000,100)
COST={
 "text.initialize":(1048576,1,64,0),"text.advance":(16384,1,1,0),"text.readout":(0,0,0,1),
 "image.initialize":(254464,1,28,0),"image.readout":(58368,1,0,3136),
 "speech.initialize":(655360,1,64,0),"speech.readout":(270336,1,0,16384),
 "video.initialize":(729088,1,256,0),"video.advance":(182272,1,64,0),"video.readout":(229376,1,0,12288),
 "wait":(0,0,0,0)}
LOSS=(6000000000,3000000000,4000000000,5000000000)
ROOT=Path(sys.argv[1]);OUT=Path(sys.argv[2]);PUBLIC=ROOT/"public_review"
CHECKS=[];EVIDENCE={}
def check(name,condition,detail=None):
 CHECKS.append(dict(name=name,passed=bool(condition),detail=detail))
 if not condition:raise ValueError(name)
def fid(path):
 path=Path(path);h=hashlib.sha256();n=0
 check("regular:"+str(path),path.is_file() and not path.is_symlink())
 with path.open("rb") as f:
  while True:
   b=f.read(1048576)
   if not b:break
   n+=len(b);h.update(b)
 return dict(bytes=n,sha256=h.hexdigest())
def doc(path):
 raw=Path(path).read_bytes()
 if len(raw)>8*1024*1024:raise ValueError("bounded JSON")
 return json.loads(raw)
def vector(value):return tuple(value[k] for k in AXES)
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def zero():return (0,0,0,0)
def action(kind,p):
 return kind+"."+("initialize" if p==0 else "advance" if kind in ("text","video") and p%2==0 else "readout")
def spent(p):
 out=zero()
 for k,n in zip(KINDS,p):
  for j in range(n):out=add(out,COST[action(k,j)])
 return out
def price(label):return sum(a*b for a,b in zip(COST[label],PRICE))
def holding(p):
 out=0
 for k,n,m in zip(KINDS,p,MAX):
  for j in range(n,m):
   x=Fraction.from_float(.02)*price(action(k,j));out+=-(-x.numerator//x.denominator)+256
 return out
def totals(meter):return tuple(sum(row[k] for row in meter.values()) for k in AXES[:3])
def account(view):
 return [(r["operation_id"],r["process_id"],r["ticket"]["action"],r["ticket"]["cost"],r["outcome"]) for r in view["operations"]]

def audit():
 q=doc(PUBLIC/"results/QUALIFICATION.json");run=doc(PUBLIC/"RUN_RECEIPT.json")
 ar=doc(PUBLIC/"ARTIFACT_REVIEW.json");rog=doc(PUBLIC/"ROG_RUN_RECEIPT.json")
 EVIDENCE["qualification"]=fid(PUBLIC/"results/QUALIFICATION.json")
 check("exact original qualification",EVIDENCE["qualification"]==dict(bytes=723851,sha256="863286b12741248769ab81accc9f4e8866d1fb003e91712760e4fa6fd1ffab88"))
 for name,sha in (("RUN_RECEIPT.json","db094395e15d59a4db8e0b3c3ad7801fcdf5e77d205ad19e6fe1f78b2a527d88"),
  ("ARTIFACT_REVIEW.json","f6a8ef1d50b55ff9f161c200942efbc44de6d0d3dfec882a80ddf7be4e50f6a6"),
  ("ROG_RUN_RECEIPT.json","7706dc9aa3a6f808b84609443072c4db2bffaca5899b365ab8a711f8f9494b30")):
  EVIDENCE[name]=fid(PUBLIC/name);check("identity:"+name,EVIDENCE[name]["sha256"]==sha)
 check("72 exact source copies",len(run["source_before"])==72)
 for rel,expected in run["source_before"].items():check("source:"+rel,fid(PUBLIC/"sources"/rel)==expected)
 index=doc(ROOT.parent/"four_modal_ndu_joint_bundle_v1/ISOLATED_INPUT_INDEX.json")
 check("22 declared inputs",len(index["files"])==22 and index["model_inputs"]==15 and index["prerequisite_inputs"]==7)
 for name,row in index["files"].items():
  expected={k:row[k] for k in ("bytes","sha256")}
  check("input staged:"+name,fid(row["path"])==expected)
  check("input original:"+name,fid(row["original_path"])==expected)
 check("transport unchanged inputs",run["sources_unchanged"] and run["inputs_unchanged"] and run["prerequisites_unchanged"])
 check("authoritative successful unique invocation",rog["authoritative_state"]=="succeeded" and rog["authoritative_exit_code"]==0 and rog["job_id"]=="1a2c350a1c0-49c7-196bc")
 check("actual memory and CPU",rog["actual_affinity"]==[0,1] and rog["actual_per_process_as"]==[2147483648]*2 and all(rog[k]["memory_max_bytes"]==2147483648 and rog[k]["driver_present_in_cgroup"] for k in ("actual_before","actual_after")))
 check("whole tree stopped before artifacts",run["supervision"]["complete_tree_quiescent"] and run["supervision"]["cleanup"]["complete"] and not run["supervision"]["leader_left_descendants"] and not run["supervision"]["adopted_descendants"] and rog["tree_quiescent_before_artifact_review"])
 check("bounded unique science",run["scientific_launch_count"]==1 and run["scientific_exit_code"]==0 and not run["scientific_timeout"] and run["scientific_seconds"]<240)
 EVIDENCE["resources"]={k:rog[k] for k in ("actual_affinity","actual_per_process_as","actual_before","actual_after","scientific_seconds","transport_seconds","cloud_allocation")}
 n,c,r=q["normal"],q["crash"],q["resumed"]
 check("core versus coverage flags",q["execution_complete"] and q["core_functional_passed"] and q["training_updates"]==0 and not q["coverage_complete"] and not q["tail_recovery_observed"] and q["tail_recovery_coverage_missing"])
 p=[0,0,0,0];cost=zero();fee=0;waits=[];initializes=[]
 check("36 actually committed slots",len(n["controller"]["slots"])==36)
 for i,row in enumerate(n["controller"]["slots"]):
  label=row["action"];before=p.copy();expected_fee=1000000+holding(p)+price(label)
  check("slot identity:"+str(i),row["slot"]==i and row["progress_before"]==before and row["fee_ticks"]==expected_fee)
  if label=="wait":
   waits.append(i);check("wait has no model record:"+str(i),not row["physical_records"])
  else:
   check("no service after sticky tail:"+str(i),not waits)
   kind=label.split(".")[0];j=KINDS.index(kind)
   check("legal next phase:"+str(i),p[j]<MAX[j] and label==action(kind,p[j]))
   p[j]+=1;cost=add(cost,COST[label])
   check("one exact physical record:"+str(i),len(row["physical_records"])==1 and vector(row["physical_records"][0]["quoted_cost"])==COST[label] and vector(row["physical_records"][0]["observed_cost"])==COST[label])
   if label.endswith(".initialize"):initializes.append(i)
  fee+=expected_fee
  check("slot state:"+str(i),row["progress_after"]==p and q["planned_path"]["rows"][i]["action"]==label and q["planned_path"]["rows"][i]["before"]==before and q["planned_path"]["rows"][i]["after"]==p)
 check("actual final progress and quotes",p==n["controller"]["progress"] and cost==spent(p) and vector(n["physical_work"])==cost and n["controller"]["slot_fee_ticks"]==fee)
 unfinished=[k for k,x,m in zip(KINDS,p,MAX) if x<m]
 terminal=sum(v for x,m,v in zip(p,MAX,LOSS) if x<m)+1000000*(len(unfinished)+1)
 check("setup fee after exact work",n["controller"]["setup_fee_ticks"]==10000000+n["planning_work"] and n["planning_work"]==n["controller"]["setup"]["completed_operations"])
 check("terminal cleanup and close fee",n["controller"]["terminal_debit_ticks"]==terminal and n["controller"]["cleanup"]["fee_ticks"]==1000000*len(unfinished) and n["controller"]["cleanup"]["unfinished"]==unfinished)
 for name,result in (("normal",n),("resumed",r)):
  view=result["owner"];summed=zero()
  for op in view["operations"]:summed=add(summed,vector(op["ticket"]["cost"]))
  check("single-charge ledger:"+name,summed==cost and tuple(x-y for x,y in zip(FULL,vector(view["run"]["remaining"])))==cost and len(view["operations"])==view["run"]["used_operations"]<=79)
  check("all five final stopped:"+name,len(view["processes"])==5 and all(v["status"]=="stopped" and v["pending_operation"] is None for v in view["processes"]))
  check("logical outputs and storage:"+name,result["logical_output_bytes"]==cost[3] and sum(result["serialized_snapshot_bytes"].values())==result["storage"]["snapshot_bytes"] and result["storage"]["retained_bytes"]==result["storage"]["snapshot_bytes"]+result["storage"]["unacknowledged_emission_bytes"]<=67108864)
 check("actual normal/resume accounts",account(n["owner"])==account(r["owner"]))
 EVIDENCE["actual_service"]=dict(progress=p,selected=n["selected_modalities"],completed=n["completed_modalities"],physical_cost=dict(zip(AXES,cost)),owner_operations=n["owner"]["run"]["used_operations"],slot_fee_ticks=fee,setup_fee_ticks=n["controller"]["setup_fee_ticks"],terminal_debit_ticks=terminal,planning_work=n["planning_work"],policy_interval=n["generation_interval"],policy_interval_f64_hex=[x.hex() for x in n["generation_interval"]],gap=n["generation_gap"],gap_f64_hex=n["generation_gap"].hex(),tail_slots=waits)
 boundary=(waits[0] if waits else max(initializes))
 check("crash after actual last initialization",q["planned_path"]["crash_slot"]==boundary and c["crash_slot"]==boundary and c["exit_code"]==74 and c["local_pending"] and c["bridge_returned"] is False and c["tensor_snapshot_written"] is False and c["local_controller_slot"]==boundary and c["committed_controller"]["slot"]==boundary+1)
 check("no future raw initialization",all(not z["action"].endswith(".initialize") for z in q["planned_path"]["rows"][boundary+1:]))
 cp=c["committed_controller"]["progress"];prefix=spent(cp);suffix=tuple(x-y for x,y in zip(cost,prefix))
 check("actual prefix/suffix hooks",totals(c["meter"])==prefix[:3] and totals(r["meter"])==suffix[:3] and totals(n["meter"])==cost[:3] and vector(r["observed_segment_work"])==suffix)
 before={v["process_id"]:v for v in c["owner"]["processes"]}
 after={v["process_id"]:v for v in r["restore_observation"]["frontiers"]}
 check("all five atomic epoch fences",set(before)==set(after)=={"controller",*KINDS} and all(before[k]["epoch"]==0 and after[k]["epoch"]==1 and {a:b for a,b in before[k].items() if a!="epoch"}=={a:b for a,b in after[k].items() if a!="epoch"} for k in before))
 check("no restore neural work",all(v==0 for row in r["restore_observation"]["meter"].values() for v in row.values()) and not any(r["raw_attempts"].values()) and not any(r["raw_returns"].values()) and r["native_launches"]==0 and r["forbidden_attempts"]==dict(native=0,raw=dict.fromkeys(KINDS,0)))
 raw_expected={"old/text.tokens.u8","old/image.pixels.u8","old/speech.pcm.s16le","old/speech.valid.u32le","video/video.context.u8"}
 check("five actual raw files absent",set(r["raw_files_absent"])==raw_expected and all(not (ROOT/"four_modal_ndu_joint_work/results/fresh_inputs"/x).exists() for x in raw_expected))
 for name,result,epoch in (("normal",n,0),("crash",c,0),("resumed",r,1)):
  check("root-entry observation count:"+name,len(result["admission_observations"])==totals(result["meter"])[1])
  for obs in result["admission_observations"]:
   slot=int(obs["batch_id"].rsplit("-",1)[1]);slotrow=n["controller"]["slots"][slot]
   check("admitted before neural:"+name+":"+str(slot),obs["ticket_count"]==2 and set(obs["members"])=={"controller",obs["kind"]} and obs["epoch"]==epoch and obs["used_operations"]==1+2*(slot+1) and vector(obs["remaining"])==tuple(x-y for x,y in zip(FULL,spent(slotrow["progress_after"]))))
 check("real distinct processes",len({doc(PUBLIC/"results/ENTRY_RECEIPT.json")["pid"],c["pid"],r["pid"]})==3 and q["child_runs"]["crash"]["exit_code"]==74 and q["child_runs"]["resume"]["exit_code"]==0 and all(not v["timed_out"] for v in q["child_runs"].values()))
 check("original tensor equality evidence",all(q["comparison"]["payloads_bitwise_equal"].values()) and q["comparison"]["semantic_controller_equal"] and q["comparison"]["emissions_bitwise_equal"] and q["comparison"]["accounting_equal"])
 check("exact combined model work",tuple(q["combined_model_hooks"][a] for a in AXES[:3])==tuple(2*x for x in cost[:3]) and q["combined_logical_output_bytes"]==2*cost[3])
 check("stale frontier refused",r["stale_rejection"]["unchanged"] and bool(r["stale_rejection"]["error"]))
 records=q["decoder_mutants"]["records"]
 check("sixteen decoder negatives without work",len(records)==16 and all(v["passed"] and v["rejected"] and v["matched_guard"] and v["observation_unchanged"] and v["native_or_model_calls_added"]==0 and v["before"]==v["after"] for v in records))
 failure=q["failed_setup"]
 check("one real charged failed setup",failure["native_launches"]==1 and failure["native"]["process_started"] and failure["native"]["returncode"]!=0 and not failure["native"]["external_timeout"] and failure["added_model_work"]==0 and failure["added_raw_reads"]==0 and failure["owner"]["run"]["used_operations"]==1 and failure["owner"]["run"]["initial"]==failure["owner"]["run"]["remaining"])
 check("unknown failure statistics kept unknown",failure["unknown_completed_operations"] is None and failure["successful_utility"] is None and failure["native"]["completed_operations"] is None)
 check("no free failure retry",len(failure["rejections"])==2 and all(v["error"] and v["runner_calls"]==1 and v["owner_unchanged"] for v in failure["rejections"]))
 check("native launches exact",n["native_launches"]+c["native_launches"]+r["native_launches"]+failure["native_launches"]==q["native_launches"]==3 and q["successful_native_launches"]==2 and q["charged_failed_native_launches"]==1)
 EVIDENCE["crash_resume"]=dict(crash_slot=boundary,prefix_progress=cp,prefix_cost=dict(zip(AXES,prefix)),suffix_cost=dict(zip(AXES,suffix)),raw_files_absent=sorted(raw_expected),all_five_epochs=[0,1],physical_rejections=19,tensor_bytes_not_deserialized_by_auditor=True)
 native={}
 for name in ("native_normal","crash/native","native_failed"):
  directory=PUBLIC/"results"/name;receipt=doc(directory/"NATIVE_RECEIPT.json")
  for filename,expected in receipt["files"].items():check("native original:"+name+":"+filename,fid(directory/filename)==expected)
  check("native pinned:"+name,receipt["identity"]==q["native_identity"] and receipt["launch_attempts"]==1 and receipt["native_process_group_inherited"] and not receipt["execution_authority_from_native"])
  native[name]=receipt
 check("two successful frozen native plans",all(native[k]["returncode"]==0 and native[k]["completed_operations"]==n["planning_work"] and native[k]["numerical_gate_passed"] and native[k]["source_and_binary_rechecked"] for k in ("native_normal","crash/native")))
 raw=(PUBLIC/"results/native_normal/input.tsv").read_bytes();answer=(PUBLIC/"results/native_normal/stdout.tsv").read_bytes()
 check("normal and crash same exact native input/output",raw==(PUBLIC/"results/crash/native/input.tsv").read_bytes() and answer==(PUBLIC/"results/crash/native/stdout.tsv").read_bytes())
 check("failure changes only version line",(PUBLIC/"results/native_failed/input.tsv").read_bytes()==raw.replace(b"HEPTA_PROGRESS_TAIL_NDU_V1\n",b"HEPTA_PROGRESS_TAIL_NDU_INVALID\n",1))
 rows=[x.split("\t") for x in raw.decode("ascii").splitlines()];outrows=[x.split("\t") for x in answer.decode("ascii").splitlines()]
 check("native complete graph and bindings",rows[0]==["HEPTA_PROGRESS_TAIL_NDU_V1"] and rows[3]==["GRAPH","37","2478","10259","0","10000000000"] and outrows[1]==rows[1] and rows[1][1]==q["model_generation"] and rows[1][3]==n["owner"]["run"]["objective"] and outrows[2]==["INPUT",hashlib.sha256(raw).hexdigest()] and outrows[3][1:]==rows[2][1:] and outrows[4]==["COUNTS","37","2478","10259"] and outrows[7]==["AUTHORITY","DENY_ALL"])
 nodes={int(z[1]):dict(layer=int(z[2]),actions={}) for z in rows if z[0]=="NODE"}
 for z in rows:
  if z[0]=="ACTION":nodes[int(z[1])]["actions"][int(z[2])]=(int(z[3]),int(z[4]))
 states={int(z[1]):z for z in outrows if z[0]=="STATE"}
 check("all declared numeric states and service/tail records",len(nodes)==len(states)==2478 and sum(z[0]=="ACTION" for z in rows)==7844 and sum(z[0]=="TAIL" for z in rows)==2415 and sum(z[0]=="ACTION" for z in outrows)==7844 and sum(z[0]=="TAIL" for z in outrows)==2415)
 current=0;pp=[0,0,0,0]
 for i,slot in enumerate(n["controller"]["slots"]):
  choice=states[current][3]
  check("selected actual native service:"+str(i),choice not in ("-","TAIL") and nodes[current]["layer"]==i)
  eligible=[action(k,a) for k,a,m in zip(KINDS,pp,MAX) if a<m]
  label=eligible[int(choice)];fee_i,next_id=nodes[current]["actions"][int(choice)]
  check("actual follows stored native plan:"+str(i),label==slot["action"] and fee_i==slot["fee_ticks"])
  pp[KINDS.index(label.split(".")[0])]+=1;current=next_id
 check("terminal reached without fabricated TAIL",states[current][3]=="-" and nodes[current]["layer"]==36 and not waits and not q["comparison"]["tail_mode_restored"])
 EVIDENCE["native"]=dict(work=n["planning_work"],states=len(nodes),services=7844,tails=2415,edges=10259,native_inputs_equal=True,native_outputs_equal=True,normal_wall_seconds=native["native_normal"]["wall_seconds"],crash_wall_seconds=native["crash/native"]["wall_seconds"],failed_wall_seconds=native["native_failed"]["wall_seconds"],failed_work_remains_unknown=native["native_failed"]["completed_operations"] is None)
 import zipfile,zlib
 runfreeze=doc(ROOT.parent/"four_modal_ndu_joint_bundle_v1/RUN_FREEZE_V1.json")
 allowed={"sources/"+x for x in run["source_before"]}
 allowed|={"RUN_RECEIPT.json","SUPERVISOR_COMMAND.json","SUPERVISOR_RECEIPT.json","TREE_MEMORY_ENFORCEMENT.json"}
 allowed|={"logs/"+x for x in ("qualify.stdout.log","qualify.stderr.log","supervisor.stdout.log","supervisor.stderr.log")}
 allowed|={"results/"+x for x in runfreeze["public_result_paths"] if (PUBLIC/"results"/x).is_file()}
 archives=[]
 for archive in ar["archives"]:
  check("archive exact:"+archive["group"],fid(archive["archive"]["path"])=={k:archive["archive"][k] for k in ("bytes","sha256")})
  with zipfile.ZipFile(archive["archive"]["path"]) as z:
   names=z.namelist();check("archive names:"+archive["group"],names==archive["member_names"] and len(names)==archive["members"] and len(set(names))==len(names))
   if archive["visibility"]=="public":
    check("public whitelist only",set(names)==allowed and len(names)==119)
    for item in z.infolist():
     b=(PUBLIC/item.filename).read_bytes()
     check("public extraction CRC:"+item.filename,len(b)==item.file_size and zlib.crc32(b)&0xffffffff==item.CRC)
  archives.append(dict(group=archive["group"],identity=archive["archive"],members=archive["members"],
    original_crc_attested_by_operator=archive["crc_passed"],parts_attested_exact=archive["all_parts_exact"],
    private_contents_read_or_deserialized_here=False))
 check("public-review sidecars only",set(str(x.relative_to(PUBLIC)) for x in PUBLIC.rglob("*") if x.is_file())==allowed|{"ROG_RUN_RECEIPT.json","ARTIFACT_REVIEW.json"})
 check("original reported no training or changed parameters",q["parameters_unchanged"] and q["global_rng_unchanged"] and not q["new_quality_claim"] and not q["common_semantic_context_claim"] and not q["full_setup_value_audit_performed"] and not q["all_modalities_executed_claim"])
 EVIDENCE["archives"]=archives
 EVIDENCE["scope"]=dict(read_only_artifact_audit=True,model_calls=0,native_calls=0,training_updates=0,
  private_model_inputs_hashed_without_deserialization=15,actual_prerequisite_files_hashed=7,
  private_state_or_tensor_payloads_deserialized=0,private_bytes_exported=0,
  original_tensor_comparison_evidence_checked_not_recomputed=True,
  original_coverage_complete=q["coverage_complete"],original_tail_recovery_observed=q["tail_recovery_observed"],
  actual_video_model_execution=False,full_setup_value_audit_performed=False)
 return q

error=None
try:audit()
except BaseException as exc:
 error=dict(type=type(exc).__name__,message=str(exc)[:1024])
finally:
 OUT.mkdir(parents=True,exist_ok=True)
 result=dict(schema="hepta.four-ndu-actual-independent-public-audit.v1",passed=error is None,
  checks=CHECKS,evidence=EVIDENCE,error=error,scientific_reexecution=False)
 raw=(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
 target=OUT/"ACTUAL_PUBLIC_AUDIT_V1.json"
 with target.open("xb") as f:f.write(raw)
 print(json.dumps(dict(path=str(target),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),passed=error is None,check_count=len(CHECKS),error=error)))
if error is not None:raise SystemExit(1)
