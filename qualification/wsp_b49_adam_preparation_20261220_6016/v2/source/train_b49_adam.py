"""Fixed-final-iterate gradient-training comparator; source is not execution authority."""
import hashlib,json,math,os,resource,struct,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
KEY="wsp601614-protected2271-adam-b49-20261220-v1"
N=2288;P=2271;STEPS=1000
CPU0=time.process_time();WALL0=time.monotonic();OUTPUT_BYTES=0
COUNTS={"loss_evaluations":0,"analytic_gradient_evaluations":0,"adam_updates_completed":0,
 "projection_calls":0,"projection_norm_evaluations":0,"projection_bisection_iterations":0,
 "projection_preflight_norm_evaluations":0,
 "training_logit_matrix_products":0,"training_gradient_matrix_products":0,
 "training_sigmoid_elements":0,"training_softmax_exp_elements":0,
 "candidate_checkpoints_created":0,"exact_geometry_checks":0,
 "baseline_actual_heads_started":0,"baseline_actual_heads_completed":0,
 "candidate_actual_heads_started":0,"candidate_actual_heads_completed":0,
 "actual_scalar_sigmoids":0,"protected_comparisons":0,"actual_F32_lift_words_verified":0,
 "baseline_argmax_comparisons":0,"candidate_argmax_comparisons":0,
 "baseline_target_comparisons":0,"candidate_target_comparisons":0,"body_tanh_represent_DP_calls":0,
 "neural_autograd_calls":0,"solver_calls":0,"new_labels":0,"OOS_calls":0}
COST={k:{"cpu_seconds":0.,"wall_seconds":0.} for k in
      ("validation","objective_and_gradient","adam_arithmetic","projection","final_geometry","paired_actual_heads")}
def need(value,message):
 if not value:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def budget():
 need(time.process_time()-CPU0<40 and time.monotonic()-WALL0<55,"fixed CPU40/wall55 internal boundary")
def tick():return time.process_time(),time.monotonic()
def add_cost(name,start):
 COST[name]["cpu_seconds"]+=time.process_time()-start[0];COST[name]["wall_seconds"]+=time.monotonic()-start[1]
def blob(path,raw):
 global OUTPUT_BYTES
 cap=8388608 if path.name=="RESULT.json" else 8257536
 need(len(raw)<=(131072 if path.name=="RESULT.json" else 4194304) and OUTPUT_BYTES+len(raw)<=cap,"output bounds")
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 OUTPUT_BYTES+=len(raw);return {"path":path.name,"bytes":len(raw),"sha256":sha(raw)}
def save(path,value):
 return blob(path,(json.dumps(clean(value),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode())
def jsonl(path,rows):
 return blob(path,b"".join((json.dumps(clean(x),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode() for x in rows))
def pinned(root,item):
 need(Path(item["name"]).name==item["name"] and item["name"] not in (".",".."),"input leaf")
 p=root/item["name"];need(not p.is_symlink() and p.is_file() and p.stat().st_nlink==1,"regular one-link input")
 raw=p.read_bytes();need(len(raw)==item["bytes"]<=4194304 and sha(raw)==item["sha256"],"original pin "+item["name"])
 return raw
def load_data(root,protocol):
 d={k:pinned(root,v) for k,v in protocol["files"].items()}
 need(len(d)==12 and sum(map(len,d.values()))==1413283,"original twelve data inputs")
 return d
def fraction_float(value):return F.from_float(float(value))
def downward(value):
 x=float(value)
 if fraction_float(x)>value:x=math.nextafter(x,-math.inf)
 need(fraction_float(x)<=value,"downward binary64")
 return x
def upward(value):
 x=float(value)
 if fraction_float(x)<value:x=math.nextafter(x,math.inf)
 need(fraction_float(x)>=value,"upward binary64")
 return x
def geometry(head,ref):
 qcost=sum(((a-b)**2 for row,rr in zip(head[:3],ref[:3]) for a,b in zip(row,rr)),F(0))
 c=ref[3];b0=head[3];r2=F(16)-qcost;l=tuple(x-F(1,2) for x in b0);u=tuple(x+F(1,2) for x in b0)
 nearest=tuple(min(max(x,lo),hi) for x,lo,hi in zip(c,l,u));f0=sum(((x-y)**2 for x,y in zip(nearest,c)),F(0))
 baseline=qcost+sum(((x-y)**2 for x,y in zip(b0,c)),F(0));COUNTS["exact_geometry_checks"]+=1
 return {"fixed_Q147_cost":qcost,"r2":r2,"c":c,"b0":b0,"l":l,"u":u,"nearest":nearest,
         "f0":f0,"baseline_full196_norm2":baseline,"box_ball_nonempty":r2>=f0,
         "baseline_exact_feasible":baseline<=16,"degenerate_unique_point":r2==f0}

class Projector:
 def __init__(self,np,g):
  self.np=np;self.g=g;self.c=np.array([float(x) for x in g["c"]],dtype=np.float64)
  self.lo=np.array([upward(x) for x in g["l"]],dtype=np.float64)
  self.hi=np.array([downward(x) for x in g["u"]],dtype=np.float64)
  self.r2=downward(g["r2"]);self.x0=np.clip(self.c,self.lo,self.hi)
  need(bool(np.all(self.lo<=self.hi)) and self.r2>=0,"representable box/radius")
  d=self.x0-self.c
  COUNTS["projection_preflight_norm_evaluations"]+=1
  need(float(np.dot(d,d))<=self.r2 or g["degenerate_unique_point"],"floating minimum-radius preflight")
  if g["degenerate_unique_point"]:
   need(tuple(fraction_float(x) for x in self.x0)==g["nearest"],"unique feasible point exactly F64 representable")
 def norm(self,x):
  COUNTS["projection_norm_evaluations"]+=1
  d=x-self.c;v=float(self.np.dot(d,d));need(math.isfinite(v),"finite projection norm")
  return v
 def __call__(self,v):
  started=tick();COUNTS["projection_calls"]+=1;np=self.np
  need(v.shape==(49,) and bool(np.all(np.isfinite(v))),"finite Adam proposal")
  if self.g["degenerate_unique_point"]:
   result=self.x0.copy()
  else:
   proposed=np.clip(v,self.lo,self.hi)
   if self.norm(proposed)<=self.r2:result=proposed
   else:
    left=0.;right=1.;result=self.x0.copy();delta=v-self.c
    for unused in range(64):
     middle=(left+right)/2;candidate=np.clip(self.c+middle*delta,self.lo,self.hi)
     COUNTS["projection_bisection_iterations"]+=1
     if self.norm(candidate)<=self.r2:left=middle;result=candidate
     else:right=middle
  need(bool(np.all(np.isfinite(result))) and bool(np.all(result>=self.lo)) and bool(np.all(result<=self.hi)),"finite projected box")
  add_cost("projection",started);return result

def objective(np,b,H,Q03,mask,labels,with_gradient):
 started=tick();budget();COUNTS["loss_evaluations"]+=1
 z=H@b;COUNTS["training_logit_matrix_products"]+=1
 probability=1/(1+np.exp(-np.clip(z,-700,700)))
 COUNTS["training_sigmoid_elements"]+=P
 scores=np.empty((P,6),dtype=np.float64);scores[:,:4]=Q03
 scores[:,4]=1-2*probability;scores[:,5]=2*probability-1
 legal=np.where(mask,scores,-np.inf);maximum=np.max(legal,axis=1)
 exp_scores=np.exp(legal-maximum[:,None]);COUNTS["training_softmax_exp_elements"]+=P*6
 normalizer=np.sum(exp_scores,axis=1);soft=exp_scores/normalizer[:,None]
 loss=float(np.mean(np.log(normalizer)+maximum-scores[np.arange(P),labels]))
 need(math.isfinite(loss) and bool(np.all(np.isfinite(probability))) and bool(np.all(normalizer>0)),"finite masked CE")
 gradient=None
 if with_gradient:
  dz=2*probability*(1-probability)*((soft[:,5]-(labels==5))-(soft[:,4]-(labels==4)))
  dz*=((-700<z)&(z<700));gradient=(H.T@dz)/P
  COUNTS["analytic_gradient_evaluations"]+=1;COUNTS["training_gradient_matrix_products"]+=1
  need(gradient.shape==(49,) and bool(np.all(np.isfinite(gradient))),"finite analytic gradient")
 add_cost("objective_and_gradient",started);return loss,gradient

def train(np,d,g,selection,out):
 H48=np.frombuffer(d["H2288"],dtype="<f8").reshape(N,48)
 old=np.frombuffer(d["BASELINE_Q6"],dtype="<f8").reshape(N,6)
 selected=np.array(selection["selected_positions"],dtype=np.int64)
 H=np.concatenate((H48[selected],np.ones((P,1),dtype=np.float64)),axis=1)
 Q03=old[selected,:4].copy();mask=np.frombuffer(d["MASKS"],dtype=np.uint8).reshape(N,6)[selected].astype(bool)
 labels=np.frombuffer(d["LABELS"],dtype=np.uint8)[selected].astype(np.int64)
 need(H.shape==(P,49) and H.flags.c_contiguous and int(np.sum(mask))==9786,"fixed training layout/legal elements")
 b=np.array([float(x) for x in g["b0"]],dtype=np.float64);m=np.zeros(49);v=np.zeros(49)
 projector=Projector(np,g)
 save(out/"TRAINING_STARTED.json",{"steps":STEPS,"selected_count":P,"input_selection_sha256":sha(d["SELECTION"]),
 "gradient_method":"analytic_masked_action_CE","frozen_final_iterate_only":True,"candidates_created":0})
 trace=[]
 for step in range(1,STEPS+1):
  loss,gradient=objective(np,b,H,Q03,mask,labels,True)
  started=tick();m=.9*m+.1*gradient;v=.999*v+.001*(gradient*gradient)
  proposal=b-.001*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
  need(bool(np.all(np.isfinite(proposal))),"finite Adam update")
  add_cost("adam_arithmetic",started);b=projector(proposal);COUNTS["adam_updates_completed"]+=1;budget()
  trace.append({"step":step,"loss_before_update":loss})
  if step==1 or step%100==0:
   save(out/("STEP_%04d_COMPLETED.json"%step),{"step_completed":step,"counts":dict(COUNTS),
    "cpu_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,"candidate_checkpoint_created":False})
   print(json.dumps({"adam_step_completed":step,"counts":COUNTS,"checkpoint_created":False},sort_keys=True),flush=True)
 loss,_=objective(np,b,H,Q03,mask,labels,False)
 trace.append({"final_iterate":STEPS,"final_loss":loss});jsonl(out/"TRAINING_TRACE.jsonl",trace)
 blob(out/"FINAL_UNROUNDED_B49.f64le",b.astype("<f8",copy=False).tobytes())
 need(COUNTS["adam_updates_completed"]==STEPS and COUNTS["analytic_gradient_evaluations"]==STEPS
 and COUNTS["loss_evaluations"]==STEPS+1 and COUNTS["projection_calls"]==STEPS
 and COUNTS["projection_norm_evaluations"]<=65000,"fixed completed training budget")
 return b,{"initial_loss_at_original_BP4_saved_Q_surrogate":trace[0]["loss_before_update"],"final_unrounded_training_loss":loss,
 "final_iterate":STEPS,"trained_state_count":P,"gradient_training":True,"trajectory_exact_domain_qualification":False}

def final_geometry(d,b,head,ref,out):
 started=tick();budget();exact=tuple(fraction_float(x) for x in b)
 candidate,stored=patch_b49(d["BP4"],exact);pin=blob(out/"B49_ADAM_FINAL.safetensors",candidate)
 COUNTS["candidate_checkpoints_created"]+=1
 reread,words=tensors(candidate)
 need(reread[:3]==head[:3] and reread[3]==stored,"unchanged Q147 and stored B49")
 norm2=sum(((x-y)**2 for row,rr in zip(reread,ref) for x,y in zip(row,rr)),F(0))
 delta=tuple(x-y for x,y in zip(stored,head[3]));eta=max(map(abs,delta))
 raw_norm2=sum(((x-y)**2 for row,rr in zip(head[:3],ref[:3]) for x,y in zip(row,rr)),F(0))
 raw_norm2+=sum(((x-y)**2 for x,y in zip(exact,ref[3])),F(0))
 raw_eta=max(abs(x-y) for x,y in zip(exact,head[3]));COUNTS["exact_geometry_checks"]+=1
 result={"candidate":pin,"full196_original_R_norm2":norm2,"stored_delta_Linf":eta,
 "R4_pass":norm2<=16,"eta_half_pass":eta<=F(1,2),"non_B_bytes_unchanged":True,
 "unrounded_final_exact_norm2":raw_norm2,"unrounded_final_exact_delta_Linf":raw_eta,
 "unrounded_final_exact_domain_pass":raw_norm2<=16 and raw_eta<=F(1,2),
 "trajectory_exact_domain_qualified":False,"stored_B49":stored,
 "RN32_errors":tuple(x-y for x,y in zip(stored,exact)),"direct_rational_RN32_once":True}
 result["stored_geometry_pass"]=bool(result["R4_pass"] and result["eta_half_pass"])
 save(out/"FINAL_EXACT_GEOMETRY.json",result);add_cost("final_geometry",started)
 return candidate,result

def ieee_hex(value):return struct.pack("<d",float(value)).hex()
def actual_head(np,w2,b2,h,legal,target,arm):
 COUNTS[arm+"_actual_heads_started"]+=1
 out=w2@h+b2
 probability=float(1/(1+np.exp(-np.clip(out[3],-700,700))))
 COUNTS["actual_scalar_sigmoids"]+=1
 q=[0.,*out[:3].tolist(),1-2*probability,2*probability-1]
 need(all(math.isfinite(x) for x in q) and math.isfinite(probability),"finite original head")
 winner=legal[0]
 for action in legal[1:]:
  COUNTS[arm+"_argmax_comparisons"]+=1
  if q[action]>q[winner]:winner=action
 comparisons=[]
 for action in legal:
  if action!=target:
   COUNTS[arm+"_target_comparisons"]+=1
   strict=action<target;passed=q[target]>q[action] if strict else q[target]>=q[action]
   comparisons.append((action,strict,bool(passed)))
 need((winner==target)==all(x[2] for x in comparisons),"argmax and complete target comparisons agree")
 COUNTS[arm+"_actual_heads_completed"]+=1
 return out,probability,q,winner,comparisons

def paired_heads(np,d,candidate,selection,out,rounding,layout):
 started=tick();budget();heads=[]
 for original in (d["BP4"],candidate):
  unused,words=tensors(original)
  w2=np.frombuffer(words["network.w2"],dtype="<f4").astype(np.float64).reshape(4,48).copy()
  b2=np.frombuffer(words["network.b2"],dtype="<f4").astype(np.float64).copy()
  for name,array in (("network.w2",w2),("network.b2",b2)):
   stored_words=words[name];lifted=array.tobytes(order="C")
   need(len(lifted)==2*len(stored_words),"actual F32 lift layout")
   for i in range(len(stored_words)//4):
    need(lifted[8*i:8*(i+1)]==RUNTIME["exact_f32_lift_bytes"](stored_words[4*i:4*(i+1)]),"actual F32-to-F64 integer-word lift")
    COUNTS["actual_F32_lift_words_verified"]+=1
  heads.append((w2,b2))
 need(heads[0][0][:3].tobytes()==heads[1][0][:3].tobytes() and heads[0][1][:3].tobytes()==heads[1][1][:3].tobytes(),"actual Q147 same words")
 save(out/"ACTUAL_HEAD_LAYOUTS.json",{"baseline_W2":layout(heads[0][0]),"candidate_W2":layout(heads[1][0]),
  "baseline_b2":layout(heads[0][1]),"candidate_b2":layout(heads[1][1]),"row_operation":"W2 @ h + b2; original scalar sigmoid"})
 buffers={arm:{name:bytearray() for name in ("HEAD4.f64le","Q6.f64le","P.f64le","ACTIONS.uint8","MATCHES.uint8")} for arm in ("baseline","candidate")}
 selected=set(selection["selected_positions"]);rows=[];protected=[];failures=[]
 baseline_old_Q_differences=[];baseline_old_action_differences=[];candidate_repairs=[];candidate_regressions=[];q03_differences=[]
 for i in range(N):
  budget();rounding.check();h=np.frombuffer(d["H2288"][384*i:384*(i+1)],dtype="<f8").copy()
  need(h.shape==(48,) and h.flags.c_contiguous and h.flags.aligned,"saved H48 row layout")
  legal=[j for j in range(6) if d["MASKS"][6*i+j]];target=d["LABELS"][i];values=[]
  for arm,(w2,b2) in zip(("baseline","candidate"),heads):
   raw,p,q,a,comparisons=actual_head(np,w2,b2,h,legal,target,arm);buf=buffers[arm]
   qraw=struct.pack("<6d",*q);buf["HEAD4.f64le"].extend(np.asarray(raw,dtype="<f8").tobytes())
   buf["Q6.f64le"].extend(qraw);buf["P.f64le"].extend(struct.pack("<d",p))
   buf["ACTIONS.uint8"].append(a);buf["MATCHES.uint8"].append(int(a==target));values.append((qraw,a,q,comparisons))
  b,c=values
  if b[0]!=d["BASELINE_Q6"][48*i:48*(i+1)]:baseline_old_Q_differences.append(i)
  if b[1]!=d["BASELINE_ACTIONS"][i]:baseline_old_action_differences.append(i)
  if b[0][:32]!=c[0][:32]:q03_differences.append(i)
  if b[1]!=target and c[1]==target:candidate_repairs.append(i)
  if b[1]==target and c[1]!=target:candidate_regressions.append(i)
  if i in selected:
   for j,strict,passed in c[3]:
    COUNTS["protected_comparisons"]+=1
    protected.append({"state_position":i,"target":target,"competitor":j,"strict":strict,
     "target_f64le":ieee_hex(c[2][target]),"competitor_f64le":ieee_hex(c[2][j]),"passed":passed})
   if c[1]!=target:failures.append(i)
  rows.append({"state_position":i,"target":target,"legal":legal,"protected":i in selected,
   "baseline_action":b[1],"candidate_action":c[1],"baseline_match":b[1]==target,"candidate_match":c[1]==target})
  if i==0 or (i+1)%250==0 or i+1==N:
   save(out/("HEAD_ROWS_%04d_COMPLETED.json"%(i+1)),{"rows_completed_per_arm":i+1,"counts":dict(COUNTS),"candidate_sha256":sha(candidate)})
   print(json.dumps({"actual_head_rows_per_arm_completed":i+1,"counts":COUNTS},sort_keys=True),flush=True)
 pins=[]
 for arm,buf in buffers.items():
  for name,raw in buf.items():pins.append(blob(out/(arm.upper()+"_ACTUAL_"+name),bytes(raw)))
 jsonl(out/"PAIRED_HEAD_ROWS.jsonl",rows);jsonl(out/"PROTECTED_COMPARISONS.jsonl",protected)
 need(COUNTS["baseline_actual_heads_completed"]==N and COUNTS["candidate_actual_heads_completed"]==N
 and COUNTS["actual_scalar_sigmoids"]==2*N and COUNTS["protected_comparisons"]==7515
 and COUNTS["actual_F32_lift_words_verified"]==392,"complete paired-head budget")
 expected_comparisons=sum(sum(d["MASKS"][6*i:6*(i+1)])-1 for i in range(N))
 need(all(COUNTS[arm+suffix]==expected_comparisons for arm in ("baseline","candidate")
  for suffix in ("_argmax_comparisons","_target_comparisons")),"all actual comparison operations counted")
 result={"outputs":pins,"baseline_correct":sum(buffers["baseline"]["MATCHES.uint8"]),
 "candidate_correct":sum(buffers["candidate"]["MATCHES.uint8"]),"same2271_protection_failures":failures,
 "new_two_arm_Q03_byte_difference_positions":q03_differences,"baseline_vs_old_Q_byte_difference_positions":baseline_old_Q_differences,
 "baseline_vs_old_action_difference_positions":baseline_old_action_differences,
 "repairs_relative_to_current_platform_baseline":candidate_repairs,"regressions_relative_to_current_platform_baseline":candidate_regressions,
 "all2271_protected_actual_actions_pass":not failures,"new_platform_fixed_Q03_byte_identity_pass":not q03_differences,
 "same50_pass_count":sum(buffers["candidate"]["MATCHES.uint8"][i] for i in selection["same50_positions"]),
 "unconstrained17_pass_count":sum(buffers["candidate"]["MATCHES.uint8"][i] for i in selection["unconstrained_positions"]),
 "historical_exposed_only":True,"OOS_or_NDU_qualification":False,"deployment_eligible":False}
 save(out/"PAIRED_ACTUAL_QUALITY.json",result);add_cost("paired_actual_heads",started);return result

def load_sources(raw,protocol):
 b=json.loads(raw);need(b["schema"]=="hepta.protected2271-adam-source-originals.v1","source bundle schema")
 sources={};need(set(b["objects"])==set(protocol["source_objects"]),"complete nine source/reference objects")
 for name,item in b["objects"].items():
  body=item["body"].encode();expected=protocol["source_objects"][name]
  need(item["encoding"]=="utf8" and len(body)==item["bytes"]==expected["bytes"]<=262144
   and sha(body)==item["sha256"]==expected["sha256"],"complete source pin "+name)
  sources[name]=body
 return sources
def load_namespace(raw,name,initial=None):
 ns={"__name__":name}
 if initial is not None:ns.update(initial)
 exec(compile(raw,name,"exec"),ns);return ns

def calculate(d,p,sources,out):
 global F,clean,tensors,patch_b49
 started=tick();exact=EXACT
 for k in ("F","clean","tensors","patch_b49"):globals()[k]=exact[k]
 original=json.loads(sources["original_protected_PROTOCOL.json"])
 need(original["files"]==p["files"] and original["paired_protocol_sha256"]==p["paired_protocol_sha256"]
 and original["same50_positions"]==p["same50_positions"] and original["selected_comparisons"]==7515,"same original scientific inputs")
 vns=dict(exact,N=N,P=P,SAME50=tuple(p["same50_positions"]),budget=budget)
 validator=load_namespace(sources["protected_input_validation.py"],"_frozen_protected_input_validation",vns)
 head,ref,rows,selection=validator["validate"](d,p)
 need(len(rows)==P and p["selected_comparisons"]==7515,"validated original 2271");del rows
 g=geometry(head,ref);save(out/"GEOMETRY_PREFLIGHT.json",g)
 save(out/"SELECTION_CHECK.json",{"selection_sha256":sha(d["SELECTION"]),"selected_positions":selection["selected_positions"],
  "same50_positions":selection["same50_positions"],"unconstrained_positions":selection["unconstrained_positions"],
  "new_selection_or_labels":False,"protected_states":P,"protected_comparisons":7515})
 add_cost("validation",started)
 if not g["box_ball_nonempty"] or not g["baseline_exact_feasible"]:
  return {"status":"NO_TRAINING_FIXED_START_OR_GEOMETRY_PREFLIGHT_REJECTED","training_completed":False,
          "geometry":g,"actual_paired_head_quality_qualified":False}
 budget();need("numpy" not in sys.modules,"no prior NumPy import")
 import numpy as np
 need([sys.version_info.major,sys.version_info.minor,sys.version_info.micro,np.__version__] in p["historically_observed_dependency_versions"],"declared existing dependency versions")
 profile=load_namespace(sources["head_numeric_profile.py"],"_frozen_adam_head_profile")
 rounding=profile["RoundingGuard"]();before=profile["observe"](np,rounding);save(out/"PROFILE_BEFORE.json",before)
 save(out/"HISTORICAL_PROFILE_COMPARISON.json",{
  "equal_previous_local_profile":before==json.loads(sources["PREVIOUS_LOCAL_PROFILE.json"]),
  "equal_previous_cloud_profile":before==json.loads(sources["PREVIOUS_CLOUD_PROFILE.json"]),
  "historical_images_not_assumed_current":True,"same_new_platform_two_arm_head_required":True})
 b,training=train(np,d,g,selection,out)
 after_training=profile["observe"](np,rounding);save(out/"PROFILE_AFTER_TRAINING.json",after_training)
 need(after_training==before,"training numerical profile unchanged")
 candidate,post=final_geometry(d,b,head,ref,out);actual=None
 if post["stored_geometry_pass"]:actual=paired_heads(np,d,candidate,selection,out,rounding,RUNTIME["layout"])
 after=profile["observe"](np,rounding);save(out/"PROFILE_AFTER.json",after)
 need(after==before,"whole comparison numerical profile unchanged")
 passed=bool(post["stored_geometry_pass"] and actual and actual["all2271_protected_actual_actions_pass"]
             and actual["new_platform_fixed_Q03_byte_identity_pass"])
 return {"status":"FIXED_FINAL_ADAM_F32_PROTECTED2271_PAIRED_HEAD_PASSED" if passed else
  "FIXED_FINAL_ADAM_F32_CANDIDATE_REJECTED_BY_FROZEN_GEOMETRY_OR_ACTUAL_PROTECTION",
  "training_completed":True,"training":training,"final_geometry":post,"paired_actual_quality":actual,
  "actual_paired_head_quality_qualified":passed,"numerical_profile_unchanged":True}

def main():
 global F,clean,tensors,patch_b49,RUNTIME,EXACT
 need(len(sys.argv)==3,"protocol path and original SHA required")
 path=Path(sys.argv[1]).resolve();raw=path.read_bytes()
 need(len(raw)<=65536 and sha(raw)==sys.argv[2],"frozen protocol identity")
 p=json.loads(raw);root=path.parent
 need(p["schema"]=="hepta.protected2271-adam-fixed-final.v1" and p["scientific_key"]==KEY,"one fixed experiment")
 need(p["updates"]==1000 and p["loss_evaluations"]==1001 and p["selected_states"]==2271
 and p["selected_comparisons"]==7515 and p["legal_training_elements"]==9786
 and p["maximum_actual_row_heads"]==4576 and p["maximum_F32_candidates"]==1
 and p["maximum_actual_F32_lift_words"]==392
 and p["maximum_body_tanh_represent_DP_calls"]==0 and p["maximum_solver_calls"]==0
 and p["all_venues_combined_scientific_executions"]==1 and p["automatic_retry"] is False,"fixed call caps")
 need(p["optimizer"]=={"name":"Adam","lr":0.001,"beta1":0.9,"beta2":0.999,"epsilon":1e-8,
 "epsilon_outside_sqrt":True,"weight_decay":0,"batch_states":2271,"temperature":1,"randomness":False},"fixed optimizer")
 need(p["projection_bisection_iterations"]==64 and p["radius_squared"]=={"numerator":"16","denominator":"1"}
 and p["eta"]=={"numerator":"1","denominator":"2"},"original radius/box")
 names={v["name"] for v in p["files"].values()}|{p[k]["name"] for k in ("worker","source_bundle","method")}|{"PROTOCOL_FROZEN.json"}
 need(len(names)==16 and {x.name for x in root.iterdir()}==names,"exact sixteen private inputs")
 need(Path(__file__).resolve()==root/p["worker"]["name"] and pinned(root,p["worker"])==Path(__file__).read_bytes(),"fixed worker")
 source_raw=pinned(root,p["source_bundle"]);sources=load_sources(source_raw,p);method=pinned(root,p["method"])
 EXACT=load_namespace(sources["exact_numeric.py"],"_frozen_adam_exact")
 for k in ("F","clean","tensors","patch_b49"):globals()[k]=EXACT[k]
 RUNTIME=load_namespace(sources["runtime_guard.py"],"_frozen_paired_runtime_guard")
 out=Path.cwd().resolve();need(out.name=="scientific" and not any(out.iterdir()),"fresh fixed output directory")
 save(out/"INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"gradient_training":True,
 "maximum_updates":1000,"maximum_final_F32_candidates":1,"maximum_saved_H_actual_heads":4576,
 "body_tanh_represent_DP":0,"OOS":False,"final_iterate_only":True,"automatic_retry":False})
 print(json.dumps({"scientific_entry_started":True,"scientific_key":KEY,"protocol_sha256":sha(raw),"counts":COUNTS},sort_keys=True),flush=True)
 result={"scientific_key":KEY,"scientific_completed":False,"training_completed":False};code=2;denials=[]
 try:
  limits_before=RUNTIME["limits"]();guard,denials=RUNTIME["runtime_denials_and_inventory"]()
  save(out/"RUNTIME_GUARD.json",guard);d=load_data(root,p);budget()
  result.update(calculate(d,p,sources,out));load_data(root,p);budget()
  need(pinned(root,p["source_bundle"])==source_raw and pinned(root,p["method"])==method,"source/method unchanged")
  need(path.read_bytes()==raw and pinned(root,p["worker"])==Path(__file__).read_bytes(),"protocol/worker unchanged")
  need(RUNTIME["limits"]()==limits_before,"process resources unchanged")
  need(COUNTS["adam_updates_completed"]<=1000 and COUNTS["analytic_gradient_evaluations"]<=1000
   and COUNTS["loss_evaluations"]<=1001 and COUNTS["candidate_checkpoints_created"]<=1
   and COUNTS["baseline_actual_heads_started"]<=2288 and COUNTS["candidate_actual_heads_started"]<=2288,"post execution budgets")
  result.update(scientific_completed=True,input_source_pins_unchanged=True,observed_limits=limits_before);code=0
 except BaseException as exc:
  result.update(error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
 result.update(schema="hepta.protected2271-adam-fixed-final-result.v1",exit_code=code,counts=dict(COUNTS),cost_by_stage=COST,
  CPU_seconds=time.process_time()-CPU0,wall_seconds=time.monotonic()-WALL0,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
  Python_denial_attempts=denials,gradient_training=True,training_trajectory_exact_domain_qualified=False,
  cost_by_stage_scope="completed blocks only; partial failed block is covered by total CPU/wall",
  ideal_global_optimality_qualified=False,NDU_value_or_OOS_qualified=False,deployment_eligible=False,
  old_unknown_jobs_touched=False,automatic_retry=False)
 result["retained_outputs"]=[{"path":x.name,"bytes":x.stat().st_size,"sha256":sha(x.read_bytes())} for x in sorted(out.iterdir()) if x.is_file()]
 pin=save(out/"RESULT.json",result)
 print(json.dumps({"scientific_key":KEY,"scientific_completed":result["scientific_completed"],"status":result.get("status"),
 "counts":COUNTS,"exit_code":code,"result":pin},sort_keys=True),flush=True)
 return code
if __name__=="__main__":sys.exit(main())
