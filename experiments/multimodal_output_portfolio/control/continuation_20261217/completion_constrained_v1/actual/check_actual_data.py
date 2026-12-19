import hashlib,json,pathlib
from fractions import Fraction as F
r=pathlib.Path("/workspace/scratch/722d298732ac/ndu_data_checks")
v=json.loads((r/"completion_verification.json").read_bytes()); m=json.loads((r/"completion_manifest.json").read_bytes())["files"]; p=json.loads((r/"completion_parent.json").read_bytes())
checks=[]; rows=[]; out=r/"completion_reconstructed_originals"; out.mkdir(exist_ok=True)
def ck(ok,n):
 if not ok: raise ValueError(n)
 checks.append(n)
def q(x): return F(int(x[0]),int(x[1]))
def keep(n,b,origin):
 e=m[n]; ck(len(b)==e["bytes"] and hashlib.sha256(b).hexdigest()==e["sha256"],"raw "+n)
 f=out/n; f.parent.mkdir(parents=True,exist_ok=True); f.write_bytes(b); rows.append(dict(name=n,origin=origin,**e))
ck(p["passed"] and p["child_result"]["child_files"]==485 and len(m)==489,"parent schedule")
ck(hashlib.sha256((r/"completion_verification.json").read_bytes()).hexdigest()==p["child_result"]["verification"]["sha256"],"verification binding")
ck(hashlib.sha256((r/"completion_parent.json").read_bytes()).hexdigest()==m["parent_receipt.json"]["sha256"],"parent binding")
for z in v["rounds"]:
 g=z["content_gate"]
 ck(g["context_ids"]==["P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105"],"train cohort")
 for j in range(4): ck(q(g["quality_after"][j])-q(g["quality_before"][j])==q(g["quality_gain"][j]),"gain")
 ck(q(g["quality_gain"][0])==0 and g["candidate_incomplete_path_count"]==0,"zero text complete")
 ck(g["content_gate_passed"] is False and z["ndu_and_content_passed"] is False,"content hold")
 ck(z["gate"]["strictly_accepted"] is True and q(z["gate"]["new_minus_old_quantized_ce_lower"])>F(1,2**32),"CE pass")
 ck(z["committed"]==(z["arm"]=="joint_ungated"),"commit")
 keep("calculation/"+z["arm"]+"/round_%02d/decision.json"%z["round"],(json.dumps(z,sort_keys=True,separators=(",",":"))+"\n").encode(),"complete verification and original canonical writer; full SHA equality")
for arm in ["joint_gated","joint_ungated","static_gated","factorized_gated"]:
 for i,c in enumerate([127,503,503,36288,7,96,9,19]): keep("calculation/"+arm+"/representatives/packet_%02d/text.txt"%i,chr(c).encode(),"previously received strict UTF8 scalar; full SHA equality")
for c in v["comparisons"]:
 ck(q(c["evaluation_content_before"]["quality_means"][0])==q(c["evaluation_content_after"]["quality_means"][0])==0,"eval text zero")
 ck(c["evaluation_content_used_for_selection"] is False,"eval no selection")
last=[z for z in v["rounds"] if z["arm"]=="joint_ungated" and z["round"]==4][0]
ck(q(last["content_gate"]["quality_gain"][2])<0,"last audio negative")
o={"schema":"hepta.completion-actual-root-data-checks.v1","checks":checks,"check_count":len(checks),"all_passed":True,"normal_job":"1a28d6921e7-774e-7d8d","normal_state":"succeeded","normal_exit_code":0,"files_declared":490,"bytes_declared":sum(x["bytes"] for x in m.values())+(r/"completion_manifest.json").stat().st_size,"gated_hold":12,"ungated_commit":4,"reconstructed_exact_originals":rows,"all_counterfactual_payloads_independently_rescored":False,"all_490_originals_locally_received":False,"candidate_execution_here":False,"loss_of_transient_transport_metadata_preserved":True}
(r/"completion_ROOT_DATA_CHECKS.json").write_text(json.dumps(o,indent=2)+"\n")
print(json.dumps({"checks":len(checks),"small_originals":len(rows),"bytes_declared":o["bytes_declared"]}))
