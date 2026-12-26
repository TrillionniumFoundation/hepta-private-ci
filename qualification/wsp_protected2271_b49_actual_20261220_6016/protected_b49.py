"""One protected SAME50+BP4-correct B49 LP; preparation is not authorization."""
import hashlib,json,math,os,platform,resource,struct,sys,time,traceback,warnings
from pathlib import Path
sys.dont_write_bytecode=True
CPU0=time.process_time();WALL0=time.monotonic()
KEY="wsp601614-belief49-protected2271-20261220-v1"
N=2288;P=2271
SAME50=(77,121,154,310,357,420,434,448,493,506,646,761,796,876,879,909,922,963,1003,1014,1033,1138,1141,1190,1192,1240,1262,1384,1401,1560,1637,1652,1747,2067,2080,2103,2117,2131,2138,2189,2191,2192,2197,2203,2219,2222,2246,2263,2275,2277)
ROLES={"BP4","R","H2288","BASELINE_Q6","BASELINE_ACTIONS","BASELINE_MATCHES","MASKS","LABELS","IDENTITIES","PAIRED_RESULT","REFERENCES","SELECTION"}
COUNTS={"selected_states":0,"exact_affine_comparisons":0,"identical_H_groups":0,
"rational_logit_endpoint_requests":0,"unique_logit_enclosures":0,"log2_enclosures":0,
"atanh_terms_per_enclosure":24,"outward_dyadic_endpoint_enclosures":0,
"exact_baseline_logit_dot_products":0,"exact_candidate_logit_dot_products":0,
"LP_calls_started":0,"LP_calls_returned":0,"F32_candidate_checkpoints_created":0,
"exact_unrounded_LP_inequalities_checked":0,"exact_full196_parameter_norms":0,
"actual_head_body_sigmoid_training_DP_calls":0,"old_unknown_jobs_touched":0}
TOTAL_OUTPUT=0
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def budget():
 need(time.process_time()-CPU0<40 and time.monotonic()-WALL0<55,"fixed scientific CPU40/wall55 budget")
def blob(path,b):
 global TOTAL_OUTPUT
 limit=8388608 if path.name=="RESULT.json" else 8257536
 need(len(b)<=(131072 if path.name=="RESULT.json" else 4194304) and TOTAL_OUTPUT+len(b)<=limit,"bounded outputs reserve128KiB")
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 TOTAL_OUTPUT+=len(b)
 return {"path":path.name,"bytes":len(b),"sha256":sha(b)}
def save(path,x):return blob(path,(json.dumps(clean(x),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode())
def save_lines(path,rows,record_limit=1536):
 chunks=[]
 for r in rows:
  b=(json.dumps(clean(r),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
  need(len(b)<=record_limit,"fixed complete JSONL record cap")
  chunks.append(b)
 return blob(path,b"".join(chunks))
def pinned(root,item):
 need(Path(item["name"]).name==item["name"] and item["name"] not in (".",".."),"input leaf")
 path=root/item["name"];need(path.is_file() and not path.is_symlink(),"regular input")
 b=path.read_bytes();need(len(b)==item["bytes"]<=4194304 and sha(b)==item["sha256"],"input pin "+item["name"])
 return b
def load_inputs(p,root):
 need(set(p["files"])==ROLES,"twelve original data roles")
 d={k:pinned(root,x) for k,x in p["files"].items()}
 need(sum(map(len,d.values()))==p["input_data_total_bytes"]<=8388608,"complete bounded inputs")
 return d
def checked_limits():
 e={resource.RLIMIT_CPU:(45,46),resource.RLIMIT_AS:(1073741824,1073741824),resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
 need(all(resource.getrlimit(k)==v for k,v in e.items()),"scientific limits")
 need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"one affinity nice15")
 need(sys.byteorder=="little" and sys.float_info.radix==2 and sys.float_info.mant_dig==53 and struct.calcsize("d")==8,"F64 proposal ABI")
 return {"rlimits":{str(k):list(resource.getrlimit(k)) for k in e},"affinity":sorted(os.sched_getaffinity(0)),"nice":15}
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def refs(raw):
 b=json.loads(raw);out={}
 need(b["schema"]=="hepta.protected49-reference-originals.v1","reference bundle schema")
 for role,x in b["objects"].items():
  v=x["body"].encode() if x["encoding"]=="utf8" else bytes.fromhex(x["body"])
  need(x["encoding"] in ("utf8","hex") and len(v)==x["bytes"]<=262144 and sha(v)==x["sha256"],"reference original "+role)
  out[role]=v
 need(set(out)=={"DOMAIN_SOURCE","DOMAIN_PROOF","PAIR_PROTOCOL","SAME50_LP_PROTOCOL","HEAD_ROWS","HEAD_Q6","ACTOR_SOURCE","PAIR_INTENT"},"eight original references")
 return out
def ratpair(q):return [str(q.numerator),str(q.denominator)]
def validate(d,p):
 rr=refs(d["REFERENCES"]);head,hw=tensors(d["BP4"]);ref,rw=tensors(d["R"])
 need(all(hw[k]==rw[k] for k in ("network.w1","network.b1")),"original R body")
 need(all(abs(v)<=16 for row in head+ref for v in row),"bounded original head coefficients")
 need(sha(rr["DOMAIN_SOURCE"])=="41cbd97fbb8315b866aaeb1ace1dab4bc35c57ecfdf704b8c136259ea5040a6b","original radius source")
 oldproof=json.loads(rr["DOMAIN_PROOF"]);need(oldproof["schema"]=="closed2288-exact-necessary-outer-ball-certificate.v1","original domain proof")
 d0=tuple(a-b for a,b in zip(head[3],ref[3]))
 need(F(16)-dot(d0,d0)==rat(oldproof["remaining_Q_radius_squared"]),"exact original full196 radius")
 pp=json.loads(rr["PAIR_PROTOCOL"]);pi=json.loads(rr["PAIR_INTENT"]);pr=json.loads(d["PAIRED_RESULT"])
 need(pp["scientific_key"]==pr["scientific_key"]==pi["scientific_key"]=="wsp601614-belief49-paired2288-20261220-v1","actual paired identity")
 need(pi["protocol_sha256"]==sha(rr["PAIR_PROTOCOL"])==p["paired_protocol_sha256"],"actual paired protocol")
 need(pr["scientific_completed"] is True and pr["exit_code"]==0 and pr["input_source_pins_unchanged"] is True
 and pr["matched_current_platform_two_arm_forward"] is True and pr["paired_numeric_profile_unchanged"] is True,"completed paired original evidence")
 po={x["path"]:x for x in pr["outputs"]}
 for role,name in (("H2288","CURRENT_H48.f64le"),("BASELINE_Q6","BASELINE_Q6.f64le"),("BASELINE_ACTIONS","BASELINE_ACTIONS.uint8"),("BASELINE_MATCHES","BASELINE_MATCHES.uint8")):
  x=po[name];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"actual paired output "+role)
 for role in ("BP4","R","MASKS","LABELS","IDENTITIES"):
  x=pp["files"][role];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"original paired input "+role)
 need(len(d["H2288"])==878592 and len(d["BASELINE_Q6"])==109824,"full saved arrays")
 need(sha(d["H2288"])=="09503668f821fa85c051c132f5f508fdaf5c999c57f40fedc3c0e1d39f634c0f","unchanged original H")
 ident=json.loads(d["IDENTITIES"]);ids=ident["rows"]
 need(ident["domain_codes"]=={"0":"design161","1":"fresh128"} and len(ids)==N,"all identities")
 need(all(x["domain"]=="design161" for x in ids[:1387]) and all(x["domain"]=="fresh128" for x in ids[1387:]),"historical exposed domains")
 masks,labels,acts,flags=(d[k] for k in ("MASKS","LABELS","BASELINE_ACTIONS","BASELINE_MATCHES"))
 need(len(masks)==6*N and len(labels)==len(acts)==len(flags)==N and set(masks)<={0,1} and set(flags)<={0,1},"discrete arrays")
 legal=[]
 for i in range(N):
  a=[j for j in range(6) if masks[6*i+j]]
  need(labels[i] in a and acts[i] in a and flags[i]==int(acts[i]==labels[i]) and len(a) in (3,4,5),"original action/target/mask metadata")
  legal.append(a)
 correct=[i for i,f in enumerate(flags) if f]
 selected=sorted(set(correct)|set(SAME50));unconstrained=sorted(set(range(N))-set(selected))
 sel=json.loads(d["SELECTION"]);oldlp=json.loads(rr["SAME50_LP_PROTOCOL"])
 need(len(correct)==2267 and len(selected)==P and len(unconstrained)==17,"frozen protection sizes")
 need(sel["selected_positions"]==selected and sel["baseline_correct_positions"]==correct and sel["unconstrained_positions"]==unconstrained,"complete protection union")
 need(tuple(sel["same50_positions"])==tuple(pp["same50_positions"])==tuple(oldlp["frozen_state_positions"])==SAME50,"same original50")
 need(sel["same50_baseline_correct_overlap"]==46 and sum(bool(flags[i]) for i in SAME50)==46,"original overlap")
 comparisons=sum(len(legal[i])-1 for i in selected)
 need(comparisons==sel["selected_competitor_comparisons"]==p["selected_comparisons"]<=7582,"all selected comparisons")
 need([i for i in range(N) if not flags[i]]==pr["baseline_failure_positions"],"baseline failures unchanged")
 rows50=[json.loads(v) for v in rr["HEAD_ROWS"].splitlines()]
 need(len(rows50)==50 and len(rr["HEAD_Q6"])==2400,"complete original50 bytes")
 h50=b"".join(d["H2288"][384*i:384*(i+1)] for i in SAME50)
 need(sha(h50)==oldlp["files"]["H50"]["sha256"],"original50 H subset")
 need(sha(rr["HEAD_Q6"])==oldlp["files"]["Q6"]["sha256"],"original50 Q source")
 for k,(i,r) in enumerate(zip(SAME50,rows50)):
  need(r["state_position"]==i and r["identity"]==ids[i] and r["legal_actions"]==legal[i] and r["existing_requested_label"]==labels[i],"original50 row metadata")
  need(sha(d["H2288"][384*i:384*(i+1)])==r["saved_H_row_sha256"],"original50 H row")
  need(d["BASELINE_Q6"][48*i:48*(i+1)]==rr["HEAD_Q6"][48*k:48*(k+1)],"actual unchanged baseline50 scores")
 hs=f64_values(d["H2288"]);qs=f64_values(d["BASELINE_Q6"])
 need(all(abs(v)<=1 and max(abs(v.numerator).bit_length(),v.denominator.bit_length())<=128 for v in hs),"finite H bit and range budget")
 rows=[]
 for i in selected:
  budget();q=qs[6*i:6*i+4];h=hs[48*i:48*(i+1)]+(F(1),)
  need(q[0]==0 and all(max(abs(v.numerator).bit_length(),v.denominator.bit_length())<=128 for v in q),"fixed Q0 and exact bit budget")
  rows.append({"state_position":i,"h":h,"hraw":d["H2288"][384*i:384*(i+1)],"q03":q,"target":labels[i],"legal":legal[i]})
 return head,ref,rows,sel
def pointwise(rows,out,p):
 records=[];failures=[];groups={}
 for row in rows:
  budget();s=row["state_position"];t=row["target"]
  constants=row["q03"]+(F(1),F(-1));coeff=(0,0,0,0,-2,2)
  lo,hi=F(0),F(1);lop=hip=False;los=[None];his=[None];lw=uw=None;fixed=[]
  for j in row["legal"]:
   if j==t:continue
   A=coeff[t]-coeff[j];C=constants[t]-constants[j];strict=j<t
   COUNTS["exact_affine_comparisons"]+=1
   if not A:
    if not (C>0 if strict else C>=0):fixed.append({"competitor":j,"strict":strict,"fixed_gap":ratpair(C)})
    continue
   v=-C/A
   if A>0:
    if v>lo:lo,lop,los,lw=v,strict,[j],j
    elif v==lo:
     los.append(j)
     if strict and not lop:lw=j
     lop=lop or strict
   else:
    if v<hi:hi,hip,his,uw=v,strict,[j],j
    elif v==hi:
     his.append(j)
     if strict and not hip:uw=j
     hip=hip or strict
  nonempty=(lo<hi or (lo==hi and not lop and not hip)) and not fixed
  row.update(lower=lo,upper=hi,lower_open=lop,upper_open=hip,lower_witness=lw,upper_witness=uw)
  rec={"s":s,"t":t,"legal":row["legal"],"L":ratpair(lo),"L_open":lop,"L_sources":los,
       "U":ratpair(hi),"U_open":hip,"U_sources":his,"L_witness":lw,"U_witness":uw,
       "fixed_failures":fixed,"nonempty":bool(nonempty)}
  records.append(rec)
  if not nonempty:failures.append(s)
  groups.setdefault(row["hraw"],[]).append(row)
  COUNTS["selected_states"]+=1
 need(COUNTS["selected_states"]==P and COUNTS["exact_affine_comparisons"]==p["selected_comparisons"],"complete pointwise budget")
 save_lines(out/"POINTWISE_INTERVALS.jsonl",records)
 duplicates=[];alias_failures=[]
 for hraw,members in groups.items():
  COUNTS["identical_H_groups"]+=1
  if len(members)<2:continue
  first=members[0];lo=first["lower"];hi=first["upper"];lop=first["lower_open"];hip=first["upper_open"]
  lw=[first["state_position"],first["lower_witness"]];uw=[first["state_position"],first["upper_witness"]]
  for r in members[1:]:
   if r["lower"]>lo:lo,lop,lw=r["lower"],r["lower_open"],[r["state_position"],r["lower_witness"]]
   elif r["lower"]==lo:
    if r["lower_open"] and not lop:lw=[r["state_position"],r["lower_witness"]]
    lop=lop or r["lower_open"]
   if r["upper"]<hi:hi,hip,uw=r["upper"],r["upper_open"],[r["state_position"],r["upper_witness"]]
   elif r["upper"]==hi:
    if r["upper_open"] and not hip:uw=[r["state_position"],r["upper_witness"]]
    hip=hip or r["upper_open"]
  ok=lo<hi or (lo==hi and not lop and not hip)
  rec={"H_row_sha256":sha(hraw),"states":[r["state_position"] for r in members],"L":ratpair(lo),"U":ratpair(hi),
       "L_open":lop,"U_open":hip,"L_witness":lw,"U_witness":uw,"interval_nonempty":bool(ok)}
  duplicates.append(rec)
  if not ok:alias_failures.append(rec)
 alias_pin=save(out/"EXACT_H_ALIAS_GROUPS.json",{"all_unique_H_groups":len(groups),"duplicate_groups":duplicates,"failed_duplicate_groups":alias_failures})
 summary={"all2271_pointwise_reference_p_intervals_nonempty":not failures,"pointwise_failure_positions":failures,
 "all_identical_H_group_intersections_nonempty":not alias_failures,"alias_failure_group_count":len(alias_failures),
 "alias_failure_positions":sorted({s for g in alias_failures for s in g["states"]}),"alias_complete_record":alias_pin,
 "ideal_protected_B49_excluded":bool(failures or alias_failures),"actual_FP_exclusion_admitted":False}
 save(out/"POINTWISE_SUMMARY.json",summary)
 return summary
def geometry(head,ref,out):
 qd=tuple(a-b for x,y in zip(head[:3],ref[:3]) for a,b in zip(x,y))
 d0=tuple(a-b for a,b in zip(head[3],ref[3]));cq=dot(qd,qd);old=cq+dot(d0,d0)
 COUNTS["exact_full196_parameter_norms"]+=1
 g={"fixed_Q147_to_R_squared":cq,"available_B49_radius_squared":F(16)-cq,
 "baseline_full196_to_R_squared":old,"B49_original":head[3],"B49_center":ref[3],
 "fixed_Q_outside_original_R4":cq>16,"actual_FP_exclusion_admitted":False}
 save(out/"GEOMETRY_PREFLIGHT.json",g);return g
def dyadic_enclosure(prob,log2):
 v=logit_interval(prob,log2);scale=1<<80
 a=(v["lower"].numerator*scale)//v["lower"].denominator
 b=-((-v["upper"].numerator*scale)//v["upper"].denominator)
 lo,hi=F(a,scale),F(b,scale)
 need(lo<=v["lower"]<=v["upper"]<=hi and hi-lo<=F(1,1<<64),"outward80 certified logit enclosure")
 COUNTS["outward_dyadic_endpoint_enclosures"]+=1
 return (lo,hi,a,b,v["range_reduction_k"])
def make_inner(rows,b0,center,g,out):
 ETA=F(1,2);MU=F(1,65536);scale=1<<80
 eps=tuple(rn32_error_bound(abs(v)+ETA) for v in b0)
 d0=tuple(a-b for a,b in zip(b0,center))
 norm_reserve=sum((2*(abs(d0[k])+ETA)*eps[k]+eps[k]*eps[k] for k in range(49)),F(0))
 log2=atanh_log_interval(F(2),24);COUNTS["log2_enclosures"]+=1
 cache={};bounds=[];empty=[];records=[]
 for r in rows:
  budget();lo,hi=r["lower"],r["upper"];lower,upper=F(-700),F(700)
  if lo==1 or hi==0:empty.append({"s":r["state_position"],"reason":"FINITE_IDEAL_ENDPOINT_UNREACHABLE"})
  for side,prob in (("lower",lo),("upper",hi)):
   if 0<prob<1:
    COUNTS["rational_logit_endpoint_requests"]+=1
    if prob not in cache:
     cache[prob]=dyadic_enclosure(prob,log2);COUNTS["unique_logit_enclosures"]+=1
    a,b,_,_,_=cache[prob]
    if side=="lower":lower=max(lower,b+MU)
    else:upper=min(upper,a-MU)
  if lower>upper:empty.append({"s":r["state_position"],"reason":"FIXED_MARGIN_INNER_EMPTY"})
  reserve=sum((abs(a)*b for a,b in zip(r["h"],eps)),F(0))
  z0=dot(r["h"],b0);COUNTS["exact_baseline_logit_dot_products"]+=1
  if lower+reserve>upper-reserve:empty.append({"s":r["state_position"],"reason":"RN32_RESERVE_INNER_EMPTY"})
  bounds.append({"s":r["state_position"],"h":r["h"],"lower":lower,"upper":upper,"reserve":reserve,"z0":z0})
  records.append({"s":r["state_position"],"L80":str(int(lower*scale)),"U80":str(int(upper*scale)),
  "RN32_reserve":ratpair(reserve),"z0":ratpair(z0)})
 need(len(bounds)==P and COUNTS["rational_logit_endpoint_requests"]<=2*P,"fixed endpoint budget")
 endpoint_rows=[{"p":ratpair(v),"L80":str(x[2]),"U80":str(x[3]),"range_k":x[4]} for v,x in cache.items()]
 save_lines(out/"LOGIT_ENDPOINT_ENCLOSURES.jsonl",endpoint_rows,512)
 save_lines(out/"INNER_ROWS.jsonl",records,1024)
 save_lines(out/"INNER_FAILURES.jsonl",empty,256)
 summary={"N":24,"dyadic_scale_exponent":80,"ETA":ETA,"MU":MU,"epsilon49":eps,"norm_storage_reserve":norm_reserve,
 "unique_endpoint_enclosures":len(cache),"log2_original_enclosure":log2,"inner_failure_count":len(empty),
 "inner_failure_positions":sorted({x["s"] for x in empty}),"inner_empty_is_not_original_infeasibility":True}
 save(out/"INNER_PROTOCOL_SUMMARY.json",summary)
 constraints=[]
 def add(kind,owner,a,b):constraints.append({"kind":kind,"owner":owner,"a":a,"b":b})
 for r in bounds:
  h=r["h"];z0=r["z0"]
  add("lower",r["s"],{k:-v for k,v in enumerate(h) if v},z0-r["lower"]-r["reserve"])
  add("upper",r["s"],{k:v for k,v in enumerate(h) if v},r["upper"]-r["reserve"]-z0)
 for k in range(49):
  add("absolute_positive",k,{k:F(1),49+k:F(-1)},F(0))
  add("absolute_negative",k,{k:F(-1),49+k:F(-1)},F(0))
  add("Linf_epigraph",k,{49+k:F(1),98:F(-1)},F(0))
 ball={k:2*v for k,v in enumerate(d0) if v};ball.update({49+k:ETA for k in range(49)})
 add("original_full196_inner_ball",None,ball,F(16)-g["baseline_full196_to_R_squared"]-norm_reserve)
 need(len(constraints)==4690,"4690 complete planning constraints")
 return {"bounds":bounds,"constraints":constraints,"epsilon49":eps,"summary":summary,"empty":bool(empty),"ETA":ETA}
def run_lp(inner,out):
 global TOTAL_OUTPUT
 budget()
 need(time.process_time()-CPU0<20 and time.monotonic()-WALL0<30,"fixed pre-LP resource reserve")
 need("numpy" not in sys.modules,"no early numerical proposal import")
 import ctypes
 import threadpoolctl
 inventory_class=threadpoolctl.ThreadpoolController
 need(inventory_class._system_libraries.get("libc") is None,"fresh loaded-library inventory")
 libc=ctypes.CDLL("libc.so.6",mode=os.RTLD_NOLOAD)
 need(hasattr(libc,"dl_iterate_phdr"),"existing libc inventory")
 inventory_class._system_libraries["libc"]=libc
 need(inventory_class._get_libc() is libc,"actual libc cache only")
 import numpy as np
 import scipy
 from scipy.optimize import linprog
 from threadpoolctl import threadpool_info
 pools=threadpool_info();threads_before=len(list(Path("/proc/self/task").iterdir()))
 need(threads_before==1,"one observed proposal thread before LP")
 need(all(v.get("num_threads")==1 for v in pools),"observed one-thread numerical pools")
 A=np.zeros((4690,99),dtype=np.float64);rhs=np.empty(4690,dtype=np.float64)
 for i,row in enumerate(inner["constraints"]):
  for k,v in row["a"].items():A[i,k]=float(v)
  rhs[i]=float(row["b"])
 c=np.zeros(99,dtype=np.float64);c[98]=1.
 vb=np.asarray([(-0.5,0.5)]*49+[(0.,0.5)]*50,dtype=np.float64)
 need(np.isfinite(A).all() and np.isfinite(rhs).all(),"finite proposal matrices")
 matrix=out/"LP_LITERAL_INPUT.npz"
 with matrix.open("xb") as f:np.savez(f,A_ub=A,b_ub=rhs,c=c,bounds=vb)
 raw=matrix.read_bytes()
 need(len(raw)<=4194304 and TOTAL_OUTPUT+len(raw)<=8257536,"bounded actual literal matrix")
 TOTAL_OUTPUT+=len(raw)
 profile={"python":sys.version,"platform":platform.platform(),"numpy":np.__version__,"scipy":scipy.__version__,
 "threadpools_before":pools,"observed_process_threads_before":threads_before,"loaded_libc_cache_only":True,"threads_requested":{k:os.environ.get(k) for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}}
 options={"presolve":True,"time_limit":12.0,"maxiter":10000,"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9,"threads":1}
 save(out/"LP_INTENT.json",{"scientific_key":KEY,"maximum_LP_calls":1,"maximum_candidate_checkpoints":1,
 "method":"highs-ds","variables":99,"constraints":4690,"options":options,
 "literal_matrix":{"bytes":len(raw),"sha256":sha(raw)},"profile":profile,"automatic_retry":False})
 need(time.process_time()-CPU0<20 and time.monotonic()-WALL0<30,"fixed reserve immediately before LP")
 COUNTS["LP_calls_started"]+=1;cpu=time.process_time();wall=time.monotonic()
 with warnings.catch_warnings(record=True) as captured:
  warnings.simplefilter("always")
  result=linprog(c,A_ub=A,b_ub=rhs,bounds=vb,method="highs-ds",options=options)
 COUNTS["LP_calls_returned"]+=1
 cost={"CPU_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-wall}
 x=None if result.x is None else np.asarray(result.x,dtype=np.float64)
 finite=x is not None and x.shape==(99,) and bool(np.isfinite(x).all())
 bounded=finite and bool((np.abs(x)<=2).all())
 after=threadpool_info();threads_after=len(list(Path("/proc/self/task").iterdir()))
 obj={"status":int(result.status),"success":bool(result.success),"message":str(result.message),
 "nit":None if result.nit is None else int(result.nit),
 "fun":None if result.fun is None or not math.isfinite(float(result.fun)) else float(result.fun),
 "finite_99_vector_available":bool(finite),"within_technical_abs2_bound":bool(bounded),
 "solver_x_f64le_hex":None if not finite else x.tobytes().hex(),"profile_after":after,
 "observed_process_threads_after":threads_after,"threadpool_profile_stable":after==pools,
 "warnings":[{"type":type(w.message).__name__,"text":str(w.message)} for w in captured],"cost":cost,
 "numerical_infeasibility_is_not_exact_domain_exclusion":True,"solver_optimality_exactly_verified":False,"automatic_retry":False}
 save(out/"LP_RESULT.json",obj)
 need(after==pools and threads_after==1,"observed proposal pool/thread stability")
 budget()
 return obj,None if not bounded else f64_values(x.tobytes())
def posterior(d,head,ref,inner,x,out):
 budget();raw_b=tuple(v+x[k] for k,v in enumerate(head[3]))
 candidate,stored=patch_b49(d["BP4"],raw_b)
 identity=blob(out/"CANDIDATE_PROTECTED_B49.safetensors",candidate)
 COUNTS["F32_candidate_checkpoints_created"]+=1
 candidate_head,_=tensors(candidate);need(candidate_head[:3]==head[:3],"all Q147 original words")
 delta=tuple(a-b for a,b in zip(stored,head[3]))
 diff=tuple(a-b for xrow,rrow in zip(candidate_head,ref) for a,b in zip(xrow,rrow))
 norm2=dot(diff,diff);COUNTS["exact_full196_parameter_norms"]+=1
 trust_ok=all(abs(v)<=F(1,2) for v in delta);records=[];failures=[]
 for row in inner["bounds"]:
  budget();z=dot(row["h"],stored);COUNTS["exact_candidate_logit_dot_products"]+=1
  ok=row["lower"]<=z<=row["upper"] and -700<=z<=700
  records.append({"s":row["s"],"stored_exact_z":ratpair(z),"lower_pass":z>=row["lower"],
  "upper_pass":z<=row["upper"],"clip_inactive_or_endpoint":-700<=z<=700,"pass":bool(ok)})
  if not ok:failures.append(row["s"])
 save_lines(out/"CANDIDATE_POSTERIOR_ROWS.jsonl",records,1536)
 violations=[];worst=None;worst_index=None
 for i,row in enumerate(inner["constraints"]):
  if not i%32:budget()
  slack=row["b"]-sum((v*x[k] for k,v in row["a"].items()),F(0))
  COUNTS["exact_unrounded_LP_inequalities_checked"]+=1
  if slack<0:
   violations.append(i)
   if worst is None or slack<worst:worst,worst_index=slack,i
 bounds_ok=all(abs(x[k])<=F(1,2) for k in range(49)) and all(0<=x[k]<=F(1,2) for k in range(49,99))
 quant_ok=all(abs(stored[k]-raw_b[k])<=inner["epsilon49"][k] for k in range(49))
 need(COUNTS["exact_candidate_logit_dot_products"]==P and COUNTS["exact_unrounded_LP_inequalities_checked"]==4690,"full stored and raw posterior scope")
 planning={"raw_solver_vector_in_frozen_bounds":bounds_ok,"unrounded_exact_violation_indices":violations,
 "unrounded_exact_violation_count":len(violations),"most_negative_exact_slack":worst,"most_negative_constraint_index":worst_index,
 "all4690_reconstructable_from_original_H_endpoint_bounds_protocol_and_solver_words":True,
 "actual_RN32_errors_within_reserve":quant_ok,"solver_optimality_exactly_verified":False}
 save(out/"UNROUNDED_PLANNING_REVIEW.json",planning)
 passed=norm2<=16 and trust_ok and not failures
 post={"candidate":identity,"non_B_all_checkpoint_bytes_unchanged":True,"Q147_unchanged":True,
 "full196_L2_to_original_R_squared":norm2,"original_R4_norm_gate_passed":norm2<=16,
 "stored_B49_delta_Linf":max(map(abs,delta)),"stored_B49_delta_L2_squared":dot(delta,delta),
 "stored_B49_delta49":delta,"original_eta_half_stored_step_gate_passed":trust_ok,
 "all2271_post_round_exact_inner_intervals_passed":not failures,"failed_selected_positions":failures,
 "ideal_protected2271_R4_eta_feasibility_verified":bool(passed),"unrounded_planning_summary":planning,
 "minimum_Linf_optimality_exactly_verified":False,"actual_FP_head_or_action_quality_verified":False,
 "actual_head_calls":0,"full2288_actual_NDU_OOS_verified":False,"deployment_eligible":False}
 save(out/"CANDIDATE_EXACT_POSTERIOR.json",post);return post
def calculate(d,p,out):
 head,ref,rows,selection=validate(d,p)
 save(out/"SELECTION_CHECK.json",{"selected_positions":selection["selected_positions"],
 "unconstrained_positions":selection["unconstrained_positions"],"original_same50":list(SAME50),
 "baseline_correct_count":2267,"overlap":46,"protected_count":P,"selected_comparisons":p["selected_comparisons"],
 "no_new_labels":True,"history_exposed_fresh128_not_OOS":True})
 pw=pointwise(rows,out,p)
 if pw["ideal_protected_B49_excluded"]:
  return {"status":"IDEAL_PROTECTED_B49_EXCLUDED_BY_EXACT_POINTWISE_OR_IDENTICAL_H_CONFLICT",
  "pointwise_summary":pw,"ideal_protected_B49_excluded":True,"ideal_protected2271_R4_eta_feasibility_verified":False}
 g=geometry(head,ref,out)
 if g["fixed_Q_outside_original_R4"]:
  return {"status":"FIXED_Q147_OUTSIDE_ORIGINAL_R4_NO_LP","geometry":g,
  "ideal_protected_B49_excluded":True,"ideal_protected2271_R4_eta_feasibility_verified":False}
 inner=make_inner(rows,head[3],ref[3],g,out)
 if inner["empty"]:
  return {"status":"FIXED_PRECISION_MARGIN_INNER_EMPTY_NO_LP","inner_summary":inner["summary"],
  "ideal_protected_B49_excluded":False,"ideal_protected2271_R4_eta_feasibility_verified":False}
 lp,x=run_lp(inner,out)
 if x is None:
  return {"status":"ONE_LP_NO_BOUNDED_FINITE_VECTOR_UNQUALIFIED","LP":lp,
  "ideal_protected_B49_excluded":False,"ideal_protected2271_R4_eta_feasibility_verified":False}
 post=posterior(d,head,ref,inner,x,out)
 return {"status":"F32_IDEAL_PROTECTED2271_R4_ETA_CANDIDATE_VERIFIED" if post["ideal_protected2271_R4_eta_feasibility_verified"]
 else "ONE_PROTECTED_F32_CANDIDATE_REJECTED_BY_EXACT_POSTERIOR",
 "LP":lp,"candidate_posterior":post,"ideal_protected_B49_excluded":False,
 "ideal_protected2271_R4_eta_feasibility_verified":post["ideal_protected2271_R4_eta_feasibility_verified"]}
def main():
 global F,clean,rat,tensors,f64_values,atanh_log_interval,logit_interval,rn32_error_bound,patch_b49
 need(len(sys.argv)==3,"protocol path SHA")
 path=Path(sys.argv[1]);raw=path.read_bytes();need(len(raw)<=65536 and sha(raw)==sys.argv[2],"frozen protocol")
 p=json.loads(raw);need(p["schema"]=="hepta.protected2271-b49-inner-program.v1" and p["scientific_key"]==KEY,"frozen problem")
 root=path.parent.resolve();need(Path(__file__).resolve()==root/p["worker"]["name"],"fixed worker")
 need(sha(Path(__file__).read_bytes())==p["worker"]["sha256"],"worker SHA")
 helper=pinned(root,p["numeric_helper"]);ns={"__name__":"_frozen_exact_numeric"}
 exec(compile(helper,"frozen_exact_numeric","exec"),ns)
 for k in ("F","clean","rat","tensors","f64_values","atanh_log_interval","logit_interval","rn32_error_bound","patch_b49"):globals()[k]=ns[k]
 need(p["N"]==24 and p["logit_outward_dyadic_exponent"]==80 and p["ETA"]=={"numerator":"1","denominator":"2"}
 and p["MU"]=={"numerator":"1","denominator":"65536"} and p["maximum_LP_calls"]==1
 and p["maximum_actual_model_calls"]==0 and p["selected_states"]==P
 and p["radius_squared"]=={"numerator":"16","denominator":"1"} and p["maximum_candidate_checkpoints"]==1
 and p["LP_variables"]==99 and p["LP_inequalities"]==4690,"fixed math and call budget")
 names={v["name"] for v in p["files"].values()}|{p[k]["name"] for k in ("worker","numeric_helper","method")}|{"PROTOCOL_FROZEN.json"}
 need(len(names)==16 and {x.name for x in root.iterdir()}==names,"exact sixteen input/source files")
 out=Path.cwd().resolve();need(out.name=="scientific" and not any(out.iterdir()),"fresh scientific output")
 attempts=[]
 def audit(event,args):
  if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.exec","os.fork","os.forkpty","os.posix_spawn"):
   attempts.append(event);raise PermissionError("extra process/network forbidden")
  if event=="import" and args:
   top=str(args[0]).split(".",1)[0]
   if top.startswith("hepta_") or top in {"colab_cli","google","googleapiclient","kaggle","boto3","botocore","azure","requests","httpx"}:
    attempts.append("SDK:"+top);raise PermissionError("SDK import forbidden")
 sys.addaudithook(audit)
 save(out/"INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"selected_states":P,
 "maximum_LP_calls":1,"maximum_candidate_checkpoints":1,"maximum_actual_model_training_DP_calls":0,
 "automatic_retry":False})
 result={"scientific_completed":False,"scientific_key":KEY};code=2
 try:
  observed=checked_limits();method=pinned(root,p["method"]);d=load_inputs(p,root)
  result.update(calculate(d,p,out));load_inputs(p,root);budget()
  need(pinned(root,p["method"])==method and checked_limits()==observed,"method/resource unchanged")
  need(path.read_bytes()==raw and sha(Path(__file__).read_bytes())==p["worker"]["sha256"],"protocol/worker unchanged")
  need(pinned(root,p["numeric_helper"])==helper,"helper unchanged")
  result.update(scientific_completed=True,input_source_pins_unchanged=True,observed_limits=observed);code=0
 except BaseException as e:
  result.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
 result.update(schema="hepta.protected2271-b49-inner-result.v1",exit_code=code,counts=dict(COUNTS),
 CPU_seconds=time.process_time()-CPU0,wall_seconds=time.monotonic()-WALL0,
 maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,Python_denial_attempts=attempts,
 actual_FP_exclusion_admitted=False,actual_FP_head_or_action_quality_verified=False,
 NDU_or_value_law_qualification=False,OOS_qualification=False,deployment_eligible=False,automatic_retry=False)
 pin=save(out/"RESULT.json",result)
 print(json.dumps({"scientific_completed":result["scientific_completed"],"status":result.get("status"),
 "exit_code":code,"counts":COUNTS,"result":pin},sort_keys=True),flush=True)
 return code
if __name__=="__main__":sys.exit(main())
