"""Independent reception of saved outputs; no optimization or new policy evaluations."""
import hashlib,json,math,struct
from pathlib import Path
from fractions import Fraction as F
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"actual_one"
checks=0
def need(x,label):
 global checks
 checks+=1
 if not x:raise AssertionError(label)
def J(p):return json.loads(p.read_bytes())
def pin(p):
 b=p.read_bytes()
 return dict(name=p.name,path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest())
def rat(a):return F(int(a[0]),int(a[1]))
def f32(w):return F.from_float(struct.unpack("<f",w.to_bytes(4,"little"))[0])
def project(v):
 out=[]
 for a in range(5):
  row=v[22*a:22*a+22];s=sum(row[18:22])+v[110+a]
  out+=row[:16]+[s+row[16],s+(row[16]+row[17])/2]
 return out
def domain(v):
 return len(v)==90 and all(all(abs(x)<=4 for x in v[a*18:a*18+16]) and abs(v[a*18+16])<=24 and abs(2*v[a*18+17]-v[a*18+16])<=24 and abs(v[a*18+16]-v[a*18+17])<=4 for a in range(5))
manifest=J(OUT/"MANIFEST.json")
need({p.name for p in OUT.iterdir()}=={x["name"] for x in manifest["files"]}|{"MANIFEST.json"},"exact10")
pins=[]
for e in manifest["files"]:
 p=pin(OUT/e["name"]);need(all(p[k]==e[k] for k in ("name","bytes","sha256","git_blob")),"whole-byte manifest "+e["name"]);pins.append(p)
pins.append(pin(OUT/"MANIFEST.json"))
need(len(pins)==10 and sum(x["bytes"] for x in pins)==1420097,"all10 size")
obs=J(ROOT/"ROOT_EXECUTION_OBSERVATIONS.json");need(obs["original_launch"]["session_id"]==29963 and obs["terminal"]["exit_code"]==0,"original terminal")
outer=json.loads(obs["terminal"]["output"]);need(outer["publication_complete"] and outer["exit_code"]==0 and outer["files"]==10,"complete terminal")
spec=J(ROOT/"INPUT.json")
for name,p in {"source":spec["source"],**spec["files"]}.items():
 a=pin(Path(p["path"]));need(a["bytes"]==p["bytes"] and a["sha256"]==p["sha256"],"input postimage "+name)
result=J(OUT/"RESULT.json");receipt=J(OUT/"RECEIPT.json")
need(result["exit_code"]==receipt["exit_code"]==0 and receipt["inputs_before_after_verified"],"normal completion")
count=result["counts"];need(count==receipt["counts"]==outer["primary"]["counts"],"three counter copies")
for k,v in dict(SLSQP_entered=2,SLSQP_returned=2,callbacks=160,reference_pairs=6,gradient_records=8,exported_heads=27,RNE32_calls=3105,F32_domain_checks=3105,exact_lift_action_checks=135,Torch_actual_forward_calls=0,encoder_decoder_backbone_calls=0,exact_R_calls=0,project_imports=0).items():need(count[k]==v,"count "+k)
need(count["local_float_calls"]==64*count["cohorts"] and count["head_forward_calls"]==count["cohorts"]-54 and count["head_node_evaluations"]==72*count["head_forward_calls"] and count["batch_local_calls"]==2*(count["cohorts"]-6),"logical accounting")
g=J(OUT/"GRADIENT_CHECK.json");need(g["complete"] and g["six_reference_pairs_complete"] and len(g["fixed_scalar_batch_reference"])==6 and len(g["records"])==8,"all reference records")
references=[]
for r in g["fixed_scalar_batch_reference"]:
 need(len(r["scalar_gradient90"])==len(r["batch_gradient90"])==90 and len(r["all54_scalar_constraints"])==len(r["all54_batch_constraints"])==54,"reference shapes")
 a=[x for row in r["all64_scalar_values"] for x in row];b=[x for row in r["all64_batch_values"] for x in row];need(len(a)==len(b)==64,"64 node values")
 ve=max(abs(x-y) for x,y in zip(a,b));ge=max(abs(x-y) for x,y in zip(r["scalar_gradient90"],r["batch_gradient90"]));ce=max(abs(x-y) for x,y in zip(r["all54_scalar_constraints"],r["all54_batch_constraints"]))
 need(ve<=2e-12 and ge<=2e-11 and ce<=2e-12,"saved scalar batch tolerances")
 need(r["all4860_jacobian_entries_checked"] and len(r["jacobian54_row_max_absolute_errors"])==54 and max(r["jacobian54_row_max_absolute_errors"])==r["jacobian_max_absolute_error"]<=2e-11,"executed full Jacobian bound")
 references.append(dict(point_index=r["point_index"],profile=r["profile"],value_max_error=ve,gradient_max_error=ge,constraint_max_error=ce,executed_jacobian_max_error=r["jacobian_max_absolute_error"]))
for r in g["records"]:need(len(r["all54_absolute_errors"])==54 and max(r["all54_absolute_errors"])<=1e-7 and r["objective_absolute_error"]<=1e-7,"saved directional checks")
traces=J(OUT/"TRACE.json")["records"]
need(len(traces)==2 and len({t["initial_binary64_le_hex"] for t in traces})==1,"same two objective initial states")
need(all(t["entered"] and t["returned"] and t["nit"]==len(t["iterations"])==80 and t["status"]==9 and not t["success_flag"] for t in traces),"both reached fixed80; not solver convergence")
cr=J(OUT/"CANDIDATES.json")["result"];heads=cr["all27_exported_heads"];lifts=J(OUT/"LIFT_CHECK.json")["records"];laws=J(OUT/"NODE_LAWS.json")["records"];raw=(OUT/"HEADS.f32le").read_bytes()
need(len(heads)==len(lifts)==len(laws)==27 and len(raw)==12420,"all candidate representations")
for i,(h,l,n) in enumerate(zip(heads,lifts,laws)):
 b=raw[i*460:(i+1)*460];sha=hashlib.sha256(b).hexdigest()
 need(h["head_index"]==l["head_index"]==n["head_index"]==i and h["policy_f32le_sha256"]==l["policy_f32le_sha256"]==n["policy_f32le_sha256"]==sha,"candidate bytes")
 need(h["offset"]==l["policy_offset_in_HEADS_f32le"]==i*460,"offset")
 words=struct.unpack("<115I",b);exact=[rat(x) for x in l["exact115_before_RNE"]];decoded=[f32(w) for w in words]
 need(len(exact)==115 and all(abs(x)<=4 for x in exact+decoded),"box4")
 for x,z,w in zip(exact,decoded,words):
  if w&0x7fffffff==0:neighbors=(0x80000001,1)
  elif w&0x80000000:neighbors=(w+1,w-1)
  else:neighbors=(w-1,w+1)
  for neighbor in neighbors:
   e=abs(x-z);other=abs(x-f32(neighbor));need(e<=other and (e!=other or w&1==0),"independent adjacent-F32 nearest-even")
 pre=[rat(x) for x in l["theta90_exact_before_lift"]];post=[rat(x) for x in l["theta90_exact_from_final_F32"]]
 need(project(exact)==pre and project(decoded)==post and domain(pre) and domain(post),"exact lift and final shared domain")
 need(max(abs(x-z) for x,z in zip(exact,decoded))==rat(l["max_absolute_parameter_rounding_error"]),"exact rounding error")
 need(len(n["contexts"])==8 and not n["actual_Torch_or_original_model_forward"],"stored law scope")
 for c in n["contexts"]:
  need(len(c["p72_chunk"])==len(c["q72_chunk"])==9,"all9 nodes")
  for p,q in zip(c["p72_chunk"],c["q72_chunk"]):
   need(len(p)==len(q)==5 and abs(math.fsum(p)-1)<=1e-14 and abs(math.fsum(q)-1)<=1e-14,"recorded law normalization")
   need(all(abs(y-(1+11*x)/16)<=1e-15 for x,y in zip(p,q)),"recorded softened law")
 s=h["numeric_scores"];need(len(s["all32_original_margins"])==len(s["all24_guard_margins"])==8,"all context quality")
 need(all(len(row)==4 and row[0]==0 for row in s["all32_original_margins"]) and all(len(row)==3 for row in s["all24_guard_margins"]),"32 original and24 guard records")
 need(s["numeric_all32_pass"]==all(x>=0 for row in s["all32_original_margins"] for x in row) and s["numeric_all24_guard_pass"]==all(x>=0 for row in s["all24_guard_margins"] for x in row),"saved numerical feasibility")
def feasible(h):return h["numeric_scores"]["numeric_all32_pass"] and h["numeric_scores"]["numeric_all24_guard_pass"]
menus=cr["records"]
for r in menus:
 choices=[heads[0]]+[heads[i] for i in r["all13_head_indices"]];best=max((h for h in choices if feasible(h)),key=lambda h:h["numeric_scores"]["profiles"][r["training_profile"]]["global_mean"])
 need(best["head_index"]==r["numerically_selected_head_index"],"full menu selection")
a=heads[menus[0]["numerically_selected_head_index"]];b=max((heads[i] for i in [0]+menus[0]["all13_head_indices"] if feasible(heads[i])),key=lambda h:h["numeric_scores"]["profiles"]["implicit_cubic_q8over9"]["global_mean"]);c=heads[menus[1]["numerically_selected_head_index"]]
roles=[dict(role=role,head_index=h["head_index"],offset=h["offset"],bytes=460,sha256=h["policy_f32le_sha256"],numeric_NDU=h["numeric_scores"]["profiles"]["implicit_cubic_q8over9"]["global_mean"],strict_admission=False) for role,h in [("A_mean_recommendation",a),("B_best_NDU_among_mean_full_menu",b),("C_NDU_recommendation",c)]]
need([r["head_index"] for r in roles]==[2,2,15],"predeclared three roles including A=B")
normal=dict(schema="hepta.shared90-v2.root-full-reception.v1",complete=True,checks=checks,files=pins,total_bytes=sum(p["bytes"] for p in pins),input_postimages_equal=True,original_launch_chunk="ff408f",original_session=29963,normal_terminal_chunk="92d0bd",reference_summary=references,counts=count,solver_results=[{k:t[k] for k in ("profile","nit","status","success_flag","message","nfev","njev")} for t in traces],CPU_seconds=receipt["CPU_seconds"],wall_seconds=receipt["wall_seconds"],maxrss_bytes_linux=receipt["maxrss_bytes_linux"],fixed_strict_followup_roles=roles,same_bytes_for_A_B_do_not_remove_role=True,independent_nearest_even_words_checked=3105,all_final_parameter_box4_and_shared_projections_exact=True,saved_numeric_values_checked_without_new_solver_or_head_evaluation=True,new_strict_lower=None,actual_Torch_calls=0,encoder_decoder_backbone_calls=0,prior_strict_lower_unchanged=0.6269311477944751,prior_strict_upper_unchanged=0.6437827347073094)
out=ROOT/"ROOT_NORMAL.json";need(not out.exists(),"fresh reception");out.write_text(json.dumps(normal,ensure_ascii=False,indent=2)+"\n")
print(json.dumps(dict(normal=pin(out),checks=checks,roles=roles,CPU_seconds=receipt["CPU_seconds"],wall_seconds=receipt["wall_seconds"],complete=True),ensure_ascii=False))

