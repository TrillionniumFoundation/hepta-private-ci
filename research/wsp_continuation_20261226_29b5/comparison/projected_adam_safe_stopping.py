"""Fixed first-order Adam comparison. No TEST, new rollout, or production write."""
from fractions import Fraction as F
from pathlib import Path
import argparse,gzip,hashlib,json,platform,resource,sys,time
import numpy as np
import scipy
from scipy.optimize import minimize,LinearConstraint,Bounds
PINS={"shared147_recovery_v2.py":"1540ac874ab6f81d1300e6ae6accfd2a8330fad7ea28d8eb77a7cefccd35384b","solve_safe_subset.py":"703550f6836f294c7712bd7bebb0770274928a8d1a08ddcd81d25a71df2b0350"}
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def wf(x):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
def need(ok,msg):
 if not ok:raise ValueError(msg)
class StopBudget(RuntimeError):pass
class BadProjection(RuntimeError):pass
def prepare(bank,gains,tick):
 keys=sorted(bank);H=np.array([[float(v) for v in bank[k]["h"]] for k in keys]);safe={}
 for k,g in gains.items():
  s=bank[k];a=min((a for a in (0,4,5) if a in s["legal"]),key=lambda a:(-s["scores"][a],a))
  if g["tick"]==tick and s["original"] in (1,2,3) and g["selected_action"]==a:safe[k]=g
 A=[-H];b=[np.zeros(len(H))];uk=[];caps=[]
 for k in keys:
  s=bank[k]
  if s["original"] in (1,2,3) and k not in safe:
   gap=s["scores"][s["original"]]-max(s["scores"][a] for a in (0,4,5) if a in s["legal"])
   need(gap>=0,"GAP");uk.append(k);caps.append(gap*F(1023,1024))
 if uk:A.append(np.array([[float(v) for v in bank[k]["h"]] for k in uk]));b.append(np.array([float(x) for x in caps]))
 tk=sorted(safe);T=np.array([[float(v) for v in bank[k]["h"]] for k in tk]).reshape(-1,49)
 g=np.array([float((bank[k]["scores"][bank[k]["original"]]-bank[k]["scores"][safe[k]["selected_action"]])*F(1025,1024)) for k in tk])
 w=np.array([float(safe[k]["probability"]*safe[k]["exact"]["J_lower"]) for k in tk])
 return dict(keys=keys,H=H,safe=safe,T=T,g=g,w=w,A=np.concatenate(A),b=np.concatenate(b),uk=uk,caps=caps)
def objective(v,c):
 ratio=(c["T"]@v)/c["g"];active=(ratio>=0)&(ratio<1)
 return float(c["w"]@np.clip(ratio,0,1)),c["T"][active].T@(c["w"][active]/c["g"][active]),ratio
class Projector:
 def __init__(self,c,check):
  A,b=c["A"],c["b"];norm=np.linalg.norm(A,axis=1);self.A=A/norm[:,None];self.b=b/norm;self.check=check;self.active=[]
  I=np.eye(49);self.C0=np.vstack([np.c_[I,-I],np.c_[-I,-I],np.r_[np.zeros(49),np.ones(49)][None,:]]);self.d0=np.r_[np.zeros(98),.5]
  self.bounds=Bounds(np.r_[np.full(49,-np.inf),np.zeros(49)],np.full(98,np.inf));self.calls=self.qps=self.iters=self.fullchecks=0;self.cpu=0.
 def project(self,z,v):
  start=time.process_time();self.check();self.calls+=1;bad=self.A@z-self.b;self.fullchecks+=1
  if max(bad)<=0 and np.abs(z).sum()<=.5:return z.copy()
  self.active=[i for i in self.active if abs(float(self.A[i]@v-self.b[i]))<=1e-7];x=np.r_[v,np.abs(v)];u=z
  for _ in range(64):
   self.check();bad=self.A@u-self.b;self.fullchecks+=1;seen=set(self.active)
   self.active.extend([int(i) for i in np.argsort(bad)[::-1] if bad[i]>1e-9 and int(i) not in seen][:16])
   C=np.vstack([np.c_[self.A[self.active],np.zeros((len(self.active),49))],self.C0]) if self.active else self.C0
   d=np.r_[self.b[self.active],self.d0] if self.active else self.d0
   def fun(y):
    self.check();e=y[:49]-z;return .5*float(e@e)
   self.qps+=1
   res=minimize(fun,x,jac=lambda y:np.r_[y[:49]-z,np.zeros(49)],constraints=[LinearConstraint(C,-np.inf,d)],bounds=self.bounds,method="SLSQP",callback=lambda y:self.check(),options={"ftol":1e-12,"maxiter":200,"disp":False})
   self.iters+=int(res.nit)
   if not res.success:raise BadProjection(str(res.status)+":"+res.message)
   x=res.x;u=x[:49];bad=self.A@u-self.b;self.fullchecks+=1
   if max(bad)<=1e-9 and np.abs(u).sum()<=.5+1e-9:
    self.cpu+=time.process_time()-start;return u
   if not any(bad[i]>1e-9 and i not in set(self.active) for i in range(len(bad))):raise BadProjection("full feasibility failed")
  raise BadProjection("constraint-generation cap")

def verify(bank,parent,c,v,check):
 child=np.asarray(parent-v,dtype="<f8");delta=[[F(float(child[i,j]))-F(float(parent[i,j])) for j in range(49)] for i in range(3)]
 n2=sum((x*x for row in delta for x in row),F());changed=[];bad=[];total={k:F() for k in ("mean","hinge","calls","J_lower")};margin=None
 for index,k in enumerate(c["keys"]):
  if index%128==0:check()
  s=bank[k];scores=list(s["scores"])
  for i in range(3):scores[i+1]+=sum((delta[i][j]*s["h"][j] for j in range(49)),F())
  a=min(s["legal"],key=lambda a:(-scores[a],a))
  if a!=s["original"]:
   if k not in c["safe"] or a!=c["safe"][k]["selected_action"]:bad.append(dict(feature_ref=k,parent=s["original"],actual=a))
   else:
    g=c["safe"][k];changed.append(dict(feature_ref=k,parent=s["original"],actual=a,reach=str(g["probability"]),conditional_gain={t:str(x) for t,x in g["exact"].items()}))
    for t in total:total[t]+=g["probability"]*g["exact"][t]/128
  m=min(scores[a]-scores[b] for b in s["legal"] if b!=a);margin=m if margin is None else min(margin,m)
 vf=[F(float(x)) for x in v];pbad=0;worst=F()
 for k in c["keys"]:
  x=sum((a*b for a,b in zip(bank[k]["h"],vf)),F())
  if x<0:pbad+=1;worst=max(worst,-x)
 for k,cap in zip(c["uk"],c["caps"]):
  x=sum((a*b for a,b in zip(bank[k]["h"],vf)),F())-cap
  if x>0:pbad+=1;worst=max(worst,x)
 l1=sum((abs(x) for x in vf),F());valid=not bad and n2<=1 and bool(changed) and total["J_lower"]>0
 r=dict(proposal_generated=True,exact_old_support_verified=not bad,action_violations=bad,changed_rows=len(changed),all_changed_rows=changed,stored_delta_norm_squared=wf(n2),stored_delta_norm_display=float(n2)**.5,minimum_winning_margin=wf(margin or F()),pooled_exact_gains={t:wf(x) for t,x in total.items()},pooled_gain_display={t:float(x) for t,x in total.items()},CVaR_difference_upper_bound=wf(20*total["hinge"]),actual_child_3x49_f64le_hex=child.tobytes().hex(),candidate_valid_in_ideal_anchor=valid,exact_nominal_polytope=dict(violations=pbad,largest_violation=wf(worst),l1=wf(l1),l1_within_budget=l1<=F(1,2)))
 return r,child
def run(bank,gains,parent,tick,check):
 start=time.process_time();c=prepare(bank,gains,tick);r=dict(tick=tick,safe_targets=len(c["safe"]),planned_steps=1024,completed_steps=0,proposal_generated=False)
 if not c["safe"]:r["status"]="no_safe_targets";return r,None
 p=Projector(c,check);v=np.zeros(49);m=v.copy();s=v.copy();diag=[];gradient_calls=0
 try:
  for step in range(1,1025):
   check();gradient_calls+=1;value,grad,_=objective(v,c);g=-grad;m=.9*m+.1*g;s=.999*s+.001*g*g
   z=v-.01*(m/(1-.9**step))/(np.sqrt(s/(1-.999**step))+1e-8);v=p.project(z,v);r["completed_steps"]=step
   if step in (32,128,512,1024):
    value,_,ratio=objective(v,c);diag.append(dict(step=step,surrogate=value,targets_at_progress_one=int(sum(ratio>=1)),L1=float(np.abs(v).sum()),maximum_linear_violation=max(0.,float(max(c["A"]@v-c["b"]))),CPU_seconds=time.process_time()-start))
  r["status"]="completed"
 except (StopBudget,BadProjection) as e:r["status"]="budget_exhausted" if isinstance(e,StopBudget) else "projection_failure";r["error"]=str(e)
 r.update(diagnostics=diag,projection=dict(calls=p.calls,QP_calls=p.qps,QP_iterations=p.iters,full_constraint_checks=p.fullchecks,CPU_seconds=p.cpu),optimizer_CPU_seconds=time.process_time()-start,gradient_evaluations=gradient_calls,training_row_exposures=gradient_calls*len(c["keys"]),surrogate=objective(v,c)[0],final_v_f64le_hex=np.asarray(v,dtype="<f8").tobytes().hex())
 if r["status"]!="completed":r["partial_point_not_candidate"]=True;return r,None
 try:checked,child=verify(bank,parent,c,v,check)
 except StopBudget as error:
  r.update(status="budget_exhausted",error=str(error),partial_point_not_candidate=True);return r,None
 r.update(checked);r["CPU_seconds_including_exact_verification"]=time.process_time()-start
 return r,child if r["candidate_valid_in_ideal_anchor"] else None

def main():
 p=argparse.ArgumentParser()
 for k in ("archive","selected","checkpoint","math-source","outdir","protocol"):p.add_argument("--"+k,required=True,type=Path)
 a=p.parse_args();need(not a.outdir.exists(),"NEW_OUTPUT");a.outdir.mkdir(parents=True);cpu=time.process_time();wall=time.perf_counter()
 def check():
  if time.process_time()-cpu>=120:raise StopBudget("Frozen 120 CPU seconds")
 protocol=json.loads(a.protocol.read_text());need(protocol["steps_per_tick"]==1024 and protocol["learning_rate"]==.01 and protocol["CPU_ceiling_seconds"]==120,"PROTOCOL")
 for name,sha in PINS.items():need(pin((a.math_source/name).read_bytes())["sha256"]==sha,"SOURCE_PIN:"+name)
 sys.path.insert(0,str(a.math_source));import solve_safe_subset as safe
 # Closed-form derivative and first Adam step checks; no real examples used.
 toy=dict(T=np.array([[1.,0.],[0.,1.],[1.,1.]]),g=np.array([2.,3.,4.]),w=np.array([.5,.7,.9]))
 _,g,_=objective(np.array([.1,.2]),toy);expected=np.array([.5/2+.9/4,.7/3+.9/4]);need(max(abs(g-expected))<1e-15,"ANALYTIC_GRADIENT")
 first=.01*(.1*g/(1-.9))/(np.sqrt(.001*g*g/(1-.999))+1e-8);need(max(abs(first-.01*g/(abs(g)+1e-8)))<1e-15,"ADAM_FIRST_STEP")
 bank,gains,model,parent,archive,baseline=safe.load_inputs(a.archive,a.selected,a.checkpoint);cases=[];accepted=[]
 for tick in range(6):
  try:r,child=run(bank,gains,parent,tick,check)
  except StopBudget as e:r,child=dict(tick=tick,status="budget_exhausted",proposal_generated=False,error=str(e)),None
  cases.append(r);(a.outdir/("tick_"+str(tick)+".private.json")).write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
  print(json.dumps(dict(tick=tick,status=r["status"],steps=r.get("completed_steps"),changed=r.get("changed_rows"),valid=r.get("candidate_valid_in_ideal_anchor"),CPU_seconds=time.process_time()-cpu)),flush=True)
  if child is not None:
   j,n=r["pooled_exact_gains"]["J_lower"],r["stored_delta_norm_squared"];accepted.append((F(int(j["numerator"]),int(j["denominator"])),-F(int(n["numerator"]),int(n["denominator"])),-tick,child))
  if r["status"]=="budget_exhausted":break
 full=len(cases)==6 and all(r["status"] in ("completed","no_safe_targets") for r in cases);chosen=max(accepted,key=lambda x:x[:3]) if accepted and full else None
 result=dict(schema="hepta.wsp.projected-adam-safe-stopping.result.v1",protocol=pin(a.protocol.read_bytes()),source=pin(Path(__file__).read_bytes()),source_dependencies=PINS,source_archive=archive,baseline=baseline,cases=cases,selected_tick=None if chosen is None else -chosen[2],full_frozen_menu_completed=full,explicit_analytical_gradient=True,autograd_calls=0,self_checks={"analytical_gradient":True,"first_Adam_step":True,"real_data_used":False},python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,CPU_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,max_rss_kib_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,new_model_forwards=0,new_PMF_calls=0,TEST_reads=0,production_checkpoint_writes=0,actual_BLAS_verified=False,new_world_quality_verified=False,production_eligible=False,fallback="original_E6" if chosen is None else None)
 if chosen is not None:
  tick,child=-chosen[2],chosen[3];n=model["network"];belief=[list(n["w2"][3]),n["b2"][3]]
  for i in range(3):n["w2"][i]=child[i,:48].tolist();n["b2"][i]=float(child[i,48])
  need([n["w2"][3],n["b2"][3]]==belief,"BELIEF_UNCHANGED")
  proposal=dict(schema="hepta.wsp.e6-head-stop-proposal.v1",parent_sha256="da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d",method="projected_adam",head_order="WAIT,READ,REPAIR; 48 W2 then B2",tick=tick,new_head_f64le_hex=child.tobytes().hex(),adoption_authorized=False)
  (a.outdir/"HEAD_STOP_PROPOSAL.private.json").write_text(json.dumps(proposal,indent=2)+"\n")
  raw=gzip.compress((json.dumps(model,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode(),mtime=0)
  (a.outdir/"E6_STOP_SUBSET_CANDIDATE.private.json.gz").write_bytes(raw);result["candidate_checkpoint"]=pin(raw)
 for path,q in ((a.archive,archive),(a.selected,{"bytes":184016,"sha256":"40fd80b1abb5f8ec8505a98296b27aad6bef917753d61889a1474bd0e0388e58"}),(a.checkpoint,{"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"})):
  need(pin(path.read_bytes())==q,"INPUT_UNCHANGED")
 for name,sha in PINS.items():need(pin((a.math_source/name).read_bytes())["sha256"]==sha,"SOURCE_UNCHANGED")
 (a.outdir/"RESULT.private.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
 print(json.dumps(dict(full_menu=full,selected_tick=result["selected_tick"],CPU_seconds=result["CPU_seconds"],wall_seconds=result["wall_seconds"])),flush=True)
if __name__=="__main__":main()
