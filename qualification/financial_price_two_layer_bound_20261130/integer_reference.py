"""Exact-real feasibility bounds from qualified frozen activations; no model execution."""
from pathlib import Path
from fractions import Fraction
import hashlib,io,json,math,os,resource,signal,stat,struct,sys,time,traceback
os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
os.umask(0o077);sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"execution_v1"
START_CPU,START_WALL=time.process_time(),time.monotonic()
VERSIONS={}
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(b):return dict(bytes=len(b),sha256=sha(b))
def encode(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def version(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
def checked(path,p,cap=8<<20):
 path=Path(path);fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  a=os.fstat(f.fileno())
  if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>cap:raise ValueError("stable bounded single-link input")
  raw=f.read(cap+1);b=os.fstat(f.fileno())
 if version(a)!=version(b) or version(b)!=version(path.lstat()) or len(raw)!=a.st_size:raise ValueError("changed input")
 if p and (sha(raw)!=p["sha256"] or len(raw)!=p["bytes"]):raise ValueError("input pin mismatch "+path.name)
 VERSIONS[str(path)]=version(b);return raw
def save(name,v):
 raw=encode(v);p=OUT/name
 with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return dict(name=name,**pin(raw))
def budget():
 if time.process_time()-START_CPU>120 or time.monotonic()-START_WALL>180:raise TimeoutError("fixed diagnostic budget")
def finite32(a):
 return a.dtype==np.dtype("<f4") and bool(np.isfinite(a).all())
def meta(a):return dict(shape=list(a.shape),dtype=a.dtype.str,bytes=a.nbytes,sha256=sha(a.tobytes(order="C")))
def npz(path,record):
 raw=checked(path,record)
 with np.load(io.BytesIO(raw),allow_pickle=False) as z:
  if set(z.files)!=set(record["arrays"]):raise ValueError("exact array inventory")
  arrays={k:z[k].copy() for k in z.files}
 for k,a in arrays.items():
  if meta(a)!=record["arrays"][k]:raise ValueError("full source array commitment")
 return arrays
def safetensors(path,p):
 raw=checked(path,p);n=struct.unpack("<Q",raw[:8])[0]
 if not 2<=n<=65536 or 8+n>=len(raw):raise ValueError("safetensors header extent")
 h=json.loads(raw[8:8+n]);data=memoryview(raw)[8+n:];intervals=[];out={}
 for k,v in h.items():
  if k=="__metadata__":raise ValueError("unexpected metadata")
  if v["dtype"]!="F32" or not all(type(x) is int and x>0 for x in v["shape"]):raise ValueError("F32 dense tensors")
  a,b=v["data_offsets"]
  if not (0<=a<b<=len(data)) or b-a!=4*math.prod(v["shape"]):raise ValueError("complete tensor span")
  intervals.append((a,b));out[k]=np.frombuffer(data[a:b],dtype="<f4").reshape(v["shape"]).copy()
  if not finite32(out[k]):raise ValueError("nonfinite source")
 previous=0
 for a,b in sorted(intervals):
  if a!=previous:raise ValueError("tensor overlaps or gaps")
  previous=b
 if previous!=len(data):raise ValueError("complete data coverage")
 return out
def f32word_integer(word):
 # Exact finite binary32 value = returned integer * 2**-149.
 sign=-1 if word>>31 else 1;exponent=(word>>23)&255;mantissa=word&0x7fffff
 if exponent==255:raise ValueError("nonfinite F32 word")
 return sign*(mantissa if exponent==0 else (mantissa+(1<<23))<<(exponent-1))
def integers(a):
 if not finite32(a):raise ValueError("finite exact binary32 input")
 return [f32word_integer(int(w)) for w in a.reshape(-1).view("<u4")]
def squared(v):return sum(x*x for x in v)
def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def exact_witness(g,weight_norm,feature_norm,scale=1):
 # g is the integer-scaled positive gap. All scales cancel after squaring.
 lhs=g*g*LAMBDA_DEN*LAMBDA_DEN
 rhs=scale*LAMBDA_NUM*LAMBDA_NUM*weight_norm*feature_norm
 return dict(positive_gap=g>0,strict_gap_larger_than_budget=g>0 and lhs>rhs,
             gap_numerator=str(g),squared_gap_minus_squared_bound_numerator=str(lhs-rhs),
             lhs_sha256=sha(str(lhs).encode()),rhs_sha256=sha(str(rhs).encode()))
def ce(logits,target):
 z=logits.astype(np.float64);z=z-z.max(axis=1,keepdims=True)
 return float(np.mean(np.log(np.exp(z).sum(axis=1))-z[np.arange(len(target)),target]))
def controls():
 words=[0,0x80000000,1,0x80000001,0x007fffff,0x00800000,0x3f000000,0xbf000000,
        0x3f800000,0x3f800001,0x7f7fffff,0xff7fffff]
 for word in words:
  value=struct.unpack("<f",struct.pack("<I",word))[0]
  if Fraction.from_float(value)!=Fraction(f32word_integer(word),1<<149):raise ValueError("independent Fraction F32 decode")
 for word in (0x7f800000,0xff800000,0x7fc00000):
  try:f32word_integer(word)
  except ValueError:pass
  else:raise ValueError("nonfinite control accepted")
 for g,w,f,scale in ((0,1,1,1),(1,1,1,1),(-1,1,1,1),(2,4,1,2),(3,5,7,2),(5,10000000,100000,2)):
  got=exact_witness(g,w,f,scale)["strict_gap_larger_than_budget"]
  want=g>0 and Fraction(g*g)>scale*Fraction.from_float(.005)**2*w*f
  if got!=want:raise ValueError("independent Fraction strict inequality")
 return dict(F32_exact_decode_cases=len(words),nonfinite_refusals=3,independent_Fraction_predicates=6,
             no_manufactured_networks=True)
def main():
 global np,LAMBDA_NUM,LAMBDA_DEN
 import numpy as np
 protocol=json.loads(checked(ROOT/"PROTOCOL.json",None))
 checked(Path(__file__),protocol["owner"])
 cfg=json.loads(checked(ROOT/"FROZEN_INPUTS.json",protocol["inputs"]))
 prior=json.loads(checked(cfg["prior_failed_result"]["path"],cfg["prior_failed_result"]))
 diagnosis=json.loads(checked(cfg["interval_diagnosis_result"]["path"],cfg["interval_diagnosis_result"]))
 if prior["status"]!="FAILED" or diagnosis["status"]!="DIAGNOSIS_COMPLETE":raise ValueError("prior numerical-domain failure must remain explicit")
 qualified=Path(cfg["qualified_root"])
 worker=json.loads(checked(qualified/"WORKER_RESULT.json",cfg["worker_result"]))
 owner=json.loads(checked(qualified/"OWNER_RESULT.json",cfg["owner_result"]))
 if worker["status"]!="PASS" or owner["status"]!="PASS" or owner["worker_result"]!=cfg["worker_result"]:raise ValueError("qualified original activation owner")
 if worker["work"]["encoder_forward_calls"]!=74 or worker["work"]["source_tail_replay_completed"]!=72:raise ValueError("fixed actual qualification")
 heads=safetensors(qualified/worker["head_state"]["name"],worker["head_state"])
 parent=safetensors(qualified/worker["original_parent_effective"]["name"],worker["original_parent_effective"])
 if set(heads)!=set(worker["head_state"]["tensors"]):raise ValueError("complete qualified head inventory")
 for k,a in heads.items():
  old=worker["head_state"]["tensors"][k]
  h=hashlib.sha256(json.dumps(dict(shape=list(a.shape),dtype="torch.float32"),sort_keys=True,separators=(",",":")).encode())
  h.update(a.tobytes())
  if old["shape"]!=list(a.shape) or h.hexdigest()!=old["word_hash"]:raise ValueError("original tensor word commitment")
 price=npz(qualified/worker["groups"]["price_train"]["archive"]["name"],worker["groups"]["price_train"]["archive"])
 action=npz(qualified/worker["groups"]["action_train"]["archive"]["name"],worker["groups"]["action_train"]["archive"])
 rows_doc=json.loads(checked(qualified/"ACTION_TRAIN_ROWS.json",worker["groups"]["action_train"]["row_receipt"]))
 if len(rows_doc["rows"])!=40:raise ValueError("original action rows")
 actual_confidence=[]
 for index,record in enumerate(rows_doc["rows"]):
  row=npz(qualified/"rows"/"action_train"/("%03d"%index)/"FULL_CAPTURE.npz",record["full_capture"])
  x=row["act_input"]
  if x.shape!=(1,772) or x[:,:768].tobytes()!=action["pooled"][index:index+1].tobytes():raise ValueError("original pooled boundary")
  if not bool(((x[:,768:771]>=0)&(x[:,768:771]<=1)).all()):raise ValueError("observed confidence outside real box")
  actual_confidence.append(x[0,768:].copy())
 confidence=np.asarray(actual_confidence,dtype="<f4")
 if len(set(int(x) for x in confidence[:,3].copy().view("<u4")))!=1:raise ValueError("fixed source k word")
 k_integer=integers(confidence[0,3:4])[0]
 LAMBDA_NUM,LAMBDA_DEN=(.005).as_integer_ratio()
 control=controls()
 if parent["scorer.3"].shape!=(1,768) or parent["act_head.2"].shape!=(2,256):raise ValueError("parent family shape")
 price_parent=integers(parent["scorer.3"]);price_norm=squared(price_parent)
 price_rows=[];price_full=[];actual_price=np.argmax(price["price_logits"],axis=1)
 for i,(features,target) in enumerate(zip(price["scorer3_input"],price["price_target"],strict=True)):
  budget();target=int(target);x=[integers(a) for a in features];tests=[]
  for j in range(7):
   if j==target:continue
   d=[a-b for a,b in zip(x[j],x[target],strict=True)]
   g=dot(price_parent,d);w=exact_witness(g,price_norm,squared(d))
   tests.append(dict(competitor=j,**w))
  impossible=any(t["strict_gap_larger_than_budget"] for t in tests)
  price_full.append(dict(row_index=i,target=target,tests=tests))
  price_rows.append(dict(row_index=i,target=target,current_prediction=int(actual_price[i]),
    current_correct=bool(actual_price[i]==target),exact_real_family_target_unreachable=impossible,
    certifying_competitors=[t["competitor"] for t in tests if t["strict_gap_larger_than_budget"]]))
 price_witness=save("PRICE_EXACT_WITNESSES.json",dict(lambda_num=str(LAMBDA_NUM),lambda_den=str(LAMBDA_DEN),
  parent_squared_integer=str(price_norm),gap_unit="2^-298",rows=price_full))
 action_parent=[integers(a) for a in parent["act_head.2"]];action_norm=sum(squared(a) for a in action_parent)
 biases=integers(heads["act_head.2.base.bias"])
 first=[integers(a) for a in heads["act_head.0.weight"]];first_bias=integers(heads["act_head.0.bias"])
 actual_act=np.argmax(action["action_logits"],axis=1)
 action_rows=[];action_full=[];envelope_counts=[]
 for i,(features,pooled,target) in enumerate(zip(action["act2_input"],action["pooled"],action["action_target"],strict=True)):
  budget();target=int(target);other=1-target
  h=integers(features);u=integers(pooled);v=[a-b for a,b in zip(action_parent[other],action_parent[target],strict=True)]
  g=dot(v,h)+((biases[other]-biases[target])<<149)
  local=exact_witness(g,action_norm,squared(h[:64]),2)
  lower=[];upper=[]
  for weights,bias in zip(first,first_bias,strict=True):
   # Pre-activation intervals use actual fixed F32 pooled/k words and allow every first-three confidence feature in [0,1].
   center=dot(weights[:768],u)+(bias<<149)+weights[771]*k_integer
   lo=center+sum(min(0,x)<<149 for x in weights[768:771])
   hi=center+sum(max(0,x)<<149 for x in weights[768:771])
   # For all real t: ReLU(t)-2/5 <= GELU(t) <= ReLU(t), by the Gaussian Mills bound.
   lower.append(5*max(0,lo)-2*(1<<298));upper.append(5*max(0,hi))
  observed_within=all(lo<=value*5*(1<<149)<=hi for lo,hi,value in zip(lower,upper,h,strict=True))
  envelope_counts.append(observed_within)
  gmin=sum(c*(lo if c>=0 else hi) for c,lo,hi in zip(v,lower,upper,strict=True))
  gmin+=(biases[other]-biases[target])*5*(1<<298)
  max_h=[max(abs(lo),abs(hi)) for lo,hi in zip(lower[:64],upper[:64],strict=True)]
  joint=exact_witness(gmin,action_norm,squared(max_h),2)
  action_full.append(dict(row_index=i,target=target,other=other,fixed_ACT_input=local,
     arbitrary_PRICE_confidence=joint,fixed_gap_unit="2^-298",joint_gap_unit="1/(5*2^447)",
     exact_real_GELU_envelope_contains_observed_F32=observed_within))
  action_rows.append(dict(row_index=i,target=target,current_prediction=int(actual_act[i]),
     current_correct=bool(actual_act[i]==target),
     fixed_upstream_target_unreachable=local["strict_gap_larger_than_budget"],
     any_PRICE_confidence_target_unreachable=joint["strict_gap_larger_than_budget"],
     observed_activation_inside_real_envelope=observed_within))
 action_witness=save("ACTION_EXACT_WITNESSES.json",dict(lambda_num=str(LAMBDA_NUM),lambda_den=str(LAMBDA_DEN),
  parent_squared_integer=str(action_norm),k_F32_word_hex=hex(int(confidence[0,3:].view("<u4")[0])),rows=action_full))
 for path,old in VERSIONS.items():
  if version(Path(path).lstat())!=old:raise ValueError("original bound source changed")
 if "torch" in sys.modules:raise ValueError("unexpected model runtime import")
 budget()
 return dict(schema="hepta.financial-rowlora.exact-real-budget-feasibility.v2",status="PASS",
  study="Declared real domains; all observed F32 membership violations reported without changing the real-domain inequalities",
  prior_failed_attempt=cfg["prior_failed_result"],interval_diagnosis=cfg["interval_diagnosis_result"],
  inputs=cfg,source_tensors_bound=True,controls=control,
  price=dict(rows=price_rows,current_correct=sum(r["current_correct"] for r in price_rows),
   exact_real_family_target_unreachable=sum(r["exact_real_family_target_unreachable"] for r in price_rows),
   original_saved_logit_CE_F64=ce(price["price_logits"],price["price_target"]),witnesses=price_witness,
   family="Fixed original upstream/scorer.1; arbitrary real effective final PRICE row within parent-relative F64(.005) ball. Any nonzero fixed B spans this entire real row family."),
  action=dict(rows=action_rows,current_correct=sum(r["current_correct"] for r in action_rows),
   fixed_upstream_target_unreachable=sum(r["fixed_upstream_target_unreachable"] for r in action_rows),
   arbitrary_PRICE_confidence_target_unreachable=sum(r["any_PRICE_confidence_target_unreachable"] for r in action_rows),
   original_saved_logit_CE_F64=ce(action["action_logits"],action["action_target"]),
   saved_logit_abs_max=float(np.abs(action["action_logits"]).max()),
   saved_top1_gap_abs_min=float(np.abs(np.diff(action["action_logits"].astype(np.float64),axis=1)).min()),
   saved_top1_gap_abs_max=float(np.abs(np.diff(action["action_logits"].astype(np.float64),axis=1)).max()),
   witnesses=action_witness,
   family="Fixed original pooled state and first ACT linear layer; relax masked rank-one update to ANY 2x64 real matrix with original parent-relative F64(.005) Frobenius ball.",
   joint_extension="All first-three PRICE confidence features independently range over [0,1], exact original fixed k F32 word. ReLU(t)-2/5 <= exact real GELU(t) <= ReLU(t); exact integer interval and Cauchy-Schwarz bound."),
  claim_boundary=dict(real_arithmetic_structural_family_certified=True,
   confidence_box_and_exact_GELU_are_declared_mathematical_domain=True,
   observed_40_rows_do_not_establish_general_F32_domain=True,
   actual_F32_counterfactual_kernel_globally_certified=False,
   exact_original_runtime_norm_report_rounding_certified=False,
   all_current_observed_F32_ACT_inputs_inside_real_envelope=all(envelope_counts),
   current_F32_ACT_rows_outside_real_envelope=sum(not x for x in envelope_counts),
   all_certified_unreachable_PRICE_rows_currently_incorrect=all(not r["current_correct"] for r in price_rows if r["exact_real_family_target_unreachable"]),
   all_certified_unreachable_fixed_ACT_rows_currently_incorrect=all(not r["current_correct"] for r in action_rows if r["fixed_upstream_target_unreachable"]),
   all_certified_unreachable_joint_ACT_rows_currently_incorrect=all(not r["current_correct"] for r in action_rows if r["any_PRICE_confidence_target_unreachable"]),
   theorem_does_not_cover_upstream_encoder_or_first_ACT_layer_changes=True,
   theorem_does_not_cover_relaxed_parameter_budgets=True,
   theorem_is_not_fresh_market_quality_evidence=True),
  work=dict(original_checkpoint_model_constructions=0,new_encoder_calls=0,new_head_forward_calls=0,
   gradient_calls=0,optimizer_steps=0,parameter_edits=0,PRICE_pair_exact_margin_tests=192,
   ACT_fixed_margin_tests=40,ACT_joint_confidence_interval_tests=40,
   ACT_first_linear_exact_interval_dot_products=10240,original_FULL_CAPTURE_archives_read=40,
   complete_source_npz_archives_read=42,saved_logit_metric_rows=72,
   exact_integer_diagnostic_arithmetic_is_not_free=True),
  source_and_inputs_unchanged=True,production_adoption=False,broker_operations=0,
  CPU_seconds=time.process_time()-START_CPU,wall_seconds=time.monotonic()-START_WALL,
  NumPy=np.__version__,Python=sys.version)
if __name__=="__main__":
 if OUT.exists():raise SystemExit("existing diagnostic attempt; reconcile without rerun")
 OUT.mkdir(mode=0o700)
 resource.setrlimit(resource.RLIMIT_CPU,(150,150))
 def alarm(_s,_f):raise TimeoutError("hard diagnostic wall")
 signal.signal(signal.SIGALRM,alarm);signal.alarm(210)
 try:
  value=main();budget()
  value.update(CPU_seconds=time.process_time()-START_CPU,wall_seconds=time.monotonic()-START_WALL)
 except BaseException as e:value=dict(status="FAILED",error=type(e).__name__,message=str(e),traceback=traceback.format_exc(),
  partial_integer_diagnostic_work_not_assumed_zero=True,model_calls=0,parameter_edits=0,
  CPU_seconds=time.process_time()-START_CPU,wall_seconds=time.monotonic()-START_WALL)
 receipt=save("RESULT.json",value);signal.alarm(0)
 print(json.dumps(dict(status=value["status"],receipt=receipt,CPU_seconds=value["CPU_seconds"],wall_seconds=value["wall_seconds"],
  error=value.get("error"),message=value.get("message"))),flush=True)
 sys.exit(0 if value["status"]=="PASS" else 1)

