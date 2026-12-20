"""Two bounded NDU upper LP proposals; exact duals and independent lower laws.

Fixed-catalog box4 exact-real continuous class only. No model or Torch call.
The source is statically prepared; ROOT alone may execute it.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib, importlib.util, importlib.metadata, json, math, os
import resource, signal, stat, sys, time, warnings
START=time.monotonic()
SCHEMA="hepta.fixed-catalog-ndu-global-upper.v1"
FIXED={'bundle': (670503, '74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d'), 'catalog_reader': (48773, '1654ff5427623f34ba57c5ae7fb328db41e27d0fa93cc97ceb254da8fd66d7de'), 'exact_R': (15300, 'f87083eece5133520afb3303d1007e59ccd2bd54ae4973ca0412ef67393fe14a'), 'seed': (209280, '44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0'), 'coupled_matrix': (378114, '1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7'), 'coupled_audit_report': (99403, '3a3fc5742c7f560c79825e328ec91fb744429e488b70753c1abf72b24e1960ab'), 'coupled_audit_final': (467, '3bed2f2ec4d0006ea7c5e8043e007d5441cab0f651aa88ec0d1f0ffd79479695'), 'lower_source': (34321, 'e18a59e375bac7a386f5ea7351b0f321ccb157599fbe9789d5e602f678ac717a'), 'lower_input': (2461, '1c674c7f7fbdccea2e65d03cc1188b348c8a9f7839666295548d5c48b3f9da97'), 'lower_normal': (4061, '76231d2e3f8ef91d940a6a33cb3244e8fd72ca849b1f23953888a194f814987b'), 'lower_admission': (3659, 'ed2145f380aa4ba3b66fe81e3215ee933f766d697c531f6949fac12d7c87e32b'), 'lower_candidates': (251176, 'f22af335d42fd39a6f36a2c2a7fe5c56bd766faa9822fa006c149f9b3ef36181'), 'lower_exact_comparisons': (56918, '48253aede21d00fdb393f70f2870881186c6f831b9c0b99a335a3f6ae4ca26d4'), 'lower_gradient_check': (1517, 'e6811752bec752f4675d642b834e30c4f8a9dc745421798df17f77492e32bfd7'), 'lower_manifest': (1302, '59027da077ddcfac9345df85266f547255aea8d2cba90dd8242379ce2158e30d'), 'lower_receipt': (1524, '68da49d11735e7664cfc2426c0e04995e41dc54ebf0680b698f97561a621aff7'), 'lower_result': (718, '0c9a031b4fd1ef6fdb4f5ab593efa47752a6dd1b202314dd440015c00eded417'), 'lower_trace': (9031, 'aa35b429c8c8680a0570ac65a8793a5ec4cb66547a8f32afd8636bcf0dacd929')}

OUTPUTS=("ADMISSION.json","LP_SYSTEM.json","NUMERICAL.json","LOWER.json","CERTIFICATES.json","RESULT.json","RECEIPT.json","MANIFEST.json")
LOWER_NAMES=("ADMISSION.json","GRADIENT_CHECK.json","TRACE.json","CANDIDATES.json","EXACT_COMPARISONS.json","RESULT.json","RECEIPT.json","MANIFEST.json")
THREADS=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS")
PROFILES={"mean":{"alpha":F(),"beta":F(),"cubic":F(),"dt":F(1,8)},
 "recursive_mean_variance":{"alpha":F(1,4),"beta":F(),"cubic":F(),"dt":F(1,8)},
 "implicit_cubic_q8over9":{"alpha":F(1,4),"beta":F(1),"cubic":F(1,8),"dt":F(1,8)}}
OPTIONS={"time_limit":4.0,"maxiter":10000,"presolve":True,"primal_feasibility_tolerance":1e-9,
         "dual_feasibility_tolerance":1e-9,"threads":1,"parallel":False}
COUNTS={"checks":0,"solver_entered":0,"solver_returned":0,"exact_cohorts":0,"exact_R_calls":0}
READS,FILES,NUMERICAL,CERTIFICATES,LOWERS={},[],[],[],[]
UNSEALED=False

class Invalid(Exception):pass
class Limited(Exception):pass

def need(ok,label):
 COUNTS["checks"]+=1
 if not ok:raise Invalid(label)

def clock(seal=False):
 if time.process_time()>(28 if seal else 25) or time.monotonic()-START>(43 if seal else 40):raise Limited("time")
 need(COUNTS["solver_entered"]<=2 and COUNTS["solver_returned"]<=2 and
      COUNTS["exact_cohorts"]<=9 and COUNTS["exact_R_calls"]<=576,"finite_work_menu")

def kept(x):
 need(isinstance(x,F) and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=8192,"rational_bits")
 return x

def frac(raw):
 need(type(raw)is list and len(raw)==2 and all(type(v)is str and len(v)<=2500 for v in raw),"fraction_pair")
 n,d=map(int,raw);need(d>0,"positive_denominator");x=kept(F(n,d))
 need([str(x.numerator),str(x.denominator)]==raw,"canonical_fraction");return x

def pair(x):
 kept(x);return [str(x.numerator),str(x.denominator)]

def pairs(xs):return [pair(x) for x in xs]

def canonical(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def parse(raw):
 def unique(rows):
  out={}
  for k,v in rows:need(k not in out,"duplicate_key");out[k]=v
  return out
 return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(Invalid(x)))

def read_pin(role,pin):
 clock();need(type(pin)is dict and set(pin)=={"path","bytes","sha256"},"pin_fields")
 p=Path(pin["path"])
 need(p.is_absolute() and ".." not in p.parts and not any(q.is_symlink() for q in (p,*p.parents)),"absolute_nofollow")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  before=os.fstat(f.fileno());need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
       0<before.st_size==pin["bytes"]<=2<<20,"regular_bound")
  raw=f.read(pin["bytes"]+1);after=os.fstat(f.fileno())
 final=p.stat(follow_symlinks=False)
 need(all(getattr(before,k)==getattr(after,k)==getattr(final,k) for k in
      ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable_input")
 need(len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"input_identity")
 READS[role]={"pin":pin,"raw":raw};return raw

def load_module(role,name):
 need(name not in sys.modules,"fresh_module")
 pin=READS[role]["pin"];spec=importlib.util.spec_from_file_location(name,pin["path"])
 need(spec is not None and spec.loader is not None,"module_loader")
 module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
 need(Path(pin["path"]).read_bytes()==READS[role]["raw"],"module_after_identity");return module

def publish(directory,name,value):
 global UNSEALED
 clock(True);need(not UNSEALED and name in OUTPUTS and name not in {x["name"] for x in FILES},"new_output")
 raw=canonical(value);need(len(raw)<=1<<20 and sum(x["bytes"] for x in FILES)+len(raw)<=4<<20,"output_bound")
 UNSEALED=True
 with (directory/name).open("xb") as f:need(f.write(raw)==len(raw),"full_write");f.flush();os.fsync(f.fileno())
 need((directory/name).read_bytes()==raw,"full_output_readback")
 FILES.append({"name":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
  "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()});UNSEALED=False

def sparse(raw):
 coeff={}
 for term in raw["terms"]:
  need(type(term)is list and len(term)==3,"sparse_term");j,n,d=term
  need(type(j)is int and 0<=j<360 and j not in coeff,"unique_column")
  v=frac([n,d]);need(v!=0,"nonzero_sparse_term");coeff[j]=v
 return {"coeff":coeff,"rhs":frac(raw["rhs"])}

def dot(row,x):return kept(sum((v*x[j] for j,v in row["coeff"].items()),F()))

def trans(rows,weights):
 need(len(rows)==len(weights),"transpose_shape");out=[F() for _ in range(360)]
 for row,w in zip(rows,weights):
  if w:
   for j,v in row["coeff"].items():out[j]+=v*w
 return [kept(x) for x in out]

def stage(q):
 need(len(q)==5 and sum(q)==1 and min(q)>F(1,16),"positive_stage")
 p=[(16*x-1)/11 for x in q]
 need(sum(p)==1 and max(p)<=15*min(p),"exact_P15_realization_lemma");return p

def leaf_law(r,c):
 law=[r[4]]
 for i in range(1,73):
  n,j=1+(i-1)//9,(i-1)%9;a,b=(n-1)//2,4 if j==0 else (j-1)//2
  law.append(kept(r[a]*c[b]/(2 if j==0 else 4)))
 need(sum(law)==1 and min(law)>0,"complete_exact_leaf_law");return law

def occupancy(r,c):
 one=list(r)
 for n in range(1,9):one.extend(kept(r[(n-1)//2]*x/2) for x in c)
 need(len(one)==45,"45_occupancies_per_context");return one*8

def admit_lower_provenance(raw):
 actual={name:raw["lower_"+Path(name).stem.lower()] for name in LOWER_NAMES}
 normal=parse(raw["lower_normal"]);terminal=parse(normal["terminal"]["output"])
 need(normal["state"]=="NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" and
      normal["terminal"]["exit_code"]==terminal["exit_code"]==terminal["primary"]["exit_code"]==0 and
      terminal["publication_complete"] is True and terminal["files"]==8 and
      terminal["bytes"]==sum(map(len,actual.values())),"actual_lower_normal_exit0")
 need(len(normal["artifacts"])==8 and {r["name"] for r in normal["artifacts"]}==set(LOWER_NAMES),"lower_normal_names")
 for r in normal["artifacts"]:
  need(r["bytes"]==len(actual[r["name"]]) and r["sha256"]==hashlib.sha256(actual[r["name"]]).hexdigest(),"normal_artifact_identity")
 manifest=parse(actual["MANIFEST.json"])
 need(manifest["manifest_excludes_itself"] is True and len(manifest["files"])==7 and
      {r["name"] for r in manifest["files"]}==set(LOWER_NAMES)-{"MANIFEST.json"},"lower_manifest")
 for r in manifest["files"]:
  body=actual[r["name"]]
  need(r["bytes"]==len(body) and r["sha256"]==hashlib.sha256(body).hexdigest() and
       r["git_blob"]==hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest(),"lower_manifest_member")
 result=parse(actual["RESULT.json"]);receipt=parse(actual["RECEIPT.json"]);admission=parse(actual["ADMISSION.json"])
 need(result["status"]==receipt["status"]==terminal["status"]=="COMPLETE_EXACT_REAL_FIXED_MENU_NO_DEPLOYMENT_CLAIM" and
      result["finite_menu_complete"] is True and receipt["inputs_before_after_verified"] is True and
      result["counts"]==receipt["counts"]==terminal["primary"]["counts"],"lower_completion_agreement")
 need(result["global_optimum"] is None and result["F32_deployment_blocker_closed"] is False,"lower_original_scope")
 lower_input=parse(raw["lower_input"])
 need(lower_input["source"]==READS["lower_source"]["pin"] and
      admission["input_pins"]["source"]==READS["lower_source"]["pin"] and lower_input["selected_index"]==3,"lower_source_binding")
 for name in ("bundle","seed","catalog_reader","exact_R"):
  need(lower_input["files"][name]==admission["input_pins"][name]==READS[name]["pin"],"lower_fixed_data_"+name)
 return parse(actual["CANDIDATES.json"])["records"],parse(actual["EXACT_COMPARISONS.json"])["result"]

def admit(spec):
 need(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_AFTER_EXACT_REAL_V2_NORMAL" and
      set(spec["files"])==set(FIXED),"frozen_request")
 raw={k:read_pin(k,v) for k,v in spec["files"].items()};need(sum(map(len,raw.values()))<=6<<20,"joint_inputs")
 for role,(n,h) in FIXED.items():need(len(raw[role])==n and hashlib.sha256(raw[role]).hexdigest()==h,"fixed_"+role)
 candidates,old_exact=admit_lower_provenance(raw)
 matrix=parse(raw["coupled_matrix"]);report=parse(raw["coupled_audit_report"]);final=parse(raw["coupled_audit_final"])
 need(report["coupled_matrix_sha256"]==hashlib.sha256(raw["coupled_matrix"]).hexdigest() and
      report["original_matrix_fully_retained"] is True and final["passed"] is True and
      final["exit_code"]==0,"independent_original_matrix_audit")
 C=load_module("catalog_reader","hepta_upper_saved_catalog")
 members,_=C.unpack_bundle(raw["bundle"]);problems=C.admit_catalog(members);mapping=parse(members["mapping.json"])
 need((len(matrix["variables"]),len(matrix["E"]),len(matrix["F"]))==(360,232,2112),"original_coupled_shape")
 need(matrix["variables"]==mapping["variables"] and matrix["E"][:112]==mapping["equalities"] and
      matrix["F"][:392]==mapping["greater_equal_inequalities"],"all_original_rows_retained")
 need(sum(r["kind"]=="quality" for r in matrix["F"])==32 and
      all(r["kind"]=="shared_root_lipschitz" for r in matrix["F"][1832:]),"quality_and_necessary_root_rows")
 E,G=[list(map(sparse,matrix[name])) for name in ("E","F")]
 flow=[]
 for c in range(8):
  rows=[]
  for n in range(9):
   want={45*c+5*n+a:F(1) for a in range(5)}
   if n:want[45*c+(n-1)//2]=F(-1,2)
   matches=[i for i,r in enumerate(E) if matrix["E"][i]["kind"]=="flow" and
            r["coeff"]==want and r["rhs"]==(F() if n else F(1))]
   need(len(matches)==1,"exact_original_flow_shape");rows.append(matches[0])
  flow.append(rows)
 need(sum(r["kind"]=="flow" for r in matrix["E"])==72,"all_72_original_flows")
 H=[]
 for indices in flow:
  row={}
  for i in indices:
   for j,v in E[i]["coeff"].items():row[j]=row.get(j,F())+v
  H.append({j:v for j,v in row.items() if v})
 for c,p in enumerate(problems):
  p["phi_exact"]=[F(int(leaf["reward_q32_raw"]),1<<32) for leaf in mapping["leaves"][73*c:73*(c+1)]]
  need(all(float(x)==v for x,v in zip(p["phi_exact"],p["phi"])),"same_Q32_terminal_values")
  p["ranges"]=[max(q[m] for q in p["quality"])-min(q[m] for q in p["quality"]) for m in range(4)]
 numeric_G=[];transforms=[]
 for i,(r,g) in enumerate(zip(matrix["F"],G)):
  if r["kind"]!="quality":numeric_G.append(g);continue
  c,m=r["context"],r["modality"];kappa=problems[c]["kappa"][m];span=problems[c]["ranges"][m]
  need(g["rhs"]==kappa and span>=0,"original_kappa_scale");scale=span if span else F(1)
  coeff={j:(g["coeff"].get(j,F())-kappa*H[c].get(j,F()))/scale for j in set(g["coeff"])|set(H[c])}
  numeric_G.append({"coeff":{j:kept(v) for j,v in coeff.items() if v},"rhs":F()})
  transforms.append({"index":i,"context":c,"modality":m,"scale":scale,"kappa":kappa,"flow":flow[c]})
 need(len(transforms)==32 and len(numeric_G)==2112,"same_all32_preconditioned_rows")
 objectives=[]
 for label,a in (("mean_and_MV",F(1)),("implicit_cubic_q8over9",F(9,8))):
  coeff=[F() for _ in range(360)];context_caps=[]
  for c,p in enumerate(problems):
   cap=[]
   for i,leaf in enumerate(mapping["leaves"][73*c:73*(c+1)]):
    j=leaf["variable"];chance=frac(leaf["chance"]);discount=a if i==0 else a*a
    value=p["phi_exact"][i]/discount
    expected_variable=45*c+4 if i==0 else 45*c+5*(1+(i-1)//9)+(4 if (i-1)%9==0 else ((i-1)%9-1)//2)
    need(j==expected_variable and chance==(F(1) if i==0 or (i-1)%9==0 else F(1,2)),"leaf_chance_domain")
    coeff[j]+=chance*value/8;cap.append(value)
   context_caps.append(max(cap))
  objectives.append({"label":label,"a":a,"coeff":[kept(v) for v in coeff],"context_caps":context_caps,
                     "trivial_upper":kept(sum(context_caps)/8)})
 seed=parse(raw["seed"])["records"][3]
 q0=[[frac(x) for x in seed[k+"_q"]] for k in ("root","child")]
 lower=[{"label":"index3_exact_real","q":q0,"trained_profile":None}]
 need(len(candidates)==2 and [r["profile"] for r in candidates]==["mean","implicit_cubic_q8over9"],"both_original_candidates_kept")
 for r in candidates:
  lower.append({"label":r["selected_label"],"q":[list(map(frac,r["selected_root_q"])),list(map(frac,r["selected_child_q"]))],
                "trained_profile":r["profile"]})
 return {"E":E,"F":G,"numeric_F":numeric_G,"transforms":transforms,"flow":flow,"mapping":mapping,
         "problems":problems,"objectives":objectives,"lower":lower,"old_exact":old_exact,
         "catalog_checks":C.COUNTERS["checks"]}


def exact_lower(problem):
 R=load_module("exact_R","hepta_upper_original_R")
 need(R.BITS==80 and R.START is None,"original_R80_guard");R.START=START
 original={x["label"]:x for x in problem["old_exact"]["policies"]}
 need(len(original)==4 and "original_Hamilton16_incumbent" in original,"four_actual_lower_policies")
 for lower in problem["lower"]:
  clock();r,c=lower["q"]
  for q in (r,c):stage(q)
  law=leaf_law(r,c);u=occupancy(r,c)
  er=[dot(row,u)-row["rhs"] for row in problem["E"]]
  fr=[dot(row,u)-row["rhs"] for row in problem["F"]]
  need(all(x==0 for x in er) and all(x>=0 for x in fr),"lower_in_original_outer_class")
  for context in range(8):
   for i,leaf in enumerate(problem["mapping"]["leaves"][73*context:73*(context+1)]):
    need(frac(leaf["chance"])*u[leaf["variable"]]==law[i],"lower_exact_same_leaf_map")
  quality=[]
  for data in problem["problems"]:
   margins=[kept(sum(law[i]*data["quality"][i][m] for i in range(73))-data["kappa"][m]) for m in range(4)]
   need(all(x>=0 for x in margins),"lower_all_original32_kappa")
   quality.append({"context":data["context"],"margins":pairs(margins),"pass":[x>=0 for x in margins]})
  need(quality==original[lower["label"]]["quality"],"lower_saved_quality_recomputed")
  profiles={}
  for name,profile in PROFILES.items():
   clock();COUNTS["exact_cohorts"]+=1;roots=[]
   for context,data in enumerate(problem["problems"]):
    clock();phi=data["phi_exact"];root_rows=[(law[0],phi[0],phi[0])]
    for group in data["groups"]:
     reach=sum(law[i] for i in group)
     bounds=R.aggregate([(law[i]/reach,phi[i],phi[i]) for i in group],profile);COUNTS["exact_R_calls"]+=1
     root_rows.append((reach,*bounds))
    bounds=R.aggregate(root_rows,profile);COUNTS["exact_R_calls"]+=1
    roots.append({"context":context,"value":pairs(bounds)})
   interval=[kept(sum(frac(row["value"][k]) for row in roots)/8) for k in (0,1)]
   record={"roots":roots,"global_interval":pairs(interval),"no_extra_data_mixing_utility":True}
   need(record==original[lower["label"]]["profiles"][name],"same80bit_lower_independently_recomputed")
   profiles[name]=record
  LOWERS.append({"label":lower["label"],"trained_profile":lower["trained_profile"],
                 "root_q":pairs(r),"child_q":pairs(c),"quality":quality,"profiles":profiles,
                 "all232_E_zero":True,"all2112_F_nonnegative":True,"P15_box4_realization_lemma":True,
                 "all_original32_quality_pass":True,"independent_match_to_saved_v2":True})
 need(COUNTS["exact_cohorts"]==9 and COUNTS["exact_R_calls"]==576,"three_lowers_three_profiles")
 return {"original_R_bits":R.BITS,"original_R_checks":R.CHECKS,"R_START_set_once_to_driver_START":True,
         "original_R_100second_guard_unchanged":True}

def float_row(row):
 return {"terms":[[j,float(v).hex()] for j,v in sorted(row["coeff"].items())],"rhs":float(row["rhs"]).hex()}

def make_system(problem):
 E,G=problem["E"],problem["numeric_F"]
 Aeq=[[float(row["coeff"].get(j,F())) for j in range(360)] for row in E]
 Aub=[[-float(row["coeff"].get(j,F())) for j in range(360)] for row in G]
 beq=[float(row["rhs"]) for row in E];bub=[-float(row["rhs"]) for row in G]
 need(all(math.isfinite(x) for rows in (Aeq,Aub) for row in rows for x in row) and
      all(math.isfinite(x) for x in beq+bub),"finite_matrix")
 system={"variables":360,"nonnegative_occupancy":True,"equalities":232,"greater_equal_rows":2112,
         "original_quality_rows":32,"tau_or_A_or_delta_or_gamma_rows_used":False,
         "E_binary64":[float_row(row) for row in E],"F_preconditioned_binary64":[float_row(row) for row in G],
         "linprog_uses_Aub_minus_F_and_bub_minus_f":True,
         "quality_transforms":[{**t,"scale":pair(t["scale"]),"kappa":pair(t["kappa"])} for t in problem["transforms"]],
         "objectives":[{"label":x["label"],"a":pair(x["a"]),"max_objective_exact":pairs(x["coeff"]),
                         "linprog_min_objective_binary64":[(-float(v)).hex() for v in x["coeff"]],
                         "context_trivial_caps":pairs(x["context_caps"]),"trivial_upper":pair(x["trivial_upper"])}
                       for x in problem["objectives"]]}
 return (Aeq,Aub,beq,bub),system

def finite_hex_vector(value,length):
 if value is None:return None
 try:out=[float(x) for x in value]
 except (TypeError,ValueError,OverflowError):return None
 if len(out)!=length or not all(math.isfinite(x) for x in out):return None
 return [x.hex() for x in out]

def numeric_proposal(objective,system,linprog):
 clock();Aeq,Aub,beq,bub=system;result=None;exception=None
 began_wall,began_cpu=time.monotonic(),time.process_time()
 with warnings.catch_warnings(record=True) as seen:
  warnings.simplefilter("always")
  try:
   COUNTS["solver_entered"]+=1
   result=linprog([-float(x) for x in objective["coeff"]],A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=beq,
                  bounds=[(0,None)]*360,method="highs-ds",options=dict(OPTIONS))
   COUNTS["solver_returned"]+=1
  except Exception as error:exception={"type":type(error).__name__,"message":str(error)[:2048]}
  warning_rows=[{"category":type(w.message).__name__,"message":str(w.message)} for w in seen]
 record={"objective":objective["label"],"method":"highs-ds","options":dict(OPTIONS),"warnings":warning_rows,
         "exception":exception,"CPU_seconds":time.process_time()-began_cpu,"wall_seconds":time.monotonic()-began_wall,
         "solver_status_is_not_an_exact_bound":True,"result":None}
 if result is not None:
  eq=getattr(result,"eqlin",None);ineq=getattr(result,"ineqlin",None)
  fun=getattr(result,"fun",None)
  record["result"]={"status":int(result.status),"success":bool(result.success),"message":str(result.message)[:2048],
    "nit":int(result.nit),"min_fun_hex":None if fun is None or not math.isfinite(float(fun)) else float(fun).hex(),
    "x_hex":finite_hex_vector(getattr(result,"x",None),360),
    "equality_marginals_hex":finite_hex_vector(getattr(eq,"marginals",None),232),
    "inequality_marginals_hex":finite_hex_vector(getattr(ineq,"marginals",None),2112),
    "equality_residuals_hex":finite_hex_vector(getattr(eq,"residual",None),232),
    "inequality_residuals_hex":finite_hex_vector(getattr(ineq,"residual",None),2112)}
 NUMERICAL.append(record)
 for w in warning_rows:
  text=w["message"]
  need(text.startswith("Unrecognized options detected:") and "'threads': 1" in text and "'parallel': False" in text and
       text.endswith("These will be passed to HiGHS verbatim."),"confirmed_solver_options_warning")
 if exception is not None:raise Limited("preserved_solver_exception:"+exception["type"])
 clock();return record["result"]

def dual_certificate(problem,objective,numerical):
 clock();E,G=problem["E"],problem["F"]
 available=numerical is not None and numerical["equality_marginals_hex"] is not None and numerical["inequality_marginals_hex"] is not None
 if available:
  y=[-F.from_float(float.fromhex(x)) for x in numerical["equality_marginals_hex"]]
  unprojected=[-F.from_float(float.fromhex(x)) for x in numerical["inequality_marginals_hex"]]
  z=[max(F(),x) for x in unprojected]
 else:y=[F()]*232;z=[F()]*2112;unprojected=list(z)
 need(all(x>=0 for x in z),"dual_z_nonnegative")
 # F'_i=(F_i-kappa_i*sum(flow rows))/scale_i. Convert to original rows.
 for t in problem["transforms"]:
  i=t["index"];z[i]=kept(z[i]/t["scale"])
  for j in t["flow"]:y[j]+=t["kappa"]*z[i]
 y=[kept(x) for x in y];z=[kept(x) for x in z]
 def columns(y_):return [kept(a-b-c) for a,b,c in zip(trans(E,y_),trans(G,z),objective["coeff"])]
 def bound(y_):return kept(sum(r["rhs"]*v for r,v in zip(E,y_))-sum(r["rhs"]*v for r,v in zip(G,z)))
 before=columns(y);before_bound=bound(y)
 epsilon=[max(F(),-min(before[45*c:45*(c+1)])) for c in range(8)]
 for c,indices in enumerate(problem["flow"]):
  y[indices[0]]+=2*epsilon[c]
  for i in indices[1:]:y[i]+=epsilon[c]
 y=[kept(x) for x in y];after=columns(y);upper=bound(y)
 need(all(x>=0 for x in after) and all(x>=0 for x in z),"exact_repaired_original_dual")
 need(after==[v+(2 if j%45==4 else 1)*epsilon[j//45] for j,v in enumerate(before)],"all360_repair_column_identity")
 need(upper-before_bound==2*sum(epsilon),"exact2_sum_epsilon_objective_repair")
 trivial=objective["trivial_upper"];selected=min(upper,trivial)
 certificate={"label":objective["label"],"a":pair(objective["a"]),"derived_from_numeric_marginals":available,
   "numeric_marginals_unavailable_uses_zero_dual":not available,"negative_z_clipped":sum(v<0 for v in unprojected),
   "y":pairs(y),"z":pairs(z),"original_column_slacks":pairs(after),"original_dual_upper":pair(upper),
   "columns_before_repair":pairs(before),"upper_before_repair":pair(before_bound),"epsilon_per_context":pairs(epsilon),
   "repair_increment":pair(2*sum(epsilon)),"trivial_context_bound":pair(trivial),"selected_upper":pair(selected),
   "selected_bound_kind":"original_exact_dual" if upper<=trivial else "leafwise_context_maximum",
   "all_original32_kappa_included":True,"delta_gamma_tau_A_constraints_included":False,
   "original_rows_E232_F2112_only":True,"Hamilton16_class_covered":False}
 CERTIFICATES.append(certificate);return selected

def gaps(uppers):
 rows=[]
 for profile in PROFILES:
  upper=uppers["implicit_cubic_q8over9" if profile=="implicit_cubic_q8over9" else "mean_and_MV"]
  choices=[]
  for lower in LOWERS:
   lo,hi=map(frac,lower["profiles"][profile]["global_interval"])
   need(lo<=hi and lo<=upper,"lower_below_certified_global_upper")
   choices.append({"label":lower["label"],"trained_profile":lower["trained_profile"],"value_interval":pairs((lo,hi)),
                   "gap_upper":pair(upper-lo),"upper_bound_minus_value_interval":pairs((max(F(),upper-hi),upper-lo))})
  best=max(choices,key=lambda x:frac(x["value_interval"][0]));lo=frac(best["value_interval"][0])
  rows.append({"profile":profile,"global_upper":pair(upper),"all_three_exact_real_lower_choices":choices,
               "largest_proven_lower_label":best["label"],"largest_proven_lower":pair(lo),
               "certified_optimality_gap_interval":pairs((F(),upper-lo)),"gap_upper":pair(upper-lo),
               "exact_global_optimum_closed":upper==lo,"best_selected_by_largest_exact_interval_lower_endpoint":True})
 return rows

def limits():
 need(sys.platform=="linux" and sys.version_info[:3]==(3,12,16) and sys.flags.isolated and sys.dont_write_bytecode,"frozen_python")
 observed={}
 for name,soft,hard in (("CPU",30,31),("AS",536870912,536870912),("FSIZE",1048576,1048576),("NOFILE",64,64),("CORE",0,0)):
  kind=getattr(resource,"RLIMIT_"+name);a,b=resource.getrlimit(kind);hard=hard if b==resource.RLIM_INFINITY else min(hard,b)
  soft=min(soft,hard) if a==resource.RLIM_INFINITY else min(soft,hard,a);resource.setrlimit(kind,(soft,hard));observed[name]=list(resource.getrlimit(kind))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});nice=os.getpriority(os.PRIO_PROCESS,0)
 if nice<15:os.nice(15-nice)
 before={k:os.environ.get(k) for k in THREADS}
 for k in THREADS:os.environ[k]="1"
 signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(45)
 need(importlib.metadata.version("numpy")=="2.3.5" and importlib.metadata.version("scipy")=="1.17.0","frozen_solver")
 return {"python":sys.version,"executable":sys.executable,"numpy":"2.3.5","scipy":"1.17.0","limits":observed,
   "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
   "thread_env_before":before,"thread_env_after":{k:os.environ[k] for k in THREADS},"alarm_seconds":45,
   "work_CPU_seconds":25,"work_wall_seconds":40,"sealing_CPU_seconds":28,"sealing_wall_seconds":43,
   "wall_START_after_stdlib_imports":True,"cgroup":False,"external_watchdog":False}

def main():
 directory=None;owned=False;runtime=None;lower_check=None;gap_rows=None
 status,reason,exit_code="UNKNOWN_PREFIX",None,1
 try:
  runtime=limits();body=sys.stdin.buffer.read(32769);need(len(body)<=32768,"stdin_cap");spec=parse(body)
  need(spec["source"]["path"]==str(Path(__file__).resolve()),"own_source");read_pin("source",spec["source"])
  directory=Path(spec["output"]);need(directory.is_absolute() and not directory.exists() and not directory.is_symlink(),"fresh_output")
  directory.mkdir(mode=0o700);owned=True;problem=admit(spec)
  publish(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","input_pins":{k:v["pin"] for k,v in READS.items()},
   "scope":"fixed original catalog and public filtration; box4 exact-real continuous shared head class", "runtime":runtime,
   "Hamilton16_execution_class_covered":False,"F32_or_deployment_closed":False,"original_kappa_unchanged":True,
   "same_original_three_profiles":True,"catalog_reader_checks":problem["catalog_checks"],"catalog_model_calls":0,
   "original_E_F_only_no_A_tau_delta_gamma":True,"both_v2_training_profiles_preserved":True})
  lower_check=exact_lower(problem)
  system,record=make_system(problem);publish(directory,"LP_SYSTEM.json",{"schema":SCHEMA+".system",**record})
  import numpy as np
  import scipy
  from scipy.optimize import linprog
  need(np.__version__=="2.3.5" and scipy.__version__=="1.17.0","actual_package_versions")
  uppers={}
  for objective in problem["objectives"]:
   numerical=numeric_proposal(objective,system,linprog)
   uppers[objective["label"]]=dual_certificate(problem,objective,numerical)
  need(COUNTS["solver_entered"]==COUNTS["solver_returned"]==2 and len(CERTIFICATES)==2,"two_fixed_LP_requests")
  gap_rows=gaps(uppers)
  for entry in READS.values():need(Path(entry["pin"]["path"]).read_bytes()==entry["raw"],"all_inputs_postimages")
  status,exit_code="COMPLETE_TWO_LP_PROPOSALS_AND_EXACT_GLOBAL_GAPS",0
 except Invalid as e:status,reason="REJECTED_INPUT_OR_INVARIANT",str(e)
 except (Limited,MemoryError,TimeoutError) as e:status,reason="UNKNOWN_RESOURCE_OR_SOLVER_PREFIX",type(e).__name__+":"+str(e)
 except OSError as e:status,reason="UNKNOWN_IO",type(e).__name__+":"+str(e)
 except Exception as e:status,reason="UNKNOWN_IMPLEMENTATION",type(e).__name__+":"+str(e)
 primary={"status":status,"reason":reason,"exit_code":exit_code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned or UNSEALED:raise Limited("not_sealable")
  publish(directory,"NUMERICAL.json",{"schema":SCHEMA+".numerical","records":NUMERICAL})
  publish(directory,"LOWER.json",{"schema":SCHEMA+".lower","records":LOWERS,"R_check":lower_check})
  publish(directory,"CERTIFICATES.json",{"schema":SCHEMA+".certificates","records":CERTIFICATES})
  publish(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"complete":exit_code==0,"profile_gaps":gap_rows,
    "mean_control_not_hidden":True,"scope":"fixed-catalog box4 exact-real continuous class",
    "Hamilton16_execution_class_covered":False,"F32_deployment_blocker_closed":False,"adopted":False,
    "normal_exit0_eight_files_required":True})
  publish(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,"CPU_seconds":time.process_time(),
    "wall_seconds":time.monotonic()-START,"maxrss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
    "model_encoder_generator_BP_sampling_calls":0,"SLSQP_calls":0,"new_HiGHS_calls":COUNTS["solver_entered"],
    "exact_R_calls":COUNTS["exact_R_calls"],"inputs_before_after_verified":exit_code==0})
  publish(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(FILES),"manifest_excludes_itself":True})
  need({p.name for p in directory.iterdir()}=={f["name"] for f in FILES},"exact_output_namespace")
  need(exit_code!=0 or len(FILES)==8,"complete_eight_outputs");complete=True
 except Exception as e:status,reason,exit_code="UNKNOWN_PUBLICATION_PREFIX",type(e).__name__+":"+str(e),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":exit_code,"primary":primary,"publication_complete":complete,
                   "files":len(FILES),"bytes":sum(x["bytes"] for x in FILES)},sort_keys=True),flush=True)
 return exit_code

if __name__=="__main__":raise SystemExit(main())
