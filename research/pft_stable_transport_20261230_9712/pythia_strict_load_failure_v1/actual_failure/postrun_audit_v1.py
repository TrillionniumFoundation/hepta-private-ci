"""Read-only binding audit and public projection of one completed cloud failure."""
import argparse, hashlib, json, time, zipfile
from pathlib import Path
SOURCE="84bda1bc85edef9e28e92a3000f5037c258d09299d087fcca4d78d3b06004029"
REQUEST="0b1f1a0761b8729f6f25877425218c6b2debf9dbc48e021522b67368fb3dec7b"
CHECKPOINT="116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"
CONTRACT="ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc"
OPERATOR="efc2c7c630317666aef6bee4925e3b14431f913898eeda15fabbed3698d94014"
ARCHIVE="40f12f34d8dba96b9a555b9b279d58dbf36d4992d4b84f79d6d4f364f85830dd"
def sha(b): return hashlib.sha256(b).hexdigest()
def unique(rows):
 d={}
 for k,v in rows:
  if k in d: raise ValueError("duplicate key")
  d[k]=v
 return d
def parse(b): return json.loads(b,object_pairs_hook=unique)
def main(root,frozen,out):
 t=time.perf_counter(); out.mkdir(exist_ok=False); checks=[]; io={"reads":0,"bytes":0}
 def gate(n,v):
  checks.append({"name":n,"passed":bool(v)})
  if not v: raise ValueError(n)
 def read(p):
  b=p.read_bytes();io["reads"]+=1;io["bytes"]+=len(b);return b
 def write(n,b):
  with (out/n).open("xb") as f:f.write(b)
 def save(n,v):write(n,(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode())
 raw=read(root/"receipts/RAW_TOOL_EVIDENCE_V1.private.json");records=parse(raw)["records"]
 def tool(k):
  r=records["greedy_model_"+k+"_v1"];r=r.get("response",r)
  gate("tool_ok_"+k,not r.get("isError",False))
  text=[x["text"] for x in r["content"] if x["type"]=="text"]
  gate("tool_text_"+k,len(text)==1);return parse(text[0])
 routes={}; phases={}
 for phase,st in [("plan","plan_status_2"),("execute","execute_status_2"),("collect","collect_status_1")]:
  status=tool(st)
  for k,v in [("state","succeeded"),("exit_code",0),("audit_recorded",True),("output_complete",True),("output_durable",True),("terminal_publication_confirmed",True),("automatic_retry",False)]:
   gate(phase+"_"+k,status.get(k)==v)
  r=tool(phase+"_read");streams={}
  for n in ("stdout","stderr"):
   s=r[n];b=bytes.fromhex(s["bytes_hex"])
   gate(phase+"_"+n+"_full",s["eof"] is True and s["offset"]==0 and s["next_offset"]==s["size"]==len(b) and s["text"]==b.decode())
   streams[n]={"bytes":len(b),"sha256":sha(b)}
  v=parse(bytes.fromhex(r["stdout"]["bytes_hex"]));gate(phase+"_normal_ok",v["ok"] is True);routes[phase]=v["result"]
  phases[phase]={"terminal":{k:status[k] for k in ("state","exit_code","audit_recorded","output_complete","output_durable","terminal_publication_confirmed","automatic_retry","timed_out","cancelled","log_bytes","log_errors","log_truncated")},"normal_state":v["result"]["state"],"original_streams":streams,"controller_cpu_seconds":None,"controller_peak_rss_kib":None,"controller_complete_wall_seconds":None}
 p,x,c=[routes[k] for k in ("plan","execute","collect")]
 gate("normal_order",[p["state"],x["state"],c["state"]]==["PLANNED","REMOTE_TERMINAL","COLLECTED"])
 for k in ("request_id","digest","provider_request_id","account","account_identity_sha256"):gate("one_"+k,p[k]==x[k]==c[k])
 for phase,r in routes.items():
  for k,v in [("source_sha256",SOURCE),("requested_account",None),("timeout",600)]:gate(phase+"_intent_"+k,r["intent"][k]==v)
  gate(phase+"_contract",r["intent"]["colab_resource_contract"]["sha256"]==CONTRACT)
 for phase,r in [("execute",x),("collect",c)]:
  for n in ("run","observation"):
   v=r["receipts"][n];gate(phase+"_"+n,v["state"]=="failed" and v["cloud_execution_stopped"] is True and v["code_sha256"]==SOURCE)
 release=c["receipts"]["release"]
 gate("released_owned",release["phase"]=="released" and release["owned_kernel"] and release["owned_runtime"])
 for k in ("runtime_submit_attempts","kernel_submit_attempts","release_submit_attempts"):gate(k,release[k]==1)
 gate("request_freeze",sha(read(frozen/"normal_dispatch_v1/REQUEST_FREEZE_V1.json"))==REQUEST)
 gate("production_source",sha(read(frozen/"review_bundle_v1/PUBLIC_GREEDY_COLAB_V1.py"))==SOURCE)
 ob=read(root/"received/OPERATOR_RESULT.json");ab=read(root/"received/RESULTS_ARCHIVE.zip");op=parse(ob)
 gate("operator_identity",len(ob)==20289 and sha(ob)==OPERATOR);gate("archive_identity",len(ab)==21427 and sha(ab)==ARCHIVE)
 gate("stdout_equals_operator",read(root/"received/stdout.log")==ob);gate("stderr_empty",read(root/"received/stderr.log")==b"")
 for n,r in c["artifact_manifest"].items():
  b=ob if n.endswith("OPERATOR_RESULT.json") or n=="stdout" else ab if n.endswith("RESULTS_ARCHIVE.zip") else b"" if n=="stderr" else None
  gate("collected_"+n.rsplit("/",1)[-1],b is not None and r["size"]==len(b) and r["sha256"]==sha(b))
 with zipfile.ZipFile(root/"received/RESULTS_ARCHIVE.zip") as z:
  names=z.namelist();gate("archive_unique",len(names)==len(set(names))==12)
  mb=z.read("ARCHIVE_CONTENTS.json");rows=parse(mb)["files"]
  gate("archive_roster",sorted(names)==sorted([r["name"] for r in rows]+["ARCHIVE_CONTENTS.json"]));gate("operator_roster",rows==op["artifact_inventory"]);members={}
  for r in rows:
   b=z.read(r["name"]);gate("member_"+r["name"],len(b)==r["bytes"] and sha(b)==r["sha256"])
   gate("extracted_"+r["name"],read(root/"received/unpacked"/r["name"])==b);members[r["name"]]=b
 gate("no_arrays",all(not n.endswith((".npz",".npy",".safetensors")) for n in names))
 s=parse(members["science/science/RESULTS.json"]);f=parse(members["fetch/FETCH_RESULT.json"]);g=parse(members["science/OFFLINE_GUARD.json"])
 gate("science_failed",s["status"]=="execution_failed" and not s["completed"] and s["phase"]=="load_public_checkpoint")
 gate("exception_detail_missing",s["failure"]=={"reason":"see_private_controller_log","type":"RuntimeError"} and members["science/STDERR.private.txt"]==b"")
 lc={k:1 for k in ("config_attempted","config_completed","model_init_attempted","model_init_completed","model_to_f32_cpu_attempted","model_to_f32_cpu_completed","safetensors_load_attempted","safetensors_load_completed","strict_state_load_attempted")};lc["strict_state_load_completed"]=0
 gate("load_counts",s["load_counts"]==op["science_load_counts"]==lc)
 def zero(v):return all(zero(x) for x in v.values()) if isinstance(v,dict) else v==0
 gate("zero_forward_counts",zero(s["forward_counts"]) and s["forward_counts"]==op["science_forward_counts"])
 for k in ("autograd_calls","optimizer_updates","construction_attempts","production_writes","independent_holdout_reads"):gate("zero_"+k,s[k]==0)
 gate("checkpoint_read",s["checkpoint_weights_read"] is True)
 gate("audit_events",g["observed_counts"]=={"allowed_checkpoint_open_events":1,"network_attempts":0,"subprocess_attempts":0,"unexpected_weight_open_attempts":0})
 gate("fetch_success",f["checkpoint_committed"] and f["checkpoint_rehash_verified"] and f["downloaded_sha256"]==CHECKPOINT and f["final_body_application_bytes_read"]==28143920)
 gate("fetch_once",f["acquisition_attempted"]==1 and not f["automatic_retry"] and f["http_open_attempted"]==2 and f["redirects_attempted"]==f["redirects_admitted"]==1)
 gate("sources_prepost",op["source_before"]==op["source_after"] and op["source_unchanged"])
 for n,r in op["source_before"].items():
  b=read(frozen/"review_bundle_v1/source"/n);gate("source_"+n,r=={"bytes":len(b),"sha256":sha(b)})
 for phase,code in [("fetch",0),("science",1)]:
  r=op["phases"][phase];gate(phase+"_terminal_cost",r["child_exit_code"]==code and r["child_terminal_received"] and not r["terminal_unknown"] and r["cleanup_completed"] and not r["cleanup_errors"] and r["complete_child_cost_available"])
 gate("no_unknown_or_retry",op["science_partial_work_may_be_unknown"] is False and op["scientific_retry_performed"] is False)
 gate("old_unknown_unchanged",op["old_fetch_status"]=="UNKNOWN unchanged")
 exact={"OPERATOR_RESULT.original.json":ob,"SCIENCE_RESULTS.original.json":members["science/science/RESULTS.json"],"SCIENCE_OUTPUT_MANIFEST.original.json":members["science/science/OUTPUT_MANIFEST.json"],"OFFLINE_GUARD.original.json":members["science/OFFLINE_GUARD.json"],"FETCH_RESULT.original.json":members["fetch/FETCH_RESULT.json"],"FETCH_EVENTS.original.jsonl":members["fetch/FETCH_EVENTS.jsonl"],"FETCH_PROCESS_LIMITS.original.json":members["fetch/PROCESS_LIMITS.json"],"SCIENCE_PROCESS_LIMITS.original.json":members["science/PROCESS_LIMITS.json"],"SCIENCE_STDOUT.original.txt":members["science/STDOUT.private.txt"],"ARCHIVE_CONTENTS.original.json":mb}
 private=[str(c[k]) for k in ("account","account_identity_sha256","provider_request_id","provision_key")]+[str(c["receipts"]["run"][k]) for k in ("endpoint","kernel_id","session_id","remote_dir")]
 for n,b in exact.items():
  gate("public_scan_"+n,all(v.encode() not in b for v in private if v) and all(v not in b for v in (b"/home/",b"/content/",b"/workspace/")));write(n,b)
 save("NORMAL_ROUTE_PUBLIC_RECEIPTS_V1.json",{"schema":"hepta.pythia-greedy.normal-route.public-projection.v1","projection":True,"phases":phases,"source_sha256":SOURCE,"request_freeze_sha256":REQUEST,"resource_contract":c["intent"]["colab_resource_contract"],"configuration":c["execution_configuration"],"provider":"colab","accelerator":"cpu","cloud_execution_stopped":True,"provider_terminal_state":"failed","release":{k:release[k] for k in ("phase","owned_kernel","owned_runtime","runtime_submit_attempts","kernel_submit_attempts","release_submit_attempts")},"currency_cost":None,"cloud_billed_duration_seconds":None,"omitted":["account identities","host/job/request identifiers","endpoint/kernel/session identifiers","remote paths"],"raw_evidence_identity":{"bytes":len(raw),"sha256":sha(raw)}})
 save("ACTUAL_FAILURE_SUMMARY_V1.json",{"schema":"hepta.pythia-greedy.actual-failure-summary.v1","status":"collected_released_scientific_load_failed","checkpoint":op["checkpoint_final_identity"],"new_acquisition_attempts":1,"load_counts":s["load_counts"],"weight_bytes_read":True,"matching_tensors_may_have_been_copied":True,"model_forward_attempts":0,"candidate_constructions":0,"processed_token_positions":0,"quality_admission":"NOT_EVALUATED","whole_child_costs":op["phases"],"operator_self_cost_before_receipt":{"wall_seconds":op["operator_wall_seconds_before_receipt"],"cpu_seconds":op["operator_self_cpu_seconds_before_receipt"],"peak_rss_kib":op["operator_self_peak_rss_kib_before_receipt"]},"cost_scope":op["cost_scope"],"automatic_retry":False,"old_fetch_status":"UNKNOWN unchanged","possible_duplicate_acquisition_cost":True,"currency_cost":None,"wire_bytes_including_headers_tls":None,"checkpoint_collected":False,"specific_runtimeerror_detail_available":False,"exception_gap":"The original catch discarded str(exc) and traceback. It refers to a private log, but stderr is empty and stdout contains only status/counts.","not_established":["successful strict model load","greedy replay","protection gates","candidate quality","generalization","decentralized efficiency"]})
 sb=read(Path(__file__));write("postrun_audit_v1.py",sb)
 report={"schema":"hepta.pythia-greedy.postrun-audit.v1","status":"passed_record_consistency_not_scientific_success","checks":checks,"passed":len(checks),"total":len(checks),"source":{"bytes":len(sb),"sha256":sha(sb)},"read_counts":io,"wall_seconds_before_receipt":time.perf_counter()-t,"model_imports":0,"model_calls":0,"npz_decodes":0,"checkpoint_reads":0,"new_scientific_execution":0}
 save("POSTRUN_AUDIT_V1.json",report)
 print(json.dumps({"passed":len(checks),"total":len(checks),"files":len(list(out.iterdir())),"output":str(out)}))
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--frozen",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
 a=p.parse_args();main(a.root,a.frozen,a.out)

