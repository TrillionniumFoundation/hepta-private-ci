"""One bounded convex-QP proposal for the frozen protected2271 B49 problem."""
import hashlib,io,json,math,os,resource,struct,sys,time,traceback,warnings
from pathlib import Path
sys.dont_write_bytecode=True
KEY="wsp601614-belief49-protected2271-qp-20261220-v1"
OLDKEY="wsp601614-belief49-protected2271-20261220-v1"
N=2288;P=2271;D=49;M=4640
CPU0=time.process_time();WALL0=time.monotonic()
PREFIX_COUNTS={};PREFIX_COST={};PREFIX_RESTORED=False
ROLES={"BP4","R","H2288","INNER_ROWS","INNER_SUMMARY","PRIOR_RESULT","PRIOR_PROTOCOL",
"SELECTION","PRIOR_LITERAL","REFERENCES","PRIOR_RECEIPTS","ENCLOSURES"}
COUNTS={"reused_logit_enclosures":0,"new_logit_enclosures":0,"original_selected_states":0,
"exact_baseline_logit_dot_products":0,"exact_storage_error_rows_checked":0,
"proposal_matrix_rows_verified":0,"QP_calls_started":0,"QP_calls_returned":0,
"objective_invocations":0,"objective_evaluations_completed":0,
"objective_jac_invocations":0,"objective_jac_evaluations_completed":0,
"constraint_invocations":0,"constraint_evaluations_completed":0,
"constraint_jac_invocations":0,"constraint_jac_evaluations_completed":0,
"callback_invocations":0,"exact_unrounded_constraint_rows_checked":0,"exact_unrounded_delta_logit_dot_products":0,
"exact_dual_constraint_rows_checked":0,"exact_candidate_logit_dot_products":0,
"exact_full196_parameter_norms":0,"F32_candidate_checkpoints_created":0,"direct_RN32_coordinate_roundings":0,
"actual_model_body_head_clip_exp_sigmoid_calls":0,"training_backward_DP_calls":0,
"finite_difference_gradient_calls":0,"old_unknown_jobs_touched":0}
TOTAL_OUTPUT=0
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def budget():need(time.process_time()-CPU0<38 and time.monotonic()-WALL0<53,"continuation worker CPU38/wall53 soft gate; prior two-second charge retained")
def blob(path,b):
 global TOTAL_OUTPUT
 cap=131072 if path.name=="RESULT.json" else 4194304
 total=8388608 if path.name=="RESULT.json" else 8257536
 need(len(b)<=cap and TOTAL_OUTPUT+len(b)<=total,"bounded output with final receipt reserve")
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 TOTAL_OUTPUT+=len(b)
 return {"path":path.name,"bytes":len(b),"sha256":sha(b)}
def save(path,x):return blob(path,(json.dumps(clean(x),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode())
def lines(path,records,cap=2048):
 chunks=[]
 for r in records:
  b=(json.dumps(clean(r),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
  need(len(b)<=cap,"bounded complete JSONL record");chunks.append(b)
 return blob(path,b"".join(chunks))
def pinned(root,x):
 need(Path(x["name"]).name==x["name"] and x["name"] not in (".",".."),"input leaf")
 q=root/x["name"];need(q.is_file() and not q.is_symlink(),"regular pinned input")
 b=q.read_bytes();need(len(b)==x["bytes"]<=4194304 and sha(b)==x["sha256"],"pin "+x["name"]);return b
def load_inputs(root,p):
 need(set(p["files"])==ROLES,"twelve complete data roles")
 d={k:pinned(root,x) for k,x in p["files"].items()}
 need(sum(map(len,d.values()))==p["input_data_total_bytes"]<=8388608,"bounded data");return d
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def pair(x):
 need(isinstance(x,list) and len(x)==2 and all(isinstance(v,str) and len(v)<=2048 for v in x),"bounded rational pair")
 v=F(int(x[0]),int(x[1]));need([str(v.numerator),str(v.denominator)]==x,"canonical pair");return v
def rp(x):return [str(x.numerator),str(x.denominator)]
def limits():
 v={resource.RLIMIT_CPU:(43,44),resource.RLIMIT_AS:(1073741824,1073741824),
 resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
 need(all(resource.getrlimit(k)==x for k,x in v.items()),"scientific resource limits")
 need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"one CPU affinity/nice15")
 need(sys.byteorder=="little" and sys.float_info.radix==2 and sys.float_info.mant_dig==53 and struct.calcsize("d")==8,"binary64 proposal ABI")
 return {"rlimits":{str(k):list(resource.getrlimit(k)) for k in v},"affinity":sorted(os.sched_getaffinity(0)),"nice":15}
def unpack_references(raw,schema,expected):
 obj=json.loads(raw);need(obj["schema"]==schema and set(obj["objects"])==expected,"reference object schema")
 out={}
 for k,x in obj["objects"].items():
  need(x["encoding"] in ("utf8","hex"),"reference encoding")
  b=x["body"].encode() if x["encoding"]=="utf8" else bytes.fromhex(x["body"])
  need(len(b)==x["bytes"]<=262144 and sha(b)==x["sha256"],"original bytes "+k);out[k]=b
 return out
def validate(d,p,out):
 old=json.loads(d["PRIOR_PROTOCOL"]);res=json.loads(d["PRIOR_RESULT"])
 need(sha(d["PRIOR_PROTOCOL"])==p["prior_protocol_sha256"] and old["scientific_key"]==res["scientific_key"]==OLDKEY,"original protected identity")
 need(res["scientific_completed"] is True and res["exit_code"]==0
 and res["input_source_pins_unchanged"] is True and res["status"]=="ONE_LP_NO_BOUNDED_FINITE_VECTOR_UNQUALIFIED","completed original negative")
 need(res["counts"]["LP_calls_started"]==res["counts"]["LP_calls_returned"]==1
 and res["counts"]["F32_candidate_checkpoints_created"]==0,"no reuse of prior candidate")
 for role in ("BP4","R","H2288","SELECTION","REFERENCES"):
  x=old["files"][role];need(len(d[role])==x["bytes"] and sha(d[role])==x["sha256"],"unchanged original input "+role)
 rr=unpack_references(d["PRIOR_RECEIPTS"],"hepta.protected2271-qp-prior-receipts.v1",{"INTENT","SUPERVISOR"})
 intent=json.loads(rr["INTENT"]);sup=json.loads(rr["SUPERVISOR"])
 need(intent["scientific_key"]==sup["scientific_key"]==OLDKEY and intent["protocol_sha256"]==sha(d["PRIOR_PROTOCOL"]),"original execution binding")
 need(sup["scientific_completed"] is True and sup["child_exit_code"]==0 and sup["child_stopped"] is True and sup["input_and_source_pins_unchanged"] is True,"original terminal receipt")
 for role,name in (("INNER_ROWS","INNER_ROWS.jsonl"),("INNER_SUMMARY","INNER_PROTOCOL_SUMMARY.json"),
 ("ENCLOSURES","LOGIT_ENDPOINT_ENCLOSURES.jsonl"),("PRIOR_LITERAL","LP_LITERAL_INPUT.npz"),("PRIOR_RESULT","RESULT.json")):
  found=[x for x in sup["files"] if x["path"]==OLDKEY+"/scientific/"+name]
  need(len(found)==1 and found[0]["bytes"]==len(d[role]) and found[0]["sha256"]==sha(d[role]),"original completed output "+role)
 refbytes=unpack_references(d["REFERENCES"],"hepta.protected49-reference-originals.v1",
 {"DOMAIN_SOURCE","DOMAIN_PROOF","PAIR_PROTOCOL","SAME50_LP_PROTOCOL","HEAD_ROWS","HEAD_Q6","ACTOR_SOURCE","PAIR_INTENT"})
 need(sha(refbytes["DOMAIN_SOURCE"])=="41cbd97fbb8315b866aaeb1ace1dab4bc35c57ecfdf704b8c136259ea5040a6b","original domain source")
 head,words=tensors(d["BP4"]);ref,rwords=tensors(d["R"])
 need(all(words[k]==rwords[k] for k in ("network.w1","network.b1")),"original R/body identity")
 need(all(abs(x)<=16 for r in head+ref for x in r),"bounded original head")
 b0,rb=head[3],ref[3];d0=tuple(a-b for a,b in zip(b0,rb))
 proof=json.loads(refbytes["DOMAIN_PROOF"])
 need(proof["schema"]=="closed2288-exact-necessary-outer-ball-certificate.v1"
 and F(16)-dot(d0,d0)==rat(proof["remaining_Q_radius_squared"]),"original full196 R4 domain")
 cq=sum(((a-b)**2 for h,r in zip(head[:3],ref[:3]) for a,b in zip(h,r)),F(0))
 base_norm=cq+dot(d0,d0);COUNTS["exact_full196_parameter_norms"]+=1
 geom={"fixed_Q147_to_R_squared":cq,"available_B49_radius_squared":16-cq,
 "baseline_full196_to_R_squared":base_norm,"B49_original":b0,"B49_center":rb,"delta_center_difference":d0}
 save(out/"GEOMETRY.json",geom)
 sel=json.loads(d["SELECTION"]);selected=sel["selected_positions"];correct=sel["baseline_correct_positions"]
 need(len(selected)==P and selected==sorted(set(selected)) and all(isinstance(i,int) and 0<=i<N for i in selected),"frozen selected positions")
 need(len(correct)==2267 and selected==sorted(set(correct)|set(old["same50_positions"]))
 and len(sel["unconstrained_positions"])==17 and sel["selected_competitor_comparisons"]==7515
 and sel["same50_baseline_correct_overlap"]==46,"same original protection union")
 need(sel["unconstrained_positions"]==sorted(set(range(N))-set(selected))
 and sel["same50_positions"]==old["same50_positions"],"unchanged exclusions/same50")
 summary=json.loads(d["INNER_SUMMARY"])
 need(summary["N"]==24 and summary["dyadic_scale_exponent"]==80 and rat(summary["ETA"])==F(1,2)
 and rat(summary["MU"])==F(1,65536) and summary["inner_failure_count"]==0,"saved nonempty fixed inner intervals")
 eps=tuple(rat(x) for x in summary["epsilon49"])
 need(len(eps)==49 and eps==tuple(rn32_error_bound(abs(v)+F(1,2)) for v in b0),"original RN32 reserve")
 en=sum((2*(abs(d0[j])+F(1,2))*eps[j]+eps[j]*eps[j] for j in range(D)),F(0))
 need(en==rat(summary["norm_storage_reserve"]),"same uniform norm storage reserve")
 endpoints=d["ENCLOSURES"].splitlines()
 need(len(endpoints)==summary["unique_endpoint_enclosures"]==2914,"only reuse all original 2914 endpoints")
 for raw in endpoints:
  x=json.loads(raw);lo,hi=F(int(x["L80"]),1<<80),F(int(x["U80"]),1<<80)
  prob=pair(x["p"]);need(0<prob<1 and lo<=hi and hi-lo<=F(1,1<<64),"saved endpoint width only")
 COUNTS["reused_logit_enclosures"]=len(endpoints)
 rawrows=[json.loads(x) for x in d["INNER_ROWS"].splitlines()]
 need([x["s"] for x in rawrows]==selected and len(d["H2288"])==878592,"same2271 original order/H extent")
 rows=[]
 for x in rawrows:
  budget();s=x["s"];h=f64_values(d["H2288"][384*s:384*(s+1)])+(F(1),)
  need(len(h)==49 and all(abs(v)<=1 and max(abs(v.numerator).bit_length(),v.denominator.bit_length())<=128 for v in h),"saved H bounded exact words")
  lo,hi=F(int(x["L80"]),1<<80),F(int(x["U80"]),1<<80)
  e=pair(x["RN32_reserve"]);z=pair(x["z0"])
  need(-700<=lo<=hi<=700 and lo+e<=hi-e,"original nonempty reserved interval")
  need(e==sum((abs(a)*b for a,b in zip(h,eps)),F(0)),"original row storage reserve")
  COUNTS["exact_storage_error_rows_checked"]+=1
  need(z==dot(h,b0),"original baseline exact logit")
  COUNTS["exact_baseline_logit_dot_products"]+=1
  rows.append({"s":s,"h":h,"lower":lo,"upper":hi,"reserve":e,"z0":z})
 COUNTS["original_selected_states"]=len(rows)
 save(out/"REUSED_BOUNDS_VALIDATION.json",{"selected_states":P,"selected_competitor_comparisons":7515,
 "same50_positions":sel["same50_positions"],"unconstrained_positions":sel["unconstrained_positions"],
 "input_pins":p["files"],"new_logit_enclosures":0,"reused_endpoint_count":2914,
 "N":24,"dyadic_exponent":80,"MU":F(1,65536),"ETA":F(1,2),"epsilon49":eps,
 "norm_storage_reserve":en,"history_exposed_fresh128_not_OOS":True})
 return head,ref,rows,geom,eps,en

def restore_completed_prefix(d,p,out):
 global PREFIX_COUNTS,PREFIX_COST,PREFIX_RESTORED
 c=p["continuation"];expected_names={"ORIGINAL_PROTOCOL","INTENT","RESULT","SUPERVISOR","GEOMETRY","BOUNDS","ENTRY","CHILD_RESOURCES","CLAIM"}
 need(c["schema"]=="hepta.protected2271-qp-verified-prefix-continuation.v1"
 and set(c["objects"])==expected_names,"complete fixed failed-prefix evidence")
 raw={}
 for role,x in c["objects"].items():
  need(x["encoding"]=="utf8" and isinstance(x["body"],str),"prefix UTF8 original")
  b=x["body"].encode()
  need(len(b)==x["bytes"]<=32768 and sha(b)==x["sha256"],"prefix original bytes "+role);raw[role]=b
 prior={k:json.loads(v) for k,v in raw.items()}
 op=prior["ORIGINAL_PROTOCOL"];intent=prior["INTENT"];result=prior["RESULT"];sup=prior["SUPERVISOR"]
 need(sha(raw["ORIGINAL_PROTOCOL"])=="d767e0ab94de7a0e06bc4bcdc0456f8daa336d7c6bf0165ab42e343691de58cb"
 and op["worker"]["sha256"]=="bea5ce74f93b5bc0d3950c70aaa20565bfe6d89d36e7dab65c434623a9643161","reviewed original scientific source")
 need(op["files"]==p["files"]==prior["BOUNDS"]["input_pins"],"same all twelve original data pins")
 need(op["numeric_helper"]==p["numeric_helper"] and op["proposer_profiles"]==p["proposer_profiles"],"same math helper and proposer source contracts")
 for role in ("INTENT","RESULT","SUPERVISOR","ENTRY","CLAIM"):
  need(prior[role]["scientific_key"]==KEY,"same original scientific key "+role)
 need(intent["protocol_sha256"]==sha(raw["ORIGINAL_PROTOCOL"]) and prior["CLAIM"]["protocol_sha256"]==sha(raw["ORIGINAL_PROTOCOL"]),"failed-prefix protocol binding")
 need(sup["child_started"] is True and sup["child_stopped"] is True and sup["child_exit_code"]==2
 and sup["scientific_completed"] is False and sup["timed_out"] is False and sup["error"] is None
 and sup["input_and_source_pins_unchanged"] is True,"completed stopped first local failure")
 need(result["scientific_completed"] is False and result["exit_code"]==2
 and result["error_type"]=="AttributeError"
 and result["error"]=="/lib/x86_64-linux-gnu/libc.so.6: undefined symbol: fegetround"
 and result["Python_denial_attempt_count"]==0,"exact original fenv binding failure")
 expected={k:0 for k in COUNTS}
 expected.update(reused_logit_enclosures=2914,original_selected_states=2271,
 exact_baseline_logit_dot_products=2271,exact_storage_error_rows_checked=2271,exact_full196_parameter_norms=1)
 need(result["counts"]==expected,"all completed prefix counts; zero QP/candidate/model")
 need(prior["ENTRY"]["scientific_completed"] is False and prior["ENTRY"]["worker_exit_code"]==2,"same stopped entry")
 files={x["path"]:x for x in sup["files"]}
 for role,name in (("INTENT","INTENT.json"),("RESULT","RESULT.json"),("GEOMETRY","GEOMETRY.json"),("BOUNDS","REUSED_BOUNDS_VALIDATION.json")):
  pin=files[KEY+"/scientific/"+name]
  need(pin["bytes"]==len(raw[role]) and pin["sha256"]==sha(raw[role]),"supervisor original output "+role)
 for role,name in (("ENTRY",KEY+"/ENTRY_RESULT.json"),("CHILD_RESOURCES","CHILD_RESOURCES.json"),("CLAIM","EXECUTION_CLAIM.json")):
  pin=files[name];need(pin["bytes"]==len(raw[role]) and pin["sha256"]==sha(raw[role]),"supervisor original "+role)
 need(result["CPU_seconds"]<2 and result["wall_seconds"]<2
 and sup["parent_RUSAGE_CHILDREN_CPU_delta_seconds"]<2 and sup["wall_seconds"]<2,"conservative two-second carry charge")
 need(c["prior_worker_CPU_seconds"]==result["CPU_seconds"] and c["prior_worker_wall_seconds"]==result["wall_seconds"]
 and c["prior_child_CPU_seconds"]==sup["parent_RUSAGE_CHILDREN_CPU_delta_seconds"] and c["prior_supervisor_wall_seconds"]==sup["wall_seconds"],"actual prior costs preserved")
 head,unused=tensors(d["BP4"]);ref,unused=tensors(d["R"])
 g=prior["GEOMETRY"];vector_keys={"B49_original","B49_center","delta_center_difference"}
 scalar_keys={"fixed_Q147_to_R_squared","available_B49_radius_squared","baseline_full196_to_R_squared"}
 need(set(g)==vector_keys|scalar_keys,"full saved exact geometry schema")
 geom={k:tuple(rat(x) for x in v) if k in vector_keys else rat(v) for k,v in g.items()}
 need(all(len(geom[k])==D for k in vector_keys) and geom["B49_original"]==head[3]
 and geom["B49_center"]==ref[3],"saved B49 words equal original F32-decoded words")
 bounds=prior["BOUNDS"]
 need(bounds["selected_states"]==P and bounds["selected_competitor_comparisons"]==7515
 and bounds["new_logit_enclosures"]==0 and bounds["reused_endpoint_count"]==2914
 and bounds["N"]==24 and bounds["dyadic_exponent"]==80
 and rat(bounds["ETA"])==F(1,2) and rat(bounds["MU"])==F(1,65536),"saved completed enclosure contract")
 eps=tuple(rat(x) for x in bounds["epsilon49"]);en=rat(bounds["norm_storage_reserve"])
 need(len(eps)==D,"all saved coordinate reserves")
 selection=json.loads(d["SELECTION"]);rawrows=[json.loads(x) for x in d["INNER_ROWS"].splitlines()]
 need(len(rawrows)==P and [r["s"] for r in rawrows]==selection["selected_positions"]
 and selection["same50_positions"]==bounds["same50_positions"]
 and selection["unconstrained_positions"]==bounds["unconstrained_positions"],"same restored order and protection metadata")
 rows=[]
 for x in rawrows:
  budget();s=x["s"];h=f64_values(d["H2288"][384*s:384*(s+1)])+(F(1),)
  rows.append({"s":s,"h":h,"lower":F(int(x["L80"]),1<<80),"upper":F(int(x["U80"]),1<<80),
  "reserve":pair(x["RN32_reserve"]),"z0":pair(x["z0"])})
 PREFIX_COUNTS=dict(expected);COUNTS.update(expected)
 PREFIX_COST={"worker_CPU_seconds":result["CPU_seconds"],"worker_wall_seconds":result["wall_seconds"],
 "child_CPU_seconds":sup["parent_RUSAGE_CHILDREN_CPU_delta_seconds"],"supervisor_wall_seconds":sup["wall_seconds"]}
 PREFIX_RESTORED=True
 blob(out/"RESTORED_GEOMETRY.json",raw["GEOMETRY"])
 blob(out/"RESTORED_BOUNDS_VALIDATION.json",raw["BOUNDS"])
 save(out/"PREFIX_RESTORATION.json",{"previous_result_sha256":sha(raw["RESULT"]),
 "previous_protocol_sha256":sha(raw["ORIGINAL_PROTOCOL"]),"previous_counts":PREFIX_COUNTS,
 "previous_cost":PREFIX_COST,"restored_rows":len(rows),"H_words_decoded_again":48*P,
 "checkpoint_parameter_words_decoded_again":392,"new_baseline_dot_products":0,
 "new_storage_reserve_row_checks":0,"new_endpoint_checks":0,"new_geometry_norms":0,
 "new_logit_enclosures":0,"prior_numeric_profile_or_QP_matrix_saved":False,
 "future_QP_matrix_verification_and_profile_are_first_calls":True})
 return head,ref,rows,geom,eps,en


def run_qp(d,p,rows,geom,out):
 budget();need(time.process_time()-CPU0<8 and time.monotonic()-WALL0<13,"continuation pre-QP reserve CPU8/wall13")
 need("numpy" not in sys.modules and "scipy" not in sys.modules,"no prior numerical import")
 import ctypes,importlib.metadata
 import threadpoolctl
 controller=threadpoolctl.ThreadpoolController
 need(controller._system_libraries.get("libc") is None,"fresh library inventory cache")
 libc=ctypes.CDLL("libc.so.6",mode=os.RTLD_NOLOAD)
 need(hasattr(libc,"dl_iterate_phdr"),"loaded libc inventory")
 controller._system_libraries["libc"]=libc
 need(controller._get_libc() is libc,"loaded libc cache only")
 libm=ctypes.CDLL("libm.so.6")
 libm.fegetround.argtypes=[];libm.fegetround.restype=ctypes.c_int
 need(libm.fegetround()==0,"FE_TONEAREST proposal profile")
 import numpy as np
 import scipy
 from scipy.optimize import minimize
 from threadpoolctl import threadpool_info
 versions={"numpy":np.__version__,"scipy":scipy.__version__,"threadpoolctl":importlib.metadata.version("threadpoolctl")}
 matches=[v for v in p["proposer_profiles"] if v["numpy"]==np.__version__ and v["scipy"]==scipy.__version__ and v["python_version"]==list(sys.version_info[:3])]
 need(len(matches)==1,"one frozen actually observed proposer profile")
 chosen_profile=matches[0]
 runtime={}
 for rel,pin in chosen_profile["scipy_runtime_sources"].items():
  b=(Path(scipy.__file__).parent/rel).read_bytes()
  need(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"reviewed SciPy callback implementation "+rel)
  runtime[rel]={"bytes":len(b),"sha256":sha(b)}
 pools=threadpool_info();threads=len(list(Path("/proc/self/task").iterdir()))
 need(threads==1 and all(v.get("num_threads")==1 for v in pools),"observed one-thread numerical libraries")
 with np.load(io.BytesIO(d["PRIOR_LITERAL"]),allow_pickle=False) as old:
  need(set(old.files)=={"A_ub","b_ub","c","bounds"},"original literal matrix namespace")
  olda,oldb,oldc,oldbounds=(old[k] for k in ("A_ub","b_ub","c","bounds"))
  need(olda.shape==(4690,99) and oldb.shape==(4690,) and oldc.shape==(99,) and oldbounds.shape==(99,2),"original literal matrix shapes")
  need(all(v.dtype.str=="<f8" for v in (olda,oldb,oldc,oldbounds)),"original literal F64 dtype")
  need(bool(np.isfinite(olda).all()) and bool(np.isfinite(oldb).all()),"finite original literal constraints")
  need(bool((olda[:2*P,D:]==0).all()),"logit rows have no old u/t variables")
  a=np.zeros((M,D),dtype=np.float64);rhs=np.empty(M,dtype=np.float64)
  a[:2*P]=olda[:2*P,:D];rhs[:2*P]=oldb[:2*P]
 for k,r in enumerate(rows):
  budget()
  expected_lower=struct.pack("<49d",*(float(-v) if v else 0. for v in r["h"]))
  expected_upper=struct.pack("<49d",*(float(v) if v else 0. for v in r["h"]))
  need(a[2*k].tobytes()==expected_lower and a[2*k+1].tobytes()==expected_upper,"same original literal h coefficients")
  bl=r["z0"]-r["lower"]-r["reserve"];bu=r["upper"]-r["reserve"]-r["z0"]
  need(rhs[2*k:2*k+2].tobytes()==struct.pack("<2d",float(bl),float(bu)),"same original literal RN32 rhs")
  COUNTS["proposal_matrix_rows_verified"]+=2
 for k in range(D):
  a[2*P+2*k,k]=1.;a[2*P+2*k+1,k]=-1.
  rhs[2*P+2*k:2*P+2*k+2]=.5
 d0=np.asarray([float(v) for v in geom["delta_center_difference"]],dtype=np.float64)
 x0=np.zeros(D,dtype=np.float64);neg_a=-a
 need(np.isfinite(a).all() and np.isfinite(rhs).all() and np.isfinite(d0).all(),"finite actual QP data")
 stream=io.BytesIO();np.savez(stream,A_ub=a,b_ub=rhs,objective_center_difference=d0,x0=x0)
 literal=blob(out/"QP_LITERAL_INPUT.npz",stream.getvalue())
 profile={"python":sys.version,"kernel":dict(zip(("sysname","nodename","release","version","machine"),os.uname())),
 "packages":versions,"chosen_proposer_profile":chosen_profile["profile_id"],"scipy_runtime_sources":runtime,"threadpools_before":pools,
 "observed_threads_before":threads,"loaded_libc_cache_only":True,"FE_TONEAREST":True,
 "fenv_symbol_library":"libm.so.6","finite_rounding_checks_not_global_DAZ_FTZ_qualification":True,
 "no_platform_processor_subprocess_probe":True,
 "objective_center_difference_exactly_represented":f64_values(d0.tobytes())==geom["delta_center_difference"],
 "threads_requested":{k:os.environ.get(k) for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}}
 options={"maxiter":100,"ftol":1e-10,"disp":False}
 need(options==p["SLSQP_options"],"fixed one-call options")
 save(out/"QP_INTENT.json",{"scientific_key":KEY,"problem":"strictly convex 49-variable QP",
 "numerical_proposal_algorithm":"SciPy SLSQP; not an exact QP certificate","method":"SLSQP",
 "objective":"0.5 * ||delta + (BP4_B - R_B)||_2^2","variables":D,"linear_inequalities":M,
 "removed_only":"old auxiliary u/t variables, Linf objective, and eta*sum(abs(delta)) radius inner approximation",
 "retained":"all original 4542 reserved logit rows and 98 eta-half box inequalities",
 "maximum_solver_calls":1,"maximum_candidate_checkpoints":1,"literal":literal,"profile":profile,
 "analytic_objective_jacobian":True,"analytic_constant_constraint_jacobian":True,"finite_differences":False,
 "options":options,"callback_soft_solver_CPU_seconds":18,"callback_soft_solver_wall_seconds":25,
 "native_solver_call_may_cross_callback_threshold":True,"process_CPU_seconds":[43,44],"process_wall_seconds":58,
 "automatic_retry":False})
 need(time.process_time()-CPU0<8 and time.monotonic()-WALL0<13,"resource reserve immediately before QP")
 caps={"objective":2000,"objective_jac":202,"constraint":2004,"constraint_jac":202}
 class QPBudgetStop(RuntimeError):pass
 callback_log=[];denied=[];cpu=time.process_time();wall=time.monotonic()
 def timed_out():
  return time.process_time()-cpu>=18 or time.monotonic()-wall>=25 or time.process_time()-CPU0>=28 or time.monotonic()-WALL0>=43
 def gate(kind):
  COUNTS[kind+"_invocations"]+=1
  if COUNTS[kind+"_invocations"]>caps[kind] or timed_out():
   denied.append({"kind":kind,"invocation":COUNTS[kind+"_invocations"],
   "QP_CPU_seconds":time.process_time()-cpu,"QP_wall_seconds":time.monotonic()-wall})
   raise QPBudgetStop("fixed QP evaluation cap or cooperative CPU/wall gate")
  budget()
 def objective(x):
  gate("objective");v=x+d0;y=float(.5*np.dot(v,v))
  COUNTS["objective_evaluations_completed"]+=1;return y
 def objective_jac(x):
  gate("objective_jac");y=x+d0;COUNTS["objective_jac_evaluations_completed"]+=1;return y
 def constraint(x):
  gate("constraint");y=rhs-a@x;COUNTS["constraint_evaluations_completed"]+=1;return y
 def constraint_jac(x):
  gate("constraint_jac");COUNTS["constraint_jac_evaluations_completed"]+=1;return neg_a
 def callback(xk):
  COUNTS["callback_invocations"]+=1
  c,w=time.process_time()-cpu,time.monotonic()-wall
  callback_log.append({"call":COUNTS["callback_invocations"],"QP_CPU_seconds":c,"QP_wall_seconds":w})
  if COUNTS["callback_invocations"]>101 or timed_out():raise QPBudgetStop("fixed callback cooperative gate; no iterate selected")
 result=None;exception=None;COUNTS["QP_calls_started"]+=1
 with warnings.catch_warnings(record=True) as captured:
  warnings.simplefilter("always")
  try:
   result=minimize(objective,x0,method="SLSQP",jac=objective_jac,
   constraints=({"type":"ineq","fun":constraint,"jac":constraint_jac},),callback=callback,options=options)
   COUNTS["QP_calls_returned"]+=1
  except BaseException as ex:
   exception={"type":type(ex).__name__,"message":str(ex),"traceback":traceback.format_exc()}
 cost={"CPU_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-wall}
 after=threadpool_info();thread_after=len(list(Path("/proc/self/task").iterdir()))
 rawx=rawmu=None;xp=mup=None;finite=False;bounded=False;mu_available=False
 if result is not None:
  xx=np.asarray(result.x,dtype=np.float64)
  finite=xx.shape==(D,) and bool(np.isfinite(xx).all())
  bounded=finite and bool((np.abs(xx)<=2).all())
  if finite:rawx=xx.tobytes();xp=blob(out/"SOLVER_X.f64le",rawx)
  mm=np.asarray(result.get("multipliers",[]),dtype=np.float64)
  mu_available=mm.shape==(M,) and bool(np.isfinite(mm).all())
  if mu_available:rawmu=mm.tobytes();mup=blob(out/"SOLVER_MULTIPLIERS.f64le",rawmu)
 report={"solver_returned":result is not None,"status":None if result is None else int(result.status),
 "success":False if result is None else bool(result.success),"message":None if result is None else str(result.message),
 "nit":None if result is None else int(result.nit),"nfev":None if result is None else int(result.nfev),
 "njev":None if result is None else int(result.njev),"exception":exception,"cost":cost,
 "finite_49_vector":bool(finite),"technical_abs2_vector_bound":bool(bounded),
 "raw_solver_x":xp,"all4640_finite_multipliers_available":bool(mu_available),"raw_multipliers":mup,
 "callback_log":callback_log,"denied_evaluation_invocations":denied,
 "counts":dict(COUNTS),"profile_before":profile,"threadpools_after":after,"observed_threads_after":thread_after,
 "threadpool_profile_stable":after==pools,"FE_TONEAREST_after":libm.fegetround()==0,
 "warnings":[{"type":type(w.message).__name__,"text":str(w.message)} for w in captured],
 "numerical_failure_is_not_original_domain_exclusion":True,"no_best_iterate_selection":True,"automatic_retry":False}
 rpinned=save(out/"QP_RESULT.json",report)
 need(after==pools and thread_after==1 and libm.fegetround()==0,"proposal threads and rounding profile stable")
 budget()
 return report,rpinned,(None if not bounded else f64_values(rawx)),(None if rawmu is None else f64_values(rawmu))

def posterior(d,head,ref,rows,geom,eps,norm_reserve,x,multipliers,out):
 budget()
 d0=geom["delta_center_difference"];b0=head[3];raw_b=tuple(a+b for a,b in zip(b0,x))
 raw_objective=dot(tuple(a+b for a,b in zip(d0,x)),tuple(a+b for a,b in zip(d0,x)))/2
 raw_full_norm=geom["fixed_Q147_to_R_squared"]+2*raw_objective
 COUNTS["exact_full196_parameter_norms"]+=1
 have_dual=multipliers is not None
 lam=tuple(max(F(0),v) for v in multipliers) if have_dual else None
 negative_indices=[] if not have_dual else [i for i,v in enumerate(multipliers) if v<0]
 at=[F(0) for _ in range(D)];lb=F(0);complementarity=[]
 violations=[];worst=None;worst_index=None;raw_rows=[]
 def inspect(i,slack):
  nonlocal worst,worst_index
  COUNTS["exact_unrounded_constraint_rows_checked"]+=1
  if slack<0:
   violations.append(i)
   if worst is None or slack<worst:worst,worst_index=slack,i
  if have_dual:
   COUNTS["exact_dual_constraint_rows_checked"]+=1
   if lam[i]*slack!=0:complementarity.append(i)
 for k,r in enumerate(rows):
  budget();hd=dot(r["h"],x);COUNTS["exact_unrounded_delta_logit_dot_products"]+=1;z=r["z0"]+hd
  bl=r["z0"]-r["lower"]-r["reserve"];bu=r["upper"]-r["reserve"]-r["z0"]
  sl,su=bl+hd,bu-hd;inspect(2*k,sl);inspect(2*k+1,su)
  raw_rows.append({"s":r["s"],"unrounded_exact_z":rp(z),"reserved_lower_pass":sl>=0,"reserved_upper_pass":su>=0})
  if have_dual:
   weight=lam[2*k+1]-lam[2*k]
   if weight:
    for j,v in enumerate(r["h"]):at[j]+=weight*v
   lb+=lam[2*k]*bl+lam[2*k+1]*bu
 for j in range(D):
  i=2*P+2*j;inspect(i,F(1,2)-x[j]);inspect(i+1,F(1,2)+x[j])
  if have_dual:at[j]+=lam[i]-lam[i+1];lb+=(lam[i]+lam[i+1])/2
 need(COUNTS["exact_unrounded_constraint_rows_checked"]==M,"all4640 exact raw constraints")
 rawpin=lines(out/"UNROUNDED_POSTERIOR_ROWS.jsonl",raw_rows,1536)
 feasible=not violations
 stationarity=None;dual=None;kkt=False;dual_excludes=False;exactgap=None
 if have_dual:
  need(COUNTS["exact_dual_constraint_rows_checked"]==M,"all4640 dual rows")
  stationarity=tuple(x[j]+d0[j]+at[j] for j in range(D))
  dual=-lb-dot(at,d0)-dot(at,at)/2
  exactgap=raw_objective-dual
  kkt=feasible and all(v==0 for v in stationarity) and not complementarity
  dual_excludes=2*dual>geom["available_B49_radius_squared"]
 certificate={"constraint_convention":"A delta <= b; lambda >= 0",
 "objective":"0.5 ||delta+d0||^2","raw_vector_exactly_feasible_for_all4640":feasible,
 "raw_violation_indices":violations,"raw_violation_count":len(violations),
 "minimum_exact_slack":worst,"most_negative_constraint_index":worst_index,
 "unrounded_exact_rows":rawpin,"raw_objective_exact":raw_objective,"raw_full196_to_R_squared":raw_full_norm,
 "uniform_storage_reserve":norm_reserve,
 "raw_reference_R4_feasible":bool(feasible and raw_full_norm<=16),
 "raw_sufficient_R4_with_uniform_RN32_reserve":bool(feasible and raw_full_norm+norm_reserve<=16),
 "dual_available":have_dual,"dual_construction":"lambda_i=max(0, saved finite solver multiplier_i), exactly once; no new solver",
 "negative_original_multiplier_indices":negative_indices,
 "exact_A_transpose_lambda":None if not have_dual else at,
 "exact_lambda_dot_rhs":None if not have_dual else lb,
 "exact_stationarity_residual49":stationarity,"complementarity_nonzero_indices":complementarity,
 "exact_dual_objective_lower_bound":dual,"exact_raw_primal_minus_dual":exactgap,
 "exact_KKT_for_fixed_reserved_inner_QP_verified":bool(kkt),
 "fixed_reserved_inner_continuous_R4_domain_excluded_by_exact_dual":bool(dual_excludes),
 "this_does_not_exclude_all_B49_or_all_stored_F32_candidates":True,
 "all_state_target_or_actual_FP_domain_exclusion_admitted":False}
 certpin=save(out/"EXACT_RAW_QP_AND_DUAL_REVIEW.json",certificate)
 budget()
 candidate,stored=patch_b49(d["BP4"],raw_b)
 identity=blob(out/"CANDIDATE_PROTECTED_QP_B49.safetensors",candidate)
 COUNTS["F32_candidate_checkpoints_created"]+=1;COUNTS["direct_RN32_coordinate_roundings"]+=49
 ch,cwords=tensors(candidate);_,bwords=tensors(d["BP4"])
 need(ch[:3]==head[:3] and cwords["network.w1"]==bwords["network.w1"]
 and cwords["network.b1"]==bwords["network.b1"],"original non-B/body/Q words")
 ds=tuple(a-b for a,b in zip(stored,b0));all_delta=tuple(a-b for h,r in zip(ch,ref) for a,b in zip(h,r))
 norm=dot(all_delta,all_delta);COUNTS["exact_full196_parameter_norms"]+=1
 trust=all(abs(v)<=F(1,2) for v in ds)
 errors=tuple(abs(a-b) for a,b in zip(stored,raw_b));within=all(e<=v for e,v in zip(errors,eps))
 failures=[];records=[]
 for r in rows:
  budget();z=dot(r["h"],stored);COUNTS["exact_candidate_logit_dot_products"]+=1
  lo=z>=r["lower"];hi=z<=r["upper"];clip=-700<=z<=700
  records.append({"s":r["s"],"stored_exact_z":rp(z),"lower_pass":lo,"upper_pass":hi,
  "clip_inactive_or_endpoint":clip,"pass":lo and hi and clip})
  if not (lo and hi and clip):failures.append(r["s"])
 need(COUNTS["exact_candidate_logit_dot_products"]==P,"complete stored2271 posterior")
 postpin=lines(out/"CANDIDATE_POSTERIOR_ROWS.jsonl",records,1536)
 passed=norm<=16 and trust and not failures
 post={"candidate":identity,"non_B_all_checkpoint_bytes_unchanged":True,"Q147_unchanged":True,
 "full196_L2_to_original_R_squared":norm,"original_R4_norm_gate_passed":norm<=16,
 "stored_B49_delta_Linf":max(map(abs,ds)),"stored_B49_delta_L2_squared":dot(ds,ds),
 "stored_B49_delta49":ds,"original_eta_half_stored_step_gate_passed":trust,
 "actual_RN32_errors_within_frozen_reserves":within,"RN32_error49":errors,
 "all2271_post_round_exact_inner_intervals_passed":not failures,
 "failed_selected_positions":failures,"full_candidate_posterior_rows":postpin,
 "ideal_protected2271_R4_eta_feasibility_verified":bool(passed),"raw_QP_dual_review":certpin,
 "raw_solver_QP_optimality_exactly_verified":bool(kkt),
 "stored_F32_candidate_optimality_claimed":False,
 "actual_FP_head_or_action_quality_verified":False,"actual_head_calls":0,
 "full2288_actual_NDU_OOS_verified":False,"deployment_eligible":False}
 pp=save(out/"CANDIDATE_EXACT_POSTERIOR.json",post)
 return {"candidate":identity,"candidate_posterior":pp,"ideal_protected2271_R4_eta_feasibility_verified":bool(passed),
 "stored_R4_passed":norm<=16,"stored_eta_half_passed":trust,"stored_inner_failure_positions":failures,
 "raw_QP_dual_review":certpin,"exact_raw_QP_KKT_verified":bool(kkt),
 "fixed_reserved_inner_continuous_R4_domain_excluded_by_exact_dual":bool(dual_excludes)}
def calculate(d,p,out):
 head,ref,rows,geom,eps,en=restore_completed_prefix(d,p,out)
 if geom["fixed_Q147_to_R_squared"]>16:
  return {"status":"FIXED_Q147_OUTSIDE_R4_NO_QP","ideal_protected2271_R4_eta_feasibility_verified":False,
  "ideal_protected_B49_excluded":True}
 result,qp_pin,x,mu=run_qp(d,p,rows,geom,out)
 if x is None:
  return {"status":"ONE_QP_NO_BOUNDED_FINITE_RETURNED_VECTOR_UNQUALIFIED","QP_result":qp_pin,
  "ideal_protected2271_R4_eta_feasibility_verified":False,"ideal_protected_B49_excluded":False}
 post=posterior(d,head,ref,rows,geom,eps,en,x,mu,out)
 return {"status":"F32_IDEAL_PROTECTED2271_R4_ETA_QP_CANDIDATE_VERIFIED"
 if post["ideal_protected2271_R4_eta_feasibility_verified"] else "ONE_QP_F32_CANDIDATE_REJECTED_BY_EXACT_POSTERIOR",
 "QP_result":qp_pin,"ideal_protected_B49_excluded":False,**post}
def main():
 global F,clean,rat,tensors,f64_values,rn32_error_bound,patch_b49
 need(len(sys.argv)==3,"protocol path and SHA")
 path=Path(sys.argv[1]);raw=path.read_bytes();need(len(raw)<=65536 and sha(raw)==sys.argv[2],"frozen protocol")
 p=json.loads(raw);need(p["schema"]=="hepta.protected2271-b49-original-radius-qp-continuation.v1" and p["scientific_key"]==KEY,"one frozen new QP")
 root=path.parent.resolve();need(Path(__file__).resolve()==root/p["worker"]["name"],"worker location")
 need(sha(Path(__file__).read_bytes())==p["worker"]["sha256"],"worker source")
 helper=pinned(root,p["numeric_helper"]);ns={"__name__":"_frozen_exact_numeric"}
 exec(compile(helper,"frozen_exact_numeric","exec"),ns)
 for k in ("F","clean","rat","tensors","f64_values","rn32_error_bound","patch_b49"):globals()[k]=ns[k]
 need(p["selected_states"]==P and p["QP_variables"]==D and p["QP_inequalities"]==M
 and p["maximum_QP_calls"]==p["maximum_candidate_checkpoints"]==1
 and p["maximum_model_training_DP_calls"]==p["maximum_new_logit_enclosures"]==0
 and rat(p["ETA"])==F(1,2) and rat(p["radius_squared"])==16
 and p["all_venues_combined_maximum_scientific_executions"]==2 and p["scientific_process_index"]==2,"fixed cumulative counts and original domain")
 names={x["name"] for x in p["files"].values()}|{p[k]["name"] for k in ("worker","numeric_helper","method")}|{"PROTOCOL_FROZEN.json"}
 need(len(names)==16 and {q.name for q in root.iterdir()}==names,"complete sixteen-file input namespace")
 out=Path.cwd().resolve();need(out.name=="scientific" and not any(out.iterdir()),"fresh output")
 attempts=[];attempt_count=0
 def audit(event,args):
  nonlocal attempt_count
  forbidden=event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.exec","os.fork","os.forkpty","os.posix_spawn")
  if event=="import" and args:
   top=str(args[0]).split(".",1)[0]
   forbidden=forbidden or top.startswith("hepta_") or top in {"colab_cli","google","googleapiclient","kaggle","boto3","botocore","azure","requests","httpx"}
  if forbidden:
   attempt_count+=1
   if len(attempts)<8:attempts.append({"event":event,"stack":traceback.format_stack(limit=6)})
   raise PermissionError("extra process, SDK or network forbidden")
 sys.addaudithook(audit)
 save(out/"INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"selected_states":P,
 "maximum_QP_calls":1,"maximum_candidate_checkpoints":1,"new_logit_enclosures":0,
 "actual_model_training_DP_calls":0,"automatic_retry":False,"scientific_process_index":2,
 "previous_failed_preflight_is_retained":True,"remaining_solver_calls":1})
 result={"scientific_completed":False,"scientific_key":KEY};code=2
 try:
  observed=limits();method=pinned(root,p["method"]);d=load_inputs(root,p)
  result.update(calculate(d,p,out));load_inputs(root,p);budget()
  need(limits()==observed and pinned(root,p["method"])==method,"resource/method unchanged")
  need(path.read_bytes()==raw and sha(Path(__file__).read_bytes())==p["worker"]["sha256"]
  and pinned(root,p["numeric_helper"])==helper,"source pins unchanged")
  result.update(scientific_completed=True,input_source_pins_unchanged=True,observed_limits=observed);code=0
 except BaseException as ex:
  result.update(error_type=type(ex).__name__,error=str(ex),traceback=traceback.format_exc(limit=12))
 result.update(schema="hepta.protected2271-b49-original-radius-qp-continuation-result.v1",exit_code=code,
 counts=dict(COUNTS),CPU_seconds=time.process_time()-CPU0,wall_seconds=time.monotonic()-WALL0,
 maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
 Python_denial_attempt_count=attempt_count,Python_denial_attempts=attempts,
 actual_FP_exclusion_admitted=False,actual_FP_head_or_action_quality_verified=False,
 NDU_or_value_law_qualification=False,OOS_qualification=False,deployment_eligible=False,automatic_retry=False)
 result.update(prefix_restored=PREFIX_RESTORED,prior_failed_prefix_counts=PREFIX_COUNTS,prior_failed_prefix_cost=PREFIX_COST,
 counts_scope="cumulative including verified first failed prefix" if PREFIX_RESTORED else "this process only; prior evidence not yet restored",
 this_process_counts={k:v-PREFIX_COUNTS.get(k,0) for k,v in COUNTS.items()},
 cumulative_observed_worker_CPU_seconds=None if not PREFIX_RESTORED else PREFIX_COST["worker_CPU_seconds"]+result["CPU_seconds"],
 cumulative_observed_worker_wall_seconds=None if not PREFIX_RESTORED else PREFIX_COST["worker_wall_seconds"]+result["wall_seconds"],
 actual_scientific_process_index=2,maximum_cumulative_QP_calls=1,prior_cloud_scientific_wrapper_calls=0)
 pin=save(out/"RESULT.json",result)
 print(json.dumps({"scientific_completed":result["scientific_completed"],"status":result.get("status"),
 "exit_code":code,"counts":COUNTS,"result":pin},sort_keys=True),flush=True)
 return code
if __name__=="__main__":sys.exit(main())
