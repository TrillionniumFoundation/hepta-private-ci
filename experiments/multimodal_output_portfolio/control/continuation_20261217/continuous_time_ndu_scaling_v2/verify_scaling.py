"""One fixed deterministic NDU time-scaling enclosure menu. ROOT-only execution."""
import sys,time
START=time.monotonic()
import hashlib,json,os,resource,signal,stat
from pathlib import Path
from fractions import Fraction as F

SCHEMA="hepta.continuous-time-ndu-scaling.v2"
N_VALUES=(2,4,8,16,32,64,128,256,512,1024)
Q=1<<64
QR=1<<96
C=F(3,4)
T=F(2)
DELTA=F(1,8)
KAPPA=F(1,64)
C_WORD=3*Q//4
LAWS=("fixed_h","scaled_h")
OUTPUTS=("ADMISSION.json","REFERENCE.json","FIXED_TRAJECTORIES.json",
         "SCALED_TRAJECTORIES.json","COMPARISONS.json","RESULT.json","RECEIPT.json","MANIFEST.json")
MENU={"T":["2","1"],"c":["3","4"],"delta":["1","8"],"kappa":["1","64"],"r":["0","1"],
      "N_values":list(N_VALUES),"laws":list(LAWS),"trajectory_grid_bits":64,
      "inverse_rounds":64,"reference_grid_bits":96,"reference_rounds":96,"exp_last_term":64}
BUDGET={"work_CPU_seconds":10,"work_wall_seconds":20,"sealing_CPU_seconds":12,"sealing_wall_seconds":24,
        "alarm_seconds":25,"RLIMIT_CPU":[15,16],"RLIMIT_AS":134217728,"RLIMIT_FSIZE":1048576,
        "RLIMIT_NOFILE":64,"RLIMIT_CORE":0,"affinity_count":1,"nice_minimum":15,
        "maximum_total_output_bytes":2097152,"maximum_single_output_bytes":1048576,
        "new_model_LP_research_R_random_calls":0,"shared_budget_for_all_laws_and_N":True}
CAPS={"menu_cases":20,"complete_steps":4092,"interval_inverse_calls":4092,"endpoint_roots":8184,
      "paired_bisection_rounds":261888,"midpoint_polynomial_comparisons":523776,
      "endpoint_bracket_comparisons":16368,"exp_terms":65,"exp_tail_terms":1,
      "reference_bisection_rounds":96,"reference_midpoint_square_comparisons":192,
      "reference_endpoint_comparisons":2,"fixed_analytic_bounds":10,"scaled_error_checks":10,
      "delta_one_full_trajectory_checks":1,"model_calls":0,"LP_calls":0,
      "research_R_module_calls":0,"random_calls":0,"project_scientific_imports":0}
COUNTS={"checks":0,**dict.fromkeys(CAPS,0)}
READS={}
WRITTEN=[]
OBSERVED={"reference":None,"fixed":[],"scaled":[],"comparisons":None}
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
 need(isinstance(value,F) and max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=8192,
      "bounded exact rational")
 return value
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
 need(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_ONE_DETERMINISTIC_SCALING_MENU","fixed request identity")
 need(spec["menu"]==MENU and spec["scope"]=="DETERMINISTIC_SCALING_NOT_MULTIMODAL_QUALITY","fixed scientific menu")
 root=Path(__file__).resolve().parent
 need(spec["source"]["path"]==str(Path(__file__).resolve()) and
      spec["input_path"]==str(root/"INPUT.json") and spec["output"]==str(root/"actual_one"),"fixed local namespace")
 need(set(spec["files"])=={"theory","budget","contract"},"fixed document bindings")
 READS["source"]=(spec["source"],read_pin(spec["source"]))
 for key,pin in spec["files"].items():READS[key]=(pin,read_pin(pin))
 need(parse(READS["budget"][1])==BUDGET,"exact original budget")
 executable=spec["runtime"]
 need(executable["path"]==str(Path(sys.executable).resolve()),"exact interpreter path")
 READS["runtime"]=(executable,read_pin(executable))
 raw=read_file(spec["input_path"],65536)
 need(raw==request,"stdin equals complete INPUT.json")
 READS["input"]=({"path":spec["input_path"],"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},raw)
 return root

def inverse_interval(lower,upper,N,law):
 work();need(type(lower)is int and type(upper)is int and 0<=lower<=upper<=C_WORD and
             N in N_VALUES and law in LAWS,"inverse fixed domain")
 count("interval_inverse_calls");count("endpoint_roots",2)
 A,B=(72,64) if law=="fixed_h" else (32*N+8,32*N)
 K=A*Q*Q;rhs0=B*lower*Q*Q;rhs1=B*upper*Q*Q
 left0=left1=0;right0=right1=Q
 need(COUNTS["paired_bisection_rounds"]+64<=CAPS["paired_bisection_rounds"] and
      COUNTS["midpoint_polynomial_comparisons"]+128<=CAPS["midpoint_polynomial_comparisons"],
      "whole fixed 64-round inverse capacity")
 for _ in range(64):
  COUNTS["paired_bisection_rounds"]+=1
  COUNTS["midpoint_polynomial_comparisons"]+=2
  middle=(left0+right0)//2
  if middle*(K+middle*middle)<=rhs0:left0=middle
  else:right0=middle
  middle=(left1+right1)//2
  if middle*(K+middle*middle)<=rhs1:left1=middle
  else:right1=middle
 for left,right,rhs in ((left0,right0,rhs0),(left1,right1,rhs1)):
  need(right-left==1,"Q64 endpoint bracket width")
  lhs=left*(K+left*left);high=right*(K+right*right)
  count("endpoint_bracket_comparisons",2)
  need(lhs<=rhs and high>rhs,"exact integer inverse endpoint inequalities")
 lo,hi=left0,right1
 need(0<=lo<hi<=upper<=C_WORD,"monotone propagated Q64 domain")
 return lo,hi

def reference():
 work();terms=[];term=F(1);partial=F()
 for k in range(65):
  work();count("exp_terms");partial=bounded(partial+term)
  terms.append({"k":k,"term":pair(term),"partial_sum":pair(partial)})
  if k<64:term=bounded(term/F(2*(k+1)))
 count("exp_tail_terms")
 next_term=bounded(term/F(130));ratio=F(1,132)
 tail=bounded(next_term/(1-ratio))
 exp_lo=partial;exp_hi=bounded(partial+tail)
 Dlo=bounded(F(137,72)*exp_lo-F(1,8));Dhi=bounded(F(137,72)*exp_hi-F(1,8))
 need(1<exp_lo<exp_hi and 0<Dlo<Dhi,"positive exact exponential/reference denominator bounds")
 lo,hi=0,QR;trace=[]
 OBSERVED["reference"]={"exp_terms":terms,"exp_lower":pair(exp_lo),"exp_upper":pair(exp_hi),
  "term65":pair(next_term),"tail_ratio_upper":pair(ratio),"tail_upper":pair(tail),
  "reference_denominator_lower":pair(Dlo),"reference_denominator_upper":pair(Dhi),
  "reference_bisection_trace":trace,"complete":False}
 for step in range(96):
  work();count("reference_bisection_rounds");count("reference_midpoint_square_comparisons",2)
  middle=(lo+hi)//2
  below=middle*middle*Dhi.numerator<=QR*QR*Dhi.denominator
  above=middle*middle*Dlo.numerator>=QR*QR*Dlo.denominator
  trace.append({"round":step+1,"midpoint_word":str(middle),"proved_below":below,"proved_above":above})
  need(below!=above,"UNRESOLVED_REFERENCE_GRID_SEPARATOR_NO_MENU_EXTENSION")
  if below:lo=middle
  else:hi=middle
 count("reference_endpoint_comparisons",2)
 need(hi-lo==1 and lo*lo*Dhi.numerator<=QR*QR*Dhi.denominator and
      hi*hi*Dlo.numerator>=QR*QR*Dlo.denominator,"Q96 reference enclosure")
 need(0<lo<hi<QR,"positive reference")
 OBSERVED["reference"].update({"complete":True,"grid_bits":96,"lower_word":str(lo),"upper_word":str(hi),
  "interval":[pair(F(lo,QR)),pair(F(hi,QR))],"width":pair(F(1,QR)),
  "only_Taylor_and_integer_square_comparisons":True,"transcendental_library_calls":0})
 return F(lo,QR),F(hi,QR)

def trajectories(reference_interval):
 ref_lo,ref_hi=reference_interval
 Fmax=bounded(DELTA*C+KAPPA*C**3);Lmax=bounded(DELTA+3*KAPPA*C*C)
 need(Fmax==F(411,4096) and Lmax==F(155,1024),"derived uniform ODE constants")
 results={}
 for N in N_VALUES:
  for law in LAWS:
   work();count("menu_cases");lo=hi=C_WORD;steps=[]
   record={"law":law,"N":N,"delta_time":pair(T/N),"grid_bits":64,
           "initial_word":str(C_WORD),"full_backward_steps":steps,"complete":False}
   OBSERVED["fixed" if law=="fixed_h" else "scaled"].append(record)
   for step in range(1,N+1):
    lo,hi=inverse_interval(lo,hi,N,law);count("complete_steps")
    steps.append({"backward_step":step,"time_index":N-step,"lower_word":str(lo),"upper_word":str(hi)})
   record.update({"complete":True,"final_grid_interval":[pair(F(lo,Q)),pair(F(hi,Q))],
                  "all_N_steps_performed":True,"lower_zero_is_not_an_exact_zero_claim":True})
   results[N,law]=(lo,hi,record)
 count("delta_one_full_trajectory_checks")
 need(results[2,"fixed_h"][2]["full_backward_steps"]==results[2,"scaled_h"][2]["full_backward_steps"],
      "N2 delta1 exact full trajectory equality")
 comparisons=[]
 for N in N_VALUES:
  work();flo,fhi,_=results[N,"fixed_h"];slo,shi,_=results[N,"scaled_h"]
  count("fixed_analytic_bounds")
  fixed_bound=bounded(C*F(8,9)**N)
  need(fixed_bound>0 and F(flo,Q)<=fixed_bound,"fixed finite-N positive analytical upper bound")
  fixed_upper=min(F(fhi,Q),fixed_bound)
  count("scaled_error_checks")
  error_bound=bounded(T*Lmax*Fmax*(T/N)/2)
  need(error_bound==F(63705,2097152*N),"exact TLF delta/2 constant")
  error_lo=bounded(F(slo,Q)-ref_hi);error_hi=bounded(F(shi,Q)-ref_lo)
  need(0<=error_lo<=error_hi<=error_bound,"Q64/Q96 enclosures independently meet Euler direction and bound")
  comparisons.append({"N":N,"delta_time":pair(T/N),"fixed_grid_interval":[pair(F(flo,Q)),pair(F(fhi,Q))],
   "fixed_positive_analytic_upper":pair(fixed_bound),"fixed_combined_interval":[pair(F(flo,Q)),pair(fixed_upper)],
   "fixed_exact_finite_N_positive_from_monotone_inverse":True,"fixed_grid_lower_zero":flo==0,
   "fixed_zero_value_claim":False,"scaled_grid_interval":[pair(F(slo,Q)),pair(F(shi,Q))],
   "reference_interval":[pair(ref_lo),pair(ref_hi)],"scaled_minus_reference_interval":[pair(error_lo),pair(error_hi)],
   "analytic_Euler_error_upper":pair(error_bound),"scaled_above_reference_and_within_bound_verified":True})
 OBSERVED["comparisons"]={"F":pair(Fmax),"L":pair(Lmax),"T":pair(T),"all10_cases":comparisons,
   "N2_full_trajectory_equality":True,"fixed_analytic_contraction":"0<Y0<=c*(8/9)^N",
   "all_grid_lower_zero_flags_do_not_claim_real_zero":True,"real_multimodal_quality_or_optimality_verified":False}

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
  runtime=limits();request=sys.stdin.buffer.read(65537)
  need(0<len(request)<=65536,"bounded complete request")
  spec=parse(request);root=admission(spec,request)
  directory=Path(spec["output"])
  need(not directory.exists() and directory.parent==root and
       not any(p.is_symlink() for p in (directory,*directory.parents)),"fresh output namespace")
  directory.mkdir(mode=0o700);owned=True
  emit(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","input_pins":{k:p for k,(p,_) in READS.items()},
       "runtime":runtime,"menu":MENU,"scope":spec["scope"],"unique_ROOT_launch_required":True})
  ref=reference();trajectories(ref)
  need(all(COUNTS[k]==v for k,v in CAPS.items()),"all fixed menus and exact guarded counts complete")
  for pin,raw in READS.values():need(read_pin(pin)==raw,"all original input postimages equal")
  postimages=True;status,exit_code="COMPLETE_DETERMINISTIC_TIME_SCALING_ENCLOSURES",0
 except Rejected as error:status,reason="REJECTED_INPUT_OR_PROOF_PREMISE",str(error)
 except (Limited,MemoryError,TimeoutError) as error:status,reason="UNKNOWN_RESOURCE_PREFIX",type(error).__name__+":"+str(error)
 except OSError as error:status,reason="UNKNOWN_IO_PREFIX",type(error).__name__+":"+str(error)
 except Exception as error:status,reason="UNKNOWN_IMPLEMENTATION_PREFIX",type(error).__name__+":"+str(error)
 primary={"status":status,"reason":reason,"exit_code":exit_code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned or UNSEALED:raise Limited("not sealable")
  emit(directory,"REFERENCE.json",{"schema":SCHEMA+".reference","result":OBSERVED["reference"]})
  emit(directory,"FIXED_TRAJECTORIES.json",{"schema":SCHEMA+".fixed-trajectories","cases":OBSERVED["fixed"]})
  emit(directory,"SCALED_TRAJECTORIES.json",{"schema":SCHEMA+".scaled-trajectories","cases":OBSERVED["scaled"]})
  emit(directory,"COMPARISONS.json",{"schema":SCHEMA+".comparisons","result":OBSERVED["comparisons"]})
  emit(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"complete":exit_code==0,
    "scope":"deterministic scaling and exact enclosures only","model_LP_research_R_random_calls":0,
    "PDE_comparison_or_shared_network_optimum_proved":False,"actual_multimodal_quality_verified":False,
    "encoder_Markov_sufficiency_verified":False,"original_delta1_benchmark_replaced":False,"adopted":False})
  emit(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,
    "CPU_seconds":time.process_time(),"wall_seconds":time.monotonic()-START,
    "maxrss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
    "all_input_postimages_verified":postimages,"proof_arithmetic":"integers and Fraction only",
    "timers_are_not_proof_quantities":True,"project_scientific_imports":0,
    "count_scope":"explicit guarded menu work, not all native integer or Fraction operations"})
  emit(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(WRITTEN),"manifest_excludes_itself":True})
  need({p.name for p in directory.iterdir()}==set(OUTPUTS) and len(WRITTEN)==8,"complete exact output namespace")
  work(True)
  complete=True
 except Exception as error:status,reason,exit_code="UNKNOWN_PUBLICATION_PREFIX",type(error).__name__+":"+str(error),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":exit_code,"primary":primary,
  "publication_complete":complete,"files":len(WRITTEN),"bytes":sum(r["bytes"] for r in WRITTEN)},sort_keys=True),flush=True)
 return exit_code

if __name__=="__main__":raise SystemExit(main())
