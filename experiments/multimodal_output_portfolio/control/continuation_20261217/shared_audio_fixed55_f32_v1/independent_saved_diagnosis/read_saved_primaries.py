"""Pure saved-primary arithmetic; no model or scientific program imports."""
import json,hashlib,pathlib,resource,signal,time
from fractions import Fraction as F
ROOT=pathlib.Path("/workspace/scratch/722d298732ac/.audit_tmp/shared_audio_fixed55_f32_v1/actual_primary_root/run_01")
OUT=pathlib.Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/fixed55_saved_diagnosis_v1")
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
signal.alarm(20);started=time.monotonic();checks=[]
def ck(s,x):
 checks.append({"name":s,"passed":bool(x)})
 if not x:raise ValueError(s)
def rat(v):
 if isinstance(v,dict):v=[v["numerator"],v["denominator"]]
 assert isinstance(v,list) and len(v)==2 and int(v[1])>0
 return F(int(v[0]),int(v[1]))
def pair(q):return [str(q.numerator),str(q.denominator)]
def show(q):return {"exact":pair(q),"approx":float(q),"sign":(q>0)-(q<0)}
names=["decision.json","verification.json","development_observation.json","quality_measures.json","head2_bias_changes.json","ARTIFACT_MANIFEST.json","process_receipt.json"]
raw={n:(ROOT/n).read_bytes() for n in names};obj={n:json.loads(b) for n,b in raw.items()}
pins={n:{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"computed_git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()} for n,b in raw.items()}
D,V,E,Q,B,M,R=[obj[n] for n in names]
mp={x["name"]:x for x in M["files"]}
ck("complete science manifest87",M["complete"] and len(mp)==len(M["files"])==86 and M["expected_success_file_count_including_manifest"]==87)
for n in names:
 if n!="ARTIFACT_MANIFEST.json":ck("manifest "+n,len(raw[n])==mp[n]["bytes"] and pins[n]["sha256"]==mp[n]["sha256"])
ck("all candidate identities",D["candidate"]==D["retained"]==V["current_accepted_functional_model_after"]==E["retained_functional_model"])
ck("old checkpoint677d",D["incumbent"]["checkpoint_sha256"]==B["old_sha256"]=="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8")
ck("new checkpoint583913",D["candidate"]["checkpoint_sha256"]==B["candidate_sha256"]==V["candidate_checkpoint_sha256"]=="583913b24b215bbd8e1ddf2d618f58926f23b46d60dfb6ff3b0f85ff276496d5")
ck("recorded complete commit",D["committed"] and V["complete"] and V["program_exit_code"]==0 and R["complete"] and R["program_exit_code"]==0)
ck("no dev selection or deployment",not D["deployment_accepted"] and not D["development_used_for_selection"] and not E["used_to_change_candidate_or_thresholds"] and E["selection_complete_before_any_development_payload_read"])
def leafcounts(rows):
 assert len(rows)==9 and all(len(r)==5 and sum(r)==16 and all(type(k)is int and k>=1 for k in r) for r in rows)
 k=rows[0];out=[64*k[4]]
 for j in range(8):
  e=rows[j+1];ka=k[j//2];out.append(2*ka*e[4])
  for b in range(4):out.extend([ka*e[b],ka*e[b]])
 assert len(out)==73 and sum(out)==1024
 return out
def cohort(label,old,new):
 ck(label+"eight contexts",len(old["contexts"])==len(new["contexts"])==8);rows=[]
 for x,y in zip(old["contexts"],new["contexts"]):
  vid=x["video_id"];ck(label+"context targets "+vid,vid==y["video_id"] and x["targets_sha256"]==y["targets_sha256"])
  mu=[rat(b)-rat(a) for a,b in zip(x["fixed_mu_quality"],y["fixed_mu_quality"])]
  law=[rat(b)-rat(a) for a,b in zip(x["policy_weighted_quality"],y["policy_weighted_quality"])]
  er=rat(y["expected_reward"])-rat(x["expected_reward"]);fee=rat(y["expected_fee"])-rat(x["expected_fee"])
  ck(label+"same73law "+vid,leafcounts(x["all_node_counts"])==leafcounts(y["all_node_counts"]) and x["all_node_counts"]==y["all_node_counts"])
  ck(label+"same fee and no failure "+vid,fee==0 and x["incomplete_mass"]==y["incomplete_mass"]==0)
  ck(label+"non audio means same "+vid,all(mu[m]==law[m]==0 for m in [0,1,3]))
  ck(label+"mean reward audio eighth "+vid,er==law[2]/8)
  rows.append({"video_id":vid,"uniform_audio":show(mu[2]),"ownlaw_audio":show(law[2]),"ownlaw_minus_uniform_audio":show(law[2]-mu[2]),"mean_reward":show(er),"fee":pair(fee),"counts_unchanged":True,"count_patterns":sorted({tuple(r) for r in x["all_node_counts"]})})
 for t in [old,new]:
  for field in ["fixed_mu_quality","policy_weighted_quality"]:
   for m in range(4):ck(label+"mean aggregation "+field+str(m),rat(t[field][m])==sum((rat(c[field][m]) for c in t["contexts"]),F())/8)
  for field in ["expected_fee","expected_reward"]:ck(label+"mean aggregation "+field,rat(t[field])==sum((rat(c[field]) for c in t["contexts"]),F())/8)
 agg={k:show(rat(new[f][m])-rat(old[f][m])) for k,f,m in [("uniform_audio","fixed_mu_quality",2),("ownlaw_audio","policy_weighted_quality",2)]}
 agg["mean_reward"]=show(rat(new["expected_reward"])-rat(old["expected_reward"]))
 return {"contexts":rows,"aggregate":agg,"negative_uniform":[r["video_id"] for r in rows if r["uniform_audio"]["sign"]<0],"negative_ownlaw":[r["video_id"] for r in rows if r["ownlaw_audio"]["sign"]<0],"opposite_sign":[r["video_id"] for r in rows if r["uniform_audio"]["sign"]*r["ownlaw_audio"]["sign"]<0]}
train=cohort("train",Q["baseline"],Q["candidate"])
dev=cohort("dev",E["original_accepted"],E["retained"])
for label,hist,row in [("train",Q["historical_uniform_strict_B"],train),("dev",E["uniform_content_comparison"],dev)]:
 ck(label+"original uniform gate",rat(hist["quality_gain"][2])==rat(row["aggregate"]["uniform_audio"]["exact"]) and not hist["content_gate_passed"])
floor_summary={}
for label,g,co in [("baseline",Q["current677d_baseline_floor_gate"],Q["baseline"]),("candidate",Q["candidate_actual_law_floor_gate"],Q["candidate"])]:
 by={c["video_id"]:c for c in co["contexts"]};res=[]
 ck(label+"32 floor rows",len(g["rows"])==32 and len({(r["video_id"],r["modality"]) for r in g["rows"]})==32)
 for r in g["rows"]:
  val=rat(by[r["video_id"]]["policy_weighted_quality"][r["modality"]]);floor=rat(r["floor"]);diff=val-floor
  ck(label+"floor exact "+r["video_id"]+str(r["modality"]),val==rat(r["candidate"]) and diff==rat(r["difference"]) and r["passed"]==(diff>=0))
  res.append(diff)
 ck(label+"floor aggregate",g["passed"]==all(x>=0 for x in res))
 floor_summary[label]={"positive":sum(x>0 for x in res),"zero":sum(x==0 for x in res),"negative":sum(x<0 for x in res)}
ck("decision floor same",D["conditional32_floor"]==Q["candidate_actual_law_floor_gate"])
oldlo,oldhi=[rat(E["original_interval"]["ce_interval"][s]) for s in ["lower","upper"]]
newlo,newhi=[rat(E["retained_interval"]["ce_interval"][s]) for s in ["lower","upper"]]
qdlo,qdhi=newlo-oldhi,newhi-oldlo
de={"quantized_lower":qdlo,"quantized_upper":qdhi,"unquantized_lower":qdlo-F(1,1<<32),"unquantized_upper":qdhi+F(1,1<<32)}
for k,x in de.items():ck("dev interval difference "+k,rat(E["difference"][k])==x)
ck("strict negative dev interval",de["unquantized_upper"]<0)
trlo=rat(D["strict_CE"]["new_minus_old_quantized_ce_lower"]);trtrue=rat(D["strict_CE"]["unquantized_ce_gain_lower"])
ck("train strict CE margin",trlo-F(1,1<<32)==trtrue and trtrue>0 and D["strict_CE"]["strictly_accepted"])
def intword(h):
 u=int.from_bytes(bytes.fromhex(h),"little");s=-1 if u>>31 else 1;e=(u>>23)&255;m=u&((1<<23)-1)
 assert e!=255
 return s*(m if e==0 else ((1<<23)+m)<<(e-1))
ns=sum((intword(r["new_f32_hex"])-intword(r["old_f32_hex"]))**2 for r in B["rows"])
ck("110 actual changed words",len(B["rows"])==B["changed_F32_words"]==110 and len({r["byte_offset"] for r in B["rows"]})==110 and all(r["old_f32_hex"]!=r["new_f32_hex"] for r in B["rows"]))
ck("reported exact norm",ns==int(B["squared_norm_integer"]) and B["squared_norm_scale_exponent"]==-298)
ck("fixed55 no inverse queries",D["realized_pairs"]==V["realized_pairs"]==55 and V["inverse_calls"]==0 and not V["new_inverse_search_performed"])
ck("policy frozen record",V["all_115_policy_words_unchanged"] and V["all_non_head2_b_words_unchanged"] and B["all_other_parameter_bytes_unchanged"])
for n in names:ck("primary bytes remain "+n,(ROOT/n).read_bytes()==raw[n])
report={"schema":"hepta.fixed55.saved-primary-diagnosis.v1","status":"SAVED_DATA_ONLY","passed":True,"inputs":pins,"complete87_originals_received_claimed":False,"normal_terminal_independently_read":False,"primary_manifest_verified":True,"checks":checks,"train":train,"development":dev,"original_floor32":floor_summary,"train_strict_CE_gain_lower":show(trtrue),"development_CE_difference":{k:show(x) for k,x in de.items()},"current_checkpoint":B["old_sha256"],"candidate_checkpoint":B["candidate_sha256"],"realized_D_min_reported":V["realized_D_min"],"negative_occurrence_count_fixed55_independently_recomputed":None,"historical_19_negative_occurrences_transferred_to55":False,"parameter_norm_squared":show(F(ns,1<<298)),"all_policy_counts_unchanged_in_saved_metrics":True,"per_context_CE_recomputed":False,"all_raw_payload_or_states_compared":False,"quality_target_rescored":False,"new_model_optimizer_exp_log_random_remote_calls":0,"reader_wall_before_publication":time.monotonic()-started}
OUT.mkdir(parents=True,exist_ok=True);result=(json.dumps(report,sort_keys=True,separators=(",",":"))+"\n").encode()
assert len(result)<2<<20
with (OUT/"PRIMARY_DATA_REVIEW.json").open("xb") as f:f.write(result)
print(json.dumps({"passed":True,"checks":len(checks),"train":train,"development":dev,"train_CE_lower":show(trtrue),"dev_CE":{k:show(x) for k,x in de.items()},"floor_summary":floor_summary,"bytes":len(result),"sha256":hashlib.sha256(result).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(result)).encode()+b"\0"+result).hexdigest()},separators=(",",":")))
