"""Small q40 cross-block qualification, separate from four real prior batches.

The independent oracle uses complete Fraction source products and a known
exact stationary point. No checkpoint, SVD, model or physical worker is used.
"""
from fractions import Fraction
import hashlib,json,sys,time
from pathlib import Path

def canonical(x):
 return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def need(ok,msg):
 if not ok:raise AssertionError(msg)
def fraction_rows(a):
 return tuple(tuple(Fraction.from_float(float(x)) for x in row) for row in a)
def fraction_vector(a):return tuple(Fraction.from_float(float(x)) for x in a)
def dot(a,b):return sum((x*y for x,y in zip(a,b)),Fraction(0))
def oracle(a,r,w):
 n=len(a[0])
 return (tuple(tuple(sum((w[k]*a[k][i]*a[k][j] for k in range(len(a))),Fraction(0))
                    for j in range(n)) for i in range(n)),
         tuple(sum((w[k]*a[k][i]*r[k] for k in range(len(a))),Fraction(0)) for i in range(n)),
         sum((w[k]*r[k]*r[k] for k in range(len(a))),Fraction(0)))
def dense(cache):
 groups=cache["groups"];n=sum(map(len,groups));out=[[Fraction(0) for _ in range(n)] for _ in range(n)]
 for (i,j),block in cache["blocks"].items():
  for u,cu in enumerate(groups[i]):
   for v,cv in enumerate(groups[j]):out[cu][cv]=block[u][v];out[cv][cu]=block[u][v]
 linear=tuple(x for i in range(len(groups)) for x in cache["linear"][i])
 return tuple(tuple(row) for row in out),linear,cache["constant"]
def run(protocol,emit):
 import numpy as np
 import stream_composition as stream
 from protected_reduction import array_identity,digest_object
 from prior_adapter import make_global_contract,make_batch_contract,compose_prior_batch,compose_prior_batches,require_source_completed,exact_sources
 from prior_codec import encode_prior_cache,decode_prior_transport,bind_external_completion
 from prior_data_bridge import compose_verified_data,require_completed_data,bind_completed_v3_data
 from prior_residual import combined_contract,cached_residual,source_matvec_residual
 q,d,m=40,64,16
 B=np.zeros((d,q),dtype=np.float64)
 for j in range(q):B[j,j]=1+(j%2)
 for k in range(24):
  for j in range(q):B[40+k,j]=((k+2*j)%7-3)/256
 A=np.empty((m,q),dtype=np.float64)
 for k in range(8):
  for j in range(q):A[k,j]=A[k+8,j]=((k+3*j)%11-5)/128
 weights=np.array([1 if k%2==0 else 4 for k in range(8)]*2,dtype=np.float64)
 star=np.array([(j-20)/64 for j in range(q)],dtype=np.float64)
 offset=np.array([(k%9-4)/256 for k in range(d)],dtype=np.float64)
 slack=np.zeros(d,dtype=np.float64)
 for k in range(24):slack[40+k]=(k%5-2)/128
 for j in range(q):slack[j]=-sum(B[40+k,j]*slack[40+k] for k in range(24))/B[j,j]
 prior=offset+B@star+slack
 target=A@star+np.array([1/64]*8+[-1/64]*8,dtype=np.float64)
 point=star.copy();point[0]+=1/4096;point[17]-=3/8192;point[39]+=1/2048
 regularizer=Fraction(1,4)

 need(np.max(np.abs(B.T@slack))==0,"Fixture dyadic prior residual is orthogonal")
 ids={name:digest_object({"fixture":"q40_cross_block_nonzero_prior","field":name})
      for name in ("parent","graph","features","protection","reference_global_problem")}
 ids.update(basis=array_identity(B),reference_metric=array_identity(B.T@B))
 prior_metadata={"source_identity":ids,"source_array_ids":{
     "basis":array_identity(B),"physical_prior":array_identity(prior),"offset":array_identity(offset)}}
 data_metadata={"source_identity":ids,"observation_ids":["fixture.row.%02d"%i for i in range(m)],
     "projection_array_ids":{k:array_identity(v) for k,v in
            (("observation",A),("target",target),("global_weights",weights))}}
 implementation=protocol["implementation"];limits=protocol["batch_limits"]
 budget=stream.BatchBudget(limits)
 gc=make_global_contract(B,prior,offset,prior_metadata,regularizer,implementation,limits,row_capacity=32)
 dc=stream.make_contract(A,target,weights,data_metadata,implementation,limits,row_shard_size=16)
 data=compose_verified_data(A,target,weights,data_metadata,dc,digest_object(dc),implementation,budget,emit)
 rows=[]
 for i in range(2):
  bc=make_batch_contract(gc,i)
  value=compose_prior_batch(B,prior,offset,prior_metadata,regularizer,implementation,
         gc,bc,digest_object(gc),digest_object(bc),budget,emit)
  rows.append((bc,value))
 physical=compose_prior_batches(gc,rows,budget,emit)
 aa,bb=fraction_rows(A),fraction_rows(B)
 rr,ww=fraction_vector(target),fraction_vector(weights)
 pp,dd=fraction_vector(prior),fraction_vector(offset)
 p_eff=tuple(x-y for x,y in zip(pp,dd));star_q=fraction_vector(star)
 want_data=oracle(aa,rr,ww);want_prior=oracle(bb,p_eff,tuple(Fraction(1) for _ in bb))
 need(dense(data)==want_data and dense(physical)==want_prior,"All independent full S/g/c entries")
 S,g,c=want_data;M,h,k=want_prior
 need(any(M[i][j]!=0 for i in range(16) for j in range(16,40)),
      "Fixture must exercise cross-coordinate-block coupling")
 need(any(M[i][i]!=1 for i in range(q)) and any(h) and k>0,
      "Nonidentity metric and nonzero prior g/c required")
 need(all(dot(S[i],star_q)==g[i] and dot(M[i],star_q)==h[i] for i in range(q)),
      "Independent exact stationary-point oracle")
 cc=combined_contract(dc,gc,regularizer,array_identity(point));admitted=digest_object(cc)
 cached=cached_residual(data,dc,physical,gc,point,regularizer,cc,admitted,budget,emit)
 source=source_matvec_residual(A,target,weights,B,prior,offset,dc,physical,gc,point,
                              regularizer,cc,admitted,budget,emit)
 for key in ("half_objective","gradient","squared_gradient_norm","prior_residual_squared_norm",
             "gershgorin_lower_bound","strict_error_bounds"):
  need(cached[key]==source[key],"Cache/source objective and residual differ: "+key)
 z=fraction_vector(point);error=tuple(a-b for a,b in zip(z,star_q))
 mu=min(M[i][i]-sum(abs(M[i][j]) for j in range(q) if j!=i) for i in range(q))
 need(mu==source["gershgorin_lower_bound"] and mu>0,"Independent positive Gershgorin bound")
 physical_error2=sum((dot(row,error)**2 for row in bb),Fraction(0))
 objective_star=(sum((w*(dot(row,star_q)-r)**2 for row,r,w in zip(aa,rr,ww)),Fraction(0))
    +regularizer*sum(((dot(row,star_q)-p)**2 for row,p in zip(bb,p_eff)),Fraction(0)))/2
 bounds=source["strict_error_bounds"]
 need(dot(error,error)<=bounds["squared_coordinate_error"]
      and physical_error2<=bounds["squared_physical_error"]
      and 0<=source["half_objective"]-objective_star<=bounds["half_objective_gap"],
      "All exact residual error inequalities against known minimizer")
 expected_physical2=sum(((dot(row,z)+x)**2 for row,x in zip(bb,dd)),Fraction(0))
 need(expected_physical2==source["physical_edit_squared_norm"],"Affine physical norm")

 augmented=np.vstack((np.sqrt(weights)[:,None]*A,0.5*B))
 augmented_target=np.concatenate((np.sqrt(weights)*target,0.5*(prior-offset)))
 Q,R=np.linalg.qr(augmented,mode="reduced")
 reference=np.linalg.solve(R,Q.T@augmented_target)
 reference_error=float(np.max(np.abs(reference-star)))
 need(reference_error<=1e-11,"Independent augmented QR least-squares reference")
 checks=0;rejects=[]
 def rejected(label,fn):
  nonlocal checks
  try:fn()
  except (ValueError,AssertionError,TypeError,KeyError):
   rejects.append(label);checks+=1
  else:raise AssertionError("Required rejection missing: "+label)
 transport=[]
 for c0,v0 in rows+[(gc,physical)]:
  raw,info=encode_prior_cache(v0,c0)
  decoded=decode_prior_transport(raw,info["sha256"],c0)
  need(dense(decoded)==dense(v0) and decoded["records_verified"]==0
       and decoded["source_verification"]=="TRANSPORT_ONLY","Exact transport-only cache roundtrip")
  rejected("transport_alone_"+c0["stage"]+"_"+str(c0.get("batch_index","global")),lambda:require_source_completed(decoded,c0))
  transport.append(info)
 bad=bytearray(raw);bad[-1]^=1
 rejected("modified_cache_bytes",lambda:decode_prior_transport(bytes(bad),info["sha256"],gc))
 old=b"PFTSGC3\x00"+b"\x00"*4
 rejected("old_data_magic",lambda:decode_prior_transport(old,hashlib.sha256(old).hexdigest(),gc))
 rejected("missing_physical_batch",lambda:compose_prior_batches(gc,rows[:1],budget,emit))
 rejected("duplicate_physical_batch",lambda:compose_prior_batches(gc,[rows[0],rows[0]],budget,emit))
 import copy
 foreign=copy.deepcopy(rows[1][0]);foreign["row_interval"]=(31,63)
 rejected("foreign_row_interval",lambda:compose_prior_batches(gc,[rows[0],(foreign,rows[1][1])],budget,emit))
 rejected("regularizer_mismatch",lambda:combined_contract(dc,gc,Fraction(1,2),array_identity(point)))
 foreign_prior=copy.deepcopy(gc);foreign_prior["source_identity"]["graph"]="0"*64
 rejected("foreign_graph",lambda:combined_contract(dc,foreign_prior,regularizer,array_identity(point)))
 altered=point.copy();altered[0]+=1/1024
 rejected("changed_frozen_candidate",lambda:cached_residual(data,dc,physical,gc,altered,regularizer,
                                                          cc,admitted,budget,emit))
 incomplete=copy.deepcopy(physical);del incomplete["blocks"][(0,1)]
 rejected("missing_cross_block",lambda:require_source_completed(incomplete,gc))
 applied=copy.deepcopy(physical);applied["physical_prior_applied"]=True
 rejected("prior_already_applied",lambda:require_source_completed(applied,gc))
 oversize=copy.deepcopy(physical)
 block=[list(row) for row in oversize["blocks"][(0,1)]]
 block[0][0]=Fraction(1<<1024);oversize["blocks"][(0,1)]=tuple(tuple(row) for row in block)
 rejected("merged_cache_numerator_cap",lambda:encode_prior_cache(oversize,gc))
 bad_report=canonical({"schema":"pft.q224-data-only-two-parent-run.v3","status":"UNKNOWN"})
 rejected("unknown_original_data_run",lambda:bind_completed_v3_data(
       b"",dc,bad_report,{"bytes":len(bad_report),"sha256":hashlib.sha256(bad_report).hexdigest()},
       "configured_parent"))
 rejected("unadmitted_completion_pin",lambda:bind_external_completion(decoded,gc,b"{}",
                                      {"bytes":2,"sha256":"0"*64}))
 from prior_residual import _finish
 no_mu=_finish(Fraction(1),Fraction(1),Fraction(1),(Fraction(1),),Fraction(0),
               regularizer,budget,emit,"SYNTHETIC_BOUND_INTERFACE_ONLY")
 need(no_mu["strict_error_bounds"] is None and no_mu["status"]=="NO_POSITIVE_GERSHGORIN_BOUND",
      "Nonpositive sufficient lower bound must not be clipped to positive")

 tiny_a=np.array([[1.0]],dtype=np.float64)
 tiny_p=np.array([1.0],dtype=np.float64);tiny_d=np.array([2.0**-54],dtype=np.float64)
 _,tiny_target,_=exact_sources(tiny_a,tiny_p,tiny_d)
 need(tiny_target==(Fraction(1)-Fraction(1,1<<54),)
      and tiny_target[0]!=Fraction.from_float(float((tiny_p-tiny_d)[0])),
      "Prior subtraction must precede no rounding: exact p minus exact offset")
 B0=np.array([[1,1/8,0],[0,2,1/16],[1/32,0,1],[0,0,0]],dtype=np.float64)
 p0=np.zeros(4,dtype=np.float64);d0=p0.copy()
 ids0=dict(ids,basis=array_identity(B0),reference_metric=array_identity(B0.T@B0),
           reference_global_problem=digest_object({"fixture":"zero_prior_small"}))
 metadata0={"source_identity":ids0,"source_array_ids":{
     "basis":array_identity(B0),"physical_prior":array_identity(p0),"offset":array_identity(d0)}}
 gc0=make_global_contract(B0,p0,d0,metadata0,regularizer,implementation,limits,row_capacity=32)
 bc0=make_batch_contract(gc0,0)
 value0=compose_prior_batch(B0,p0,d0,metadata0,regularizer,implementation,
       gc0,bc0,digest_object(gc0),digest_object(bc0),budget,emit)
 zero=compose_prior_batches(gc0,[(bc0,value0)],budget,emit)
 need(zero["constant"]==0 and all(x==0 for v in zero["linear"].values() for x in v),
      "Zero physical prior must retain explicit exact zero g/c")
 need("torch" not in sys.modules,"No model framework import")
 wire=lambda x:[str(x.numerator),str(x.denominator)]
 return {"status":"COMPLETED_SMALL_HOST_PRIOR_QUALIFICATION",
     "fixture":{"physical_rows":64,"coordinates":40,"data_observations":16,
                "prior_row_batches":[[0,32],[32,64]],"nonzero_prior":True,"nonzero_offset":True},
     "source_records_verified":data["records_verified"]+physical["records_verified"]+zero["records_verified"],
     "complete_oracle_scalar_entries_compared":2*(40*40+40+1),
     "cache_source_residual_exactly_equal":True,
     "known_exact_stationary_point_verified":True,
     "augmented_QR_calls":1,"augmented_QR_maximum_absolute_error":reference_error,
     "positive_gershgorin_lower_bound":wire(mu),
     "half_objective":wire(source["half_objective"]),
     "known_minimum_half_objective":wire(objective_star),
     "squared_gradient_norm":wire(source["squared_gradient_norm"]),
     "strict_error_bounds":{k:wire(v) for k,v in bounds.items()},
     "physical_edit_squared_norm":wire(expected_physical2),
     "zero_prior_g_c_retained":True,"nonpositive_mu_bound_unavailable":True,
     "p_minus_offset_not_rounded":True,
     "transport_caches":transport,"rejection_count":checks,"rejections":rejects,
     "external_scientific_completion_receipts_admitted":0,
     "actual_B_arrays_used":0,"actual_prior_batches":0,
     "physical_distributed_workers":0,"SVD_calls":0,"model_loads":0,"model_forwards":0,
     "batch_budget":budget.snapshot()}

def main():
 import argparse,importlib.metadata,os,platform,resource
 p=argparse.ArgumentParser();p.add_argument("--protocol",required=True);p.add_argument("--output",required=True)
 p.add_argument("--protocol-sha256",required=True)
 args=p.parse_args();started=time.monotonic();cpu=time.process_time()
 output=Path(args.output);result={"schema":"pft.physical-prior-host-small-qualification.v1",
  "status":"STARTED","observed_verified_records":0,"flushed_verified_records":0,"events_flushed":0,
  "actual_B_arrays_used":0,"actual_prior_batches":0,"model_loads":0,"model_forwards":0}
 ledger=None;ledger_hash=hashlib.sha256();ledger_bytes=0;exit_code=1
 try:
  raw=Path(args.protocol).read_bytes();need(len(raw)<=131072,"Protocol byte cap")
  protocol=json.loads(raw);need(canonical(protocol)==raw and hashlib.sha256(raw).hexdigest()==args.protocol_sha256,
                                   "Externally pinned canonical protocol")
  need(protocol["schema"]=="pft.physical-prior-host-qualification-admission.v1","Dedicated small profile")
  need(resource.getrlimit(resource.RLIMIT_CPU)==(30,35)
       and resource.getrlimit(resource.RLIMIT_AS)==(536870912,536870912)
       and len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,
       "Externally imposed qualification limits")
  need(platform.python_version()==protocol["python_version"],"Frozen Python patch")
  for name,version in protocol["distribution_versions"].items():
   need(importlib.metadata.version(name)==version,"Frozen dependency version: "+name)
  source_bytes=0
  for row in protocol["files"]:
   data=Path(row["path"]).read_bytes();source_bytes+=len(data)
   need(len(data)==row["bytes"] and hashlib.sha256(data).hexdigest()==row["sha256"],
        "Frozen source file: "+row["name"])
  need(source_bytes<=2*1024*1024,"Bounded qualification sources")
  here=Path(__file__).resolve().parent
  sys.path.insert(0,protocol["mathlib_directory"]);sys.path.insert(0,str(here))
  import numpy as np
  from threadpoolctl import threadpool_info
  pools=threadpool_info()
  need(all(x["num_threads"]==1 for x in pools),"One BLAS thread")
  ledger=(output/"EVENTS.private.jsonl").open("xb")
  def emit(value):
   nonlocal ledger_bytes
   verified=value.get("kind") in ("prior_source_statistic","data_statistic")
   if verified:result["observed_verified_records"]+=1
   line=canonical(value)+b"\n";need(len(line)<=16384 and ledger_bytes+len(line)<=1024*1024,
                                   "Bounded observed-prefix ledger")
   ledger.write(line);ledger.flush();ledger_hash.update(line);ledger_bytes+=len(line)
   result["events_flushed"]+=1
   if verified:result["flushed_verified_records"]+=1
  answer=run(protocol,emit);result.update(answer)
  need(result["source_records_verified"]==19 and result["observed_verified_records"]==19
       and result["rejection_count"]==16 and len(set(result["rejections"]))==16,
       "Exactly declared original-checker source record roster")
  for row in protocol["files"]:
   data=Path(row["path"]).read_bytes()
   need(len(data)==row["bytes"] and hashlib.sha256(data).hexdigest()==row["sha256"],
        "Source changed during qualification")
  result["protocol_sha256"]=hashlib.sha256(raw).hexdigest()
  result["python_version"]=platform.python_version()
  result["distribution_versions"]=protocol["distribution_versions"];result["threadpools"]=pools
  result["source_bookends_match"]=True;exit_code=0
 except BaseException as error:
  result.update(status="FAILED",error_type=type(error).__name__,error=str(error)[:2048])

 finally:
  if ledger is not None:
   try:ledger.flush();os.fsync(ledger.fileno());ledger.close()
   except OSError as error:
    result.update(status="FAILED_LEDGER_FINALIZE",ledger_error=str(error)[:512]);exit_code=1
  result["ledger"]={"bytes":ledger_bytes,"sha256":ledger_hash.hexdigest()}
  result["cost"]={"entry_cpu_seconds":time.process_time()-cpu,
    "entry_wall_seconds":time.monotonic()-started,
    "max_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
  try:
   data=canonical(result);need(len(data)<=262144,"Bounded qualification result")
   with (output/"RESULT.private.json").open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
  except BaseException as error:
   print(json.dumps({"event":"terminal_write_failed","error":str(error)[:512],
    "observed_verified_records":result["observed_verified_records"],
    "flushed_verified_records":result["flushed_verified_records"],
    "status":result["status"]}),file=sys.stderr,flush=True);exit_code=1
  print(json.dumps({"status":result["status"],"cost":result["cost"],
                   "observed_verified_records":result["observed_verified_records"]}),flush=True)
 return exit_code
if __name__=="__main__":raise SystemExit(main())
