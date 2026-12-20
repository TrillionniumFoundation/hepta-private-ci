"""Fixed rational counterexamples for stochastic NDU assumptions. ROOT-only execution."""
import sys,time
START=time.monotonic()
import hashlib,json,os,resource,signal,stat
from pathlib import Path
from fractions import Fraction as F

SCHEMA="hepta.continuous-time-stochastic-assumption-checks.v1"
GRID=((2,"1/16","1/4"),(3,"1/64","1/8"),(4,"1/256","1/16"),(5,"1/1024","1/32"))
MENU={"grid":[list(r) for r in GRID],"alpha0":"1/4",
      "panels":["same_moments_quartic","signed_third_cubic","random_reset_variance",
                "coefficient_scaling","outside_domain_monotonicity"],
      "proof_arithmetic":"Fraction_only","primary_laws":28,"conditional_laws":8,
      "primary_case_records":36,"new_inverse_solver_random_model_calls":0}
BUDGET={"work_CPU_seconds":10,"work_wall_seconds":20,"sealing_CPU_seconds":12,"sealing_wall_seconds":24,
        "alarm_seconds":25,"RLIMIT_CPU":[15,16],"RLIMIT_AS":134217728,"RLIMIT_FSIZE":1048576,
        "RLIMIT_NOFILE":64,"RLIMIT_CORE":0,"affinity_count":1,"nice_minimum":15,
        "maximum_total_output_bytes":2097152,"maximum_single_output_bytes":1048576,
        "new_model_LP_research_R_random_calls":0,"shared_budget_for_all_panels_and_h":True}
CAPS={"dyadic_grid_points":4,"primary_laws":28,"conditional_laws":8,"completed_laws":36,
      "atom_slots":88,"normalization_terms":88,"raw_moment_terms":352,"absolute_third_terms":88,
      "central_variance_terms":88,"pair_variance_terms":72,"variance_identity_checks":72,
      "paired_moment_cases":8,"reset_cases":4,"scale_cases":12,"monotonicity_pairs":4,
      "case_records":36,"model_calls":0,"LP_calls":0,"inverse_calls":0,"random_calls":0,
      "project_scientific_imports":0}
OUTPUTS=("ADMISSION.json","VECTORS.json","CASE_CHECKS.json","SCALE_CHECKS.json",
         "PROOF_MAP.json","RESULT.json","RECEIPT.json","MANIFEST.json")
COUNTS={"checks":0,**dict.fromkeys(CAPS,0)}
READS={}
WRITTEN=[]
OBSERVED={"laws":[],"cases":[],"scales":[]}
UNSEALED=False

class Rejected(Exception):pass
class Limited(Exception):pass
def need(ok,label):
 COUNTS["checks"]+=1
 if not ok:raise Rejected(label)
def work(sealing=False):
 if time.process_time()>(12 if sealing else 10) or time.monotonic()-START>(24 if sealing else 20):
  raise Limited("shared_CPU_or_wall_budget")
def count(name,amount=1):
 need(type(amount)is int and amount>0 and COUNTS[name]+amount<=CAPS[name],"fixed work cap: "+name)
 COUNTS[name]+=amount
def bounded(value):
 need(isinstance(value,F) and max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=512,
      "bounded exact rational")
 return value
def rat(raw):
 need(type(raw)is str and raw.count("/")==1,"explicit rational spelling")
 a,b=raw.split("/");n,d=int(a),int(b)
 need(str(n)==a and str(d)==b and d>0,"canonical rational integers")
 v=bounded(F(n,d));need(str(v.numerator)+"/"+str(v.denominator)==raw,"reduced rational")
 return v
def pair(value):
 value=bounded(value);return [str(value.numerator),str(value.denominator)]
def parse(raw):
 def unique(rows):
  out={}
  for k,v in rows:need(k not in out,"duplicate JSON key");out[k]=v
  return out
 def forbidden(value):raise Rejected("non-integer JSON number: "+str(value))
 return json.loads(raw,object_pairs_hook=unique,parse_float=forbidden,parse_constant=forbidden)
def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
         "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def stamp(s):
 return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink"))
def read_file(path,maximum,sealing=False):
 work(sealing);path=Path(path)
 need(path.is_absolute() and ".." not in path.parts and
      not any(p.is_symlink() for p in (path,*path.parents)),"absolute non-symlink input")
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as stream:
  before=os.fstat(stream.fileno())
  need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=maximum,"bounded regular input")
  raw=stream.read(maximum+1);after=os.fstat(stream.fileno())
 need(stamp(before)==stamp(after)==stamp(path.lstat()) and len(raw)==before.st_size,"full stable input bytes")
 return raw
def read_pin(pin,sealing=False):
 need(type(pin)is dict and set(pin)=={"path","bytes","sha256"},"pin fields")
 need(type(pin["bytes"])is int and 0<pin["bytes"]<=16<<20,"pin size")
 raw=read_file(pin["path"],16<<20,sealing)
 need(len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"pinned whole bytes")
 return raw


def limits():
 need(sys.platform=="linux" and sys.version_info[:3]==(3,12,16) and sys.flags.isolated and
      sys.flags.no_site and sys.dont_write_bytecode,"frozen isolated no-site Python")
 observed={}
 for name,soft,hard in (("CPU",15,16),("AS",134217728,134217728),("FSIZE",1048576,1048576),
                        ("NOFILE",64,64),("CORE",0,0)):
  kind=getattr(resource,"RLIMIT_"+name);a,b=resource.getrlimit(kind)
  hard=hard if b==resource.RLIM_INFINITY else min(hard,b)
  soft=min(soft,hard) if a==resource.RLIM_INFINITY else min(soft,hard,a)
  resource.setrlimit(kind,(soft,hard));observed[name]=list(resource.getrlimit(kind))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 nice=os.getpriority(os.PRIO_PROCESS,0)
 if nice<15:os.nice(15-nice)
 signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(25)
 need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)>=15,"one core and nice")
 return {"python":sys.version,"executable":str(Path(sys.executable).resolve()),"rlimits":observed,
         "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
         "alarm_seconds":25,"effective_limits_use_inherited_minimum":True,"budget":BUDGET,
         "START_not_reset":True,"cgroup_claimed":False,"external_watchdog_claimed":False}
def admission(spec,request):
 need(type(spec)is dict and set(spec)=={"schema","state","source","files","runtime","input_path","output","menu","scope"},
      "fixed request fields")
 need(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_EXACT_RATIONAL_ASSUMPTION_MENU","fixed request identity")
 need(spec["menu"]==MENU and spec["scope"]=="EXACT_FINITE_VECTORS_NOT_STOCHASTIC_GLOBAL_CONVERGENCE","fixed scope")
 root=Path(__file__).resolve().parent
 need(spec["source"]["path"]==str(Path(__file__).resolve()) and spec["input_path"]==str(root/"INPUT.json")
      and spec["output"]==str(root/"actual_one"),"fixed local namespace")
 need(set(spec["files"])=={"theory","proof","vectors","budget","contract","prior_budget"},"fixed document bindings")
 READS["source"]=(spec["source"],read_pin(spec["source"]))
 for key,pin in spec["files"].items():READS[key]=(pin,read_pin(pin))
 need(parse(READS["budget"][1])==BUDGET,"exact fixed budget")
 prior=parse(READS["prior_budget"][1])
 for key in BUDGET:
  if key!="shared_budget_for_all_panels_and_h":
   need(prior[key]==BUDGET[key],"original deterministic resource limit retained: "+key)
 need(prior["shared_budget_for_all_laws_and_N"] is True,"prior shared budget")
 executable=spec["runtime"]
 need(executable["path"]==str(Path(sys.executable).resolve()),"exact interpreter path")
 READS["runtime"]=(executable,read_pin(executable))
 raw=read_file(spec["input_path"],16384)
 need(raw==request,"stdin equals complete INPUT.json")
 READS["input"]=({"path":spec["input_path"],"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},raw)
 return root

def law(name,n,atoms,conditional=False):
 work();count("conditional_laws" if conditional else "primary_laws")
 record={"name":name,"n":n,"conditional":conditional,"atoms":[],"complete":False}
 OBSERVED["laws"].append(record)
 total=F(0);raw=[F(0),F(0),F(0),F(0)];abs3=F(0)
 for value,prob in atoms:
  count("atom_slots");value=bounded(value);prob=bounded(prob)
  need(0<prob<=1,"strictly positive bounded atom probability")
  record["atoms"].append({"value":pair(value),"probability":pair(prob)})
  count("normalization_terms");total+=prob
  for k in range(1,5):
   count("raw_moment_terms");raw[k-1]+=prob*value**k
  count("absolute_third_terms");abs3+=prob*abs(value)**3
 need(total==1,"exact probability normalization")
 mean=bounded(raw[0]);second=bounded(raw[1]);central=F(0);pairvar=F(0)
 for value,prob in atoms:
  count("central_variance_terms");central+=prob*(value-mean)**2
 for i in range(len(atoms)):
  for j in range(i+1,len(atoms)):
   count("pair_variance_terms")
   pairvar+=atoms[i][1]*atoms[j][1]*(atoms[i][0]-atoms[j][0])**2
 var=bounded(second-mean**2)
 count("variance_identity_checks");need(var==central,"raw/central variance equality")
 count("variance_identity_checks");need(var==pairvar and var>=0,"raw/pair variance equality and sign")
 for v in raw:bounded(v)
 bounded(abs3);count("completed_laws")
 record.update({"complete":True,"probability_sum":pair(total),"raw_moments_1_to_4":[pair(v) for v in raw],
                "absolute_third_moment":pair(abs3),"mean":pair(mean),"variance":pair(var),
                "central_variance":pair(central),"pair_variance":pair(pairvar)})
 return {"mean":mean,"var":var,"raw":raw,"abs3":abs3,"name":name,"atoms":atoms}
def case(panel,n,detail,scale=False):
 count("case_records")
 row={"panel":panel,"n":n,**detail,"exact_finite_identity_verified":True}
 OBSERVED["scales" if scale else "cases"].append(row)


def run_cases():
 alpha=F(1,4)
 for n,hraw,sraw in GRID:
  work();count("dyadic_grid_points");h=rat(hraw);s=rat(sraw)
  need(h==F(1,4**n) and s==F(1,2**n) and s*s==h,"fixed dyadic h and rational square root")
  rare=law("quartic_rare",n,[(F(-1),h/2),(F(0),1-h),(F(1),h/2)])
  diff=law("quartic_diffusion",n,[(-s,F(1,2)),(s,F(1,2))])
  count("paired_moment_cases")
  need(rare["mean"]==diff["mean"]==0 and rare["var"]==diff["var"]==h,"quartic same exact mean and covariance")
  need(rare["raw"][3]==h and diff["raw"][3]==h*h,"quartic expectations h versus h squared")
  need(rare["abs3"]==h and diff["abs3"]==h*s,"quartic absolute third moments")
  for item in (rare,diff):
   case("same_moments_quartic",n,{"law":item["name"],"h":pair(h),"mean":pair(item["mean"]),
     "variance":pair(item["var"]),"quartic_expectation":pair(item["raw"][3]),
     "local_diffusion_generator_at_zero":pair(F(0)),
     "one_step_residual":pair(item["raw"][3]),"residual_divided_by_h":pair(item["raw"][3]/h),
     "absolute_third_divided_by_h_sqrt_h":pair(item["abs3"]/(h*s))})
  skew=law("cubic_skew",n,[(-s,F(2,3)),(2*s,F(1,3))])
  symmetric=law("cubic_symmetric",n,[(-2*s,F(1,4)),(F(0),F(1,2)),(2*s,F(1,4))])
  count("paired_moment_cases")
  need(skew["mean"]==symmetric["mean"]==0 and skew["var"]==symmetric["var"]==2*h,"cubic same exact mean and covariance")
  need(skew["raw"][2]==2*h*s and symmetric["raw"][2]==0,"signed third residual")
  need(skew["raw"][3]==6*h*h and symmetric["raw"][3]==8*h*h,"bounded fourth moments")
  need(skew["abs3"]==F(10,3)*h*s and symmetric["abs3"]==4*h*s,"absolute third moment scale")
  for item in (skew,symmetric):
   case("signed_third_cubic",n,{"law":item["name"],"h":pair(h),"mean":pair(item["mean"]),
     "variance":pair(item["var"]),"cubic_expectation":pair(item["raw"][2]),
     "local_diffusion_generator_at_zero":pair(F(0)),
     "one_step_residual":pair(item["raw"][2]),
     "residual_divided_by_h_sqrt_h":pair(item["raw"][2]/(h*s)),
     "residual_divided_by_h_squared":pair(item["raw"][2]/(h*h)),
     "absolute_third_divided_by_h_sqrt_h":pair(item["abs3"]/(h*s)),
     "fourth_moment_divided_by_h_squared":pair(item["raw"][3]/(h*h))})
  v=F(1,2);hazard=F(1,2);p0=1-h*hazard;pj=h*hazard
  combined=law("random_reset_mixture",n,[(v-s/4,p0/2),(v+s/4,p0/2),(F(0),pj/2),(F(1,2),pj/2)])
  no_event=law("random_reset_conditional_diffusion",n,[(v-s/4,F(1,2)),(v+s/4,F(1,2))],True)
  mark=law("random_reset_conditional_mark",n,[(F(0),F(1,2)),(F(1,2),F(1,2))],True)
  count("reset_cases")
  need(all(0<=value<=1 for value,_ in combined["atoms"]),"reset values in common unit interval")
  need(no_event["mean"]==v and no_event["var"]==h/16,"conditional diffusion moments")
  need(mark["mean"]==F(1,4) and mark["var"]==F(1,16),"conditional random mark moments")
  jump_square=mark["var"]+(mark["mean"]-v)**2
  gamma=no_event["var"]/h+hazard*jump_square
  mixture_var=p0*no_event["var"]+pj*mark["var"]+p0*pj*(mark["mean"]-no_event["mean"])**2
  need(jump_square==F(1,8) and gamma==F(1,8),"complete jump square and total risk rate")
  need(combined["mean"]==v-h/8,"mixture mean")
  need(combined["var"]==mixture_var==h/8-F(3,64)*h*h,"exact total mixture variance")
  need(combined["var"]-h*gamma==-F(3,64)*h*h,"second-order variance remainder")
  missing_within=hazard*mark["var"];missing_between=hazard*(mark["mean"]-v)**2
  need(missing_within==missing_between==F(1,32),"both omitted jump terms have positive first-order rates")
  case("random_reset_variance",n,{"law":combined["name"],"h":pair(h),"current_value":pair(v),
    "hazard":pair(hazard),"no_event_probability":pair(p0),"event_probability":pair(pj),
    "conditional_diffusion_mean":pair(no_event["mean"]),"conditional_diffusion_variance":pair(no_event["var"]),
    "mark_mean":pair(mark["mean"]),"mark_variance":pair(mark["var"]),"mark_mean_difference_squared":pair((mark["mean"]-v)**2),
    "jump_square":pair(jump_square),"Gamma":pair(gamma),"mean":pair(combined["mean"]),
    "variance":pair(combined["var"]),"total_variance_decomposition":pair(mixture_var),
    "variance_minus_h_Gamma":pair(combined["var"]-h*gamma),
    "missing_rate_if_mean_mark_only":pair(missing_within),"missing_rate_if_mark_variance_only":pair(missing_between)})


  scales=(("fixed",alpha,F(1,32)-F(3,256)*h),
          ("times_h",alpha*h,h/F(32)-F(3,256)*h*h),
          ("divided_by_h",alpha/h,F(1,32)/h-F(3,256)))
  for label,coefficient,expected_rate in scales:
   count("scale_cases")
   rate=coefficient*combined["var"]/h
   need(rate==expected_rate,"exact risk coefficient scale: "+label)
   gate=2*coefficient<=1
   need(gate==(label!="divided_by_h"),"common unit interval sufficient gate")
   case("coefficient_scaling",n,{"scale":label,"h":pair(h),"alpha_h":pair(coefficient),
     "variance":pair(combined["var"]),"risk_penalty_per_step":pair(coefficient*combined["var"]),
     "risk_penalty_per_unit_time":pair(rate),"analytical_rate":pair(expected_rate),
     "common_interval":[pair(F(0)),pair(F(1))],"two_alpha_interval_width":pair(2*coefficient),
     "common_interval_sufficient_monotonicity_gate":gate,
     "gate_failure_is_not_a_claim_that_every_fixed_law_is_nonmonotone":True},True)
  x=law("monotonicity_low_high_5_over_2",n,[(F(0),1-h),(F(5,2),h)])
  y=law("monotonicity_low_high_3",n,[(F(0),1-h),(F(3),h)])
  count("monotonicity_pairs")
  need(all(px==py and vx<=vy for (vx,px),(vy,py) in zip(x["atoms"],y["atoms"])),"same probabilities and pathwise order")
  ce_x=x["mean"]-alpha*x["var"];ce_y=y["mean"]-alpha*y["var"]
  delta=ce_y-ce_x
  need(0<h<F(3,11) and delta==h*(11*h-3)/16 and delta<0,"strict CE reverse order outside domain")
  need(2*alpha*3==F(3,2)>1,"common support exceeds universal monotonicity domain")
  case("outside_domain_monotonicity",n,{"lower_law":x["name"],"upper_law":y["name"],
    "h":pair(h),"alpha":pair(alpha),"common_support":[pair(F(0)),pair(F(3))],
    "two_alpha_support_width":pair(2*alpha*3),"pathwise_order_verified":True,
    "CE_lower_law":pair(ce_x),"CE_upper_law":pair(ce_y),"CE_upper_minus_lower":pair(delta),
    "analytical_difference":pair(h*(11*h-3)/16),"CE_order_strictly_reversed":True,
    "inverse_evaluated":False,"increasing_inverse_preserves_reversal_is_an_analytical_statement":True})

def emit(directory,name,value):
 global UNSEALED
 work(True);need(not UNSEALED and name in OUTPUTS and name not in {r["name"] for r in WRITTEN},"fresh bounded output")
 raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 need(len(raw)<=1048576 and sum(r["bytes"] for r in WRITTEN)+len(raw)<=2097152,"output byte caps")
 UNSEALED=True
 with (directory/name).open("xb") as stream:
  need(stream.write(raw)==len(raw),"complete output write");stream.flush();os.fsync(stream.fileno())
 need((directory/name).read_bytes()==raw,"whole local output readback")
 WRITTEN.append({"name":name,**identity(raw)});UNSEALED=False

def main():
 directory=None;owned=False;runtime=None;postimages=False
 status,reason,exit_code="UNKNOWN_PREFIX",None,1
 try:
  runtime=limits();request=sys.stdin.buffer.read(16385)
  need(0<len(request)<=16384,"bounded complete request")
  spec=parse(request);root=admission(spec,request)
  directory=Path(spec["output"])
  need(not directory.exists() and directory.parent==root and
       not any(p.is_symlink() for p in (directory,*directory.parents)),"fresh output namespace")
  directory.mkdir(mode=0o700);owned=True
  emit(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","input_pins":{k:p for k,(p,_) in READS.items()},
    "runtime":runtime,"menu":MENU,"caps":CAPS,"scope":spec["scope"],"unique_ROOT_launch_required":True})
  run_cases()
  need(all(COUNTS[k]==v for k,v in CAPS.items()),"all fixed menu counts complete")
  need(len(OBSERVED["laws"])==36 and len(OBSERVED["cases"])==24 and len(OBSERVED["scales"])==12,
       "all law and primary-case records retained")
  for pin,raw in READS.values():need(read_pin(pin)==raw,"all original input postimages equal")
  postimages=True;status,exit_code="COMPLETE_EXACT_STOCHASTIC_ASSUMPTION_COUNTEREXAMPLES",0
 except Rejected as error:status,reason="REJECTED_INPUT_OR_FORMULA",str(error)
 except (Limited,MemoryError,TimeoutError) as error:status,reason="UNKNOWN_RESOURCE_PREFIX",type(error).__name__+":"+str(error)
 except OSError as error:status,reason="UNKNOWN_IO_PREFIX",type(error).__name__+":"+str(error)
 except Exception as error:status,reason="UNKNOWN_IMPLEMENTATION_PREFIX",type(error).__name__+":"+str(error)
 primary={"status":status,"reason":reason,"exit_code":exit_code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned or UNSEALED:raise Limited("not sealable")
  emit(directory,"VECTORS.json",{"schema":SCHEMA+".vectors","all_primary_and_conditional_laws":OBSERVED["laws"]})
  emit(directory,"CASE_CHECKS.json",{"schema":SCHEMA+".case-checks","cases":OBSERVED["cases"]})
  emit(directory,"SCALE_CHECKS.json",{"schema":SCHEMA+".scale-checks","cases":OBSERVED["scales"]})
  emit(directory,"PROOF_MAP.json",{"schema":SCHEMA+".proof-map","primary_complete":exit_code==0,
    "verified_scope":"Exact finite vectors, moment identities, variance decomposition, scale identities and counterexamples",
    "asymptotic_formula_source":"Pinned THEORY_ZH.md and LOCAL_ERROR_PROOF_ZH.md; finite checks alone do not prove limits",
    "diffusion_moment_matching_sufficient":False,"O_h_squared_from_first_two_moments_only":False,
    "random_reset_mark_variance_or_mean_gap_may_be_dropped":False,
    "full_stochastic_viscosity_convergence_proved":False,"shared_theta_global_optimum_proved":False,
    "actual_learned_kernel_or_quality_constraints_verified":False,"original_deterministic_cases_replayed":False})
  emit(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"complete":exit_code==0,
    "scope":"Exact finite rational assumption checks only","model_LP_inverse_random_calls":0,
    "PDE_comparison_or_shared_network_optimum_proved":False,"actual_multimodal_quality_verified":False,
    "original_lower_upper_or_thresholds_changed":False,"adopted_as_real_model_validation":False})
  emit(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,
    "CPU_seconds":time.process_time(),"wall_seconds":time.monotonic()-START,
    "maxrss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
    "all_input_postimages_verified":postimages,"proof_arithmetic":"integers and Fraction only",
    "timers_are_not_proof_quantities":True,"project_scientific_imports":0,
    "count_scope":"Explicit guarded menu work, not all native integer or Fraction operations"})
  emit(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(WRITTEN),"manifest_excludes_itself":True})
  need({p.name for p in directory.iterdir()}==set(OUTPUTS) and len(WRITTEN)==8,"complete exact output namespace")
  work(True);complete=True
 except Exception as error:status,reason,exit_code="UNKNOWN_PUBLICATION_PREFIX",type(error).__name__+":"+str(error),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":exit_code,"primary":primary,
  "publication_complete":complete,"files":len(WRITTEN),"bytes":sum(r["bytes"] for r in WRITTEN)},sort_keys=True),flush=True)
 return exit_code

if __name__=="__main__":raise SystemExit(main())
