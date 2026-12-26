"""Check supplied rational certificates; never compute new minimizers."""
from fractions import Fraction as F
import hashlib,io,json,math,os,resource,signal,time,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
INPUT=Path("/workspace/scratch/601614ff46a5/root_wsp_v72/hcsn_shared_force_floor_v74/RESULT.json")
ARCHIVE=Path("/workspace/scratch/da8d4b2df479/audit/reachable_inverse_v3_run3/RESULTS.zip")
RH="cf8c4c884837041e4d5c3d6f0f6211015c1ac698150e62aba76680bae2a449be"
AH="f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73"
SH="b2a509e4f45c14d1d429074cc11f68a90a5b6bb3166d275eb7c3498141878fd0"
resource.setrlimit(resource.RLIMIT_CPU,(10,12));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
def limit(s,*_):raise TimeoutError("CPU soft limit" if s==signal.SIGXCPU else "wall limit")
signal.signal(signal.SIGXCPU,limit);signal.signal(signal.SIGALRM,limit);signal.alarm(30)
start=time.monotonic();cpu=time.process_time();checks=0
a={"schema":"hcsn-v3-independent-saved-certificate-validation-v74","status":"RUNNING","systems":[],"aggregates":[],"input_members":[],"result_sha256":RH,"archive_sha256":AH,"new_optimization_solves":0,"model_calls":0,"checkpoint_writes":0}
def sha(x):return hashlib.sha256(x).hexdigest()
def need(x,label):
 global checks
 checks+=1
 if not x:raise ValueError(label)
def unpack(x):
 need(type(x) is dict and set(x)=={"numerator","denominator","float"},"rational schema")
 need(all(type(x[k]) is str and len(x[k])<=4096 for k in ("numerator","denominator")),"rational string bound")
 n,d=int(x["numerator"]),int(x["denominator"]);need(d>0,"denominator");v=F(n,d)
 need((v.numerator,v.denominator)==(n,d),"canonical rational")
 need(type(x["float"]) in (int,float) and math.isfinite(x["float"]) and float(v)==x["float"],"float projection")
 return v
def frac(v):
 need(type(v) in (int,float) and math.isfinite(v) and abs(v)<1e20,"input scalar")
 return F(v)
def dot(x,y):
 need(len(x)==len(y),"dot dimensions");return sum((u*v for u,v in zip(x,y)),F(0))
def mv(g,c):return [dot(row,c) for row in g]
def obj(g,h,y,n,c):return (dot(c,mv(g,c))-2*dot(h,c)+y)/n
try:
 b=INPUT.read_bytes();need(len(b)==235264 and sha(b)==RH,"result identity");r=json.loads(b)
 need(r["status"]=="COMPLETE_SAVED_QUADRATIC_DIAGNOSTIC" and r["source_sha256"]==SH,"source and completion")
 need(r["linear_system_solves_completed"]==80 and r["exact_ldl_decompositions_completed"]==16,"reported solve counts")
 need(all(r[k]==0 for k in ("model_executions","checkpoint_writes","body_derivatives","neural_optimizer_steps")),"zero model counters")
 b=ARCHIVE.read_bytes();need(len(b)==1769490 and sha(b)==AH,"archive identity");z=zipfile.ZipFile(io.BytesIO(b))
 inputs={}
 for i in range(4):
  inputs[i]={}
  for name in ("COLLOCATION.json","REGRESSION.json"):
   member=f"inverse_output/round_0/candidate_{i}/{name}"
   need(z.namelist().count(member)==1,"unique member");raw=z.read(member);need(len(raw)<=32768,"member bound")
   inputs[i][name]=json.loads(raw);a["input_members"].append({"member":member,"bytes":len(raw),"sha256":sha(raw)})
 need(r["input_members"]==a["input_members"],"member binding")
 need(len(r["systems"])==16 and {(s["candidate"],s["cell"]) for s in r["systems"]}=={(i,j) for i in range(4) for j in range(4,8)},"registered systems")
 values={};active_count=0;ridge_active=0
 for s in r["systems"]:
  i=s["candidate"];j=s["cell"]-4;q=inputs[i]["COLLOCATION.json"];reg=inputs[i]["REGRESSION.json"];n=q["rows"][j]
  need(n==s["rows"]==20480 and q["scale"]==s["scale"]==[1,.5,.25,.125][i] and q["feasible"] and reg["success"],"system identity")
  g=[[frac(v) for v in row] for row in q["gram"][j]];h=[frac(v) for v in q["rhs"][j]];y=frac(q["y_square"][j])
  need(len(g)==8 and all(len(row)==8 for row in g) and len(h)==8,"matrix dimensions")
  need(all(g[k][m]==g[m][k] for k in range(8) for m in range(8)),"symmetry")
  d=[unpack(v) for v in s["ldl_positive_diagonal"]];need(len(d)==8 and all(v>0 for v in d),"saved positive D")
  l=[[F(k==m) for m in range(8)] for k in range(8)]
  # Reconstruct L from the supplied D, then check its certificate. No optimizer solve.
  for k in range(8):
   for m in range(k):l[k][m]=(g[k][m]-sum((l[k][t]*d[t]*l[m][t] for t in range(m)),F(0)))/d[m]
  need(all(sum((l[k][t]*d[t]*l[m][t] for t in range(8)),F(0))==g[k][m] for k in range(8) for m in range(8)),"saved SPD certificate")
  c=[unpack(v) for v in s["constrained_coefficients"]];u=[unpack(v) for v in s["unconstrained_coefficients"]]
  need(len(c)==len(u)==8 and mv(g,u)==h,"unconstrained stationary point")
  lower=F(1e-8);mask=s["constrained_best_mask"];need(type(mask) is int and 0<=mask<4,"mask")
  active={k for k in (6,7) if mask&(1<<(k-6))};grad=[v-w for v,w in zip(mv(g,c),h)]
  need(all(c[k]>=lower for k in (6,7)),"primal")
  need(all(c[k]==lower and grad[k]>=0 for k in active),"active dual")
  need(all(grad[k]==0 for k in range(8) if k not in active),"free stationary")
  need(all((c[k]-lower)*grad[k]==0 for k in (6,7)),"complementarity")
  need(grad==[unpack(v) for v in s["constrained_gradient_half_unnormalized"]],"saved gradient")
  anchor=[frac(v) for v in reg["cells"][j]["raw_anchor_effective_coefficients"]]
  fitted=[frac(v) for v in reg["cells"][j]["chosen"]["effective_coefficients"]]
  need(len(anchor)==len(fitted)==8 and all(point[k]>=lower for point in (anchor,fitted) for k in (6,7)),"reference feasibility")
  av,rv,fv,uv=[obj(g,h,y,n,point) for point in (anchor,fitted,c,u)]
  for key,v in zip(("anchor_value","ridge_value","constrained_floor","unconstrained_floor"),(av,rv,fv,uv)):need(unpack(s[key])==v,"exact "+key)
  need(uv<=fv<=av and fv<=rv,"minimum bounds")
  need(s["negative_saved_quadratic_floor"]==(fv<0) and s["coefficients_applied_to_model"] is False,"scope")
  need({v["mask"] for v in s["active_sets"]}==set(range(4)),"all masks retained")
  win=[v for v in s["active_sets"] if v["mask"]==mask];need(len(win)==1 and win[0]["kkt_valid"] is True and unpack(win[0]["value"])==fv,"chosen mask")
  values[i,j]=(av,rv,fv,uv);active_count+=bool(active);ridge_active+=reg["cells"][j]["chosen"]["active_gain_mask"]!=0
  a["systems"].append({"candidate":i,"scale":s["scale"],"cell":j+4,"spd_certificate":True,"unconstrained_stationarity":True,"constrained_kkt":True,"four_exact_objectives":True,"active_gain_mask":mask,"negative_floor":fv<0})
 need(len(r["scale_aggregates"])==4,"aggregate count")
 for i,s in enumerate(r["scale_aggregates"]):
  need(s["candidate"]==i and s["scale"]==[1,.5,.25,.125][i],"scale order")
  av,rv,fv,uv=[sum((values[i,j][k] for j in range(4)),F(0))/4 for k in range(4)]
  expected={"anchor_mse":av,"ridge_mse":rv,"gain_constrained_floor_mse":fv,"unconstrained_floor_mse":uv,"anchor_to_ridge_reduction":av-rv,"ridge_to_gain_constrained_floor_reduction":rv-fv,"positive_gain_constraint_excess":fv-uv}
  if av>0:expected.update({"remaining_fraction_of_anchor":fv/av,"additional_fraction_of_anchor_reducible_without_ridge":(rv-fv)/av})
  else:need(s["remaining_fraction_of_anchor"] is None and s["additional_fraction_of_anchor_reducible_without_ridge"] is None,"undefined ratios")
  for key,v in expected.items():need(unpack(s[key])==v,"exact aggregate "+key)
  need((av-rv)+(rv-fv)==av-fv,"telescoping reduction")
  a["aggregates"].append({"candidate":i,"scale":s["scale"],**{key:float(v) for key,v in expected.items()}})
 a.update({"status":"PASS_EXACT_SAVED_CERTIFICATES","active_gain_systems":active_count,"original_ridge_active_gain_systems":ridge_active,"spd_certificates":16,"unconstrained_certificates":16,"constrained_kkt_certificates":16,"alternative_mask_points_recomputed":False,"scope":"Stored binary64 quadratics; original accumulation error unbounded; no model or free-rollout improvement theorem"})
except Exception as e:a.update({"status":"FAILED_PREFIX_RETAINED","failure":{"type":type(e).__name__,"message":str(e)}})
finally:
 signal.alarm(0);a.update({"checks":checks,"wall_seconds":time.monotonic()-start,"cpu_seconds":time.process_time()-cpu,"verification_source_sha256":sha(Path(__file__).read_bytes())})
 out=HERE/"ACTUAL_CERTIFICATE_VALIDATION.json"
 with out.open("x") as f:json.dump(a,f,ensure_ascii=False,indent=2);f.write("\n")
 print(json.dumps({"status":a["status"],"systems":len(a["systems"]),"aggregates":len(a["aggregates"]),"checks":checks,"wall":a["wall_seconds"],"cpu":a["cpu_seconds"],"output_sha256":sha(out.read_bytes()),"failure":a.get("failure")}))
