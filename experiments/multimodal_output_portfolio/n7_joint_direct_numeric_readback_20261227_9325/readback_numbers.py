"""Independent saved-number readback; no model, codec, native or target API."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path
import argparse,hashlib,json,math,os,struct

REG_PATH=Path("/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1/source/REGISTRATION.json")
REG_SHA="86642ae7f35d86757553a593f8dd15680520d959af77c787dee5b956c52f1655"
S_SHA="b5d505caa296524028fa8638a149f7960a04a0fc87645b6d59f892cad98d0395"
EPISODES=("P17_01","P17_02","P17_03","P17_04","P37_101","P37_102","P37_103")
ALPHA=(F(1,8),)*4+(F(1,6),)*3
NAMES=("joint","direct")
TOL=Decimal("4e-14")

def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read_pin(path,expected):
 p=Path(path);st=p.lstat()
 if not p.is_file() or p.is_symlink() or st.st_nlink!=1:raise ValueError("Regular single-link input")
 b=p.read_bytes()
 if pin(b)!=expected:raise ValueError("Pinned input changed")
 return b
def frac(x):
 if type(x)is str:return F(x)
 if type(x)is dict and set(x)=={"numerator","denominator"}:
  if type(x["numerator"])is not str or type(x["denominator"])is not str:raise ValueError("Exact fraction strings")
  f=F(int(x["numerator"]),int(x["denominator"]))
  if (str(f.numerator),str(f.denominator))!=(x["numerator"],x["denominator"]):raise ValueError("Reduced fraction")
  return f
 raise TypeError("Explicit rational representation")
def dec(x):
 if type(x)is F:return Decimal(x.numerator)/Decimal(x.denominator)
 if type(x)is Decimal:return x
 if type(x)is float and math.isfinite(x):return Decimal.from_float(x)
 raise TypeError("Fraction or finite saved floating-point word")
def array(x,shape):
 if (x["schema"]!="ndu.modal4.public-array-words.v1" or x["dtype"]!="<f8"
     or x["shape"]!=list(shape) or x["typed_original_retained_separately"]is not True):raise ValueError("Exact F64 array projection")
 b=bytes.fromhex(x["data_hex"]);n=math.prod(shape)
 if len(b)!=8*n or x["bytes"]!=len(b) or hashlib.sha256(b).hexdigest()!=x["sha256"]:raise ValueError("Complete array bytes")
 v=struct.unpack("<"+"d"*n,b)
 if not all(map(math.isfinite,v)):raise ValueError("Finite retained array")
 return v
def close(actual,reference,label,checks):
 error=abs(dec(actual)-reference)
 checks.append({"label":label,"saved":actual,"reference":str(reference),"absolute_difference":str(error)})
 if error>TOL:raise ValueError("Numeric mismatch "+label)
def raw_ce(logs,values):
 if len(logs)!=len(values):raise ValueError("CE dimensions")
 terms=[dec(l)-4*dec(v) for l,v in zip(logs,values)];m=max(terms)
 return -(m+sum(((x-m).exp() for x in terms),Decimal(0)).ln())/4
def context_ce(values):
 terms=[dec(w)*(-4*dec(v)).exp() for w,v in zip(ALPHA,values)]
 if len(values)!=7:raise ValueError("Fixed context")
 return -sum(terms,Decimal(0)).ln()/4
def quality(r):
 qs=tuple(F(x) for x in r["per_modality"]);g=F(r["joint"])
 if len(qs)!=4 or any(not 0<=x<=1 for x in qs) or g!=sum(qs,F())/8+min(qs)/2:raise ValueError("Exact joint quality")
 return g

def c0_reference(s,children,label,checks):
 p,q=s["probability_plus"],s["complement"]
 if not 1/16<=p<=15/16 or q!=1.0-p:raise ValueError("Actual two-atom complement")
 raw=(F.from_float(q),F.from_float(p));total=sum(raw,F())
 weights=tuple(x/total for x in raw)
 for k in range(2):close(s["weights"][k],dec(weights[k]),label+".weight"+str(k),checks)
 xm,xp=map(dec,s["increments"]);vm,vp=map(dec,children)
 mean=dec(weights[0])*vm+dec(weights[1])*vp;z=(vp-vm)/(xp-xm)
 rho,kappa,amplitude=map(dec,s["coefficients"])
 if min(rho,kappa,amplitude)<0:raise ValueError("Declared nonnegative coefficients")
 t=(2*z).exp();t=(t-1)/(t+1);rhs=mean-amplitude*t*t
 def fun(y):return (1+rho)*y+kappa*y*y*y-rhs
 lo,hi=Decimal(-2),Decimal(2)
 if not fun(lo)<0<fun(hi):raise ValueError("Independent cubic bracket")
 for _ in range(260):
  mid=(lo+hi)/2
  if fun(mid)<0:lo=mid
  else:hi=mid
 y=(lo+hi)/2
 close(s["mean"],mean,label+".mean",checks);close(s["z"],z,label+".z",checks)
 close(s["value"],y,label+".value",checks)
 close(s["denominator"],1+rho+3*kappa*y*y,label+".denominator",checks)
 return y

def analyze(study,public,reg):
 if study["schema"]!="ndu.new7.S.actual-scoring-return.v1" or study["passed"]is not True or study["source_manifest_sha256"]!=S_SHA:raise ValueError("Fixed scoring profile")
 if public["schema"]!="ndu.new7.S.public-metrics.v1" or public["passed"]is not True or public["source_manifest_sha256"]!=S_SHA:raise ValueError("Public metric profile")
 if (public["aggregate"]!=study["aggregate"] or public["target_law_identity"]!=study["target_law_identity"]
     or public["generation_closure_identity"]!=study["generation_closure_identity"]):raise ValueError("Same actual return/public metric binding")
 agg=study["aggregate"];cohort=reg["cohort_weights"]
 if tuple(r["episode_id"] for r in public["rows"])!=EPISODES or set(study["objectives"])!=set(EPISODES):raise ValueError("Complete seven episodes")
 if agg["context_weights_exact"]!=[str(w) for w in ALPHA]:raise ValueError("Exact context law")
 for i,b in enumerate(cohort):
  if b["episode_id"]!=EPISODES[i] or b["numerator"]!="1" or b["denominator"]!=("8" if i<4 else "6"):raise ValueError("Original canonical cohort")
  if agg["cohort_binding"][i]!={**b,"numerator":1,"denominator":8 if i<4 else 6}:raise ValueError("Separate derived int binding")
  if public["rows"][i]["observation_identity"]!=b["observation_identity"]:raise ValueError("Observation order")
 logs_context=array(agg["context_log_mass_F64_words"],(1,7))
 masses=array(agg["context_weight_F64_words"],(7,))
 if masses!=tuple(float(w) for w in ALPHA):raise ValueError("Actual context weight words")
 checks=[];menus=[];statics={n:[] for n in NAMES}
 actual_rows={n:{"external":[],"ndu":[]} for n in NAMES}
 record_count=0;c0_count=0;paid_count=0

 for i,e in enumerate(EPISODES):
  pair=study["objectives"][e];fees=reg["per_row_fees"][i]["fees"]
  static_fees=tuple(map(frac,fees["static_total"]));terminal=tuple(map(frac,fees["terminal"]))
  current=tuple(map(frac,fees["current"]));root=frac(fees["dynamic_root"]);critic=frac(fees["critic"])
  gross_by={}
  for name in NAMES:
   r=pair[name];o=r["objective"];p=public["rows"][i]["candidates"][name]
   if (r["fees"]!=fees or o["fees"]!=fees or r["candidate"]!=name
       or r["actuator_identity"]!=reg["candidates"][name]["actuator_identity"]):raise ValueError("Same frozen owner/fees")
   for k in ("row_identity","actuator_identity","score_identity","hard_score_records"):
    if p[k]!=r[k]:raise ValueError("Public row differs from full retained score")
   if p["static_values"]!=o["static_values"] or p["external_CE"]!=o["machine_raw_log_external_ce"] or p["recursive_NDU"]!=o["recursive_ndu"]:raise ValueError("Public scalar binding")
   records=r["hard_score_records"];keys=[["static",m] for m in range(16)]
   if name=="joint":keys.extend([["paid",m,s] for m in range(4) for s in (-1,1)])
   if [x["branch"] for x in records]!=keys:raise ValueError("All hard branches in fixed order")
   gross=tuple(quality(x) for x in records);gross_by[name]=gross;record_count+=len(gross)
   net=tuple(gross[m]-static_fees[m] for m in range(16))
   if [float(x) for x in net]!=o["static_values"]:raise ValueError("Exact hard quality minus static fee")
   statics[name].append(net)
   actual_rows[name]["external"].append(o["machine_raw_log_external_ce"])
   actual_rows[name]["ndu"].append(o["recursive_ndu"])
   if name=="direct" and (o["machine_raw_log_external_ce"]!=float(net[15]) or o["recursive_ndu"]!=float(net[15]) or o["new_native_linearisations"]!=0):raise ValueError("Fixed Direct static15")
  if gross_by["joint"][0]!=gross_by["direct"][0] or pair["joint"]["hard_score_records"][0]["per_modality"]!=pair["direct"]["hard_score_records"][0]["per_modality"]:raise ValueError("Frozen static0 common quality")
  o=pair["joint"]["objective"];g=gross_by["joint"]
  logs=array(o["routing_log_words"],(5,));actions=array(o["action_values"],(5,))
  stop=g[15]-static_fees[15]-critic
  extnets=[stop];extlogs=[logs[0]];expected_actions=[float(statics["joint"][-1][15])]
  paid=[]
  for m in range(4):
   step=o["native_records"][m]
   if len(step["scalar_steps"])!=1:raise ValueError("One C0 scalar")
   s=step["scalar_steps"][0];children=tuple(float(g[16+2*m+k]-terminal[m]) for k in range(2))
   c0_reference(s,children,e+".C0."+str(m),checks);c0_count+=1
   if step["current_fees"]!=[float(current[m])] or step["values"]!=[s["value"]-float(current[m])]:raise ValueError("Current fee outside C0")
   expected_actions.append(float(step["values"][0])-float(root))
   delta=terminal[m]+current[m]+root-static_fees[15]
   if delta!=current[m]+F(1,1000):raise ValueError("Frozen paid-versus-Stop fee difference")
   for k,sgn in enumerate((-1,1)):
    net=g[16+2*m+k]-terminal[m]-current[m]-root-critic
    margin=stop-net
    paid.append({"modality":m,"sign":sgn,"gross_gain":str(g[16+2*m+k]-g[15]),"extra_fee":str(delta),"net_minus_routed_Stop":str(-margin),"Stop_margin":str(margin),"strictly_dominated":margin>0,"weakly_dominated":margin>=0})
    extnets.append(net);extlogs.append(logs[m+1]+math.log((s["complement"],s["probability_plus"])[k]));paid_count+=1
  if tuple(expected_actions)!=actions:raise ValueError("Actual action values and fees")
  if [frac(x) for x in o["actual_external_net_fractions"]]!=extnets:raise ValueError("All nine exact external nets")
  close(o["recursive_ndu"],raw_ce(logs,actions)-dec(float(critic)),e+".action_NDU",checks)
  close(o["machine_raw_log_external_ce"],raw_ce(extlogs,[float(x) for x in extnets]),e+".nine_path_external",checks)
  menus.append({"episode_id":e,"routed_Stop_net":str(stop),"static15_net":str(statics["joint"][-1][15]),"critic_fee":str(critic),"paid":paid,"all_paid_strictly_dominated":all(x["strictly_dominated"] for x in paid),"all_paid_weakly_dominated":all(x["weakly_dominated"] for x in paid),"pointwise_net_menu_upper":str(max(extnets))})

 static_reports={};context_reports={}
 for name in NAMES:
  saved=agg["candidates"][name]
  for metric,key in (("external","external_CE"),("ndu","recursive_NDU")):
   values=actual_rows[name][metric]
   if saved[key+"_row_values"]!=values:raise ValueError("Exact aggregate row list")
   ref=raw_ce(logs_context,values);close(saved[key],ref,name+".context."+metric,checks)
   context_reports[name+"."+metric]={"saved":saved[key],"raw_log_reference":str(ref),"normalized_exact_alpha_reference":str(context_ce(values))}
  static_reports[name]=[]
  for m in range(16):
   vals=[statics[name][i][m] for i in range(7)];s=saved["static_comparators"][m]
   if s["mask"]!=m or s["actual_net_fractions"]!=[str(x) for x in vals] or s["actual_row_values"]!=[float(x) for x in vals]:raise ValueError("All same-owner static comparisons")
   ref=raw_ce(logs_context,[float(x) for x in vals]);close(s["value"],ref,name+".static."+str(m),checks)
   static_reports[name].append({"mask":m,"saved":s["value"],"raw_log_reference":str(ref),"normalized_exact_net_reference":str(context_ce(vals))})
 if agg["joint_external_CE_minus_direct_static15"]!=agg["candidates"]["joint"]["external_CE"]-agg["candidates"]["direct"]["external_CE"]:raise ValueError("Primary fixed comparison")
 if (record_count,c0_count,paid_count)!=(280,28,56):raise ValueError("Complete retained matrix")
 dominated=all(m["all_paid_strictly_dominated"] for m in menus)
 weakly_dominated=all(m["all_paid_weakly_dominated"] for m in menus)
 critics=[frac(reg["per_row_fees"][i]["fees"]["critic"]) for i in range(7)]
 stop=[F(m["routed_Stop_net"]) for m in menus];upper=[F(m["pointwise_net_menu_upper"]) for m in menus]
 return {"schema":"ndu.new7.independent-saved-number-readback.v1","passed":True,
  "hard_joint_exact_checks":record_count,"hard_modality_values_checked":4*record_count,
  "static_net_exact_checks":224,"C0_real_reference_checks":c0_count,"paid_net_comparisons":paid_count,
  "numerical_checks":checks,"numeric_comparison_tolerance":str(TOL),
  "maximum_absolute_difference":str(max(Decimal(x["absolute_difference"]) for x in checks)),
  "context_reports":context_reports,"static_reports":static_reports,"joint_menu_rows":menus,
  "all_56_paid_leaves_strictly_below_routed_Stop":dominated,
  "all_56_paid_leaves_weakly_below_routed_Stop":weakly_dominated,
  "same_candidate_routing_upper_equals_static15_minus_common_critic":weakly_dominated and len(set(critics))==1,
  "common_critic_fee":str(critics[0]) if len(set(critics))==1 else None,
  "normalized_exact_net_menu_upper_decimal":str(context_ce(upper)),
  "normalized_exact_routed_Stop_CE_decimal":str(context_ce(stop)),
  "normalized_exact_joint_static15_CE_decimal":str(context_ce([r[15] for r in statics["joint"]])),
  "menu_scope":"Only these frozen generated seven-row outputs and original fees. The pointwise signed-leaf maximum is an upper bound, not a deployable candidate or a selected action.",
  "reference_scope":"80-digit Decimal is an independent real-function numerical comparison, not outward interval validation. Original reported primary metric remains raw-log F64 external CE.",
  "new_model_native_codec_target_encoder_optimizer_FD_DP_calls":0,
  "original_S_scientific_execution_repeated":False,"N7_candidate_or_hyperparameter_changed":False,
  "actual_S_normal_or_archive_admission_repeated_here":False}

def main():
 ap=argparse.ArgumentParser();ap.add_argument("--source-sha",required=True);ap.add_argument("--output",required=True);a=ap.parse_args()
 source=Path(__file__).read_bytes()
 if pin(source)["sha256"]!=a.source_sha:raise ValueError("Frozen numeric readback source")
 request_raw=__import__("sys").stdin.buffer.read(65537)
 if len(request_raw)>65536:raise ValueError("Bounded numeric readback request")
 request=json.loads(request_raw);inputs={}
 base="/home/qian-qi/work/ndu-new7-candidate-scoring-93254713-20261227-v2/first_scoring_v1/science/scored/"
 for key,name in (("study","SCORING_RETURN.json"),("public","PUBLIC_METRICS.json")):
  item=request[key]
  if item["path"]!=base+name or not 0<item["bytes"]<=16<<20:raise ValueError("Fixed completed numerical output only")
  inputs[key]=read_pin(item["path"],{k:item[k] for k in ("bytes","sha256")})
 reg_raw=read_pin(REG_PATH,{"bytes":55936,"sha256":REG_SHA})
 out=Path(a.output);os.umask(0o077);out.mkdir(mode=0o700,exist_ok=False)
 with (out/"INPUT.original.json").open("xb") as f:f.write(request_raw)
 with localcontext() as ctx:
  ctx.prec=80
  result=analyze(json.loads(inputs["study"]),json.loads(inputs["public"]),json.loads(reg_raw))
 result.update(source_sha256=a.source_sha,input_files=request,registration={"path":str(REG_PATH),**pin(reg_raw)})
 if Path(__file__).read_bytes()!=source:raise ValueError("Readback source changed")
 raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 with (out/"RESULT.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 print(json.dumps({"passed":True,"result":{"path":str(out/"RESULT.json"),**pin(raw)},"maximum_absolute_difference":result["maximum_absolute_difference"],"all_56_paid_leaves_strictly_below_routed_Stop":result["all_56_paid_leaves_strictly_below_routed_Stop"],"new_science_calls":0}))
if __name__=="__main__":main()
