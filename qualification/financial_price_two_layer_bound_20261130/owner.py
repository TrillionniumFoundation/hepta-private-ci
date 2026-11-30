"""Exact outer bounds for two original PRICE adapter layers and ACT roundoff localization.

The PRICE domain is explicitly hybrid: the four editable hidden coordinates
use exact real GELU, while the other764 original F32 activations are fixed.
This is not a counterfactual proof of the original two-linear GPU kernels.
No candidate is fitted or evaluated and no Torch module is imported.
"""
from pathlib import Path
from fractions import Fraction as F
import ast,hashlib,json,math,os,resource,signal,sys,time,traceback,types
os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
sys.dont_write_bytecode=True;os.umask(0o077)
ROOT=Path(__file__).resolve().parent;OUT=ROOT/"execution_v1"
CPU,WALL=time.process_time(),time.monotonic()
WORK=dict(new_encoder_calls=0,new_complete_head_calls=0,Torch_imports=0,gradient_calls=0,optimizer_steps=0,
 parameter_edits=0,decoded_F32_words=0,exact_PRICE_first_layer_dot_products=0,
 exact_PRICE_first_layer_scalar_products=0,integer_ceil_square_roots=0,exact_PRICE_margin_tests=0,
 exact_ACT_partial_linear_dots=0,exact_ACT_partial_linear_scalar_products=0,
 independent_ACT_Fraction_dots=0,independent_ACT_Fraction_scalar_products=0)
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def encode(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def save(path,x):
 raw=encode(x);path=Path(path);path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 return dict(name=path.name,**pin(raw))
def budget():
 if time.process_time()-CPU>120 or time.monotonic()-WALL>180:raise TimeoutError("fixed diagnostic resource budget")
def ceil_sqrt_ratio(n,d):
 if type(n)is not int or type(d)is not int or n<0 or d<=0:raise ValueError("nonnegative exact rational square")
 r=math.isqrt(n//d)
 if r*r*d<n:r+=1
 if r*r*d<n or r and (r-1)*(r-1)*d>=n:raise ArithmeticError("minimal exact integer square-root ceiling")
 return r
def main():
 import numpy as np
 protocol=json.loads((ROOT/"PROTOCOL.json").read_text());cfg=json.loads((ROOT/"FROZEN_INPUTS.json").read_text())
 if pin(Path(__file__).read_bytes())!={k:protocol["owner"][k] for k in ("bytes","sha256")} or pin((ROOT/"FROZEN_INPUTS.json").read_bytes())!=protocol["inputs"]:raise ValueError("self and frozen input pins")
 libpath=Path(cfg["integer_library"]["path"]);libraw=libpath.read_bytes()
 if pin(libraw)!={k:cfg["integer_library"][k] for k in ("bytes","sha256")}:raise ValueError("qualified integer library SHA")
 B=types.ModuleType("bound_original_integer_diagnostic");B.__file__=str(libpath)
 exec(compile(libraw,str(libpath),"exec"),B.__dict__);B.np=np
 B.LAMBDA_NUM,B.LAMBDA_DEN=(.005).as_integer_ratio()
 B.checked(ROOT/"PROTOCOL.json",pin((ROOT/"PROTOCOL.json").read_bytes()))
 B.checked(ROOT/"FROZEN_INPUTS.json",protocol["inputs"]);B.checked(Path(__file__),protocol["owner"])
 B.checked(libpath,cfg["integer_library"])
 original_source=B.checked(cfg["original_model_source"]["path"],cfg["original_model_source"]).decode()
 profile_node=next(n for n in ast.parse(original_source).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="PROFILE" for t in n.targets))
 original_profile=ast.literal_eval(profile_node.value)
 if original_profile["targets"]!={"scorer.1":{"rows":[0,1,2,3],"rank":2},"scorer.3":{"rows":[0],"rank":1}}:raise ValueError("bound original PRICE row/rank masks")
 source_controls=B.controls();ceil_controls=[]
 for n,d in ((0,1),(1,1),(2,1),(4,1),(5,1),(1,4),(4,4),(5,4),(100,9),((1<<598)+1,1<<300)):
  r=ceil_sqrt_ratio(n,d)
  if not F(r*r)>=F(n,d) or r and not F((r-1)*(r-1))<F(n,d):raise ArithmeticError("independent Fraction square-root predicate")
  ceil_controls.append(dict(n=str(n),d=str(d),ceil=str(r)))
 activation_root=Path(cfg["activation_root"]);head_root=Path(cfg["head_qualification_root"])
 activation=json.loads(B.checked(activation_root/"WORKER_RESULT.json",cfg["activation_worker_result"]))
 head_owner=json.loads(B.checked(head_root/"OWNER_RESULT.json",cfg["head_owner_result"]))
 head=json.loads(B.checked(head_root/"WORKER_RESULT.json",cfg["head_worker_result"]))
 prior=json.loads(B.checked(cfg["prior_budget_result"]["path"],cfg["prior_budget_result"]))
 if any(x["status"]!="PASS" for x in (activation,head_owner,head,prior)) or head_owner["worker_result"]!=cfg["head_worker_result"]:raise ValueError("complete qualified source receipts")
 if head["activation_receipt"]!=cfg["activation_worker_result"] or head["work"]["source_tail_calls_completed"]!=72:raise ValueError("same original72 row qualification")
 if head["original_ACT_mask"]!="columns0through63":raise ValueError("original ACT mask")
 heads=B.safetensors(activation_root/activation["head_state"]["name"],activation["head_state"])
 parents=B.safetensors(activation_root/activation["original_parent_effective"]["name"],activation["original_parent_effective"])
 price=B.npz(activation_root/activation["groups"]["price_train"]["archive"]["name"],activation["groups"]["price_train"]["archive"])
 boundaries={name:B.npz(head_root/head["groups"][name]["archive"]["name"],head["groups"][name]["archive"]) for name in ("price_train","action_train")}
 for name,a in boundaries.items():
  if not head["groups"][name]["all_original_output_and_boundary_words_equal"]:raise ValueError("original complete source boundary qualification")
 if (parents["scorer.1"].shape!=(768,768) or parents["scorer.3"].shape!=(1,768) or
     boundaries["price_train"]["scorer1_input"].shape!=(32,7,768)):raise ValueError("actual original PRICE shapes")
 if boundaries["price_train"]["scorer3_input"].tobytes()!=price["scorer3_input"].tobytes():raise ValueError("same old PRICE activations")
 def ints(a):WORK["decoded_F32_words"]+=a.size;return B.integers(a)
 p1=ints(parents["scorer.1"]);s1=sum(x*x for x in p1);w1=[p1[i*768:(i+1)*768] for i in range(4)]
 w3=ints(parents["scorer.3"]);s3=sum(x*x for x in w3);bias=ints(heads["scorer.1.base.bias"][:4].copy())
 lam_n,lam_d=B.LAMBDA_NUM,B.LAMBDA_DEN;one=1<<298;den=5*one
 rows=[];original_predictions=np.argmax(price["price_logits"],axis=1)
 for row_index in range(32):
  budget();u=[ints(a.copy()) for a in boundaries["price_train"]["scorer1_input"][row_index]]
  h=[ints(a.copy()) for a in price["scorer3_input"][row_index]];boxes=[];option_evidence=[]
  for option in range(7):
   su=sum(x*x for x in u[option]);radius=ceil_sqrt_ratio(lam_n*lam_n*s1*su,lam_d*lam_d);WORK["integer_ceil_square_roots"]+=1
   intervals=[];centers=[]
   for k in range(4):
    center=sum(a*b for a,b in zip(w1[k],u[option],strict=True))+(bias[k]<<149)
    WORK["exact_PRICE_first_layer_dot_products"]+=1;WORK["exact_PRICE_first_layer_scalar_products"]+=768
    lower=5*max(0,center-radius)-2*one;upper=5*max(0,center+radius)
    intervals.append((lower,upper));centers.append(center)
   boxes.append(intervals)
   option_evidence.append(dict(option=option,preactivation_unit="2^-298",GELU_unit="1/(5*2^298)",
    exact_parent_preactivation_numerators=[str(x) for x in centers],radius_upper_integer=str(radius),
    radius_square_ceiling_verified=radius*radius*lam_d*lam_d>=lam_n*lam_n*s1*su,
    input_norm_squared_integer=str(su),GELU_lower_numerators=[str(x[0]) for x in intervals],
    GELU_upper_numerators=[str(x[1]) for x in intervals],
    actual_original_F32_first4_inside_outer_box=all(lo<=h[option][k]*5*(1<<149)<=hi for k,(lo,hi) in enumerate(intervals))))
  target=int(price["price_target"][row_index]);tests=[]
  for competitor in range(7):
   if competitor==target:continue
   lower=[boxes[competitor][k][0]-boxes[target][k][1] for k in range(4)]
   upper=[boxes[competitor][k][1]-boxes[target][k][0] for k in range(4)]
   fixed=[(a-b)*5*(1<<149) for a,b in zip(h[competitor][4:],h[target][4:],strict=True)]
   lower+=fixed;upper+=fixed
   gmin=sum(w*(lo if w>=0 else hi) for w,lo,hi in zip(w3,lower,upper,strict=True))
   maxnorm=sum(max(abs(lo),abs(hi))**2 for lo,hi in zip(lower,upper,strict=True))
   witness=B.exact_witness(gmin,s3,maxnorm);WORK["exact_PRICE_margin_tests"]+=1
   tests.append(dict(competitor=competitor,**witness,maximum_box_difference_norm_squared_integer=str(maxnorm),
    first4_difference_lower_numerators=[str(x) for x in lower[:4]],first4_difference_upper_numerators=[str(x) for x in upper[:4]]))
  impossible=any(t["strict_gap_larger_than_budget"] for t in tests)
  artifact=save(OUT/"price_rows"/("%03d.json"%row_index),dict(row_index=row_index,target=target,
    original_prediction=int(original_predictions[row_index]),option_evidence=option_evidence,tests=tests,
    bound_gmin_unit="1/(5*2^447)",first_layer_parent_squared_integer=str(s1),final_layer_parent_squared_integer=str(s3),
    relative_radius_num=str(lam_n),relative_radius_den=str(lam_d)))
  rows.append(dict(row_index=row_index,current_correct=bool(original_predictions[row_index]==target),
    two_layer_hybrid_family_target_unreachable=impossible,
    certifying_competitors=[t["competitor"] for t in tests if t["strict_gap_larger_than_budget"]],
    actual_first4_all_inside_outer_box=all(a["actual_original_F32_first4_inside_outer_box"] for a in option_evidence),witness=artifact))
 # Localize only the two already identified ACT envelope violations, with no new model evaluation.
 badrows=[r["row_index"] for r in prior["action"]["rows"] if not r["observed_activation_inside_real_envelope"]]
 if badrows!=[13,17]:raise ValueError("fixed previously identified ACT roundoff rows")
 action=boundaries["action_train"];wa=[ints(a.copy()) for a in heads["act_head.0.weight"]];ba=ints(heads["act_head.0.bias"])
 numerical=[]
 for row_index in badrows:
  x=ints(action["act_input"][row_index].copy());pre=ints(action["act_pre_gelu"][row_index].copy());h=ints(action["act2_input"][row_index].copy())
  violations=[]
  for k,(w,b) in enumerate(zip(wa,ba,strict=True)):
   budget();center=sum(a*c for a,c in zip(w[:768],x[:768],strict=True))+(b<<149)+w[771]*x[771]
   lo=center+sum(min(0,a)<<149 for a in w[768:771]);hi=center+sum(max(0,a)<<149 for a in w[768:771])
   lower=5*max(0,lo)-2*one;upper=5*max(0,hi)
   WORK["exact_ACT_partial_linear_dots"]+=1;WORK["exact_ACT_partial_linear_scalar_products"]+=769
   if lower<=h[k]*5*(1<<149)<=upper:continue
   exact=sum(a*c for a,c in zip(w,x,strict=True))+(b<<149)
   WORK["exact_ACT_partial_linear_dots"]+=1;WORK["exact_ACT_partial_linear_scalar_products"]+=772
   independent=sum((F.from_float(float(a))*F.from_float(float(c)) for a,c in zip(heads["act_head.0.weight"][k],action["act_input"][row_index],strict=True)),F.from_float(float(heads["act_head.0.bias"][k])))
   WORK["independent_ACT_Fraction_dots"]+=1;WORK["independent_ACT_Fraction_scalar_products"]+=772
   if independent!=F(exact,one):raise ArithmeticError("independent ACT exact linear sum")
   violations.append(dict(coordinate=k,original_pre_GELU_F32=float(action["act_pre_gelu"][row_index,k]),
    original_post_GELU_F32=float(action["act2_input"][row_index,k]),
    pre_and_post_words_identical=action["act_pre_gelu"][row_index,k:k+1].tobytes()==action["act2_input"][row_index,k:k+1].tobytes(),
    exact_linear_numerator=str(exact),exact_linear_denominator_power_of_two=298,
    pre_minus_exact_linear_F64_display=float(F(pre[k],1<<149)-F(exact,one)),
    pre_GELU_outside_exact_linear_confidence_box=not lo<=pre[k]*(1<<149)<=hi,
    independent_Fraction_dot_equals_integer=True,
    diagnosis_is_observed_case_only=True,counterfactual_F32_primitive_proof=False))
  if not violations:raise ValueError("previous ACT violation not reproduced")
  numerical.append(dict(row_index=row_index,violations=violations))
 if any(WORK[k]!=v for k,v in {"exact_PRICE_first_layer_dot_products":896,"exact_PRICE_first_layer_scalar_products":688128,"integer_ceil_square_roots":224,"exact_PRICE_margin_tests":192}.items()):raise ValueError("complete fixed exact diagnostic work")
 if "torch" in sys.modules:raise ValueError("unexpected Torch import")
 for name,v in B.VERSIONS.items():
  if B.version(Path(name).lstat())!=v:raise ValueError("bound source changed")
 budget()
 return dict(schema="hepta.financial-price-two-layer-hybrid-bound.v1",status="PASS",rows=rows,
   current_correct=sum(r["current_correct"] for r in rows),
   target_unreachable=sum(r["two_layer_hybrid_family_target_unreachable"] for r in rows),
   certified_rows_currently_incorrect=all(not r["current_correct"] for r in rows if r["two_layer_hybrid_family_target_unreachable"]),
   actual_original_first4_observed_inside_all_boxes=all(r["actual_first4_all_inside_outer_box"] for r in rows),
   ACT_numerical_localization=numerical,work=WORK,source_controls=source_controls,ceil_controls=ceil_controls,
   family=dict(first_layer="arbitrary real first4 by768 delta in parent-relative .005 Frobenius ball; rank2/shared-row constraints relaxed",
    final_layer="arbitrary real1 by768 delta in its independent parent-relative .005 ball",
    LayerNorm_inputs="fixed actual originalF32 normalized vectors",first_layer_bias="original frozen bias",
    nonlinear_first4="exact real GELU; universal ReLU(t)-2/5 <= GELU(t) <= ReLU(t)",
    remaining764="fixed original storedF32 activations; explicit hybrid mathematical domain",
    global_coupled_profile="relaxed to independent per-layer balls; a certificate applies to their subset",
    cross_option_parameter_coupling="relaxed to independent preactivation intervals; no monotone-GELU assumption"),
   claim_boundary=dict(actual_F32_two_linear_counterfactual_certified=False,actual_original_norm_rounding_certified=False,
    passing_current_membership_is_not_global_F32_proof=True,no_train_or_DEV_or_future_quality_claim=True,
    cannot_conclude_entire_model_unrepairable=True,does_not_cover_encoder_LayerNorm_or_bias_edits=True),
   inputs=cfg,source_and_inputs_unchanged=True,production_adoption=False,broker_operations=0,
   CPU_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-WALL,NumPy=np.__version__)
if __name__=="__main__":
 if OUT.exists():raise SystemExit("existing scientific identity; reconcile without rerun")
 OUT.mkdir(mode=0o700);resource.setrlimit(resource.RLIMIT_CPU,(150,150))
 def alarm(_s,_f):raise TimeoutError("hard diagnostic wall budget")
 signal.signal(signal.SIGALRM,alarm);signal.alarm(210)
 try:
  result=main();budget();result.update(CPU_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-WALL)
 except BaseException as exc:result=dict(status="FAILED",error=type(exc).__name__,message=str(exc),traceback=traceback.format_exc(),work=WORK,partial_work_not_assumed_zero=True,CPU_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-WALL)
 receipt=save(OUT/"RESULT.json",result);signal.alarm(0)
 print(json.dumps(dict(status=result["status"],receipt=receipt,CPU_seconds=result["CPU_seconds"],wall_seconds=result["wall_seconds"],error=result.get("error"),message=result.get("message"))),flush=True)
 sys.exit(0 if result["status"]=="PASS" else 1)
