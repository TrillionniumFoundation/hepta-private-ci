"""Finite-event recursive utility and its adjoint, in double precision.

This differentiable reference uses a fixed observable graph. It does not
differentiate a quantizer, compile a policy, or invoke a model. Costs already
included at a leaf must not be charged again at an interior node.
"""
from dataclasses import dataclass
from math import exp, frexp, fsum, isfinite, ldexp, nextafter, inf
from typing import Mapping


@dataclass(frozen=True)
class Profile:
    alpha: float = 0.0
    beta: float = 0.0
    cubic: float = 0.0
    dt: float = 0.125

    def validate(self):
        if not isfinite(self.alpha) or not 0 <= self.alpha <= 0.5:
            raise ValueError("alpha must lie in [0, 1/2]")
        for x in (self.beta, self.cubic, self.dt):
            if not isfinite(x) or not 0 <= x <= 1e6:
                raise ValueError("bounded nonnegative numeric profile required")


@dataclass(frozen=True)
class LocalValue:
    value: float
    probabilities: tuple[float, ...]
    child_gradient: tuple[float, ...]
    weight_gradient: tuple[float, ...]
    logit_gradient: tuple[float, ...]
    profile_gradient: Mapping[str, float]
    mean: float
    variance: float
    implicit_residual: float


def softmax(logits):
    logits = tuple(float(x) for x in logits)
    if not logits or len(logits) > 512 or not all(isfinite(x) for x in logits):
        raise ValueError("one to 512 finite logits required")
    top = max(logits)
    unnormalized = tuple(exp(x - top) for x in logits)
    total = fsum(unnormalized)
    return tuple(x / total for x in unnormalized)


def _divide_by_product(numerator, left, right):
    if numerator == 0:
        return 0.0
    m, e = frexp(numerator)
    lm, le = frexp(left)
    rm, re = frexp(right)
    try:
        value = ldexp(m / (lm * rm), e - le - re)
    except OverflowError as error:
        raise ArithmeticError("weight derivative exceeds binary64 range") from error
    if not isfinite(value):
        raise ArithmeticError("nonfinite weight derivative")
    return value


def local_value(children, weights, profile=Profile()):
    """Return R and derivatives, including changes in the probability law.

    weights are normalized internally. weight_gradient differentiates these
    unnormalized nonnegative weights. logit_gradient differentiates logits
    whose softmax equals the returned probabilities. At zero weight the
    weight derivative denotes the one-sided feasible extension.
    """
    profile.validate()
    x, w = tuple(map(float, children)), tuple(map(float, weights))
    if not x or len(x) > 512 or len(x) != len(w):
        raise ValueError("matching one to 512 children and weights required")
    if not all(isfinite(v) and 0 <= v <= 1 for v in x):
        raise ValueError("child utilities must lie in [0, 1]")
    if not all(isfinite(v) and v >= 0 for v in w):
        raise ValueError("finite nonnegative weights required")
    try:
        total = fsum(w)
    except OverflowError as error:
        raise ValueError("weight mass exceeds binary64 range") from error
    if not isfinite(total) or total <= 0:
        raise ValueError("positive finite weight mass required")
    q = tuple(v / total for v in w)
    mean = fsum(p * v for p, v in zip(q, x))
    variance = fsum(p * (v - mean) ** 2 for p, v in zip(q, x))
    rhs = mean - profile.alpha * variance
    if not isfinite(rhs) or rhs < 0:
        raise ArithmeticError("invalid bounded mean-variance calculation")
    a, b = 1 + profile.dt * profile.beta, profile.dt * profile.cubic
    if rhs == 0:
        y = 0.0
    elif b == 0:
        y = rhs / a
    else:
        low, high = 0.0, rhs / a
        if high == 0:
            raise ArithmeticError("positive implicit root below binary64 range")
        def polynomial(point):
            return point * (a + b * point * point)
        if polynomial(high) < rhs:
            high = nextafter(high, inf)
        for _ in range(96):
            middle = low + (high - low) / 2
            if middle == low or middle == high:
                break
            observed = polynomial(middle)
            if observed == rhs:
                low = high = middle
                break
            if observed < rhs:
                low = middle
            else:
                high = middle
        y = min((low, high), key=lambda point: abs(polynomial(point) - rhs))
        if y == 0:
            raise ArithmeticError("positive implicit root not resolved in binary64")
    if rhs > 0 and y == 0:
        raise ArithmeticError("positive utility below binary64 range")
    slope = a + 3 * b * y * y
    child = tuple(p * (1 - 2 * profile.alpha * (v - mean)) / slope
                  for p, v in zip(q, x))
    influence = tuple(v - profile.alpha * v * v +
                      2 * profile.alpha * mean * v for v in x)
    center = fsum(p * v for p, v in zip(q, influence))
    normalized_weights = tuple(_divide_by_product(v - center, total, slope) for v in influence)
    logits = tuple(p * (v - center) / slope for p, v in zip(q, influence))
    parameters = {
        "alpha": -variance / slope,
        "beta": -profile.dt * y / slope,
        "cubic": -profile.dt * y ** 3 / slope,
        "dt": -(profile.beta * y + profile.cubic * y ** 3) / slope,
    }
    if not all(isfinite(v) for v in (y, *child, *normalized_weights, *logits, *parameters.values())):
        raise ArithmeticError("nonfinite utility derivative")
    return LocalValue(y, q, child, normalized_weights, logits, parameters,
                      mean, variance, a * y + b * y ** 3 - rhs)



# Fixed catalogue, full shared policy class; numerical proposals only.
import hashlib, importlib.metadata, io, json, math, os
from pathlib import Path
import resource, signal, stat, struct, sys, time, zipfile
from fractions import Fraction as F
START=time.monotonic()
SCHEMA="hepta.shared90-endpoint-repair.v1"
CHECKPOINT="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR="95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
FIXED={"bundle":[670503,"74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"],"seed":[209280,"44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0"],"independent_report":[22377,"160584df5ea1b0cc8cb3751e5775198a2aa6026c422ba422574e4005bdd31e91"],"independent_final":[471,"11063a6149bdf9790c0db082d4e17883b394532a7bb302cc6e14a9b55dad9d8c"],"seed_constructor":[7553,"4ca899ca19e1b60262e8ae6a46c2cb5cbcc6654412566fb0e08a57622bf9025c"],"accepted_root_normal":[11707,"d96a969ae5b3dd7b0ea414d736585eea81fc463eebd106b64129dce96a7a78fb"],"accepted_root_result":[66602,"c253c1f6f0567befa0845d8fafd3ccd7c3b111408fc31737178945b7a8e093d5"],"shared90_theory":[9024,"6dd266c9dc721937fd7040e2db328eb1d1d26454a23fd6f58801ca3848bcaf91"],"prior_source":[57897,"9f089a016a70e0a3dfba2e010ebb9612a6dd8aef5e48ad7126315bf0bf90702c"],"prior_input":[2848,"2fb1cbcedc6208ad9fa02be98fdd7f3082906cd0a533f309d361d75b8c9bf80f"],"prior_normal":[8308,"bb2ba01384401614bd00e65d64392fa63d2dc7ca514fccf41f0a8f4c53a901b9"],"prior_admission":[7100,"be43c95b22a2aefd72060ef9106804431d80b882c5cf09a788322ff47b5205a8"],"prior_gradient":[96049,"71a7e237cad936246dd438691ba6e8de952632d24cc635db58402f5927913db9"],"prior_trace":[299209,"15674a2454a3b78d9531792721e97ef656e1bece226c5915ea8d449a0e07834a"],"prior_candidates":[79724,"f05aec08afb29ae7270e571ef7323fe79a20fedd552ee9bcbfc71c581b55c1fb"],"prior_heads":[12420,"851c54499a4f94058f3624672fa49e20799000da82a03514597caab6f2da7600"],"prior_nodes":[411025,"22e4f431ab548b69cf77965444147506243f6cb4bf599eaf6569cd86a97d7193"],"prior_lift":[496357,"aa1ad750e839c242c964304ac47c2d08ff5cd0ab013fc62fa9b6ed5ac1c9b2f1"],"prior_result":[14275,"6cf9b948de062ef50a674dbb92d42795bd7695b82a6fee5c72cd8a99264d8ce7"],"prior_receipt":[2315,"395eabc09437686ce4af16d037ba13d90f48ac540855ff850531e4e9870b3182"],"prior_manifest":[1623,"bfcdd39a5b2a91b6b0c85fadab748adf9de489059009f95ae576ea838ce8593f"],"strict_normal":[10497,"5012bdfcc9ec413773de718760466143449d08c0599c6caaa0d7b85e92b1bd38"],"strict_result":[26878,"6ad69ebb490b26580f4371c2dfe88fd3a0c146b4a6a387e5e5070485fb237464"]}
Q=1<<32
MODES=("text","image","audio","video")
PROFILES={"mean":Profile(),"recursive_mean_variance":Profile(alpha=.25),
 "implicit_cubic_q8over9":Profile(alpha=.25,beta=1,cubic=.125,dt=.125)}
TRAIN=("mean","implicit_cubic_q8over9")
THREADS=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS")
OUTPUTS=("ADMISSION.json","GRADIENT_CHECK.json","TRACE.json","CANDIDATES.json","HEADS.f32le",
 "NODE_LAWS.json","LIFT_CHECK.json","RESULT.json","RECEIPT.json","STRICT_FOLLOWUP.json","MANIFEST.json")
COUNTS={"checks":0,"cohorts":0,"local_float_calls":0,"SLSQP_entered":0,"SLSQP_returned":0,
 "objective_calls":0,"constraint_calls":0,"callbacks":0,"gradient_records":0,
 "head_forward_calls":0,"head_node_evaluations":0,"exported_heads":0,"RNE32_calls":0,
 "exact_lift_action_checks":0,"F32_domain_checks":0,"endpoint_menu_cases":0,
 "reference_pairs":0,"scalar_reference_cohorts":0,"scalar_local_value_elements":0,
 "batch_local_calls":0,"batch_local_value_elements":0,"batch_bisection_sweeps":0,
 "batch_midpoint_polynomial_elements":0,"batch_active_midpoint_tests":0,
 "Torch_actual_forward_calls":0,"encoder_decoder_backbone_calls":0,"exact_R_calls":0,"project_imports":0}
READS,FILES,TRACES,CANDIDATES,NODE_RECORDS,LIFT_RECORDS,HEAD_BODIES={},[],[],[],[],[],[]
OBSERVED={}
ACTIVE_PHASE=None
CAMPAIGNS=[]
COUNTS.update({"origin_head_checks":0,"repair_rounds":0,"repair_trial_slots":0})
SCALAR_LOCAL_ROWS=[]
UNSEALED=False

BASE_ROLES=["bundle","seed","independent_report","independent_final","seed_constructor","accepted_root_normal","accepted_root_result","shared90_theory"]
PRIOR_OUTPUTS=["ADMISSION.json","GRADIENT_CHECK.json","TRACE.json","CANDIDATES.json","HEADS.f32le","NODE_LAWS.json","LIFT_CHECK.json","RESULT.json","RECEIPT.json","MANIFEST.json"]
PRIOR_ROLES=["prior_admission","prior_gradient","prior_trace","prior_candidates","prior_heads","prior_nodes","prior_lift","prior_result","prior_receipt","prior_manifest"]
ORIGIN_HEADS={"mean":[1,"0d444db2300daead73c0b10c98e0d48ad6726da479e3ec2eafa6e8ec05555442"],"implicit_cubic_q8over9":[14,"2956eba92d32f657e3115d11195dfe1c939a8fc6d53c8d4a765489f8c77fdfb5"]}
ETA=F(1,1<<20)
DOMAIN_RESERVE=F(1,1<<36)
STEP=F(1,8)
RADIUS=F(1,4)
INNER_RADIUS=RADIUS-F(1,1<<16)
MENU=json.loads("{\"kind\":\"symmetric_fixed_full_endpoint_postprocessing\",\"original_training_reruns\":0,\"original_training_initial_equal\":true,\"origin_full_head_indices\":[1,14],\"order\":[\"mean\",\"implicit_cubic_q8over9\"],\"rounds_each\":3,\"QP_each\":{\"method\":\"SLSQP\",\"maxiter\":64,\"ftol\":1e-14,\"initial\":\"zero_correction90\",\"objective\":\"0.5*sum(d_j^2)\",\"quality_derivative_profile\":\"mean_for_both\",\"objective_wrapper_cap\":256,\"constraint_wrapper_cap\":512,\"callback_cap\":64},\"eta\":[\"1\",\"1048576\"],\"domain_reserve\":[\"1\",\"68719476736\"],\"step_inf\":[\"1\",\"8\"],\"origin_radius_inf\":[\"1\",\"4\"],\"origin_inner_radius_inf\":[\"16383\",\"65536\"],\"trial_step_fractions\":[[1,1],[1,2],[1,4],[1,8],[1,16],[1,32],[1,64]],\"trial_arithmetic\":\"exact Fraction(current90)+lambda*Fraction.from_float(correction90)\",\"all_trials_evaluated_including_duplicate_or_failed_QP_zero_steps\":true,\"carry\":\"minimum post-RNE guard deficit; tied deficit maximum own objective; exact ties retain earlier/current\",\"carry_Armijo_factor\":\"1-lambda/4; if current deficit zero require trial deficit zero\",\"each_objective_CPU_seconds\":8,\"each_objective_wall_seconds\":12,\"profiles\":[\"mean\",\"recursive_mean_variance\",\"implicit_cubic_q8over9\"],\"families\":\"A/B: original mean+21mean repairs+seed; C: original NDU+21NDU repairs+seed\",\"acceptance\":\"original32 kappa and24 delta+gamma, no tolerance relaxation\",\"strict_state\":\"pending independent final F32 real-law certification\"}")

class Invalid(Exception):pass
class Limited(Exception):pass

def need(ok,label):
 COUNTS["checks"]+=1
 if not ok:raise Invalid(label)

def work(seal=False):
 if time.process_time()>(28 if seal else 25) or time.monotonic()-START>(43 if seal else 40):raise Limited("time")
 if ACTIVE_PHASE is not None and not seal:
  if time.process_time()-ACTIVE_PHASE["cpu0"]>8 or time.monotonic()-ACTIVE_PHASE["wall0"]>12:raise Limited("equal_per_objective_budget")
 caps={"SLSQP_entered":6,"SLSQP_returned":6,"cohorts":900,"local_float_calls":57600,"objective_calls":1536,"constraint_calls":3072,
       "callbacks":384,"head_forward_calls":900,"head_node_evaluations":64800,
       "exported_heads":42,"RNE32_calls":4830,"exact_lift_action_checks":210,
       "F32_domain_checks":4830,"endpoint_menu_cases":0,"origin_head_checks":2,"repair_rounds":6,"repair_trial_slots":42,"gradient_records":8,
       "reference_pairs":6,"scalar_reference_cohorts":6,"scalar_local_value_elements":384,
       "batch_local_calls":1800,"batch_local_value_elements":57600,"batch_bisection_sweeps":172800,
       "batch_midpoint_polynomial_elements":5529600,"batch_active_midpoint_tests":5529600}
 if any(COUNTS[k]>v for k,v in caps.items()):raise Limited("work_cap")

def bound(x):
 need(isinstance(x,F) and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=8192,"rational_bits")
 return x

def rat(p):
 need(type(p)is list and len(p)==2 and all(type(v)is str and len(v)<=2500 for v in p),"rational_pair")
 n,d=map(int,p);need(d>0,"positive_denominator");x=bound(F(n,d))
 need([str(x.numerator),str(x.denominator)]==p,"canonical_rational")
 return x

def pair(x):bound(x);return [str(x.numerator),str(x.denominator)]
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def parse(raw):
 def unique(rows):
  out={}
  for k,v in rows:need(k not in out,"duplicate_key");out[k]=v
  return out
 return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(Invalid(x)))

def read_pin(role,pin):
 work();need(type(pin)is dict and set(pin)=={"path","bytes","sha256"},"pin_fields")
 p=Path(pin["path"]);need(p.is_absolute() and ".." not in p.parts and not any(q.is_symlink() for q in (p,*p.parents)),"absolute_nofollow")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  before=os.fstat(f.fileno());need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size==pin["bytes"]<=2<<20,"regular_bound")
  raw=f.read(pin["bytes"]+1);after=os.fstat(f.fileno())
 final=p.stat(follow_symlinks=False)
 need(all(getattr(before,k)==getattr(after,k)==getattr(final,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable_input")
 need(len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"input_identity")
 READS[role]={"pin":pin,"raw":raw};return raw

def publish(directory,name,value,binary=False):
 global UNSEALED
 work(True);raw=value if binary else canonical(value)
 need(type(raw)is bytes and name in OUTPUTS and name not in {x["name"] for x in FILES},"fresh_output")
 need(len(raw)<=1<<20 and sum(x["bytes"] for x in FILES)+len(raw)<=4<<20,"output_budget")
 UNSEALED=True
 with (directory/name).open("xb") as f:need(f.write(raw)==len(raw),"full_write");f.flush();os.fsync(f.fileno())
 need((directory/name).read_bytes()==raw,"full_output_readback")
 FILES.append({"name":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
 "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()});UNSEALED=False

def finite_words(text,length):
 need(type(text)is str and len(text)==8*length,"F32 byte-word length");raw=bytes.fromhex(text)
 need(all((int.from_bytes(raw[4*i:4*i+4],"little")>>23)&255!=255 for i in range(length)),"finite F32 bit patterns")
 return raw

def decode_word(word):
 sign=-1 if word>>31 else 1;e=(word>>23)&255;m=word&((1<<23)-1)
 need(e!=255,"finite represented F32")
 if e:m+=1<<23;e-=150
 else:e=-149
 return bound(sign*(F(m<<e) if e>=0 else F(m,1<<(-e))))

def stage(q):
 need(len(q)==5 and sum(q)==1 and min(q)>F(1,16),"seed_stage_simplex")
 p=[(16*x-1)/11 for x in q];need(sum(p)==1 and max(p)<=15*min(p),"seed_only_P15")
 return p

def physical_law(q):
 need(len(q)==9 and all(len(r)==5 for r in q),"all_nine_node_laws")
 out=[q[0][4]]
 for i in range(1,73):
  n,j=1+(i-1)//9,(i-1)%9;a,b=(n-1)//2,4 if j==0 else (j-1)//2
  out.append(q[0][a]*q[n][b]/(2 if j==0 else 4))
 return out
def catalogue(raw):
 expected={"INPUT_CONTRACT.json","audit.json","controller.json","mapping.json","policy_original.f32le","checkpoint.layout.json",
           "neural_media_model.original.py","neural_media_tree.original.py"}|{"tree_%02d.json"%c for c in range(8)}
 with zipfile.ZipFile(io.BytesIO(raw)) as archive:
  entries=archive.infolist()
  need(len(entries)==16 and {r.filename for r in entries}==expected and sum(r.file_size for r in entries)==2903455,
       "complete original archive")
  need(all(not r.is_dir() and not r.flag_bits&1 and r.file_size<=2<<20 and stat.S_IFMT(r.external_attr>>16)==stat.S_IFREG
           for r in entries),"bounded original members")
  members={r.filename:archive.read(r) for r in entries}
 need(b"torch.softmax(1.5 * torch.tanh" in members["neural_media_model.original.py"],"original latent logit multiplier is 1.5")
 contract=parse(members["INPUT_CONTRACT.json"])
 need(contract["current_checkpoint"]==CHECKPOINT and contract["floor_checkpoint"]==FLOOR and contract["training_only"] is True and
      contract["development_used"] is False and set(contract["original_files"])==expected-{"INPUT_CONTRACT.json"},"original contract")
 for name,pin in contract["original_files"].items():
  need(len(members[name])==pin["bytes"] and hashlib.sha256(members[name]).hexdigest()==pin["sha256"],"whole member "+name)
 mapping=parse(members["mapping.json"]);control=parse(members["controller.json"])
 need(mapping["Q"]==Q and rat(mapping["global_context_probability"])==F(1,8) and len(mapping["leaves"])==584,
      "fixed Q32 and context prior")
 need(control["generator_checkpoint_sha256"]==CHECKPOINT and control["original_floor_checkpoint_sha256"]==FLOOR,"original checkpoints")
 floors={};seen={};problems=[];one=bytes.fromhex("0000803f");zero=bytes(4);half=bytes.fromhex("0000003f")
 for r in mapping["greater_equal_inequalities"]:
  if r["kind"]=="quality":
   key=(r["context"],r["modality"]);need(key not in floors,"unique original floor");floors[key]=rat(r["rhs"])
 need(set(floors)=={(c,m) for c in range(8) for m in range(4)},"all original32 floors")
 for c in range(8):
  work();tree=parse(members["tree_%02d.json"%c]);nodes=tree["policy_nodes"]
  need(len(nodes)==9 and len(tree["leaves"])==73 and len(tree["payloads"])==76 and len(tree["first_branches"])==8 and
       tree["all_canonical_paths_constructed"] is True and tree["integer_total"]==1024 and tree["failure_probability_count"]==0,"whole physical tree")
  root=finite_words(nodes[0]["state_f32_hex"],16);key=(len(root).to_bytes(8,"big")+root+(16).to_bytes(8,"big")+one*4).hex()
  public=control["domains"]["public_history"][key]["observations"];feature=control["domains"]["actor_feature"][key]["observations"]
  need(len(public)==len(feature)==9 and public[0]==key,"fixed public observation list")
  states=[];feature_rows=[]
  for n,node in enumerate(nodes):
   state=finite_words(node["state_f32_hex"],16);budget=one+zero if n==0 else half+half
   packed=state+budget+one*4
   h=tuple(struct.unpack("<16f",state));need(all(math.isfinite(x) and abs(x)<=1 for x in h),"bounded saved h")
   states.append(h);feature_rows.append(tuple(struct.unpack("<22f",packed)))
   need(node["remaining_refines"]==(2 if n==0 else 1) and node["legal_actions"]==list(range(5)) and
        node["completed_modalities"]==[True]*4 and feature[n]==packed.hex(),"exact node features without float math")
   need(hashlib.sha256(bytes.fromhex(public[n])).hexdigest()==node["public_history_sha256"],"public hash")
   signature=(state.hex(),2 if n==0 else 1,feature[n]);need(seen.setdefault(public[n],signature)==signature,"public alias binding")
  grouped={}
  for n,branch in enumerate(tree["first_branches"],1):
   need(branch["first_action"]==(n-1)//2 and branch["stop_leaf"]==1+9*(n-1) and
        branch["refine_leaves"]==[[2+9*(n-1)+2*a,3+9*(n-1)+2*a] for a in range(4)] and
        branch["public_key"]==nodes[n]["public_history_sha256"],"original branch partition")
   grouped.setdefault(public[n],[]).extend(range(1+9*(n-1),1+9*n))
  groups=list(grouped.values());need(len(groups)==7 and sorted(i for g in groups for i in g)==list(range(1,73)),"original seven public groups")
  phi=[];quality=[];leaf_maps=[];integer_total=0
  for i,leaf in enumerate(tree["leaves"]):
   if i==0:path,depth,column,chance=["STOP"],0,45*c+4,F(1)
   else:
    n,j=1+(i-1)//9,(i-1)%9;a=(n-1)//2;sgn=-1 if (n-1)%2==0 else 1
    action=4 if j==0 else (j-1)//2
    path=[a,sgn,"STOP"] if j==0 else [a,sgn,action,(-1 if (j-1)%2==0 else 1)]
    depth=1 if j==0 else 2;column=45*c+5*n+action;chance=F(1) if j==0 else F(1,2)
   need(leaf["path"]==path and leaf["depth"]==depth and leaf["structural_complete"] is True and
        leaf["terminal_status"]=="complete" and type(leaf["count"])is int and leaf["count"]>0,"physical leaf")
   integer_total+=leaf["count"];ids=leaf["payload_ids"]
   need(len(ids)==4 and all(type(j)is int and 0<=j<76 for j in ids),"four physical payloads")
   payloads=[tree["payloads"][j] for j in ids];values=[rat(p["quality"]) for p in payloads]
   need([p["mode"] for p in payloads]==list(MODES) and all(p["structural_complete"] is True for p in payloads) and
        all(0<=q<=1 for q in values),"physical quality support")
   record=mapping["leaves"][73*c+i];payoff=leaf["reward_q32_raw"];reward=sum(values)/8+min(values)/2-F((10,15,19)[depth],64)
   need(type(payoff)is int and 0<=payoff<=Q and rat(leaf["reward"])==reward and abs(F(payoff,Q)-reward)<=F(1,2*Q),"original Q32 payoff")
   need(record["context"]==c and record["leaf"]==i and record["path"]==path and record["variable"]==column and
        rat(record["chance"])==chance and [rat(x) for x in record["quality"]]==values and record["reward_q32_raw"]==payoff,"original mapped leaf")
   phi.append(F(payoff,Q));quality.append(values);leaf_maps.append((column,chance))
  need(integer_total==1024,"complete saved law count")
  scales=[max(q[m] for q in quality)-min(q[m] for q in quality) for m in range(4)]
  kappa=[floors[c,m] for m in range(4)]
  need(scales[0]==0 and all(s>0 for s in scales[1:]) and quality[0][0]==kappa[0],"text constant and active supports")
  problems.append({"context":c,"phi":phi,"quality":quality,"groups":groups,"leaves":leaf_maps,"kappa":kappa,"scales":scales,"states":states,"feature_rows":feature_rows})
 need(len(seen)==64,"same public alias count")
 OBSERVED["catalogue"]={"contexts":8,"leaves":584,"public_groups":56,"original_quality_rows":32,"binary64_model_calls":0}
 layout=parse(members["checkpoint.layout.json"])
 need(layout["sha256"]==CHECKPOINT and layout["parameters"]==827123,"checkpoint layout identity")
 policy=[r for r in layout["layout"] if r["name"] in ("policy_w","policy_b")]
 need(policy==[{"bytes":440,"name":"policy_w","offset":57088,"shape":[5,22]},
               {"bytes":20,"name":"policy_b","offset":57528,"shape":[5]}],"original 115 word layout")
 return problems,mapping,policy


def admit(spec):
 need(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_NUMERIC_PROPOSALS_NOT_A_LOWER_CERTIFICATE","frozen_dispatch")
 need(set(spec["files"])==set(FIXED) and spec["selected_index"]==3,"fixed_input_roles")
 raw={k:read_pin(k,p) for k,p in spec["files"].items()};need(sum(map(len,raw.values()))<=6<<20,"joint_inputs")
 for k,(n,h) in FIXED.items():need(len(raw[k])==n and hashlib.sha256(raw[k]).hexdigest()==h,"fixed_"+k)
 seed=parse(raw["seed"])["records"][3];report=parse(raw["independent_report"]);final=parse(raw["independent_final"])
 need(report["selected_index"]==3 and final["passed"] is True and final["exit_code"]==0,"independent_seed_witness")
 need(seed["original_floor_feasible"] is True and seed["exact_binary64_margin_feasible"] is True,"original_real_seed")
 q0=[[rat(x) for x in seed[k+"_q"]] for k in ("root","child")]
 for q in q0:stage(q)
 tau=rat(seed["tau"]);need(tau>0,"positive_original_tau");gamma=tau/16;delta=F.from_float(1e-10)
 original_seed_law=physical_law([q0[0]]+[q0[1]]*8)
 need(sum(original_seed_law)==1 and min(original_seed_law)>0,"original_stage_seed_complete_law")
 problems,mapping,layout=catalogue(raw["bundle"])
 for c,p in enumerate(problems):
  p["phi_float"]=[float(x) for x in p["phi"]]
  p["normalized"]=[[float((q[m]-p["kappa"][m])/p["scales"][m]) for m in (1,2,3)] for q in p["quality"]]
  for m in range(4):
   margin=sum(original_seed_law[i]*p["quality"][i][m] for i in range(73))-p["kappa"][m]
   need(margin==rat(seed["all_32_original_quality_margins"][4*c+m]) and margin>=0,"seed_direct_original_quality")
   if m:
    need(margin/p["scales"][m]==rat(seed["all_24_normalized_margins"][3*c+m-1]),"seed_normalized_quality")
    need(margin/p["scales"][m]-delta/p["scales"][m]-gamma>0,"seed_same_delta_gamma")
 constructor=parse(raw["seed_constructor"])
 need(constructor["selected_index"]==3 and constructor["origin_candidates_sha256"]==FIXED["seed"][1] and
      constructor["base_checkpoint_sha256"]==CHECKPOINT and constructor["root_q"]==seed["root_q"] and
      constructor["child_q"]==seed["child_q"] and constructor["selected_tau"]==seed["tau"],"constructor exact seed provenance")
 initial=[[0.0]*18 for a in range(5)]
 for stage_index,label in enumerate(("root","child")):
  words=constructor[label+"_binary64_trace"]["preactivation_f64_le_hex"]
  need(len(words)==5 and all(type(w)is str and len(w)==16 for w in words),"saved seed preactivation words")
  for a,word in enumerate(words):
   value=struct.unpack("<d",bytes.fromhex(word))[0]
   need(math.isfinite(value) and abs(value)<2,"finite saved seed preactivation")
   initial[a][16+stage_index]=value
 initial=[v for row in initial for v in row]
 need(domain_exact([F.from_float(x) for x in initial]),"seed full class domain")
 normal=parse(raw["accepted_root_normal"]);previous=parse(raw["accepted_root_result"])
 need(normal["state"]=="NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" and
      normal["terminal"]["exit_code"]==0 and normal["all_manifest_bytes_verified"] is True,"accepted prior root terminal")
 artifact=[x for x in normal["artifacts"] if x["name"]=="RESULT.json"]
 need(len(artifact)==1 and artifact[0]["bytes"]==len(raw["accepted_root_result"]) and
      artifact[0]["sha256"]==FIXED["accepted_root_result"][1],"prior result normal binding")
 need(previous["exit_code"]==0 and previous["original_NDU_global_optimum_proved"] is False,"prior remains not global optimal")
 return {"problems":problems,"q0":q0,"tau":tau,"gamma":gamma,"delta":delta,"initial":initial,"layout":layout,
         "accepted_root_summary":normal["profile_summary"],"original_seed_label":"index3_exact_real",
         "original_seed_main_numeric_reference":0.6196145336001708,
         "prior_v3_main_numeric_reference":0.6269311477944751,
         "Hamilton16_numeric_reference":0.5935079128068688}

def domain_exact(theta):
 need(len(theta)==90 and all(isinstance(x,F) for x in theta),"ninety exact coefficients")
 for a in range(5):
  row=theta[18*a:18*a+18];x,y=row[16:18]
  if any(abs(v)>4 for v in row[:16]) or abs(x)>24 or abs(2*y-x)>24 or abs(x-y)>4:return False
 return True

def radial_domain_repair(theta):
 # The zero point is interior. Only repairs numerical violations of the original domain.
 need(len(theta)==90 and all(math.isfinite(x) for x in theta),"finite raw endpoint")
 exact=[F.from_float(x) for x in theta];scale=F(1)
 for a in range(5):
  row=exact[18*a:18*a+18];x,y=row[16:18]
  for v,c in [(v,F(4)) for v in row[:16]]+[(x,F(24)),(2*y-x,F(24)),(x-y,F(4))]:
   if abs(v)>c:scale=min(scale,c/abs(v))
 if scale<1:scale*=F((1<<40)-1,1<<40)
 result=[bound(scale*x) for x in exact];need(domain_exact(result),"repaired original ninety domain")
 return result,scale

def prepare_numeric(problem,np):
 for p in problem["problems"]:
  p["states_np"]=np.array(p["states"],dtype=np.float64)
  p["normalized_np"]=np.array(p["normalized"],dtype=np.float64)
 problem["states_np"]=np.array([h for p in problem["problems"] for h in p["states"]],dtype=np.float64)
 problem["features_np"]=np.array([h for p in problem["problems"] for h in p["feature_rows"]],dtype=np.float64)
 problem["root_selector"]=np.array([n%9==0 for n in range(72)])
 problem["guard_offset"]=np.array([[float(problem["gamma"]+problem["delta"]/p["scales"][m]) for m in (1,2,3)]
                                  for p in problem["problems"]],dtype=np.float64)

def numeric_head(theta,problem,np,full115=None):
 work();COUNTS["head_forward_calls"]+=1;COUNTS["head_node_evaluations"]+=72;work()
 if full115 is None:
  need(len(theta)==90 and all(math.isfinite(float(x)) and abs(float(x))<=32 for x in theta),"bounded numeric ninety vector")
  w=np.array(theta,dtype=np.float64).reshape(5,18)
  t=problem["states_np"]@w[:,:16].T
  t+=np.where(problem["root_selector"][:,None],w[:,16][None,:],w[:,17][None,:])
 else:
  need(len(full115)==115 and all(math.isfinite(float(x)) and abs(float(x))<=4 for x in full115),"decoded original F32 full vector")
  w=np.array(full115[:110],dtype=np.float64).reshape(5,22)
  t=problem["features_np"]@w.T+np.array(full115[110:],dtype=np.float64)[None,:]
 h=np.tanh(t);logits=1.5*h;expo=np.exp(logits-np.max(logits,axis=1,keepdims=True))
 p=expo/np.sum(expo,axis=1,keepdims=True);q=(1+11*p)/16
 need(bool(np.isfinite(q).all()) and bool((q>1/16).all()) and
      float(np.max(np.abs(np.sum(q,axis=1)-1)))<=1e-12,"all72 numeric node laws")
 return {"tanh":h.reshape(8,9,5),"p":p.reshape(8,9,5),"q":q.reshape(8,9,5)}

def recursive_float(problem,mu,profile):
 phi=problem["phi_float"]
 inner=[local_value([phi[i] for i in g],[mu[i] for i in g],profile) for g in problem["groups"]]
 outer=local_value([phi[0]]+[x.value for x in inner],[mu[0]]+[math.fsum(mu[i] for i in g) for g in problem["groups"]],profile)
 sensitivity=[outer.weight_gradient[0]]+[0.0]*72
 for k,g in enumerate(problem["groups"]):
  for j,i in enumerate(g):
   sensitivity[i]=outer.weight_gradient[k+1]+outer.child_gradient[k+1]*inner[k].weight_gradient[j]
 SCALAR_LOCAL_ROWS.append([x.value for x in inner]+[outer.value])
 COUNTS["scalar_local_value_elements"]+=8;COUNTS["local_float_calls"]+=8
 return outer.value,sensitivity,max([abs(outer.implicit_residual)]+[abs(x.implicit_residual) for x in inner])

def hexagon_numeric(theta):
 values=[];jac=[]
 for a in range(5):
  i,j=18*a+16,18*a+17;x,y=theta[i],theta[j]
  for cx,cy,b in ((1,0,24),(-1,0,24),(-1,2,24),(1,-2,24),(1,-1,4),(-1,1,4)):
   values.append(float(b-cx*x-cy*y));row=[0.0]*90;row[i]=-float(cx);row[j]=-float(cy);jac.append(row)
 return values,jac

def scalar_reference(theta,name,problem,np):
 COUNTS["scalar_reference_cohorts"]+=1;local_start=len(SCALAR_LOCAL_ROWS)
 work();COUNTS["cohorts"]+=1;head=numeric_head(theta,problem,np)
 gradient=np.zeros(90,dtype=np.float64);values=[];quality=[];jac=[];residual=0.0
 for c,data in enumerate(problem["problems"]):
  q=head["q"][c];mu=physical_law(q)
  need(all(math.isfinite(float(v)) and v>0 for v in mu) and abs(math.fsum(mu)-1)<1e-12,"physical numeric law")
  value,sens,error=recursive_float(data,mu,PROFILES[name]);values.append(value);residual=max(residual,error)
  influence=np.vstack((np.array(sens,dtype=np.float64),data["normalized_np"].T))
  G=np.zeros((4,9,5),dtype=np.float64);G[:,0,4]=influence[:,0]
  for i in range(1,73):
   n,j=1+(i-1)//9,(i-1)%9;a,b=(n-1)//2,4 if j==0 else (j-1)//2;chance=.5 if j==0 else .25
   G[:,0,a]+=influence[:,i]*q[n,b]*chance
   G[:,n,b]+=influence[:,i]*q[0,a]*chance
  p=head["p"][c];tt=head["tanh"][c]
  D=(33/32)*(1-tt*tt)[None,:,:]*p[None,:,:]*(G-np.sum(G*p[None,:,:],axis=2,keepdims=True))
  rows=[]
  for k in range(4):
   dw=D[k].T@data["states_np"]
   rows.append(np.column_stack((dw,D[k,0,:],np.sum(D[k,1:,:],axis=0))).reshape(90))
  gradient+=rows[0]/8
  margins=np.array(mu,dtype=np.float64)@data["normalized_np"]-problem["guard_offset"][c]
  quality.extend(float(x) for x in margins);jac.extend(row.tolist() for row in rows[1:])
 h,hj=hexagon_numeric(theta);quality+=h;jac+=hj
 need(len(quality)==len(jac)==54 and bool(np.isfinite(gradient).all()) and
      all(math.isfinite(x) for x in values+quality),"finite54 constraints and gradient")
 return {"value":math.fsum(values)/8,"gradient":gradient.tolist(),"constraints":quality,"jac":jac,"residual":residual,"local_values":SCALAR_LOCAL_ROWS[local_start:]}


def prepare_batch(problem,np):
 # Fixed complete physical graph: row0 STOP, remaining72 leaves have two nonzero q derivatives.
 parent=[4];node=[0];action=[4];chance=[1.0]
 for i in range(1,73):
  n,j=1+(i-1)//9,(i-1)%9
  parent.append((n-1)//2);node.append(n);action.append(4 if j==0 else (j-1)//2);chance.append(.5 if j==0 else .25)
 problem["leaf_parent"]=np.array(parent,dtype=np.int64)
 problem["leaf_node"]=np.array(node,dtype=np.int64)
 problem["leaf_action"]=np.array(action,dtype=np.int64)
 problem["leaf_chance"]=np.array(chance,dtype=np.float64)
 problem["leaf_child_column"]=5*problem["leaf_node"]+problem["leaf_action"]
 problem["context_index"]=np.arange(8,dtype=np.int64)[:,None]
 problem["leaf_index"]=np.arange(73,dtype=np.int64)[None,:]
 problem["states_batch"]=np.array([p["states"] for p in problem["problems"]],dtype=np.float64)
 problem["normalized_batch"]=np.array([p["normalized"] for p in problem["problems"]],dtype=np.float64)
 problem["centered_quality_batch"]=np.array([[[float(q[m]-p["kappa"][m]) for m in range(4)] for q in p["quality"]]
                                           for p in problem["problems"]],dtype=np.float64)
 phi=np.array([p["phi_float"] for p in problem["problems"]],dtype=np.float64)
 gather=np.zeros((56,18),dtype=np.int64);mask=np.zeros((56,18),dtype=np.float64)
 leaf_group=np.zeros((8,72),dtype=np.int64);leaf_slot=np.zeros((8,72),dtype=np.int64)
 for c,p in enumerate(problem["problems"]):
  need(sorted(map(len,p["groups"]))==[9]*6+[18],"same seven original complete groups")
  for g,group in enumerate(p["groups"]):
   row=7*c+g
   for j,i in enumerate(group):
    gather[row,j]=73*c+i;mask[row,j]=1.0;leaf_group[c,i-1]=row;leaf_slot[c,i-1]=j
 problem["group_gather"]=gather;problem["group_mask"]=mask
 problem["group_phi"]=phi.reshape(584)[gather]*mask
 problem["root_stop_phi"]=phi[:,0]
 problem["leaf_group_global"]=leaf_group;problem["leaf_slot"]=leaf_slot
 problem["leaf_root_group"]=leaf_group%7+1

def batch_law_and_jacobian(q,problem,np,jacobian=True):
 parent=problem["leaf_parent"];node=problem["leaf_node"];action=problem["leaf_action"];chance=problem["leaf_chance"]
 root=q[:,0,parent];child=q[:,node,action].copy();child[:,0]=1.0
 mu=root*child*chance[None,:]
 need(bool(np.isfinite(mu).all()) and bool((mu>0).all()) and
      float(np.max(np.abs(np.sum(mu,axis=1)-1)))<=1e-12,"all8 complete numerical physical laws")
 if not jacobian:return mu,None
 dr=child*chance[None,:];dc=root*chance[None,:];dc[:,0]=0.0
 J=np.zeros((8,73,45),dtype=np.float64)
 J[problem["context_index"],problem["leaf_index"],parent[None,:]]=dr
 J[problem["context_index"],problem["leaf_index"],problem["leaf_child_column"][None,:]]+=dc
 return mu,J

def batch_local(children,weights,profile,np):
 # Same real formulas and bisection as local_value; NumPy reductions have a different float order.
 work();x=np.asarray(children,dtype=np.float64);w=np.asarray(weights,dtype=np.float64)
 need(x.ndim==2 and x.shape==w.shape and x.shape[0] in (8,56) and x.shape[1] in (8,18),"fixed batched local shapes")
 need(bool(np.isfinite(x).all()) and bool(np.isfinite(w).all()) and bool(((x>=0)&(x<=1)).all()) and bool((w>=0).all()),"batched local domain")
 n=x.shape[0];COUNTS["batch_local_calls"]+=1;COUNTS["batch_local_value_elements"]+=n;COUNTS["local_float_calls"]+=n
 total=np.sum(w,axis=1)
 need(bool((total>0).all()) and bool(np.isfinite(total).all()),"positive batched weight totals")
 q=w/total[:,None];mean=np.sum(q*x,axis=1);variance=np.sum(q*(x-mean[:,None])**2,axis=1)
 rhs=mean-profile.alpha*variance
 need(bool(np.isfinite(rhs).all()) and bool((rhs>=0).all()),"batched nonnegative rhs")
 a,b=1+profile.dt*profile.beta,profile.dt*profile.cubic
 if b==0:
  y=rhs/a
 else:
  low=np.zeros(n,dtype=np.float64);high=rhs/a
  need(not bool(((rhs>0)&(high==0)).any()),"batched positive root not underflowed")
  high=np.where(high*(a+b*high*high)<rhs,np.nextafter(high,np.inf),high)
  active=rhs>0
  for unused in range(96):
   if not bool(active.any()):break
   middle=low+(high-low)/2;stopped=(middle==low)|(middle==high);take=active&~stopped
   observed=middle*(a+b*middle*middle)
   COUNTS["batch_bisection_sweeps"]+=1;COUNTS["batch_midpoint_polynomial_elements"]+=n
   COUNTS["batch_active_midpoint_tests"]+=int(np.count_nonzero(take))
   equal=observed==rhs
   low=np.where(take&((observed<rhs)|equal),middle,low)
   high=np.where(take&((observed>rhs)|equal),middle,high)
   active=take&~equal
  need(not bool(active.any()),"same96 bisection menu resolved every batched lane")
  lp=low*(a+b*low*low);hp=high*(a+b*high*high)
  y=np.where(np.abs(lp-rhs)<=np.abs(hp-rhs),low,high)
 need(not bool(((rhs>0)&(y==0)).any()) and bool(np.isfinite(y).all()),"finite nonzero batched roots")
 slope=a+3*b*y*y
 child=q*(1-2*profile.alpha*(x-mean[:,None]))/slope[:,None]
 influence=x-profile.alpha*x*x+2*profile.alpha*mean[:,None]*x
 center=np.sum(q*influence,axis=1)
 denominator=total*slope
 need(bool((denominator>=2**-20).all()) and bool((denominator<=2).all()),"safe bounded direct derivative denominators")
 weight=(influence-center[:,None])/denominator[:,None]
 residual=a*y+b*y**3-rhs
 need(bool(np.isfinite(child).all()) and bool(np.isfinite(weight).all()) and bool(np.isfinite(residual).all()),"finite batched adjoints")
 return {"value":y,"child_gradient":child,"weight_gradient":weight,"max_residual":float(np.max(np.abs(residual))),"total":total}

def batch_recursive(mu,name,problem,np):
 grouped=mu.reshape(584)[problem["group_gather"]]*problem["group_mask"]
 inner=batch_local(problem["group_phi"],grouped,PROFILES[name],np)
 root_x=np.column_stack((problem["root_stop_phi"],inner["value"].reshape(8,7)))
 root_w=np.column_stack((mu[:,0],inner["total"].reshape(8,7)))
 outer=batch_local(root_x,root_w,PROFILES[name],np)
 sensitivity=np.empty((8,73),dtype=np.float64);sensitivity[:,0]=outer["weight_gradient"][:,0]
 rg=problem["leaf_root_group"];ci=problem["context_index"]
 sensitivity[:,1:]=outer["weight_gradient"][ci,rg]+outer["child_gradient"][ci,rg]*inner["weight_gradient"][problem["leaf_group_global"],problem["leaf_slot"]]
 return {"roots":outer["value"],"sensitivity":sensitivity,
         "residual":max(inner["max_residual"],outer["max_residual"]),
         "local_values":np.column_stack((inner["value"].reshape(8,7),outer["value"]))}

def evaluate_theta(theta,name,problem,np):
 work();COUNTS["cohorts"]+=1;head=numeric_head(theta,problem,np)
 mu,J=batch_law_and_jacobian(head["q"],problem,np)
 value=batch_recursive(mu,name,problem,np)
 influence=np.concatenate((value["sensitivity"][:,None,:],problem["normalized_batch"].transpose(0,2,1)),axis=1)
 G=np.matmul(influence,J).reshape(8,4,9,5)
 p=head["p"];tt=head["tanh"]
 D=(33/32)*(1-tt*tt)[:,None,:,:]*p[:,None,:,:]*(G-np.sum(G*p[:,None,:,:],axis=3,keepdims=True))
 dw=np.matmul(D.transpose(0,1,3,2),problem["states_batch"][:,None,:,:])
 rows=np.concatenate((dw,D[:,:,0,:,None],np.sum(D[:,:,1:,:],axis=2)[:,:,:,None]),axis=3).reshape(8,4,90)
 gradient=np.sum(rows[:,0,:],axis=0)/8
 quality=(np.sum(mu[:,:,None]*problem["normalized_batch"],axis=1)-problem["guard_offset"]).reshape(24).tolist()
 jac=rows[:,1:,:].reshape(24,90).tolist()
 h,hj=hexagon_numeric(theta);quality+=h;jac+=hj
 need(len(quality)==len(jac)==54 and bool(np.isfinite(gradient).all()) and all(math.isfinite(x) for x in quality),"finite batched54 constraints and gradient")
 return {"value":float(np.sum(value["roots"])/8),"gradient":gradient.tolist(),"constraints":quality,"jac":jac,
         "residual":value["residual"],"local_values":value["local_values"].tolist()}

def fixed_scalar_batch_reference(initial,problem,np):
 perturb=[((7*j+3)%11-5)/4096 for j in range(90)]
 points=(initial,[x+d for x,d in zip(initial,perturb)]);records=[]
 for k,theta in enumerate(points):
  need(domain_exact([F.from_float(x) for x in theta]),"fixed reference points in original parameter class")
  for name in PROFILES:
   old=scalar_reference(theta,name,problem,np);new=evaluate_theta(theta,name,problem,np)
   COUNTS["reference_pairs"]+=1
   local_old=np.array(old["local_values"]);local_new=np.array(new["local_values"])
   go=np.array(old["gradient"]);gn=np.array(new["gradient"]);co=np.array(old["constraints"]);cn=np.array(new["constraints"])
   jo=np.array(old["jac"]);jn=np.array(new["jac"])
   need(bool(np.isfinite(local_new).all()) and abs(old["value"]-new["value"])<=2e-12 and
        bool((np.abs(local_new-local_old)<=2e-12).all()),"batch scalar all64 utility values")
   need(bool((np.abs(gn-go)<=2e-11*np.maximum(1,np.maximum(np.abs(gn),np.abs(go)))).all()),"batch scalar90 gradient")
   need(bool((np.abs(cn-co)<=2e-12*np.maximum(1,np.maximum(np.abs(cn),np.abs(co)))).all()),"batch scalar54 constraints")
   need(bool((np.abs(jn-jo)<=2e-11*np.maximum(1,np.maximum(np.abs(jn),np.abs(jo)))).all()),"batch scalar54x90 full Jacobian")
   error=np.abs(jn-jo);location=np.unravel_index(int(np.argmax(error)),error.shape)
   records.append({"point_index":k,"profile":name,"theta90_binary64_le_hex":struct.pack("<90d",*theta).hex(),
    "scalar_value":old["value"],"batch_value":new["value"],"all64_scalar_values":old["local_values"],"all64_batch_values":new["local_values"],
    "scalar_gradient90":old["gradient"],"batch_gradient90":new["gradient"],"all54_scalar_constraints":old["constraints"],"all54_batch_constraints":new["constraints"],
    "jacobian54_row_max_absolute_errors":np.max(error,axis=1).tolist(),
    "jacobian_worst_location":[int(v) for v in location],"jacobian_max_absolute_error":float(np.max(error)),
    "all4860_jacobian_entries_checked":True,"float_reduction_order_changed":True})
 return records

def numeric_score_all(head,problem,np):
 mu,unused=batch_law_and_jacobian(head["q"],problem,np,False)
 values={};residuals={}
 for name in PROFILES:
  work();COUNTS["cohorts"]+=1;work();result=batch_recursive(mu,name,problem,np)
  values[name]={"contexts":result["roots"].tolist(),"global_mean":float(np.sum(result["roots"])/8)};residuals[name]=result["residual"]
 raw=np.sum(mu[:,:,None]*problem["centered_quality_batch"],axis=1)
 guard=np.sum(mu[:,:,None]*problem["normalized_batch"],axis=1)-problem["guard_offset"]
 need(bool((raw[:,0]==0).all()),"same constant text rows")
 return {"profiles":values,"max_local_residuals":residuals,"all32_original_margins":raw.tolist(),"all24_guard_margins":guard.tolist(),
         "numeric_all32_pass":bool((raw>=0).all()),"numeric_all24_guard_pass":bool((guard>=0).all()),
         "strict_feasibility_certified":False,"actual_Torch_outputs":None}

def gradient_check(initial,problem,np):
 rows=[];patterns=([(-1 if j%3==0 else 1) for j in range(90)],
                  [((7*j+3)%11)-5 for j in range(90)])
 for name in TRAIN:
  base=evaluate_theta(initial,name,problem,np)
  for k,raw in enumerate(patterns):
   norm=math.sqrt(math.fsum(x*x for x in raw));direction=[x/norm for x in raw]
   analytic=math.fsum(x*y for x,y in zip(base["gradient"],direction))
   aq=[math.fsum(x*y for x,y in zip(row,direction)) for row in base["jac"]]
   for h in (1e-4,2e-5):
    plus=evaluate_theta([x+h*d for x,d in zip(initial,direction)],name,problem,np)
    minus=evaluate_theta([x-h*d for x,d in zip(initial,direction)],name,problem,np)
    fd=(plus["value"]-minus["value"])/(2*h);error=abs(fd-analytic)
    cq=[(a-b)/(2*h) for a,b in zip(plus["constraints"],minus["constraints"])]
    errors=[abs(a-b) for a,b in zip(cq,aq)]
    need(error<=1e-7*max(1,abs(fd),abs(analytic)),"full_shared_objective_gradient")
    need(all(e<=1e-7*max(1,abs(a),abs(b)) for e,a,b in zip(errors,cq,aq)),"all_quality_hexagon_directional_jacobians")
    rows.append({"profile":name,"direction":k,"step":h,"objective_analytic":analytic,"objective_finite_difference":fd,
                 "objective_absolute_error":error,"all54_analytic":aq,"all54_finite_difference":cq,
                 "all54_absolute_errors":errors})
    COUNTS["gradient_records"]+=1
 return rows


def saved_feasible(record):
 score=record["numeric_scores"]
 raw=score["all32_original_margins"];guard=score["all24_guard_margins"]
 need(len(raw)==8 and all(len(r)==4 for r in raw) and len(guard)==8 and all(len(r)==3 for r in guard),"complete saved quality rows")
 flat=[v for row in raw+guard for v in row]
 need(all(type(v) in (float,int) and math.isfinite(v) for v in flat),"finite saved margins")
 a=all(v>=0 for row in raw for v in row);b=all(v>=0 for row in guard for v in row)
 need(score["numeric_all32_pass"] is a and score["numeric_all24_guard_pass"] is b,"saved flags recomputed")
 need(set(score["profiles"])==set(PROFILES),"all original profiles")
 for item in score["profiles"].values():
  need(len(item["contexts"])==8 and all(type(v) in (float,int) and math.isfinite(v) for v in item["contexts"]+[item["global_mean"]]),"finite full scores")
 return a and b

def prior_admission(problem):
 raw={k:v["raw"] for k,v in READS.items()}
 normal=parse(raw["prior_normal"]);manifest=parse(raw["prior_manifest"]);result=parse(raw["prior_result"])
 need(normal["complete"] is True and normal["input_postimages_equal"] is True and normal["original_session"]==29963 and
      normal["normal_terminal_chunk"]=="92d0bd" and normal["total_bytes"]==1420097,"actual normal v2 origin")
 rows={r["name"]:r for r in normal["files"]};mr={r["name"]:r for r in manifest["files"]}
 need(len(normal["files"])==10 and set(rows)==set(PRIOR_OUTPUTS) and len(manifest["files"])==9 and
      set(mr)==set(PRIOR_OUTPUTS)-{"MANIFEST.json"} and manifest["manifest_excludes_itself"] is True,"prior exact namespace")
 for name,role in zip(PRIOR_OUTPUTS,PRIOR_ROLES):
  pin=READS[role]["pin"];body=raw[role]
  need(rows[name]["bytes"]==len(body)==pin["bytes"] and rows[name]["sha256"]==pin["sha256"],"prior ROOT file binding "+name)
  need(rows[name]["git_blob"]==hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest(),"prior Git whole bytes "+name)
  if name!="MANIFEST.json":need(mr[name]["bytes"]==len(body) and mr[name]["sha256"]==pin["sha256"],"prior manifest binding "+name)
 old_input=parse(raw["prior_input"]);admission=parse(raw["prior_admission"])
 need(old_input["source"]==READS["prior_source"]["pin"] and result["exit_code"]==0 and
      result["finite_menu_complete"] is True and result["status"]=="COMPLETE_FULL_SHARED90_BATCHED_NUMERIC_PROPOSALS_PENDING_STRICT_CERTIFICATION" and
      result["accepted_as_new_strict_lower"] is False,"prior exact source and normal proposal")
 for role in BASE_ROLES:
  need(old_input["files"][role]["bytes"]==READS[role]["pin"]["bytes"] and old_input["files"][role]["sha256"]==READS[role]["pin"]["sha256"],"same original input "+role)
 need(rat(admission["tau"])==problem["tau"] and rat(admission["gamma"])==problem["gamma"] and
      rat(admission["delta_binary64_exact"])==problem["delta"] and admission["checkpoint"]==CHECKPOINT and
      admission["all_original_32_kappa_unchanged"] is True and admission["all24_delta_gamma_unchanged"] is True,"same quality contract")
 trace=parse(raw["prior_trace"]);initial=struct.pack("<90d",*problem["initial"]).hex()
 need(trace["maxiter"]==80 and trace["ftol"]==1e-12 and len(trace["records"])==2,"original symmetric solver menu")
 for row,name in zip(trace["records"],TRAIN):
  need(row["profile"]==name and row["initial_binary64_le_hex"]==initial==admission["same_initial_binary64_le_hex"] and
       row["entered"] is True and row["returned"] is True and row["nit"]==80 and row["status"]==9 and
       row["success_flag"] is False and len(row["iterations"])==80,"same original initial and finite budget")
 document=parse(raw["prior_candidates"]);candidates=document["result"]["all27_exported_heads"];menu=document["result"]["records"]
 lifts=parse(raw["prior_lift"])["records"]
 need(document["partial_records"]==[] and len(candidates)==len(lifts)==27 and len(menu)==2 and len(raw["prior_heads"])==12420,"complete original27 family")
 for index,(record,lift) in enumerate(zip(candidates,lifts)):
  body=raw["prior_heads"][460*index:460*(index+1)];sha=hashlib.sha256(body).hexdigest()
  need(record["head_index"]==lift["head_index"]==index and record["offset"]==lift["policy_offset_in_HEADS_f32le"]==460*index and
       record["bytes"]==lift["policy_bytes"]==460 and record["policy_f32le_sha256"]==lift["policy_f32le_sha256"]==sha,"all27 original chunk pins")
  saved_feasible(record)
 for row,name,indices in zip(menu,TRAIN,(list(range(1,14)),list(range(14,27)))):
  need(row["training_profile"]==name and row["all13_head_indices"]==indices and row["same_seed_head_index"]==0,"both complete prior families")
  eligible=[i for i in [0]+indices if saved_feasible(candidates[i])]
  need(bool(eligible) and row["numerically_selected_head_index"]==max(eligible,key=lambda i:candidates[i]["numeric_scores"]["profiles"][name]["global_mean"]),"prior full menu recommendation")
 strict=parse(raw["strict_normal"]);strict_result=parse(raw["strict_result"])
 need(strict["complete"] is True and strict["original_session"]==32288 and strict["normal_terminal_chunk"]=="de8dc1" and
      strict["normal_exit_code"]==0 and strict["all_three_roles_pass_original32_kappa_and24_guard"] is True and
      strict["all_source_and_input_postimages_equal"] is True,"existing accepted strict normal preserved")
 sr=[x for x in strict["files"] if x["name"]=="RESULT.json"]
 need(len(sr)==1 and sr[0]["bytes"]==len(raw["strict_result"]) and sr[0]["sha256"]==READS["strict_result"]["pin"]["sha256"] and
      strict_result["exit_code"]==0 and strict_result["all_roles_original_quality_pass"] is True,"existing strict result whole binding")
 need([r["profile"] for r in strict["profiles"]]==[r["profile"] for r in strict_result["profile_bounds"]]==list(PROFILES) and
      all(a["new_lower"]==b["new_strongest_rigorous_lower"] for a,b in zip(strict["profiles"],strict_result["profile_bounds"])),"all3 accepted bounds preserved")
 return {"candidates":candidates,"lifts":lifts,"heads":raw["prior_heads"],"menu":menu,
         "normal":normal,"strict_normal":strict,"strict_result":strict_result,"common_initial_hex":initial}

def original_endpoint(data,index,name,problem,np):
 record=data["candidates"][index];lift=data["lifts"][index];raw=data["heads"][460*index:460*(index+1)]
 need(record["training_profile"]==name and record["ray_index"]==0 and rat(record["lambda"])==1 and
      hashlib.sha256(raw).hexdigest()==ORIGIN_HEADS[name][1],"fixed complete endpoint origin")
 decoded=[decode_word(int.from_bytes(raw[4*j:4*j+4],"little")) for j in range(115)]
 need(all(abs(x)<=4 for x in decoded),"original endpoint115 box4")
 theta=project115(decoded)
 need(theta==[rat(x) for x in lift["theta90_exact_from_final_F32"]] and domain_exact(theta),"original full F32 projected90")
 need(all(F.from_float(float(x))==x for x in theta),"original full endpoint90 exactly representable in binary64")
 head=numeric_head(None,problem,np,full115=[float(x) for x in decoded]);scores=numeric_score_all(head,problem,np)
 old=record["numeric_scores"]
 for profile in PROFILES:
  need(abs(scores["profiles"][profile]["global_mean"]-old["profiles"][profile]["global_mean"])<=2e-12 and
       all(abs(a-b)<=2e-12 for a,b in zip(scores["profiles"][profile]["contexts"],old["profiles"][profile]["contexts"])),"full endpoint observed scores match prior")
 for key in ("all32_original_margins","all24_guard_margins"):
  need(all(abs(a-b)<=2e-12 for ar,br in zip(scores[key],old[key]) for a,b in zip(ar,br)),"full endpoint observed quality matches prior")
 COUNTS["origin_head_checks"]+=1
 return {"origin":"v2","head_index":index,"theta":theta,"scores":scores,"body":raw,"record":record}

def deficit(scores):
 return max(0.0,float(ETA)-min(v for row in scores["all24_guard_margins"] for v in row))

def ref(point):
 return {"origin":point["origin"],"head_index":point["head_index"]}

def repair_qp(current,origin,name,round_index,problem,np,minimize):
 theta=current["theta"];center=origin["theta"];x=np.array([float(v) for v in theta],dtype=np.float64)
 need(all(F.from_float(float(v))==v for v in theta),"carried final F32 projected90 exact binary64")
 evaluation=evaluate_theta(x.tolist(),"mean",problem,np)
 old_guard=[v for row in current["scores"]["all24_guard_margins"] for v in row]
 need(max(abs(a-b) for a,b in zip(evaluation["constraints"][:24],old_guard))<=2e-12 and
      abs(evaluation["value"]-current["scores"]["profiles"]["mean"]["global_mean"])<=2e-12,"90 and final115 numerical evaluation consistency")
 # Quality rows are independent of the utility profile. Both objectives use this same Jacobian routine.
 A=np.array(evaluation["jac"],dtype=np.float64)
 b=np.array(evaluation["constraints"],dtype=np.float64)
 b[:24]-=float(ETA);b[24:]-=float(DOMAIN_RESERVE)
 bounds=[]
 for j,(v,o) in enumerate(zip(theta,center)):
  limit=F(4) if j%18<16 else F(24)
  lo=max(-STEP,o-INNER_RADIUS-v,-limit+DOMAIN_RESERVE-v)
  hi=min(STEP,o+INNER_RADIUS-v,limit-DOMAIN_RESERVE-v)
  need(lo<=hi,"nonempty fixed trust and original box bounds")
  bounds.append((float(lo),float(hi)))
 row={"kind":"local_convex_QP","profile":name,"round":round_index,"entered":False,"returned":False,
      "current":ref(current),"origin":ref(origin),"current90_exact":[pair(v) for v in theta],
      "current90_binary64_le_hex":struct.pack("<90d",*x).hex(),"zero_initial90_binary64_le_hex":bytes(720).hex(),
      "all24_current_guards":evaluation["constraints"][:24],"all30_current_hexagon_rows":evaluation["constraints"][24:],
      "quality_Jacobian24x90":evaluation["jac"][:24],
      "same_quality_derivative_profile_for_both_objectives":"mean","bounds90":bounds,
      "eta":pair(ETA),"domain_reserve":pair(DOMAIN_RESERVE),"iterations":[],
      "wrapper_counts":{"objective":0,"constraint":0,"callbacks":0}}
 TRACES.append(row);counts=row["wrapper_counts"]
 def charge(kind):
  counts[kind]+=1
  COUNTS[{"objective":"objective_calls","constraint":"constraint_calls","callbacks":"callbacks"}[kind]]+=1
  if counts[kind]>{"objective":256,"constraint":512,"callbacks":64}[kind]:raise Limited("per_QP_"+kind)
  work()
 def fun(d):charge("objective");return .5*float(np.dot(d,d))
 def jac(d):charge("objective");return np.array(d,dtype=np.float64)
 def cons(d):charge("constraint");return b+A@d
 def cj(d):charge("constraint");return A
 def callback(d):
  charge("callbacks")
  row["iterations"].append(struct.pack("<90d",*[float(v) for v in d]).hex())
 COUNTS["SLSQP_entered"]+=1;row["entered"]=True;work()
 result=minimize(fun,np.zeros(90,dtype=np.float64),jac=jac,method="SLSQP",bounds=bounds,
       constraints={"type":"ineq","fun":cons,"jac":cj},callback=callback,
       options={"maxiter":64,"ftol":1e-14,"disp":False})
 COUNTS["SLSQP_returned"]+=1
 returned=[float(v) for v in result.x]
 need(len(returned)==90 and 0<=int(result.nit)<=64,"fixed QP returned shape and iteration bound")
 row.update({"returned":True,"success_flag":bool(result.success),"status":int(result.status),
      "message":str(result.message)[:512],"nit":int(result.nit),"nfev":int(result.nfev),"njev":int(result.njev),
      "raw_correction90_binary64_le_hex":struct.pack("<90d",*returned).hex(),
      "raw_objective_hex":float(result.fun).hex(),"success_flag_is_not_feasibility":True})
 rejection=[];finite=all(math.isfinite(v) for v in returned)
 if not finite:rejection.append("nonfinite_correction")
 d=[F.from_float(v) for v in returned] if finite else [F(0)]*90
 target=[bound(v+w) for v,w in zip(theta,d)]
 predicted=None
 if finite:
  predicted=np.array(evaluation["constraints"][:24],dtype=np.float64)+A[:24]@np.array(returned)
  if not bool(np.isfinite(predicted).all()) or float(np.min(predicted))<float(ETA)/2:rejection.append("predicted_guard_below_half_internal_margin")
  if max(abs(v) for v in d)>STEP:rejection.append("exact_step_radius")
  if max(abs(v-o) for v,o in zip(target,center))>INNER_RADIUS:rejection.append("exact_origin_inner_radius")
  if not domain_exact(target):rejection.append("exact_original_parameter_domain")
 accepted=not rejection
 used=d if accepted else [F(0)]*90
 row.update({"raw_exact_target90":[pair(v) for v in target] if finite else None,
     "predicted_guard_minimum":None if predicted is None or not bool(np.isfinite(predicted).all()) else float(np.min(predicted)),
     "raw_primal_accepted":accepted,"rejection_reasons":rejection,"fallback_zero_correction":not accepted,
     "used_correction90_exact":[pair(v) for v in used],"strict_linear_or_nonlinear_feasibility_certificate":False})
 return used,row

def repair_campaign(data,name,problem,np,minimize):
 global ACTIVE_PHASE
 phase={"profile":name,"entered":True,"complete":False,"origin_head_index":ORIGIN_HEADS[name][0],
        "count_start":dict(COUNTS),"rounds":[]}
 CAMPAIGNS.append(phase);cpu0=time.process_time();wall0=time.monotonic()
 ACTIVE_PHASE={"cpu0":cpu0,"wall0":wall0,"profile":name}
 try:
  origin=original_endpoint(data,ORIGIN_HEADS[name][0],name,problem,np);current=origin
  for round_index in range(3):
   work();COUNTS["repair_rounds"]+=1
   correction,trace=repair_qp(current,origin,name,round_index,problem,np,minimize)
   before=deficit(current["scores"]);choices=[];trial_rows=[]
   for k in range(7):
    work();COUNTS["repair_trial_slots"]+=1;lam=F(1,1<<k)
    theta=[bound(v+lam*d) for v,d in zip(current["theta"],correction)]
    need(domain_exact(theta),"exact convex original-domain trial")
    record=export_head(name+":full_endpoint_repair_round_"+str(round_index)+"_trial_"+str(k),
                       theta,problem,np,name)
    record.update({"origin":"repair_v1","repair_round":round_index,"repair_trial":k,
                   "local_step_fraction":pair(lam),"origin_full_endpoint":ref(origin),
                   "carried_point":ref(current),"QP_trace_index":len(TRACES)-1,
                   "not_an_interpolation_from_original_seed":True})
    lift=LIFT_RECORDS[-1];projected=[rat(v) for v in lift["theta90_exact_from_final_F32"]]
    distance=max(abs(v-o) for v,o in zip(projected,origin["theta"]))
    need(distance<=RADIUS,"actual final F32 remains local to original full endpoint")
    score=record["numeric_scores"];after=deficit(score)
    eligible=(after==0) if before==0 else after<=(1-float(lam)/4)*before
    record.update({"post_F32_distance_from_full_endpoint_inf":pair(distance),
                   "pre_RNE_step_distance_from_carry_inf":pair(max(abs(v-w) for v,w in zip(theta,current["theta"]))),
                   "post_F32_step_distance_from_carry_inf":pair(max(abs(v-w) for v,w in zip(projected,current["theta"]))),
                   "internal_guard_deficit":after,"carry_Armijo_eligible":eligible,
                   "numeric_original_feasible":saved_feasible(record)})
    point={"origin":"repair_v1","head_index":record["head_index"],"theta":projected,
           "scores":score,"body":HEAD_BODIES[-1],"record":record}
    trial_rows.append({"candidate":ref(point),"lambda":pair(lam),"deficit":after,"eligible":eligible,
                       "policy_sha256":record["policy_f32le_sha256"]})
    if eligible:choices.append(point)
   # Carry is retained: deficit cannot increase, and tied deficits use the objective score.
   chosen=min([current]+choices,key=lambda p:(deficit(p["scores"]),
               -p["scores"]["profiles"][name]["global_mean"]))
   trace.update({"all7_trials":trial_rows,"before_deficit":before,"after_deficit":deficit(chosen["scores"]),
                 "chosen_carry":ref(chosen),"all7_evaluated_without_early_break":True})
   phase["rounds"].append({"round":round_index,"trace_index":len(TRACES)-1,
                           "before":ref(current),"after":ref(chosen)})
   current=chosen
  work()
  phase.update({"complete":True,"final_carry":ref(current),"final_guard_deficit":deficit(current["scores"])})
  return phase
 finally:
  ACTIVE_PHASE=None
  phase.update({"CPU_seconds":time.process_time()-cpu0,"wall_seconds":time.monotonic()-wall0,
                "count_end":dict(COUNTS),"CPU_cap":8,"wall_cap":12})

def combined_selection(data):
 inherited=[dict(record,origin="v2",inherited_saved_numeric_scores=True) for record in data["candidates"]]
 families={}
 for name,indices in zip(TRAIN,(list(range(1,14)),list(range(14,27)))):
  family=[inherited[i] for i in [0]+indices]+[r for r in CANDIDATES if r["training_profile"]==name]
  need(len(family)==35 and len([r for r in family if r["origin"]=="repair_v1"])==21,"complete balanced family35")
  families[name]=[r for r in family if saved_feasible(r)]
  need(bool(families[name]),"at least original known feasible seed in family")
 A=max(families[TRAIN[0]],key=lambda r:r["numeric_scores"]["profiles"][TRAIN[0]]["global_mean"])
 B=max(families[TRAIN[0]],key=lambda r:r["numeric_scores"]["profiles"][TRAIN[1]]["global_mean"])
 C=max(families[TRAIN[1]],key=lambda r:r["numeric_scores"]["profiles"][TRAIN[1]]["global_mean"])
 roles={"A":A,"B":B,"C":C}
 return {"all27_inherited_heads":inherited,"all42_new_heads":CANDIDATES,
   "family_policy":"each full original seed+13 endpoints plus all21 equally budgeted repair trials; retain duplicates",
   "roles":roles,"A_B_same_policy":A["policy_f32le_sha256"]==B["policy_f32le_sha256"],
   "numeric_primary_C_minus_A":C["numeric_scores"]["profiles"][TRAIN[1]]["global_mean"]-A["numeric_scores"]["profiles"][TRAIN[1]]["global_mean"],
   "numeric_primary_C_minus_B":C["numeric_scores"]["profiles"][TRAIN[1]]["global_mean"]-B["numeric_scores"]["profiles"][TRAIN[1]]["global_mean"],
   "repaired_full_endpoint_chosen_for_A":A["origin"]=="repair_v1",
   "repaired_full_endpoint_chosen_for_C":C["origin"]=="repair_v1",
   "all69_heads_retained":True,"numerical_proposal_only":True,"new_strict_lower":None}

def nearest_integer_even(n,d):
 need(n>=0 and d>0,"nonnegative rounding ratio");q,r=divmod(n,d)
 return q+int(2*r>d or (2*r==d and q&1))

def rne32(x):
 COUNTS["RNE32_calls"]+=1;need(isinstance(x,F) and abs(x)<=4,"RNE bounded exact parameter")
 if x==0:return 0
 sign=(1<<31) if x<0 else 0;x=abs(x);n,d=x.numerator,x.denominator
 e=n.bit_length()-d.bit_length()
 if ((n < (d<<e)) if e>=0 else ((n<<(-e)) < d)):e-=1
 if e < -126:
  significand=nearest_integer_even(n<<149,d);need(0<=significand<=1<<23,"subnormal or minimum normal rounding")
  return sign|significand
 shift=23-e
 significand=nearest_integer_even(n<<shift,d) if shift>=0 else nearest_integer_even(n,d<<(-shift))
 if significand==1<<24:significand>>=1;e+=1
 need(-126<=e<=2 and 1<<23<=significand<1<<24,"normal bounded F32 rounding")
 return sign|((e+127)<<23)|(significand-(1<<23))

def exact_lift(theta):
 need(domain_exact(theta),"target ninety in exact projected class")
 rows=[];biases=[];actions=[]
 for a in range(5):
  row=theta[18*a:18*a+18];x,y=row[16:18]
  low=max(F(-20),x-4,2*y-x-4);high=min(F(20),x+4,2*y-x+4)
  need(low<=high,"three interval common point");S=(low+high)/2;u=x-S;v=2*y-x-S;b=S/5
  original=row[:16]+[u,v]+[b]*4
  need(len(original)==22 and all(abs(t)<=4 for t in original+[b]),"all original box4 coefficients")
  need(sum(original[18:22])+b+original[16]==x and
       sum(original[18:22])+b+(original[16]+original[17])/2==y,"exact reversible stage projection")
  COUNTS["exact_lift_action_checks"]+=1;rows.extend(original);biases.append(b)
  actions.append({"action":a,"S_interval":[pair(low),pair(high)],"S":pair(S),"u":pair(u),"v":pair(v),"bias_and_four_masks":pair(b)})
 return rows+biases,actions

def project115(full):
 need(len(full)==115,"full original head shape");answer=[]
 for a in range(5):
  row=full[22*a:22*a+22];S=sum(row[18:22])+full[110+a]
  answer.extend(row[:16]+[S+row[16],S+(row[16]+row[17])/2])
 return answer

def export_head(label,theta,problem,np,training_profile=None,ray_index=None,lam=None):
 work();index=len(HEAD_BODIES);original,actions=exact_lift(theta);words=[rne32(x) for x in original]
 raw=b"".join(w.to_bytes(4,"little") for w in words);need(len(raw)==460,"full policy byte length")
 decoded=[decode_word(w) for w in words]
 for x in decoded:COUNTS["F32_domain_checks"]+=1;need(abs(x)<=4,"final F32 original box4")
 projected=project115(decoded);need(domain_exact(projected),"final F32 real projection in original class")
 COUNTS["exported_heads"]+=1
 head=numeric_head(None,problem,np,full115=[float(x) for x in decoded])
 score=numeric_score_all(head,problem,np);digest=hashlib.sha256(raw).hexdigest();HEAD_BODIES.append(raw)
 LIFT_RECORDS.append({"head_index":index,"label":label,"theta90_exact_before_lift":[pair(x) for x in theta],
  "exact115_before_RNE":[pair(x) for x in original],"action_lift":actions,
  "theta90_exact_from_final_F32":[pair(x) for x in projected],
  "max_absolute_parameter_rounding_error":pair(max(abs(x-y) for x,y in zip(original,decoded))),
  "policy_f32le_sha256":digest,"policy_offset_in_HEADS_f32le":460*index,"policy_bytes":460,
  "all115_final_F32_box4":True,"real_pre_rounding_lift_is_exact":True,
  "F32_operation_order_or_Torch_law_equivalence_claimed":False})
 NODE_RECORDS.append({"head_index":index,"label":label,"policy_f32le_sha256":digest,
  "law_kind":"binary64 mathematical-head prediction recomputed from final 115 F32 parameters and original 22-feature rows",
  "original_F32_features_reused":True,"actual_Torch_or_original_model_forward":False,
  "contexts":[{"context":c,"p72_chunk":head["p"][c].tolist(),"q72_chunk":head["q"][c].tolist()} for c in range(8)]})
 record={"head_index":index,"label":label,"training_profile":training_profile,"ray_index":ray_index,
  "lambda":None if lam is None else pair(lam),"policy_f32le_sha256":digest,"offset":460*index,"bytes":460,
  "nonzero_final_state_weight_count":sum(x!=0 for a in range(5) for x in decoded[22*a:22*a+16]),
  "prediction_recomputed_from_final_F32_parameters":True,"numeric_scores":score,
  "accepted_as_new_lower":False,"whole_parameter_ray_feasibility_certified":False}
 CANDIDATES.append(record);return record


def strict_followup(data,menu,problem,directory):
 need(menu is not None and len(CANDIDATES)==42,"complete producer menu before strict handoff")
 files={row["name"]:row for row in FILES}
 def output_pin(name):
  row=files[name];return {"path":str(directory/name),"bytes":row["bytes"],"sha256":row["sha256"],"git_blob":row["git_blob"]}
 records={}
 for role,record in menu["roles"].items():
  old=record["origin"]=="v2";index=record["head_index"]
  raw=(data["heads"][460*index:460*(index+1)] if old else HEAD_BODIES[index])
  lift=data["lifts"][index] if old else LIFT_RECORDS[index]
  whole=dict(READS["prior_heads"]["pin"]) if old else output_pin("HEADS.f32le")
  lift_pin=dict(READS["prior_lift"]["pin"]) if old else output_pin("LIFT_CHECK.json")
  if old:
   whole["git_blob"]=next(r["git_blob"] for r in data["normal"]["files"] if r["name"]=="HEADS.f32le")
   lift_pin["git_blob"]=next(r["git_blob"] for r in data["normal"]["files"] if r["name"]=="LIFT_CHECK.json")
  need(hashlib.sha256(raw).hexdigest()==record["policy_f32le_sha256"],"selected whole and chunk binding")
  records[role]={"role_definition":{"A":"mean objective maximum in complete mean family",
                 "B":"primary NDU maximum in complete mean family","C":"primary NDU maximum in complete NDU family"}[role],
     "candidate_identity":{"origin":record["origin"],"head_index":index},
     "whole_HEADS":whole,"offset":460*index,"bytes":460,"policy_sha256":record["policy_f32le_sha256"],
     "final115_f32le_hex":raw.hex(),"lift_whole_file":lift_pin,"lift_record_index":index,
     "theta90_exact_before_lift":lift["theta90_exact_before_lift"],
     "theta90_exact_from_final_F32":lift["theta90_exact_from_final_F32"],
     "exact115_before_RNE":lift["exact115_before_RNE"],"action_lift":lift["action_lift"],
     "all_numeric_profiles_and_quality":record["numeric_scores"]}
 return {"schema":SCHEMA+".strict-followup","state":"NUMERIC_PROPOSAL_PENDING_INDEPENDENT_STRICT_ADMISSION",
   "producer_source":READS["source"]["pin"],"producer_input":READS["own_input"]["pin"],
   "producer_first9_output_pins":[output_pin(name) for name in OUTPUTS[:9]],
   "required_future_ROOT_normal":{"normal_exit":0,"complete_manifest_and_all11_files":True,
          "original_operation_identity_and_terminal_receipt":True,"all_source_input_postimages_equal":True,
          "not_yet_available_in_this_producer":True},
   "all_original_family_files":{role:READS[role]["pin"] for role in PRIOR_ROLES},
   "fixed_catalogue_inputs":{role:READS[role]["pin"] for role in BASE_ROLES},
   "original_source_input_normal":{role:READS[role]["pin"] for role in ("prior_source","prior_input","prior_normal")},
   "three_roles_no_deduplication":records,"preserve_all27_and_all42_family_comparisons":True,
   "checkpoint":CHECKPOINT,"selected_original_index":3,"catalogue":OBSERVED["catalogue"],
   "original_layout":problem["layout"],"tau":pair(problem["tau"]),"gamma":pair(problem["gamma"]),
   "delta_binary64_exact":pair(problem["delta"]),"all32_original_kappa_and24_guard_unchanged":True,
   "existing_accepted_strict_normal":READS["strict_normal"]["pin"],
   "existing_accepted_strict_result":READS["strict_result"]["pin"],
   "existing_profile_bounds_preserved":data["strict_result"]["profile_bounds"],
   "strict_admission_must_be_new_version":"old strict_real_v1 fixes27/half-ray/A2B2C15 and cannot admit this menu",
   "independent_checks_required":["entire producer normal identity and final source/input bytes",
       "complete inherited and repair families, A/B/C definitions and no discarded strong mean controls",
       "full origin115 words and correction trace, exact90 fractions, exact lift S/u/v and all115 pre-RNE values",
       "independent ties-even F32 derivation and exact real law from all115 final F32 coefficients",
       "all32 kappa, all24 original delta+gamma, all3 recursive profiles and original upper bounds"],
   "reuse_interval_kernel_only_after_new_admission":"no change to precision or A/B/C evaluation counts implied",
   "exact90_pre_RNE_law":"proposal coordinates; no strict feasibility claim",
   "F32_parameter_real_law":"target of a new independent certificate; not yet certified",
   "actual_Torch_operation_law":"not executed or certified here",
   "whole_nonlinear_path_feasibility":False,"q_quadratic_prefix_used":False,"new_accepted_lower":None}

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
   "one_global_budget_shared_by_both_repairs_and_all_exports":True,"cgroup":False,"external_watchdog":False}

def main():
 directory=None;owned=False;runtime=None;problem=None;data=None;result_menu=None
 status,reason,exit_code="UNKNOWN_PREFIX",None,1
 try:
  runtime=limits();request=sys.stdin.buffer.read(32769);need(len(request)<=32768,"request_bound");spec=parse(request)
  need(spec["source"]["path"]==str(Path(__file__).resolve()),"own_source");read_pin("source",spec["source"])
  own_pin={"path":spec["input_path"],"bytes":len(request),"sha256":hashlib.sha256(request).hexdigest()}
  need(read_pin("own_input",own_pin)==request and spec["repair_menu"]==MENU,"exact stdin input and fixed independent repair budget")
  directory=Path(spec["output"]);need(directory.is_absolute() and not directory.exists() and not directory.is_symlink(),"fresh_output")
  directory.mkdir(mode=0o700);owned=True;problem=admit(spec);data=prior_admission(problem)
  publish(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","input_pins":{k:v["pin"] for k,v in READS.items()},
    "catalogue":OBSERVED["catalogue"],"selected_original_index":3,
    "tau":pair(problem["tau"]),"gamma":pair(problem["gamma"]),"delta_binary64_exact":pair(problem["delta"]),
    "all_original_32_kappa_unchanged":True,"all24_delta_gamma_unchanged":True,
    "full_original_115_box4_class_on_fixed_all_mask_catalogue":True,"no_P15_restriction_on_trained_heads":True,
    "original_two_objectives_identical_training_seed_binary64_le_hex":data["common_initial_hex"],
    "original_two_objectives_same_80_iteration_cap_and_80_actual_iterations":True,
    "repair_starts_are_the_two_distinct_actual_full_F32_endpoints":ORIGIN_HEADS,
    "new_original_training_solver_calls":0,"equal_additional_repair_menu":MENU,
    "parameter_order":"five row-major actions, each 16 state weights then root offset then child offset",
    "original_policy_layout":problem["layout"],"checkpoint":CHECKPOINT,"nonpolicy_checkpoint_bytes_not_read_or_modified":True,
    "primary":TRAIN[1],"control":TRAIN[0],"three_profiles_reported_separately":True,
    "current_accepted_bounds_unchanged":data["strict_result"]["profile_bounds"],
    "runtime":runtime,"exact90_pre_RNE_F32_real_and_actual_Torch_laws_are_distinct":True,
    "numeric_kernel":"unchanged v2 batch56groups8roots_original96round_inverse_and_sparse_leaf_J",
    "six_fixed_scalar_reference_pairs_and_original_gradient_check_preserved":True})
  import numpy as np
  from scipy.optimize import minimize
  prepare_numeric(problem,np);prepare_batch(problem,np)
  references=fixed_scalar_batch_reference(problem["initial"],problem,np)
  gradients=gradient_check(problem["initial"],problem,np)
  publish(directory,"GRADIENT_CHECK.json",{"schema":SCHEMA+".gradient","records":gradients,"complete":len(gradients)==8,
    "directions":2,"steps":[1e-4,2e-5],"all54_constraints_checked_in_each_record":True,
    "fixed_scalar_batch_reference":references,"six_reference_pairs_complete":len(references)==6,
    "includes_outer_group_weight_and_inner_conditional_value":True,"same_original_v2_reference_menu":True})
  for name in TRAIN:repair_campaign(data,name,problem,np,minimize)
  result_menu=combined_selection(data)
  need(COUNTS["SLSQP_entered"]==COUNTS["SLSQP_returned"]==COUNTS["repair_rounds"]==6 and
       COUNTS["repair_trial_slots"]==COUNTS["exported_heads"]==42 and COUNTS["origin_head_checks"]==2 and
       COUNTS["RNE32_calls"]==COUNTS["F32_domain_checks"]==4830 and COUNTS["exact_lift_action_checks"]==210,"complete fixed repair menu")
  need(COUNTS["gradient_records"]==8 and COUNTS["cohorts"]==168 and COUNTS["local_float_calls"]==10752 and
       COUNTS["head_forward_calls"]==80 and COUNTS["head_node_evaluations"]==5760,"exact complete evaluation accounting")
  need(COUNTS["reference_pairs"]==COUNTS["scalar_reference_cohorts"]==6 and
       COUNTS["scalar_local_value_elements"]==384 and
       COUNTS["batch_local_value_elements"]+COUNTS["scalar_local_value_elements"]==COUNTS["local_float_calls"] and
       COUNTS["batch_local_calls"]==324 and COUNTS["endpoint_menu_cases"]==0,"unchanged kernel and complete post-F32 accounting")
  need(len(CAMPAIGNS)==2 and all(p["complete"] for p in CAMPAIGNS) and len(TRACES)==6,"both equal campaigns complete")
  for entry in READS.values():need(Path(entry["pin"]["path"]).read_bytes()==entry["raw"],"all source and inputs after unchanged")
  status,exit_code="COMPLETE_EQUAL_BUDGET_ENDPOINT_REPAIR_NUMERIC_MENU_PENDING_STRICT",0
 except Invalid as e:status,reason="REJECTED_INPUT_OR_INVARIANT",str(e)
 except (Limited,MemoryError,TimeoutError) as e:status,reason="UNKNOWN_RESOURCE_LIMIT",type(e).__name__+":"+str(e)
 except OSError as e:status,reason="UNKNOWN_IO",type(e).__name__+":"+str(e)
 except Exception as e:status,reason="UNKNOWN_IMPLEMENTATION",type(e).__name__+":"+str(e)
 primary={"status":status,"reason":reason,"exit_code":exit_code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned or UNSEALED:raise Limited("publication_not_sealable")
  publish(directory,"TRACE.json",{"schema":SCHEMA+".trace","QP_records":TRACES,"campaigns":CAMPAIGNS,
    "fixed_menu":MENU,"all_raw_solver_results_and_unusable_primal_reasons_retained":True,
    "each_QP_starts_zero_correction":True,"postprocessor_does_not_claim_optimizer_convergence":True})
  publish(directory,"CANDIDATES.json",{"schema":SCHEMA+".candidates","result":result_menu,
    "partial_records":CANDIDATES if result_menu is None else [],
    "all27_originals_inherited_by_whole_files":{role:READS[role]["pin"] for role in PRIOR_ROLES if role in READS}})
  publish(directory,"HEADS.f32le",b"".join(HEAD_BODIES),True)
  publish(directory,"NODE_LAWS.json",{"schema":SCHEMA+".numeric-predictions","records":NODE_RECORDS,
    "all_new_rows_recomputed_from_exported_final115_F32":True,"actual_Torch_forward_calls":0,
    "original_F32_linear_tanh_softmax_validation_still_required":True})
  publish(directory,"LIFT_CHECK.json",{"schema":SCHEMA+".lift","records":LIFT_RECORDS,
    "real_class_projection_proved_both_directions":True,"RNE_uses_exact_rational_ties_even":True,
    "F32_rounding_can_change_law_and_quality":True,"full_checkpoint_created":False,
    "word_order":"each 460-byte chunk is policy_w row-major 5x22 then policy_b[5]",
    "these_indices_refer_only_to_new_HEADS":True})
  publish(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"finite_menu_complete":exit_code==0,
    "numerically_selected_roles":None if result_menu is None else {k:{"origin":v["origin"],"head_index":v["head_index"],
        "policy_sha256":v["policy_f32le_sha256"],"numeric_scores":v["numeric_scores"]} for k,v in result_menu["roles"].items()},
    "numeric_primary_C_minus_A":None if result_menu is None else result_menu["numeric_primary_C_minus_A"],
    "numeric_primary_C_minus_B":None if result_menu is None else result_menu["numeric_primary_C_minus_B"],
    "full_endpoint_repair_numerically_chosen_for_A_and_C":None if result_menu is None else
       [result_menu["repaired_full_endpoint_chosen_for_A"],result_menu["repaired_full_endpoint_chosen_for_C"]],
    "current_accepted_bounds_unchanged":None if data is None else data["strict_result"]["profile_bounds"],
    "accepted_as_new_strict_lower":False,"global_optimum":None,"original_shared_NDU_global_optimum_proved":False,
    "all32_original_constraints_and24_delta_gamma_retained":True,"whole_parameter_segment_certified":False,
    "actual_F32_Torch_and_fine64_or_Hamilton16_law_passed":None,
    "F32_deployment_blocker_closed":False,"normal_exit0_all11_files_required":True})
  publish(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,
    "CPU_seconds":time.process_time(),"wall_seconds":time.monotonic()-START,
    "maxrss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
    "new_training_optimizations":0,"new_local_QPs":COUNTS["SLSQP_entered"],
    "complete_comparison_requires_both_equal_repair_budgets_and_full69_family":True,
    "shared_policy_head_numeric_calls":COUNTS["head_forward_calls"],
    "policy_node_numeric_evaluations":COUNTS["head_node_evaluations"],
    "new_encoder_decoder_backbone_Torch_or_sampling_calls":0,"new_exact_R_calls":0,
    "no_new_lower_before_actual_final_parameters_and_strict_law_admission":True,"inputs_before_after_verified":exit_code==0})
  follow=({"schema":SCHEMA+".strict-followup","state":"INCOMPLETE_PRODUCER_NO_STRICT_ADMISSION","primary":primary}
          if exit_code else strict_followup(data,result_menu,problem,directory))
  publish(directory,"STRICT_FOLLOWUP.json",follow)
  publish(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(FILES),"manifest_excludes_itself":True})
  need({p.name for p in directory.iterdir()}=={x["name"] for x in FILES},"exact output namespace")
  need(exit_code!=0 or len(FILES)==11,"eleven complete normal success files");complete=True
 except Exception as e:status,reason,exit_code="UNKNOWN_PUBLICATION_PREFIX",type(e).__name__+":"+str(e),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":exit_code,"primary":primary,"publication_complete":complete,
   "files":len(FILES),"bytes":sum(x["bytes"] for x in FILES)},sort_keys=True),flush=True)
 return exit_code

if __name__=="__main__":
 raise SystemExit(main())
