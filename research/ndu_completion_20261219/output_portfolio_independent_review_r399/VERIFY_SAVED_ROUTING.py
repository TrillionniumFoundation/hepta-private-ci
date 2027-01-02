"""Saved-data arithmetic only; no candidate/model imports."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,os,resource,signal,traceback
resource.setrlimit(resource.RLIMIT_CPU,(10,15));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError("45s saved-data limit")));signal.alarm(45)
B=Path("/home/agent/ndu-r399-native-recovery-v2/saved_task_routing_peer_v1")
R=dict(passed=False,checks=[],evaluations=[],validation={},test={},first_error=None,model_calls=0,tensor_loads=0,candidate_imports=0,remote_calls=0)
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def ck(n,b):
 R["checks"].append(dict(name=n,passed=bool(b)))
 if not b:raise AssertionError(n)
def decode(o):
 if type(o) is dict:
  if set(o)=={"numerator","denominator"}:
   if any(type(x) is not str or len(x)>155 for x in o.values()):raise ValueError("fraction input size")
   n,d=int(o["numerator"]),int(o["denominator"])
   if d<=0 or abs(n).bit_length()>512 or d.bit_length()>512:raise ValueError("fraction input bits")
   return F(n,d)
  return {k:decode(v) for k,v in o.items()}
 if type(o) is list:return [decode(x) for x in o]
 return o
def encode(o):
 if type(o) is F:return dict(numerator=str(o.numerator),denominator=str(o.denominator))
 if type(o) is dict:return {k:encode(v) for k,v in o.items()}
 if type(o) in (list,tuple):return [encode(x) for x in o]
 return o
def f(x):
 if type(x) not in (float,int) or not math.isfinite(x):raise ValueError("finite binary64 input")
 n,d=float(x).as_integer_ratio()
 if abs(n).bit_length()>128 or d.bit_length()>128:raise ValueError("binary64 actual ratio cap")
 return F(n,d)
P=(("old_old","initial","initial"),("old_new","initial","final"),("new_old","final","initial"),("new_new","final","final"))
beta,C,ell=f(.1),f(1.+.02),f(.005)
def main():
 raw=(B/"INPUT.original.json").read_bytes();ck("input cap",len(raw)<=2<<20);inp=json.loads(raw)
 text=inp["priority_packet_text"];ck("priority whole pin",pin(text.encode())==dict(bytes=635526,sha256="ecf4c0cc4299234d48fc3461666d66690361a0c97fdf4759b077aa59d83de36a"))
 pack=json.loads(text);members=pack.get("files",pack.get("members"));files={};ck("original20",len(members)==20)
 for m in members:
  n=m.get("name",m.get("filename"));t=m.get("content",m.get("text"));ck("member "+n,n not in files and pin(t.encode())=={k:m[k] for k in ("bytes","sha256")});files[n]=t
 manifest=json.loads(files["training_artifact_manifest.json"])["archives"]["private"]
 ck("fixed private29",manifest["bytes"]==21797995 and manifest["sha256"]=="bb2b083adabab6dc8ed8b89cc8bf239c40a1b4f79d39dd46324f1913458d5f91" and len(manifest["members"])==29)
 pub=inp["published"];ck("published6",len(pub)==len(inp["published_records"])==6)
 for r in inp["published_records"]:ck("published "+r["name"],pin(pub[r["name"]].encode())==r["pin"])
 src=pub["EVALUATE_SAVED_ROUTING.py"];ck("source exact",pin(src.encode())==dict(bytes=8044,sha256="e555658a817e54ac0bbbc844fb82a0685b395c82f84fb5d92809d828541d1912"))
 proto=decode(json.loads(pub["PROTOCOL.json"]));sel=decode(json.loads(pub["SELECTION_FROZEN_BEFORE_TEST.json"]));act=decode(json.loads(pub["ACTUAL_RESULT.json"]));summ=decode(json.loads(pub["SUMMARY.json"]));res=act["result"]
 ck("protocol fixed menu",proto["policies"]==[list(p) for p in P] and proto["beta"]==beta)
 ck("original successful body45",act["status"]=="PASS" and act["first_error"] is None and len(act["checks"])==45 and all(x["passed"] for x in act["checks"]))
 ck("summary46 after result write",summ["checks"]==46 and summ["status"]=="PASS" and summ["result"]==pin(pub["ACTUAL_RESULT.json"].encode()))
 ck("protocol/frozen byte binding",sel["protocol"]==pin(pub["PROTOCOL.json"].encode()) and res["selection"]==pin(pub["SELECTION_FROZEN_BEFORE_TEST.json"].encode()))
 ev={s:{} for s in ("validation","test")}
 for split in ev:
  for phase in ("initial","final"):
   name="EVALUATION.context_ndu."+phase+"."+split+".json";e=json.loads(files[name]);obj=e["common_ndu_objective"]
   ck("evaluation "+name,e["phase"]==phase and e["split"]==split and e["label"]=="context_ndu."+phase+"."+split and e["heldout_kind"]=="development_heldout" and e["used_for_step_selection"] is False)
   ck("common weights "+name,obj["atoms"]==128 and obj["beta"]==.1 and obj["fixed_task_probability_image"]==obj["fixed_task_probability_speech"]==.5)
   y=e["content"]["continuation"];ck("bounded128 "+name,len(y)==128 and all(-2.25<=x<=-.25 for x in y));loss={}
   for g in ("image","speech"):
    z=e["content"][g]["per_example_mse"];ck("loss64 "+name+" "+g,len(z)==64 and all(math.isfinite(x) and 0<=x<=4 for x in z));loss[g]=tuple(map(f,z))
    a=e["private_inputs"][g]["artifact"];p=e["private_predictions"][g]
    ck("input pin "+name+" "+g,a["file"]=="HELDOUT_INPUT.context_ndu."+g+"."+split+".pt" and manifest["members"]["results/private/"+a["file"]]=={k:a[k] for k in ("bytes","sha256")})
    ck("prediction pin "+name+" "+g,p["file"]==phase.upper()+".context_ndu."+g+"."+split+".pt" and manifest["members"]["results/private/"+p["file"]]=={k:p[k] for k in ("bytes","sha256")})
    ck("rows "+name+" "+g,e["private_inputs"][g]["bindings"]["rows"]==list(range(64)))
   ev[split][phase]=dict(e=e,y=tuple(map(f,y)),hex=[float(x).hex() for x in y],loss=loss)
   R["evaluations"].append(dict(name=name,pin=pin(files[name].encode()),generation=e["generation"],private_inputs=e["private_inputs"],private_predictions=e["private_predictions"]))
  ck("shared targets "+split,ev[split]["initial"]["e"]["private_inputs"]==ev[split]["final"]["e"]["private_inputs"])
 ck("four evaluation identities",len({e["generation"] for e in R["evaluations"]})==4)
 def rowcheck(row,p,split):
  label,im,sp=p;i,s=ev[split][im],ev[split][sp];y=i["y"][:64]+s["y"][64:]
  ck("route phases "+split+" "+label,row["policy"]==label and row["image_phase"]==im and row["speech_phase"]==sp)
  ck("continuation words "+split+" "+label,row["continuation_hex"]==i["hex"][:64]+s["hex"][64:])
  ck("generation pins "+split+" "+label,row["source_generations"]==dict(image=i["e"]["generation"],speech=s["e"]["generation"]))
  ck("prediction pins "+split+" "+label,row["source_predictions"]==dict(image=i["e"]["private_predictions"]["image"],speech=s["e"]["private_predictions"]["speech"]))
  mu=sum(y,F(0))/128;variance=sum((x*x for x in y),F(0))/128-mu*mu
  ck("independent moments "+split+" "+label,variance>=0 and row["F"]["mean"]==mu and row["F"]["variance"]==variance)
  lo,hi=row["F"]["root_lower"],row["F"]["root_upper"];rad=1+variance;step=F(1,1<<64)
  ck("unique floor64 root "+split+" "+label,(lo*(1<<64)).denominator==1 and lo>=1 and lo*lo<=rad<(lo+step)**2)
  ck("outward root "+split+" "+label,hi==(lo if lo*lo==rad else lo+step) and hi*hi>=rad)
  lower,upper=mu-beta*(hi-1),mu-beta*(lo-1)
  ck("recomputed F "+split+" "+label,row["F"]["lower"]==lower<=upper==row["F"]["upper"])
  means=dict(image=sum(i["loss"]["image"],F(0))/64,speech=sum(s["loss"]["speech"],F(0))/64)
  ck("exact group means "+split+" "+label,row["mean_mse"]==means)
  return dict(policy=label,lower=lower,upper=upper,mean=mu,variance=variance,mean_mse=means)
 ck("four frozen validation rows",len(sel["validation"])==4 and sel["validation"]==res["validation"]==act["validation_prefix"])
 oldmeans={g:sum(ev["validation"]["initial"]["loss"][g],F(0))/64 for g in ("image","speech")}
 for row,p in zip(sel["validation"],P):
  v=rowcheck(row,p,"validation");v["feasible"]=all(v["mean_mse"][g]<=oldmeans[g] for g in oldmeans);R["validation"][p[0]]=v;ck("exact feasibility "+p[0],row["feasible"]==v["feasible"])
 feasible=[v for v in R["validation"].values() if v["feasible"]]
 ck("two feasible routes",[v["policy"] for v in feasible]==["old_old","new_old"])
 winner=max(feasible,key=lambda x:x["lower"]);others=[v for v in feasible if v["policy"]!=winner["policy"]];gap=winner["lower"]-max(v["upper"] for v in others)
 ck("unique strict validation optimum",winner["policy"]=="new_old" and gap>0 and sel["finite_feasible_gap_lower"]==gap)
 ck("one selected fixed policy",sel["policy"]==res["selected_policy"]==summ["selected"]=="new_old" and sel["image_phase"]=="final" and sel["speech_phase"]=="initial")
 ck("freeze before test in reviewed source",src.index("selection_pin=write('SELECTION_FROZEN_BEFORE_TEST.json',selection)")<src.index("observed={p:evaluation(p,'test')") and src.index("winner=max(feasible")<src.index("phase='TEST_FIXED_POLICY'"))
 ck("explicit development selection",sel["no_test_statistics_in_selection"] is True and sel["development_analysis"] is True and "not a new blinded test" in proto["data_status"])
 ck("three fixed test rows",set(res["test"])=={"old_old","new_new","new_old"} and res["test"]==act["test_prefix"])
 for label in ("old_old","new_new","new_old"):R["test"][label]=rowcheck(res["test"][label],next(p for p in P if p[0]==label),"test")
 hp=sel["H_profile"];m,M=C-ell,C+ell
 ck("exact H positive derivative bounds",hp["linear"]==C and hp["log_cosh"]==ell and hp["derivative_lower"]==m>0 and hp["derivative_upper"]==M and ell>0)
 R["H_profile"]=dict(c=C,ell=ell,derivative_lower=m,derivative_upper=M,argument="H'(u)=c+ell*tanh(u); positive global bounds imply a strictly increasing bijection. Lower F gain uses /M if nonnegative, /m if negative.")
 R["test_improvements"]={}
 for label in ("old_old","new_new"):
  gain=R["test"]["new_old"]["lower"]-R["test"][label]["upper"];u=gain/(M if gain>=0 else m)
  ck("exact test F lower "+label,gain>0 and res["selected_test_gain_F_lower"][label]==gain and summ["test_F_gain_lower"][label]==float(gain))
  ck("exact fixed-H U lower "+label,res["selected_test_gain_implicit_U_lower"][label]==u and summ["test_U_gain_lower"][label]==float(u))
  R["test_improvements"][label]=dict(F_lower=gain,U_lower=u,F_display=float(gain),U_display=float(u))
 for g in ("image","speech"):
  ok=R["test"]["new_old"]["mean_mse"][g]<=R["test"]["old_old"]["mean_mse"][g]
  ck("observed test nonregression "+g,ok and res["selected_test_each_modality_no_worse_than_old"][g] is True and summ["per_modality_nonregression"][g] is True)
 ck("approximate U not outward",res["approximate_U_is_not_outward_interval"] is True and all(math.isfinite(x) for x in res["approximate_U"].values()))
 ck("no deployment/fees/semantic claim",res["new_model_calls"]==res["new_model_backwards"]==0 and res["production_activation"] is False and res["serving_cost_measured"] is False and res["simultaneous_multimodal_semantic_claim"] is False)
 ck("summary feasible policies",summ["validation_feasible"]==["old_old","new_old"])
 R.update(passed=True,selected_policy="new_old",validation_gap_lower=gap,input_pin=pin(raw),published_commit="2f6167b9e59fb30db271388d4118c531267e0b4e",source_read_only_pin=pin(src.encode()),resource_scope="CPU10/15s, AS256MiB, FSIZE4MiB, wall45s. Four saved evaluations, seven existing route rows. No arbitrary-input completion claim.")
try:main()
except BaseException as e:R["first_error"]=dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc())
finally:
 signal.alarm(0);R["check_count"]=len(R["checks"]);raw=(json.dumps(encode(R),ensure_ascii=True,sort_keys=True,indent=2)+"\n").encode()
 if len(raw)>4<<20:raise ValueError("saved report cap")
 with (B/"RESULT.json").open("xb") as out:out.write(raw);out.flush();os.fsync(out.fileno())
 print(json.dumps(dict(passed=R["passed"],checks=R["check_count"],first_error=R["first_error"],report=pin(raw),test_improvements=encode(R.get("test_improvements",{})))))
raise SystemExit(0 if R["passed"] else 1)
