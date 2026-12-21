from pathlib import Path
import json,hashlib,shlex,stat
base=Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
package=base/"full_theta_phase1_signed_kappa_receiver_v1"
checks=0
def need(ok,label):
 global checks
 checks+=1
 if not ok: raise ValueError(label)
def pin(data):
 return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
ib=(package/"PREFIX_INPUT.json").read_bytes()
pb=(package/"PREFIX_PROCESS.json").read_bytes()
spec=json.loads(ib);process=json.loads(pb)
need(pin(ib)["sha256"]=="130424db8c84caa61386531b9708c19bc9143e26be8c1c3dc6d84ce087266446","fixed peer input")
need(process["input"]=={"path":str(package/"PREFIX_INPUT.json"),**pin(ib)},"process complete input pin")
need(process["source"]==spec["receiver_source"],"source identity in input/process")
need(process["budget"]==spec["budget"],"complete matching budget")
need(process["request"]["workdir"]=="/" and process["request"]["login"] is False,"local cwd/login contract")
need(shlex.split(process["request"]["cmd"])==[process["observed_local_interpreter"]["path"],"-I","-B",spec["receiver_source"]["path"],"--input",str(package/"PREFIX_INPUT.json"),"--input-sha256",pin(ib)["sha256"]],"one exact data-only command, not executed")
root=Path(spec["actual_root"]);out=Path(spec["output_root"])
need(root.is_absolute() and root.resolve()==root and out.is_absolute() and out.resolve()==out,"canonical independent roots")
need(root not in out.parents and out not in root.parents and root!=out,"separate prefix and receiver namespaces")
need(not out.exists(),"receiver output currently absent; no launch")
items=[("receiver_input",{"path":str(package/"PREFIX_INPUT.json"),**pin(ib)}),("receiver_source",spec["receiver_source"]),("scientific_input",spec["scientific_input"]),("native_binding",spec["native_binding"]),("terminal",spec["terminal"]),("transport",spec["transport"])]
items += [("source:"+k,v) for k,v in spec["scientific_sources"].items()]
items += [("actual:"+k,v) for k,v in spec["actual_files"].items()]
need(len(items)==27 and len({p["path"] for _,p in items})==27,"27 unique readonly dependencies")
records=[];cache={}
for name,p in items:
 path=Path(p["path"]);st=path.lstat()
 need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(st.st_mode),"regular canonical dependency:"+name)
 raw=path.read_bytes();observed=pin(raw)
 need(all(observed[k]==p[k] for k in ("bytes","sha256","git_blob")),"complete dependency pin:"+name)
 cache[name]=raw
 records.append({"name":name,"path":str(path),**observed})
need({p.name for p in root.iterdir()}==set(spec["actual_files"]) and len(list(root.iterdir()))==9,"physical nine-file closure")
terminal_outer=json.loads(cache["terminal"]);terminal=json.loads(terminal_outer["content"][0]["text"])
transport=json.loads(cache["transport"])
need(terminal["job_id"]==transport["job_id"]==process["original_job"],"same original job")
need(terminal["exit_code"]==process["original_exit_code"]==transport["original_exit_code"]==1,"preserved exit1")
actual={name:json.loads(raw) for name,raw in cache.items() if name.startswith("actual:")}
manifest=actual["actual:ARTIFACT_MANIFEST.json"];progress=actual["actual:PROGRESS_FINAL.json"]
proposal=progress["proposal_progress"];reuse=proposal["native_reuse"]
summary={"progress_top_keys":list(progress),"proposal_keys":list(proposal),"stage":proposal["stage"],"row":proposal["row"],"completed_basis_records":len(proposal["l2_basis_records"]),"basis_row_keys":list(proposal["l2_basis_records"][0]),"functional_keys":list(proposal["fixed_norm_functional_contract"]),"functional_records":len(proposal["fixed_norm_functional_contract"]["records"]),"reuse_keys":list(reuse),"reuse_validation":reuse["validation"],"bank_keys":list(actual["actual:BANK_TRAIN.json"]),"floor_keys":list(actual["actual:ORIGINAL_TRAIN_FLOORS.json"]),"anchor_keys":list(actual["actual:ANCHOR_ADMISSION.json"]),"baseline_keys":list(actual["actual:BASELINE_PHASEI_STATUS.json"]),"quality_keys":list(actual["actual:BASELINE_PHASEI_STATUS.json"]["quality"]),"quality_first_row_keys":list(actual["actual:BASELINE_PHASEI_STATUS.json"]["quality"]["rows"][0])}
for record in records:
 need(pin(Path(record["path"]).read_bytes())=={k:record[k] for k in ("bytes","sha256","git_blob")},"metadata read postimage:"+record["name"])
need((package/"PREFIX_PROCESS.json").read_bytes()==pb,"process postimage")
result={"schema":"signed-kappa-prefix-peer-metadata-preflight.v1","normal":True,"checks":checks,"source_execution":False,"receiver_executed":False,"dependency_count":27,"one_pass_input_bytes":sum(r["bytes"] for r in records),"expected_receiver_two_pass_bytes_from_contract":2*sum(r["bytes"] for r in records),"receiver_source":spec["receiver_source"],"input_pin":pin(ib),"process_pin":pin(pb),"output_absent":True,"original_terminal":terminal_outer,"original_transport":transport,"actual_prefix_schema_observations_only":summary,"dependencies":records,"norm_bin_arithmetic_or_shape_validation_performed":False,"model_or_solver_calls":0}
print(json.dumps(result,ensure_ascii=False))

