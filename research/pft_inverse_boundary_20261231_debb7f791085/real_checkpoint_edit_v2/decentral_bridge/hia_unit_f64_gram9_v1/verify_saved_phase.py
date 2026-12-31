import base64,hashlib,json,sys
from pathlib import Path
directory=Path(sys.argv[1]);p=json.loads((directory/"INPUT.private.json").read_bytes())
phase=p["phase"];h=p["status"]
if not(h["exit_code"]==0 and h["state"]=="succeeded" and h["output_complete"] and h["output_durable"] and h["terminal_publication_confirmed"] and not h["timed_out"]):raise ValueError("H terminal")
for stream in ("stdout","stderr"):
 if not p["logs"][stream]["eof"]:raise ValueError("incomplete H log")
cost=json.loads(p["logs"]["stdout"]["text"])
if cost["exit_code"]!=0 or not cost["supervisor_terminal_confirmed"] or not cost["children_cpu_seconds"]["complete_supervisor_cost"]:raise ValueError("observer terminal")
values={}
for kind in ("result","terminal"):
 r=p[kind];raw=base64.b64decode(r["data_base64"],validate=True)
 if len(raw)!=r["size"] or hashlib.sha256(raw).hexdigest()!=r["chunk_sha256"] or not r["eof"] or r["offset"]!=0:raise ValueError("binary read identity")
 values[kind]=json.loads(raw)
 (directory/(kind+".private.json")).write_bytes(raw)
r=values["result"];t=values["terminal"]
protocol_sha="6c508369bce379e29cb500d67df665c0c8e79ec7e532d2e988b67a94f7412279"
if any(x["protocol_sha256"]!=protocol_sha or x["phase"]!=phase for x in (r,t,cost)):raise ValueError("protocol or phase")
if (not t["terminal_confirmed"] or t["exit_code"]!=0 or t["unique_reap_returncode"]!=0 or t["timed_out"] or t["remaining_live_owned_members"] or t.get("supervisor_error") or t.get("cleanup_error")):raise ValueError("OS terminal")
if t["result_identity"]!={"bytes":p["result"]["size"],"sha256":p["result"]["chunk_sha256"]}:raise ValueError("result terminal binding")
process=r["process"]
if process["pid"]!=t["launched_pid"] or process["pid"]!=t["waitid_terminal"]["si_pid"] or process["observed_parent_pid"]!=process["expected_parent_pid"]:raise ValueError("process identity")
if len(process["affinity"])!=1 or process["nice"]!=15 or process["parent_death_signal"]!=9:raise ValueError("process constraints")
if process["limits"]!={k:p["protocol"]["phases"][phase][k] for k in ("CPU","AS","FSIZE","NOFILE","CORE")}:raise ValueError("actual rlimit")
expected={"prepare":("UNIT_F64_GRAM9_FIXTURES_PREPARED_NOT_NATIVE",0),"build":("UNIT_F64_GRAM9_HOSTED_DIRECT_NATIVE_BUILT_NOT_EXECUTED",0),"qualify":("UNIT_F64_GRAM9_FINITE_NATIVE_QUALIFICATION_PASSED",66),"actual":("UNIT_F64_GRAM9_ACTUAL_PAIRED_COST_COMPLETE",10)}
if (r["status"],r["native_invocations"])!=expected[phase]:raise ValueError("phase success count")
if phase=="prepare" and (r["synthetic_direct_bigint_Gram_evaluations"]!=24 or r["valid_cases"]!=24 or r["external_refusals"]!=42):raise ValueError("prepare counts")
if phase=="build":
 b=r["build"]
 if b["status"]!="native_emitted_not_executed" or b["exports"]!=["pft_unit_f64_gram9"] or b["binary_inventory"]["unresolved_imports"]!=["abort"]:raise ValueError("new build export identity")
 o=r["actual_byte_wrapper_owner"]
 if o["before"]!=o["after"] or not all(o["call_counts"].get(n,0)>0 for n in ("normalize_exports","emit_wrapper","_reference_normalize_exports","_reference_emit_wrapper")):raise ValueError("actual wrapper owner")
if phase=="qualify":
 if len(r["cases"])!=66 or not all(x["pass"] for x in r["cases"]) or len(r["host_refusals"])!=20 or not all(x["rejected"] for x in r["host_refusals"]):raise ValueError("finite qualification")
if phase=="actual":
 if r["direct_bigint_Gram_evaluations"]!=20 or len(r["parents"])!=2:raise ValueError("actual counts")
 for parent in r["parents"]:
  if len(parent["samples"])!=12 or len(parent["warmups"])!=3 or not all(x["pass"] for x in parent["samples"]) or parent["native_calls_including_warmup"]!=5:raise ValueError("actual paired samples")
out={"phase":phase,"status":"INDEPENDENT_TRANSPORT_AND_TERMINAL_GATE_PASSED","result_sha256":p["result"]["chunk_sha256"],"terminal_sha256":p["terminal"]["chunk_sha256"],"H_job_id":h["job_id"],"result_status":r["status"],"native_invocations":r["native_invocations"],"new_scientific_evaluations_by_this_check":0}
(directory/"GATE.json").write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print(json.dumps(out))
