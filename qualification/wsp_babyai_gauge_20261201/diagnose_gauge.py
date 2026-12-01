"""One fixed, invertible FiLM2 channel gauge; precision diagnostics only."""
import os,sys,io,json,time,hashlib,types,resource,importlib.abc,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PHASE=sys.argv[1] if len(sys.argv)>1 else ""
assert PHASE in ("qualify","dev") and sys.flags.optimize==0
PB=(ROOT/"DIAGNOSTIC_PROTOCOL.json").read_bytes();P=json.loads(PB)
SB=Path(__file__).read_bytes()
def sha(b):return hashlib.sha256(b).hexdigest()
assert sha(SB)==P["source_sha256"]
OUT=ROOT/PHASE;OUT_CREATED=False
START_CPU=time.process_time();START_WALL=time.monotonic()
BUDGET=P["budget"][PHASE+"_cpu_seconds"]
CALLS={};BAD={};RUNNERS={};REFS={};PAIRS={};EVENTS=None
def budget():
 if time.process_time()-START_CPU>BUDGET:raise TimeoutError("frozen diagnostic CPU budget")
def write(name,value):
 with (OUT/name).open("x") as f:json.dump(value,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())
def write_bytes(name,b):
 with (OUT/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def event(value):
 EVENTS.write(json.dumps(value,sort_keys=True,allow_nan=False)+"\n");EVENTS.flush();os.fsync(EVENTS.fileno())
def cost():return {"CPU_seconds":time.process_time()-START_CPU,"wall_seconds":time.monotonic()-START_WALL,"max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
def npz_bytes(arrays,compressed=False):
 b=io.BytesIO()
 (np.savez_compressed if compressed else np.savez)(b,**arrays)
 return b.getvalue()
def save_npz(name,arrays,compressed=False):
 b=npz_bytes(arrays,compressed);write_bytes(name,b)
 reread=(OUT/name).read_bytes();assert reread==b
 with np.load(io.BytesIO(reread),allow_pickle=False) as z:
  assert set(z.files)==set(arrays)
  for n,a in arrays.items():
   v=z[n];assert v.dtype==a.dtype and v.shape==a.shape and v.tobytes()==a.tobytes(),(name,n)
 return {"bytes":len(b),"sha256":sha(b)}
def load_npz(b):
 with np.load(io.BytesIO(b),allow_pickle=False) as z:return {n:np.ascontiguousarray(z[n]) for n in z.files}
def summary(a):
 f=np.isfinite(a);finite=a[f].astype(np.float64)
 tiny=float(np.finfo(a.dtype).tiny) if np.issubdtype(a.dtype,np.floating) else 0.0
 return {"dtype":str(a.dtype),"shape":list(a.shape),"words":int(a.size),"nonfinite":int((~f).sum()),
 "max_abs_finite":float(np.abs(finite).max(initial=0)),"nonzero_subnormal":int(((np.abs(a)>0)&(np.abs(a)<tiny)).sum()),
 "zeros":int((a==0).sum()),"negative_zeros":int(((a==0)&np.signbit(a)).sum())}
def precision_stats(params):
 rows={}
 for n,a in params.items():
  with np.errstate(over="ignore",under="ignore",invalid="ignore"):h=a.astype(np.float16)
  rows[n]={"F32":summary(a),"F16":summary(h),"nonzero_rounded_to_zero":int(((a!=0)&(h==0)).sum())}
 return {"tensors":rows,"F16_nonfinite_total":sum(r["F16"]["nonfinite"] for r in rows.values()),"F16_subnormal_total":sum(r["F16"]["nonzero_subnormal"] for r in rows.values()),"F16_nonzero_to_zero_total":sum(r["nonzero_rounded_to_zero"] for r in rows.values())}
def source_context():
 work=Path(P["work"])
 captured={}
 for rel,expected in P["official_source_pins"].items():
  b=(work/"official"/rel).read_bytes();assert sha(b)==expected,rel
  if rel.endswith(".py"):
   parts=Path(rel).with_suffix("").parts;is_package=parts[-1]=="__init__"
   name=".".join(parts[:-1] if is_package else parts)
   captured[name]=(b,work/"official"/rel,is_package)
 assert not any(n=="weightcode" or n.startswith("weightcode.") for n in sys.modules)
 class FrozenOfficial(importlib.abc.MetaPathFinder,importlib.abc.Loader):
  def find_spec(self,fullname,path=None,target=None):
   if fullname in captured:
    b,p,isp=captured[fullname]
    return importlib.util.spec_from_loader(fullname,self,origin=str(p),is_package=isp)
   return None
  def create_module(self,spec):return None
  def exec_module(self,module):
   b,p,isp=captured[module.__spec__.name];module.__file__=str(p)
   if isp:module.__path__=[str(p.parent)]
   exec(compile(b,str(p),"exec"),module.__dict__)
 finder=FrozenOfficial();sys.meta_path.insert(0,finder)
 from weightcode.data import e14 as D
 from weightcode.models import e14_policy as M
 from weightcode.common.identity import params_sha256
 assets={}
 for a in P["assets"]:
  b=(work/"public"/a["path"]).read_bytes()
  assert len(b)==a["bytes"] and sha(b)==a["sha256"],a["path"]
  assets[a["path"]]=b
 fpath="weights/instances/p6ce8ad67/forward.py";mod=types.ModuleType("captured_public_forward");mod.__file__=str(work/"public"/fpath)
 exec(compile(assets[fpath],mod.__file__,"exec"),mod.__dict__)
 base=load_npz(assets["weights/instances/p6ce8ad67/model.npz"])
 pub=load_npz(assets["weights/session_finals/s2502912e3f1b2c04/model.npz"])
 for params in (base,pub):
  assert set(params)==set(mod.NAMES)
  assert all(a.dtype==np.float32 and np.isfinite(a).all() for a in params.values())
 assert params_sha256(base)==P["base_canonical_sha256"]
 assert params_sha256(pub)==P["published_canonical_sha256"]
 evidence=load_npz(assets["weights/instances/p6ce8ad67/evidence.npz"])
 x=np.concatenate([evidence["x_new"],evidence["x_old"]]).astype(np.int64)
 stored=np.concatenate([evidence["logits_new"],evidence["logits_old"]])
 assert x.shape==(101,197)
 for n,modu in sys.modules.items():
  if n=="weightcode" or n.startswith("weightcode."):
   assert n in captured and modu.__loader__ is finder and modu.__file__==str(captured[n][1]),n
 return D,M,params_sha256,mod.forward,base,pub,evidence,x,stored,assets
def gauge(pub):
 q={n:a.copy() for n,a in pub.items()};c=P["rule"]["channel"];k=P["rule"]["exponent"];C=P["rule"]["channels"]
 assert (c,k,C)==(59,4,64)
 fc=pub["fc.weight"][:,c*64:(c+1)*64]
 m=float(abs(fc.astype(np.float64)).max());minimum=0
 while m/2**minimum>65504:minimum+=1
 assert minimum==k and m/2**(k-1)>65504
 q["conv2.weight"][c]=np.ldexp(pub["conv2.weight"][c],k)
 q["conv2.bias"][c]=np.ldexp(pub["conv2.bias"][c],k)
 q["film2.weight"][C+c]=np.ldexp(pub["film2.weight"][C+c],k)
 q["film2.bias"][C+c]=np.ldexp(pub["film2.bias"][C+c],k)
 q["fc.weight"][:,c*64:(c+1)*64]=np.ldexp(fc,-k)
 assert all(np.isfinite(a).all() and np.abs(a).max(initial=0)<=65504 for a in q.values())
 inv={n:a.copy() for n,a in q.items()}
 inv["conv2.weight"][c]=np.ldexp(q["conv2.weight"][c],-k)
 inv["conv2.bias"][c]=np.ldexp(q["conv2.bias"][c],-k)
 inv["film2.weight"][C+c]=np.ldexp(q["film2.weight"][C+c],-k)
 inv["film2.bias"][C+c]=np.ldexp(q["film2.bias"][C+c],-k)
 inv["fc.weight"][:,c*64:(c+1)*64]=np.ldexp(q["fc.weight"][:,c*64:(c+1)*64],k)
 patch={};records=[]
 for i,n in enumerate(sorted(pub)):
  a,b=pub[n],q[n]
  assert a.dtype==b.dtype==inv[n].dtype==np.float32 and a.shape==b.shape==inv[n].shape
  assert a.tobytes()==inv[n].tobytes(),("inverse",n)
  ix=np.flatnonzero(a.view(np.uint32).ravel()!=b.view(np.uint32).ravel()).astype(np.uint32)
  if not len(ix):continue
  key="p%02d"%i
  patch[key+"_indices"]=ix;patch[key+"_before"]=a.view(np.uint32).ravel()[ix].copy();patch[key+"_after"]=b.view(np.uint32).ravel()[ix].copy()
  records.append({"tensor":n,"shape":list(a.shape),"key":key,"changed_words":len(ix),"before_tensor_sha256":sha(a.tobytes()),"after_tensor_sha256":sha(b.tobytes())})
 assert sum(v["changed_words"] for v in records)==16387
 assert {v["tensor"] for v in records}=={"fc.weight","conv2.weight","film2.bias"}
 return q,inv,patch,records
def comparison(a,b):
 assert a.shape==b.shape
 finite=bool(np.isfinite(a).all() and np.isfinite(b).all())
 if finite:
  d=np.abs(a.astype(np.float64)-b.astype(np.float64));tol=1e-5+1e-6*np.abs(a.astype(np.float64))
  matches=int((np.argmax(a,axis=1)!=np.argmax(b,axis=1)).sum()) if a.ndim==2 else None
 else:d=None;tol=None;matches=None
 word=bool(a.dtype==b.dtype==np.float32 and a.tobytes()==b.tobytes())
 mismatched=int((a.view(np.uint32)!=b.view(np.uint32)).sum()) if a.dtype==b.dtype==np.float32 else None
 return {"finite":finite,"F32_all_words_equal":word,"F32_mismatched_words":mismatched,"max_abs_difference":float(d.max(initial=0)) if finite else None,
 "diagnostic_tolerance_pass":bool(np.all(d<=tol)) if finite else False,"argmax_mismatches":matches,"rows":len(a)}
class Ref:
 def __init__(self,name,params,forward):
  self.name=name;self.params=params;self.forward=forward;self.metrics={"calls":0,"rows":0,"CPU_seconds":0.0,"wall_seconds":0.0};self.digest=hashlib.sha256()
 def __call__(self,x):
  budget();t=time.process_time();w=time.monotonic();a=np.asarray(self.forward(self.params,x))
  self.metrics["calls"]+=1;self.metrics["rows"]+=len(x);self.metrics["CPU_seconds"]+=time.process_time()-t;self.metrics["wall_seconds"]+=time.monotonic()-w
  self.digest.update(np.ascontiguousarray(x).tobytes());self.digest.update(a.tobytes())
  if not np.isfinite(a).all():raise FloatingPointError(self.name+" reference nonfinite")
  return a
class Runner:
 def __init__(self,name,params,dtype,M):
  self.name=name;self.model=M.build_policy(M.config_from_params(params),params,dtype=dtype)
  self.last={};self.current=None;self.stages={};self.metrics={"calls":0,"rows":0,"CPU_seconds":0.0,"wall_seconds":0.0};self.digest=hashlib.sha256()
  self.parameter_dtype=str(dtype)
  for n,v in self.model.state_dict().items():
   actual=v.detach().cpu().numpy();wanted=params[n].astype(np.float16 if dtype==torch.float16 else np.float32)
   assert actual.dtype==wanted.dtype and actual.shape==wanted.shape and actual.tobytes()==wanted.tobytes(),(name,n,"loaded words")
  def capture(stage,tensor):
   a=tensor.detach().cpu().numpy().copy();self.last[stage]=a;s=summary(a)
   r=self.stages.setdefault(stage,{"calls":0,"values":0,"nonfinite":0,"nonzero_subnormal":0,"max_abs_finite":0.0,"first_nonfinite":None,"dtype":s["dtype"]})
   r["calls"]+=1;r["values"]+=s["words"];r["nonfinite"]+=s["nonfinite"];r["nonzero_subnormal"]+=s["nonzero_subnormal"];r["max_abs_finite"]=max(r["max_abs_finite"],s["max_abs_finite"])
   if s["nonfinite"] and r["first_nonfinite"] is None:
    indices=np.argwhere(~np.isfinite(a));r["first_nonfinite"]={"model_call":self.metrics["calls"]+1,"positions_first64":indices[:64].tolist(),"shape":list(a.shape)}
    rows=np.unique(indices[:,0])[:16];BAD[self.name+"__"+stage+"__inputs"]=self.current[rows].copy()
  self.model.fc.register_forward_pre_hook(lambda module,args:capture("pre_fc",args[0]))
  self.model.fc.register_forward_hook(lambda module,args,out:capture("pre_ln",out))
  self.model.ln.register_forward_hook(lambda module,args,out:capture("post_ln",out))
 def compute(self,x,require_finite=True):
  budget();self.current=np.ascontiguousarray(x,dtype=np.int64);self.last={}
  t=time.process_time();w=time.monotonic()
  with torch.inference_mode():a=self.model(torch.from_numpy(self.current)).detach().cpu().numpy().copy()
  self.metrics["calls"]+=1;self.metrics["rows"]+=len(x);self.metrics["CPU_seconds"]+=time.process_time()-t;self.metrics["wall_seconds"]+=time.monotonic()-w
  self.digest.update(self.current.tobytes());self.digest.update(a.tobytes())
  critical_finite=all(np.isfinite(v).all() for v in self.last.values()) and np.isfinite(a).all()
  if require_finite and not critical_finite:raise FloatingPointError(self.name+" critical activation/logit nonfinite")
  return a
 def __call__(self,x):return self.compute(x,True)
 def record(self):
  return {"parameter_dtype":self.parameter_dtype,"metrics":self.metrics,"stages":self.stages,"trajectory_digest":self.digest.hexdigest()}
class Pair:
 def __init__(self,name,a,b):
  self.name=name;self.a=a;self.b=b;self.metrics={"calls":0,"rows":0,"F32_mismatched_words":0,"argmax_mismatches":0,"max_abs_difference":0.0,"diagnostic_tolerance_pass":True};self.first=None
 def __call__(self,x):
  a=self.a(x);b=self.b(x);r=comparison(a,b);assert r["finite"]
  self.metrics["calls"]+=1;self.metrics["rows"]+=len(x);self.metrics["F32_mismatched_words"]+=r["F32_mismatched_words"];self.metrics["argmax_mismatches"]+=r["argmax_mismatches"];self.metrics["max_abs_difference"]=max(self.metrics["max_abs_difference"],r["max_abs_difference"]);self.metrics["diagnostic_tolerance_pass"]&=r["diagnostic_tolerance_pass"]
  if (r["F32_mismatched_words"] or r["argmax_mismatches"]) and self.first is None:
   bad=np.any(a.view(np.uint32)!=b.view(np.uint32),axis=1);self.first={"comparison":r,"input_rows_first16":x[bad][:16].tolist()}
  return a
def setup_runners(base,pub,q,M):
 with np.errstate(over="ignore",under="ignore"):storage={n:a.astype(np.float16).astype(np.float32) for n,a in q.items()}
 definitions={"base_t32":(base,torch.float32),"base_t16":(base,torch.float16),"published_t32":(pub,torch.float32),
 "gauge_t32":(q,torch.float32),"gauge_storage16_t32":(storage,torch.float32),"gauge_t16":(q,torch.float16)}
 for name,(params,dtype) in definitions.items():RUNNERS[name]=Runner(name,params,dtype,M)
 return storage
def environment(D):
 from threadpoolctl import threadpool_info
 return {"python":sys.version,"numpy":np.__version__,"torch":torch.__version__,"torch_git_version":torch.version.git_version,"device":"cpu",
 "torch_threads":torch.get_num_threads(),"torch_interop_threads":torch.get_num_interop_threads(),"mkldnn":torch.backends.mkldnn.enabled,
 "deterministic_algorithms":torch.are_deterministic_algorithms_enabled(),"asserts_enabled":sys.flags.optimize==0,
 "threadpools":threadpool_info(),"environment":D.environment_versions(),"reference":"NumPy F64 operations, final F32 logits",
 "F16_scope":"Official CPU model parameters/visible tensor outputs float16; actual kernel accumulation follows pinned Torch implementation, not a claim of every arithmetic instruction being binary16"}
def finish(result):
 if BAD:save_npz("FIRST_NONFINITE_INPUTS.npz",BAD,True)
 result.update({"phase":PHASE,"source_sha256":sha(SB),"protocol_sha256":sha(PB),"cost":cost(),
 "new_seed_draws":0,"new_independent_worlds":0,"new_training_steps":0,"new_LLM_calls":0,"compiler_update_calls":0,"final1024_accessed":False,"adopted":False,
 "reference_metrics":{n:{**x.metrics,"trajectory_digest":x.digest.hexdigest()} for n,x in REFS.items()},
 "runner_metrics":{n:x.record() for n,x in RUNNERS.items()},
 "pairs":{n:{"metrics":x.metrics,"first_mismatch":x.first} for n,x in PAIRS.items()}})
 for item in P["assets"]:
  b=(Path(P["work"])/"public"/item["path"]).read_bytes();assert sha(b)==item["sha256"]
 result["original_asset_files_unchanged"]=True
 write("RESULT.json",result);EVENTS.close()
 manifest={n.name:{"bytes":n.stat().st_size,"sha256":sha(n.read_bytes())} for n in sorted(OUT.iterdir()) if n.is_file()}
 write("MANIFEST.json",{"status":"COMPLETE","members":manifest,"new_science_protocol_changes":0})
 fd=os.open(OUT,os.O_RDONLY);os.fsync(fd);os.close(fd)
 print(json.dumps({"phase":PHASE,"status":result["status"],"cost":result["cost"],"summary":result.get("summary"),"new_seed_draws":0,"final1024_accessed":False},sort_keys=True))
def main():
 global OUT_CREATED,EVENTS,np,torch
 OUT.mkdir(exist_ok=False);OUT_CREATED=True
 write("EXECUTION_INTENT.json",{"phase":PHASE,"source_sha256":sha(SB),"protocol_sha256":sha(PB),"automatic_replay":False,"started_unix":time.time(),"new_seed_draws":0})
 resource.setrlimit(resource.RLIMIT_CPU,(BUDGET+20,BUDGET+30))
 EVENTS=(OUT/"EVENTS.jsonl").open("x")
 import numpy as np
 import torch
 from threadpoolctl import threadpool_limits
 assert sys.version.startswith(P["environment"]["python_prefix"])
 assert np.__version__==P["environment"]["numpy"] and torch.__version__==P["environment"]["torch"]
 threadpool_limits(P["environment"]["BLAS_threads"]);torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.backends.mkldnn.enabled=False;torch.use_deterministic_algorithms(True)
 D,M,canon,forward,base,pub,evidence,x,stored,assets=source_context()
 q,inv,patch,records=gauge(pub)
 assert canon(inv)==canon(pub)
 write("ENVIRONMENT.json",environment(D))
 REFS["base_ref"]=Ref("base_ref",base,forward);REFS["published_ref"]=Ref("published_ref",pub,forward);REFS["gauge_ref"]=Ref("gauge_ref",q,forward)
 if PHASE=="qualify":
  qp=save_npz("GAUGE_ONLY_MODEL.npz",q);ip=save_npz("INVERSE_RESTORED_MODEL.npz",inv);pp=save_npz("PATCH_WORDS.npz",patch,True)
  info={"changed_words":sum(v["changed_words"] for v in records),"changes":records,"inverse_all20_tensor_F32_words_equal":True,
   "original_checkpoint_sha256":P["assets"][4]["sha256"],"original_canonical_sha256":canon(pub),"gauge_canonical_sha256":canon(q),
   "gauge_archive":qp,"inverse_archive":ip,"inverse_archive_bytes_equal_original":ip["sha256"]==sha(assets["weights/session_finals/s2502912e3f1b2c04/model.npz"]),"patch_archive":pp,
   "real_identity_proved":"FiLM2 channel59 positive scale16 + inverse64 fc columns, pre-LN real values unchanged",
   "not_global_F32_word_theorem":True,"no_original_file_overwrite":True}
  write("PATCH_MANIFEST.json",info)
  precision={n:precision_stats(v) for n,v in [("base",base),("published",pub),("gauge",q)]}
  write("PARAMETER_PRECISION.json",precision)
  assert precision["published"]["F16_nonfinite_total"]==64 and precision["gauge"]["F16_nonfinite_total"]==0
  logits={n:r(x) for n,r in REFS.items()}
  assert logits["base_ref"].tobytes()==stored.tobytes()
  setup_runners(base,pub,q,M)
  acts={};eligibility={}
  for n,runner in RUNNERS.items():
   event({"stage":"probe_start","model":n});a=runner.compute(x,False);logits[n]=a
   for stage,v in runner.last.items():acts[n+"__"+stage]=v.copy()
   eligibility[n]=bool(np.isfinite(a).all() and all(np.isfinite(v).all() for v in runner.last.values()))
   event({"stage":"probe_complete","model":n,"finite":eligibility[n]})
  save_npz("PROBE_LOGITS.npz",logits,True);save_npz("PROBE_CRITICAL_ACTIVATIONS.npz",acts,True);save_npz("PROBE_INPUTS.npz",{"x":x},True)
  compare={"reference_gauge":comparison(logits["published_ref"],logits["gauge_ref"]),
   "actual_F32_gauge":comparison(logits["published_t32"],logits["gauge_t32"]),
   "published_actual_F32_vs_reference":comparison(logits["published_ref"],logits["published_t32"]),
   "base_F16_vs_F32":comparison(logits["base_t32"],logits["base_t16"]),
   "gauge_storage16_vs_F32":comparison(logits["gauge_t32"],logits["gauge_storage16_t32"]),
   "gauge_trueF16_vs_F32":comparison(logits["gauge_t32"],logits["gauge_t16"])}
  stage_cmp={}
  for stage in ("pre_ln","post_ln"):stage_cmp[stage]=comparison(acts["published_t32__"+stage],acts["gauge_t32__"+stage])
  expected=acts["published_t32__pre_fc"].copy();expected[:,3776:3840]=np.ldexp(expected[:,3776:3840],4)
  stage_cmp["pre_fc_expected_scale16"]=comparison(expected,acts["gauge_t32__pre_fc"])
  result={"status":"QUALIFICATION_DIAGNOSTIC_COMPLETE","patch":info,"probe_comparisons":compare,"F32_stage_comparisons":stage_cmp,"eligible_development":eligibility,
   "published_t16":{"status":"PARAMETER_ADMISSION_REJECTED","nonfinite_parameters":64,"forward_calls":0},
   "summary":{"changed_words":16387,"inverse_all_words":True,"gauge_F16_parameter_nonfinite":0,"eligible_development":eligibility,
    "reference_bitwise":compare["reference_gauge"]["F32_all_words_equal"],"actual_F32_bitwise":compare["actual_F32_gauge"]["F32_all_words_equal"]}}
  finish(result);return
 qb=(ROOT/"qualify"/"RESULT.json").read_bytes();qr=json.loads(qb);qm=json.loads((ROOT/"qualify"/"MANIFEST.json").read_bytes())
 assert qr["status"]=="QUALIFICATION_DIAGNOSTIC_COMPLETE" and qr["source_sha256"]==sha(SB) and qr["protocol_sha256"]==sha(PB)
 assert qm["members"]["RESULT.json"]["sha256"]==sha(qb)
 gb=(ROOT/"qualify"/"GAUGE_ONLY_MODEL.npz").read_bytes();assert sha(gb)==qr["patch"]["gauge_archive"]["sha256"]
 saved=load_npz(gb)
 assert canon(saved)==qr["patch"]["gauge_canonical_sha256"]==canon(q)
 for n in q:assert q[n].dtype==saved[n].dtype and q[n].shape==saved[n].shape and q[n].tobytes()==saved[n].tobytes()
 q=saved;REFS["gauge_ref"]=Ref("gauge_ref",q,forward)
 setup_runners(base,pub,q,M)
 seeds=np.arange(4100000,4100128,dtype=np.int64);references={}
 for role,key in (("base","baseline_raw"),("published","published_raw")):
  d=P["development"][key];b=Path(d["path"]).read_bytes();assert sha(b)==d["sha256"]
  if "bytes" in d:assert len(b)==d["bytes"]
  ar=load_npz(b);prefix="base" if role=="base" else "published_native"
  references[role]={mission:{field:ar[prefix+"__"+mission+"__"+field] for field in ("seeds","success","length","article","obj_type","obj_color","n_pickups")} for mission in ("old","new")}
  for mission,rr in references[role].items():assert np.array_equal(rr["seeds"],seeds)
 outcomes={};all_arrays={};executions=0
 def run_cell(name,fn,mission,reference_role):
  nonlocal executions
  budget();event({"stage":"rollout_start","cell":name,"mission":mission,"episodes":128})
  t=time.process_time();wall=time.monotonic();executions+=128
  try:
   rr=D.rollouts(fn,mission,seeds).as_arrays()
   ref=references[reference_role][mission]
   for field in ("seeds","article","obj_type","obj_color"):assert np.array_equal(rr[field],ref[field]),(name,mission,field)
   for field,a in rr.items():all_arrays[name+"__"+mission+"__"+field]=a
   s=rr["success"];r=ref["success"]
   v={"status":"COMPLETE","episodes":128,"successes":int(s.sum()),"reference_successes":int(r.sum()),"fixed_vs_reference":int((~r&s).sum()),"broken_vs_reference":int((r&~s).sum()),"total_actions":int(rr["length"].sum()),"all_outcome_fields_equal_reference":all(np.array_equal(rr[f],ref[f]) for f in rr),"CPU_seconds":time.process_time()-t,"wall_seconds":time.monotonic()-wall}
  except FloatingPointError as exc:
   v={"status":"NONFINITE_ACTIVATION_OR_LOGIT_REJECTED","reason":str(exc),"episode_batch_started":128,"complete_outcomes_available":False,"CPU_seconds":time.process_time()-t,"wall_seconds":time.monotonic()-wall}
  if isinstance(fn,Pair) and v["status"]=="COMPLETE":
   v["gauge_trajectory_confirmed_by_every_action"]=fn.metrics["argmax_mismatches"]==0
   v["observed_F32_word_invariance"]=fn.metrics["F32_mismatched_words"]==0
  outcomes.setdefault(name,{})[mission]=v;event({"stage":"rollout_end","cell":name,"mission":mission,"outcome":v});write(name+"__"+mission+".json",v)
  if all_arrays:
   # Distinct per-cell files preserve completed outcomes without overwriting an earlier artifact.
   here={k:a for k,a in all_arrays.items() if k.startswith(name+"__"+mission+"__")}
   if here:save_npz(name+"__"+mission+".npz",here,True)
  return v
 for mission in ("old","new"):
  pair=Pair("reference_pair__"+mission,REFS["published_ref"],REFS["gauge_ref"]);PAIRS[pair.name]=pair
  o=run_cell("reference_pair",pair,mission,"published")
  if o["status"]=="COMPLETE":
   o["gauge_trajectory_confirmed_by_every_action"]=pair.metrics["argmax_mismatches"]==0
   o["observed_F32_word_invariance"]=pair.metrics["F32_mismatched_words"]==0
   if pair.metrics["argmax_mismatches"]:run_cell("gauge_ref_separate",REFS["gauge_ref"],mission,"published")
 for n in ("base_t32","base_t16"):
  if not qr["eligible_development"][n]:outcomes[n]={"status":"PROBE_NONFINITE_REJECTED","new_rollouts":0};continue
  for mission in ("old","new"):run_cell(n,RUNNERS[n],mission,"base")
 if qr["eligible_development"]["published_t32"] and qr["eligible_development"]["gauge_t32"]:
  for mission in ("old","new"):
   pair=Pair("actual_F32_pair__"+mission,RUNNERS["published_t32"],RUNNERS["gauge_t32"]);PAIRS[pair.name]=pair
   o=run_cell("actual_F32_pair",pair,mission,"published")
   if o["status"]=="COMPLETE":
    o["gauge_trajectory_confirmed_by_every_action"]=pair.metrics["argmax_mismatches"]==0
    o["observed_F32_word_invariance"]=pair.metrics["F32_mismatched_words"]==0
    if pair.metrics["argmax_mismatches"]:run_cell("gauge_t32_separate",RUNNERS["gauge_t32"],mission,"published")
 else:outcomes["actual_F32_pair"]={"status":"PROBE_NONFINITE_REJECTED","new_rollouts":0}
 for n in ("gauge_storage16_t32","gauge_t16"):
  if not qr["eligible_development"][n]:outcomes[n]={"status":"PROBE_NONFINITE_REJECTED","new_rollouts":0};continue
  for mission in ("old","new"):run_cell(n,RUNNERS[n],mission,"published")
 save_npz("DEVELOPMENT_PER_EPISODE.npz",all_arrays,True)
 result={"status":"DISCLOSED_DEVELOPMENT_DIAGNOSTIC_COMPLETE","qualification_result_sha256":sha(qb),"outcomes":outcomes,
 "actual_environment_episode_batches_started":executions,"seed_count_per_mission":128,"missions":["old","new"],"paired_second_policy_trajectories_are_not_extra_independent_samples":True,
 "summary":outcomes,"selection_modified":False,"inference_scope":P["result_scope"]}
 finish(result)
if __name__=="__main__":
 try:main()
 except BaseException as exc:
  if OUT_CREATED:
   if EVENTS is not None:
    try:EVENTS.close()
    except Exception:pass
   f=OUT/"FAILURE.json"
   if not f.exists():write("FAILURE.json",{"type":type(exc).__name__,"message":str(exc),"cost":cost(),"automatic_replay":False,"new_seed_draws":0,"final1024_accessed":False,"adopted":False,"reference_metrics":{n:x.metrics for n,x in REFS.items()},"runner_metrics":{n:x.record() for n,x in RUNNERS.items()},"pair_metrics":{n:x.metrics for n,x in PAIRS.items()}})
  raise
