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


@dataclass(frozen=True)
class Leaf:
    value: float


@dataclass(frozen=True)
class Branch:
    children: tuple[str, ...]
    weights: tuple[float, ...]
    profile: Profile = Profile()


@dataclass(frozen=True)
class TreeValue:
    value: float
    values: Mapping[str, float]
    node_adjoint: Mapping[str, float]
    terminal_gradient: Mapping[str, float]
    weight_gradient: Mapping[str, tuple[float, ...]]
    logit_gradient: Mapping[str, tuple[float, ...]]
    profile_gradient: Mapping[str, Mapping[str, float]]
    max_implicit_residual: float


def evaluate(nodes: Mapping[str, Leaf | Branch], root: str):
    """Accumulate all uses in one fixed finite DAG.

    A reused node must denote the same observable continuation problem. This
    routine cannot prove that information equivalence for its caller. Shared
    neural parameters require a further Jacobian contraction.
    """
    if not 0 < len(nodes) <= 4096 or root not in nodes:
        raise ValueError("bounded nonempty graph and existing root required")
    marked, order, edges = {}, [], 0
    stack = [(root, False)]
    while stack:
        name, expanded = stack.pop()
        if name not in nodes:
            raise ValueError("missing child")
        if expanded:
            marked[name] = 2
            order.append(name)
            continue
        mark = marked.get(name, 0)
        if mark == 2:
            continue
        if mark == 1:
            raise ValueError("cycle in continuation graph")
        node = nodes[name]
        marked[name] = 1
        stack.append((name, True))
        if isinstance(node, Branch):
            if len(node.children) != len(node.weights) or not 0 < len(node.children) <= 512:
                raise ValueError("branch shape")
            edges += len(node.children)
            if edges > 131072:
                raise ValueError("edge bound")
            stack.extend((child, False) for child in reversed(node.children))
        elif not isinstance(node, Leaf):
            raise TypeError("Leaf or Branch required")
    values, locals_ = {}, {}
    for name in order:
        node = nodes[name]
        if isinstance(node, Leaf):
            value = float(node.value)
            if not isfinite(value) or not 0 <= value <= 1:
                raise ValueError("terminal utility domain")
            values[name] = value
        else:
            local = local_value([values[c] for c in node.children], node.weights, node.profile)
            values[name], locals_[name] = local.value, local
    adjoint = dict.fromkeys(order, 0.0)
    adjoint[root] = 1.0
    weights, logits, parameters = {}, {}, {}
    for name in reversed(order):
        node = nodes[name]
        if isinstance(node, Branch):
            scale, local = adjoint[name], locals_[name]
            for child, derivative in zip(node.children, local.child_gradient):
                adjoint[child] += scale * derivative
            weights[name] = tuple(scale * v for v in local.weight_gradient)
            logits[name] = tuple(scale * v for v in local.logit_gradient)
            parameters[name] = {k: scale * v for k, v in local.profile_gradient.items()}
    terminals = {n: adjoint[n] for n in order if isinstance(nodes[n], Leaf)}
    residual = max((abs(v.implicit_residual) for v in locals_.values()), default=0.0)
    return TreeValue(values[root], values, adjoint, terminals, weights, logits,
                     parameters, residual)


# Phase II driver; the preceding 8,999 bytes are unchanged adjoint definitions.
import hashlib, importlib.util, importlib.metadata, io, json, math, os
from pathlib import Path
import resource, signal, stat, struct, sys, time
from fractions import Fraction as F
START=time.monotonic()
SCHEMA="hepta.two-stage-shared-ndu-phase2.v1"
FIXED={
 "bundle":(670503,"74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"),
 "seed":(209280,"44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0"),
 "polynomials":(19748,"fb348e1c4547d4255d6e458136ae82efad1ce431157f4d2da87aea1c7451f093"),
 "independent_report":(22377,"160584df5ea1b0cc8cb3751e5775198a2aa6026c422ba422574e4005bdd31e91"),
 "independent_final":(471,"11063a6149bdf9790c0db082d4e17883b394532a7bb302cc6e14a9b55dad9d8c"),
 "f32_candidate":(7553,"4ca899ca19e1b60262e8ae6a46c2cb5cbcc6654412566fb0e08a57622bf9025c"),
 "exact_R":(15300,"f87083eece5133520afb3303d1007e59ccd2bd54ae4973ca0412ef67393fe14a"),
 "catalog_reader":(48773,"1654ff5427623f34ba57c5ae7fb328db41e27d0fa93cc97ceb254da8fd66d7de")}
PROFILES={"mean":Profile(),"recursive_mean_variance":Profile(alpha=.25),
 "implicit_cubic_q8over9":Profile(alpha=.25,beta=1,cubic=.125,dt=.125)}
TRAIN=("mean","implicit_cubic_q8over9")
THREADS=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS")
MONOMIALS=[()]+[(i,) for i in range(8)]+[(i,j) for i in range(4) for j in range(4,8)]
OUTPUTS=("ADMISSION.json","GRADIENT_CHECK.json","TRACE.json","CANDIDATES.json","EXACT_COMPARISONS.json","RESULT.json","RECEIPT.json","MANIFEST.json")
COUNTS={"checks":0,"cohorts":0,"local_float_calls":0,"SLSQP_entered":0,"SLSQP_returned":0,
 "objective_calls":0,"constraint_calls":0,"callbacks":0,"gradient_records":0,"ray_candidates":0,"exact_cohorts":0,"exact_R_calls":0}
READS,FILES,TRACES,CANDIDATES={},[],[],[]
UNSEALED=False

class Invalid(Exception):pass
class Limited(Exception):pass

def check(ok,label):
 COUNTS["checks"]+=1
 if not ok:raise Invalid(label)

def clock(seal=False):
 if time.process_time()>(28 if seal else 25) or time.monotonic()-START>(43 if seal else 40):raise Limited("time")
 caps={"cohorts":900,"local_float_calls":57600,"objective_calls":1200,"constraint_calls":2400,
       "callbacks":160,"ray_candidates":26,"exact_cohorts":18,"exact_R_calls":1152}
 if any(COUNTS[k]>v for k,v in caps.items()):raise Limited("work_cap")

def bounded(x):
 check(isinstance(x,F) and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=8192,"rational_bits")
 return x

def frac(p):
 check(type(p) is list and len(p)==2 and all(type(v)is str and len(v)<=2500 for v in p),"rational_pair")
 n,d=map(int,p);check(d>0,"positive_denominator");x=bounded(F(n,d))
 check([str(x.numerator),str(x.denominator)]==p,"canonical_rational")
 return x

def pair(x):
 bounded(x);return [str(x.numerator),str(x.denominator)]

def canonical(x):
 return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def parse(raw):
 def unique(rows):
  out={}
  for k,v in rows:check(k not in out,"duplicate_key");out[k]=v
  return out
 return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(Invalid(x)))

def read_pin(role,pin):
 clock();check(type(pin)is dict and set(pin)=={"path","bytes","sha256"},"pin_fields")
 p=Path(pin["path"])
 check(p.is_absolute() and ".." not in p.parts and not any(q.is_symlink() for q in (p,*p.parents)),"absolute_nofollow")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  before=os.fstat(f.fileno())
  check(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size==pin["bytes"]<=2<<20,"regular_bound")
  raw=f.read(pin["bytes"]+1);after=os.fstat(f.fileno())
 final=p.stat(follow_symlinks=False)
 check(all(getattr(before,k)==getattr(after,k)==getattr(final,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable_input")
 check(len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"input_identity")
 READS[role]={"pin":pin,"raw":raw};return raw

def publish(directory,name,value):
 global UNSEALED
 clock(True);raw=canonical(value)
 check(name in OUTPUTS and name not in {x["name"] for x in FILES},"fresh_output")
 check(len(raw)<=1<<20 and sum(x["bytes"] for x in FILES)+len(raw)<=4<<20,"output_budget")
 UNSEALED=True
 with (directory/name).open("xb") as f:check(f.write(raw)==len(raw),"full_write");f.flush();os.fsync(f.fileno())
 check((directory/name).read_bytes()==raw,"full_output_readback")
 FILES.append({"name":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
  "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()});UNSEALED=False

def load_module(role,name):
 check(name not in sys.modules,"fresh_module")
 pin=READS[role]["pin"];spec=importlib.util.spec_from_file_location(name,pin["path"])
 check(spec is not None and spec.loader is not None,"loader")
 module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
 check(Path(pin["path"]).read_bytes()==READS[role]["raw"],"module_after_identity")
 return module

def stage(q):
 check(len(q)==5 and sum(q)==1 and min(q)>F(1,16),"positive_stage")
 p=[(16*x-1)/11 for x in q];check(sum(p)==1 and max(p)<=15*min(p),"P15");return p

def leaf_law(r,c):
 out=[r[4]]
 for i in range(1,73):
  n,j=1+(i-1)//9,(i-1)%9;a,b=(n-1)//2,4 if j==0 else (j-1)//2
  out.append(r[a]*c[b]/(2 if j==0 else 4))
 return out

def repair(q):
 check(len(q)==5 and sum(q)==1,"raw_stage_simplex");u=[F(1,5)]*5
 def slack(x):return [240*x[j]-16*x[i]-14 for i in range(5) for j in range(5) if i!=j]
 t=F(1)
 for a,b in zip(slack(u),slack(q)):
  if b<0:t=min(t,a/(a-b))
 if t<1:t*=F((1<<40)-1,1<<40)
 result=[bounded(a+t*(b-a)) for a,b in zip(u,q)];stage(result);return result,t

def poly(coeff,x):
 ans=F()
 for a,monomial in zip(coeff,MONOMIALS):
  for j in monomial:a*=x[j]
  ans+=a
 return bounded(ans)

def ray_coefficients(coeff,x0,dx):
 c=poly(coeff,x0);end=poly(coeff,[x+d for x,d in zip(x0,dx)])
 half=poly(coeff,[x+d/2 for x,d in zip(x0,dx)])
 a=bounded(2*(end+c-2*half));b=bounded(end-c-a)
 return a,b,c

def ray_minimum(abc,lam):
 a,b,c=abc;endpoint=bounded(a*lam*lam+b*lam+c)
 points=[(F(),c),(lam,endpoint)]
 if a>0:
  v=-b/(2*a)
  if 0<v<lam:points.append((v,bounded(c-b*b/(4*a))))
 t,value=min(points,key=lambda row:row[1])
 return value,t,len(points)==3

def admit(spec):
 check(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_AFTER_ACTUAL_TORCH","no_unbound_dispatch")
 check(set(spec["files"])==set(FIXED)|{"torch_result","torch_assessment","torch_normal"} and spec["selected_index"]==3,"input_roles")
 raw={k:read_pin(k,p) for k,p in spec["files"].items()};check(sum(map(len,raw.values()))<=6<<20,"joint_inputs")
 for k,(n,h) in FIXED.items():check(len(raw[k])==n and hashlib.sha256(raw[k]).hexdigest()==h,"fixed_"+k)
 seed=parse(raw["seed"])["records"][3];report=parse(raw["independent_report"]);final=parse(raw["independent_final"])
 check(report["selected_index"]==3 and final["passed"] is True and final["exit_code"]==0,"independent_witness")
 check(seed["original_floor_feasible"] is True and seed["exact_binary64_margin_feasible"] is True,"real_feasible")
 q0=[[frac(x) for x in seed[k+"_q"]] for k in ("root","child")]
 for q in q0:stage(q)
 tau=frac(seed["tau"]);check(tau>0,"positive_tau");gamma=tau/16
 po=parse(raw["polynomials"]);check(po["monomials"]==[list(x) for x in MONOMIALS],"bilinear_basis")
 orig=[[frac(x) for x in row] for row in po["raw_quality_margin_coefficients"]]
 guarded=[[frac(x) for x in row] for row in po["normalized_margin_coefficients"]];delta=list(map(frac,po["d"]))
 check((len(orig),len(guarded),len(delta))==(32,24,24),"all_quality_rows")
 for row,d in zip(guarded,delta):row[0]-=d+gamma
 x0=q0[0][:4]+q0[1][:4]
 check(all(poly(row,x0)>=0 for row in orig) and all(poly(row,x0)>0 for row in guarded),"strict_seed")
 actual=parse(raw["torch_result"]);assessment=parse(raw["torch_assessment"]);parse(raw["torch_normal"])
 att=spec["root_normal_attestation"]
 check(att["normal_terminal_observed"] is True and att["exit_code"]==0 and type(att["original_operation_id"])is str and len(att["original_operation_id"])>0,"ROOT_original_normal")
 for k in ("torch_result","torch_assessment","torch_normal"):check(att[k+"_sha256"]==hashlib.sha256(raw[k]).hexdigest(),"normal_pin_"+k)
 check(actual["complete"] is True and actual["baseline_exact"] is True and actual["status"]=="COMPLETE_INDEX3_SAVED_NODE_TORCH_DIAGNOSTIC_NO_ADOPTION","actual_Torch_complete")
 check(actual["candidate_policy_sha256"]=="88102b197b1c66dcb20115e082d87700817f101eaa3978a1b7ef6ddee0d75990","actual_fixed_index3")
 check(all(actual["candidate_action_laws"][k]["all_32_saved_law_quality_floors_pass"] is True for k in ("continuous_q","fine64_q")),"actual_quality_gate")
 check(assessment["complete"] is True and assessment["shared_public_filtering_not_actor_feature_filtering"] is True and assessment["same_frozen_net_Q32_leaf_values"] is True,"actual_semantics")
 C=load_module("catalog_reader","hepta_phase2_catalog_reader")
 members,_=C.unpack_bundle(raw["bundle"]);problems=C.admit_catalog(members)
 for p in problems:
  p["phi_exact"]=[F.from_float(x) for x in p["phi"]]
  check(all((x*(1<<32)).denominator==1 for x in p["phi_exact"]),"exact_Q32_float")
  p["scales"]=[max(q[m] for q in p["quality"])-min(q[m] for q in p["quality"]) for m in range(4)]
  check(p["scales"][0]==0 and all(x>0 for x in p["scales"][1:]),"fixed_active_rows")
  p["normalized"]=[[float((q[m]-p["kappa"][m])/p["scales"][m]) for m in (1,2,3)] for q in p["quality"]]
  p["baseline"]=C.masses(p["saved_counts"])
 seedlaw=leaf_law(*q0)
 for c,p in enumerate(problems):
  for m in range(4):
   margin=sum(seedlaw[i]*p["quality"][i][m] for i in range(73))-p["kappa"][m]
   check(margin==poly(orig[4*c+m],x0),"seed_direct_quality_equals_original_polynomial")
   if m:check(delta[3*c+m-1]*p["scales"][m]==F.from_float(1e-10),"same_exact_margin_guard")
 references={}
 for label,name in (("incumbent_677d","actual_incumbent_continuous"),("two_stage_index3","actual_index3_continuous")):
  rows=[x for x in assessment["laws"] if x["label"]==label and x["law_kind"]=="continuous_q"]
  check(len(rows)==1 and len(rows[0]["roots"])==8,"one_actual_law")
  laws=[]
  for c,row in enumerate(rows[0]["roots"]):
   law=list(map(frac,row["leaf_probabilities"]))
   check(row["context"]==c and len(law)==73 and sum(law)==1 and min(law)>0,"actual_complete_law")
   check(all(frac(row["quality"][m]["kappa"])==problems[c]["kappa"][j] for j,m in enumerate(C.MODES)),"actual_kappa")
   laws.append(law)
  references[name]=laws
 return {"problems":problems,"q0":q0,"x0":x0,"tau":tau,"gamma":gamma,
         "original_poly":orig,"guarded_poly":guarded,"references":references,"catalog_reader_checks":C.COUNTERS["checks"]}


def numeric_law(q):
 mu=leaf_law(*q)
 check(all(math.isfinite(x) and x>0 for x in mu) and abs(math.fsum(mu)-1)<1e-12,"positive_numeric_law")
 return mu

def recursive_float(problem,mu,profile):
 inner=[local_value([problem["phi"][i] for i in group],[mu[i] for i in group],profile) for group in problem["groups"]]
 outer=local_value([problem["phi"][0]]+[x.value for x in inner],
                   [mu[0]]+[math.fsum(mu[i] for i in group) for group in problem["groups"]],profile)
 sensitivity=[outer.weight_gradient[0]]+[0.0]*72
 for g,group in enumerate(problem["groups"]):
  for j,i in enumerate(group):
   sensitivity[i]=outer.weight_gradient[g+1]+outer.child_gradient[g+1]*inner[g].weight_gradient[j]
 COUNTS["local_float_calls"]+=8
 return outer.value,sensitivity,max([abs(outer.implicit_residual)]+[abs(x.implicit_residual) for x in inner])

def evaluate_z(z,name,problem):
 clock();COUNTS["cohorts"]+=1
 check(len(z)==8 and all(math.isfinite(x) and abs(x)<=32 for x in z),"bounded_logits")
 p=[softmax(tuple(z[4*s:4*s+4])+(0.0,)) for s in range(2)]
 q=[[1/16+(11/16)*x for x in row] for row in p]
 dq=[[[11/16*p[s][a]*(float(a==j)-p[s][j]) for j in range(4)] for a in range(5)] for s in range(2)]
 mu=numeric_law(q);deriv=[[0.0]*8 for _ in range(73)];deriv[0][:4]=dq[0][4]
 for i in range(1,73):
  n,j=1+(i-1)//9,(i-1)%9;a,b=(n-1)//2,4 if j==0 else (j-1)//2;h=.5 if j==0 else .25
  deriv[i]=[h*q[1][b]*x for x in dq[0][a]]+[h*q[0][a]*x for x in dq[1][b]]
 values,gradient,quality,jac=[],[0.0]*8,[],[];residual=0.0
 for data in problem["problems"]:
  value,sens,error=recursive_float(data,mu,PROFILES[name]);values.append(value);residual=max(residual,error)
  for j in range(8):gradient[j]+=math.fsum(sens[i]*deriv[i][j] for i in range(73))/8
  for m in range(3):
   quality.append(math.fsum(mu[i]*data["normalized"][i][m] for i in range(73))-
                  float(problem["gamma"])-float(F.from_float(1e-10)/data["scales"][m+1]))
   jac.append([math.fsum(deriv[i][j]*data["normalized"][i][m] for i in range(73)) for j in range(8)])
 L=math.log(15.0)
 for s in range(2):
  zz=list(z[4*s:4*s+4])+[0.0]
  for a in range(5):
   for b in range(5):
    if a==b:continue
    quality.append(L-zz[a]+zz[b]);row=[0.0]*8
    if a<4:row[4*s+a]-=1
    if b<4:row[4*s+b]+=1
    jac.append(row)
 check(len(quality)==len(jac)==64 and all(math.isfinite(x) for x in values+gradient+quality),"finite_64_constraints")
 return {"value":math.fsum(values)/8,"gradient":gradient,"constraints":quality,"jac":jac,"residual":residual}

def gradient_check(initial,problem):
 rows=[]
 for name in TRAIN:
  base=evaluate_z(initial,name,problem)
  for k,raw in enumerate(([1,-1,1,-1,1,-1,1,-1],[1,2,-1,-2,2,-1,1,-2])):
   norm=math.sqrt(math.fsum(x*x for x in raw));direction=[x/norm for x in raw]
   analytic=math.fsum(x*y for x,y in zip(base["gradient"],direction))
   for h in (1e-4,2e-5):
    plus=evaluate_z([x+h*d for x,d in zip(initial,direction)],name,problem)["value"]
    minus=evaluate_z([x-h*d for x,d in zip(initial,direction)],name,problem)["value"]
    fd=(plus-minus)/(2*h);error=abs(fd-analytic)
    check(error<=1e-7*max(1,abs(fd),abs(analytic)),"coordinate_gradient")
    rows.append({"profile":name,"direction":k,"step":h,"analytic":analytic,"finite_difference":fd,"absolute_error":error})
    COUNTS["gradient_records"]+=1
 return rows

def ray_objective(q,name,problem):
 clock();COUNTS["cohorts"]+=1;mu=numeric_law([[float(x) for x in row] for row in q])
 return math.fsum(recursive_float(data,mu,PROFILES[name])[0] for data in problem["problems"])/8

def final_rays(z,name,problem):
 raw=[]
 for s in range(2):
  words=[F.from_float(x) for x in softmax(tuple(z[4*s:4*s+4])+(0.0,))]
  pp=[x/sum(words) for x in words];raw.append([(1+11*x)/16 for x in pp])
 fixed,factors=zip(*(repair(q) for q in raw))
 dx=[b-a for a,b in zip(problem["x0"],list(fixed[0][:4])+list(fixed[1][:4]))]
 original_coefficients=[ray_coefficients(row,problem["x0"],dx) for row in problem["original_poly"]]
 guarded_coefficients=[ray_coefficients(row,problem["x0"],dx) for row in problem["guarded_poly"]]
 q0=problem["q0"];best={"label":name+":retained_index3","q":q0,"value":ray_objective(q0,name,problem),"ray_index":None};rows=[]
 for k in range(13):
  clock();COUNTS["ray_candidates"]+=1;lam=F(1,1<<k)
  q=[[bounded(a+lam*(b-a)) for a,b in zip(s,t)] for s,t in zip(q0,fixed)]
  for row in q:stage(row)
  orig=[ray_minimum(abc,lam) for abc in original_coefficients]
  guard=[ray_minimum(abc,lam) for abc in guarded_coefficients]
  feasible=all(x[0]>=0 for x in orig+guard)
  value=ray_objective(q,name,problem) if feasible else None
  rows.append({"index":k,"lambda":pair(lam),"root_q":[pair(x) for x in q[0]],"child_q":[pair(x) for x in q[1]],
               "all_32_original_prefix_minima":[pair(x[0]) for x in orig],
               "all_24_guarded_prefix_minima":[pair(x[0]) for x in guard],
               "original_internal_vertices_checked":[i for i,x in enumerate(orig) if x[2]],
               "guarded_internal_vertices_checked":[i for i,x in enumerate(guard) if x[2]],
               "entire_prefix_feasible":feasible,"numeric_objective":value})
  if feasible and value>best["value"]:best={"label":name+":selected_ray","q":q,"value":value,"ray_index":k}
 CANDIDATES.append({"profile":name,"raw_endpoint_q":[[pair(x) for x in row] for row in raw],
   "original_path_polynomials_ABC":[[pair(x) for x in abc] for abc in original_coefficients],
   "guarded_path_polynomials_ABC":[[pair(x) for x in abc] for abc in guarded_coefficients],
   "P15_repair_factors":[pair(x) for x in factors],"rays":rows,"selected_index":best["ray_index"],
   "selected_label":best["label"],"selected_root_q":[pair(x) for x in best["q"][0]],
   "selected_child_q":[pair(x) for x in best["q"][1]],"selected_numeric_objective":best["value"],
   "float_improvement_is_not_acceptance":True})
 return best

def optimize(initial,problem,np,minimize):
 selected=[]
 for name in TRAIN:
  trace={"profile":name,"iterations":[],"entered":True,"returned":False};TRACES.append(trace);last=[None,None]
  def cached(z):
   key=tuple(float(x) for x in z)
   if last[0]!=key:last[:]=[key,evaluate_z(key,name,problem)]
   return last[1]
  def fun(z):COUNTS["objective_calls"]+=1;return -cached(z)["value"]
  def jac(z):COUNTS["objective_calls"]+=1;return -np.array(cached(z)["gradient"])
  def cons(z):COUNTS["constraint_calls"]+=1;return np.array(cached(z)["constraints"])
  def cj(z):COUNTS["constraint_calls"]+=1;return np.array(cached(z)["jac"])
  def callback(z):
   COUNTS["callbacks"]+=1;clock();trace["iterations"].append([float(x) for x in z])
  COUNTS["SLSQP_entered"]+=1;L=math.log(15.0)
  result=minimize(fun,np.array(initial),jac=jac,method="SLSQP",bounds=[(-L,L)]*8,
    constraints={"type":"ineq","fun":cons,"jac":cj},callback=callback,
    options={"maxiter":80,"ftol":1e-12,"disp":False})
  COUNTS["SLSQP_returned"]+=1;z=[float(x) for x in result.x]
  check(len(z)==8 and all(math.isfinite(x) for x in z) and int(result.nit)<=80,"returned_menu")
  trace.update({"returned":True,"success_flag":bool(result.success),"status":int(result.status),
    "message":str(result.message)[:512],"nit":int(result.nit),"nfev":int(result.nfev),"njev":int(result.njev),
    "z":z,"objective":float(-result.fun),"global_optimum":None,"success_flag_is_not_feasibility":True})
  selected.append(final_rays(z,name,problem))
 return selected

def exact_assess(label,laws,problem,R):
 profiles={};quality=[]
 for law,data in zip(laws,problem["problems"]):
  check(len(law)==73 and sum(law)==1 and min(law)>0,"exact_complete_law")
  margins=[sum(law[i]*data["quality"][i][m] for i in range(73))-data["kappa"][m] for m in range(4)]
  quality.append({"context":data["context"],"margins":[pair(x) for x in margins],"pass":[x>=0 for x in margins]})
 for name,p in PROFILES.items():
  clock();COUNTS["exact_cohorts"]+=1
  profile={k:F.from_float(float(getattr(p,k))) for k in ("alpha","beta","cubic","dt")};roots=[]
  for c,(law,data) in enumerate(zip(laws,problem["problems"])):
   clock();phi=data["phi_exact"];rows=[(law[0],phi[0],phi[0])]
   for group in data["groups"]:
    reach=sum(law[i] for i in group)
    val=R.aggregate([(law[i]/reach,phi[i],phi[i]) for i in group],profile);COUNTS["exact_R_calls"]+=1
    rows.append((reach,*val))
   val=R.aggregate(rows,profile);COUNTS["exact_R_calls"]+=1
   roots.append({"context":c,"value":[pair(x) for x in val]})
  mean=[sum(frac(row["value"][j]) for row in roots)/8 for j in (0,1)]
  profiles[name]={"roots":roots,"global_interval":[pair(x) for x in mean],"no_extra_data_mixing_utility":True}
 return {"label":label,"quality":quality,"all_32_quality_pass":all(all(r["pass"]) for r in quality),"profiles":profiles}

def exact_comparisons(selected,problem):
 R=load_module("exact_R","hepta_phase2_original_exact_R")
 check(R.BITS==80 and R.START is None,"original_R_guard_and_precision");R.START=START
 seedlaw=leaf_law(*problem["q0"])
 policies=[("index3_exact_real",[seedlaw]*8),("original_Hamilton16_incumbent",[p["baseline"] for p in problem["problems"]])]
 policies.extend(problem["references"].items());policies.extend((s["label"],[leaf_law(*s["q"])]*8) for s in selected)
 assessed=[exact_assess(label,laws,problem,R) for label,laws in policies];check(len(assessed)==6,"six_comparisons")
 check(assessed[0]["all_32_quality_pass"] and all(x["all_32_quality_pass"] for x in assessed[4:]),"selected_exact_physical_quality")
 differences=[]
 for k,candidate in enumerate(assessed[4:]):
  per={}
  for reference in assessed[:4]:
   d={}
   for name in PROFILES:
    lo,hi=map(frac,candidate["profiles"][name]["global_interval"])
    blo,bhi=map(frac,reference["profiles"][name]["global_interval"]);delta=(lo-bhi,hi-blo)
    d[name]={"delta_interval":[pair(x) for x in delta],"strictly_positive":delta[0]>0,"strictly_negative":delta[1]<0}
   per[reference["label"]]=d
  name=TRAIN[k]
  differences.append({"training_profile":name,"label":candidate["label"],"deltas":per,
    "strict_improvement_over_index3":per["index3_exact_real"][name]["strictly_positive"],
    "strict_improvement_over_original_Hamilton16":per["original_Hamilton16_incumbent"][name]["strictly_positive"],
    "new_F32_Torch_or_fine64_realization":False,"adopted":False})
 return {"policies":assessed,"comparisons":differences,"original_R_bits":R.BITS,"original_R_checks":R.CHECKS,
         "R_START_set_once_to_this_START":True,"original_R_100second_guard_unchanged":True}

def limits():
 check(sys.platform=="linux" and sys.version_info[:3]==(3,12,16) and sys.flags.isolated and sys.dont_write_bytecode,"frozen_python")
 observed={}
 for name,soft,hard in (("CPU",30,31),("AS",536870912,536870912),("FSIZE",1048576,1048576),("NOFILE",64,64),("CORE",0,0)):
  kind=getattr(resource,"RLIMIT_"+name);a,b=resource.getrlimit(kind);hard=hard if b==resource.RLIM_INFINITY else min(hard,b)
  soft=min(soft,hard) if a==resource.RLIM_INFINITY else min(soft,hard,a);resource.setrlimit(kind,(soft,hard));observed[name]=list(resource.getrlimit(kind))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});nice=os.getpriority(os.PRIO_PROCESS,0)
 if nice<15:os.nice(15-nice)
 before={k:os.environ.get(k) for k in THREADS}
 for k in THREADS:os.environ[k]="1"
 signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(45)
 check(importlib.metadata.version("numpy")=="2.3.5" and importlib.metadata.version("scipy")=="1.17.0","frozen_solver")
 return {"python":sys.version,"executable":sys.executable,"numpy":"2.3.5","scipy":"1.17.0","limits":observed,
   "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
   "thread_env_before":before,"thread_env_after":{k:os.environ[k] for k in THREADS},"alarm_seconds":45,
   "work_CPU_seconds":25,"work_wall_seconds":40,"sealing_CPU_seconds":28,"sealing_wall_seconds":43,
   "wall_START_after_stdlib_imports":True,"cgroup":False,"external_watchdog":False}

def main():
 directory=None;owned=False;runtime=None;compared=None;status,reason,exit_code="UNKNOWN_PREFIX",None,1
 try:
  runtime=limits();raw=sys.stdin.buffer.read(32769);check(len(raw)<=32768,"request_bound");spec=parse(raw)
  check(spec["source"]["path"]==str(Path(__file__).resolve()),"own_source");read_pin("source",spec["source"])
  directory=Path(spec["output"]);check(directory.is_absolute() and not directory.exists() and not directory.is_symlink(),"fresh_output")
  directory.mkdir(mode=0o700);owned=True;problem=admit(spec)
  publish(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","input_pins":{k:v["pin"] for k,v in READS.items()},
    "selected_index":3,"original_kappa_unchanged":True,"primary_profile":TRAIN[1],"control_profile":TRAIN[0],
    "three_profiles_separate":True,"tau":pair(problem["tau"]),"gamma":pair(problem["gamma"]),
    "entire_ray_prefix_quality_checked":True,"runtime":runtime,"catalog_reader_checks":problem["catalog_reader_checks"],
    "catalog_reader_only_unpack_bundle_admit_catalog_and_masses_called":True,"catalog_reader_Torch_forward_called":False})
  initial=[]
  for q in problem["q0"]:
   pp=stage(q);initial.extend(math.log(float(x)/float(pp[4])) for x in pp[:4])
  gradients=gradient_check(initial,problem)
  publish(directory,"GRADIENT_CHECK.json",{"schema":SCHEMA+".gradient","records":gradients,"complete":len(gradients)==8,
    "directions":2,"steps":[1e-4,2e-5],"analytic_chain":True})
  import numpy as np
  from scipy.optimize import minimize
  selected=optimize(initial,problem,np,minimize)
  check(COUNTS["SLSQP_entered"]==COUNTS["SLSQP_returned"]==2 and COUNTS["ray_candidates"]==26,"fixed_menu_complete")
  compared=exact_comparisons(selected,problem)
  for entry in READS.values():check(Path(entry["pin"]["path"]).read_bytes()==entry["raw"],"inputs_after_equal")
  status,exit_code="BOUNDED_NDU_PHASE2_MENU_COMPLETE",0
 except Invalid as e:status,reason="REJECTED_INPUT_OR_INVARIANT",str(e)
 except (Limited,MemoryError,TimeoutError) as e:status,reason="UNKNOWN_RESOURCE_LIMIT",type(e).__name__+":"+str(e)
 except OSError as e:status,reason="UNKNOWN_IO",type(e).__name__+":"+str(e)
 except Exception as e:status,reason="UNKNOWN_IMPLEMENTATION",type(e).__name__+":"+str(e)
 primary={"status":status,"reason":reason,"exit_code":exit_code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned or UNSEALED:raise Limited("publication_not_sealable")
  publish(directory,"TRACE.json",{"schema":SCHEMA+".trace","records":TRACES,"maxiter":80,"ftol":1e-12})
  publish(directory,"CANDIDATES.json",{"schema":SCHEMA+".candidates","records":CANDIDATES})
  publish(directory,"EXACT_COMPARISONS.json",{"schema":SCHEMA+".exact","result":compared})
  publish(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"finite_menu_complete":exit_code==0,
    "global_optimum":None,"new_model_or_F32_candidate_execution":False,"adopted":False,
    "all_original_32_kappa_unchanged":True,"normal_exit0_eight_files_required":True})
  publish(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,"CPU_seconds":time.process_time(),
    "wall_seconds":time.monotonic()-START,"maxrss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
    "new_model_encoder_generator_BP_or_sampling_calls":0,"new_SLSQP_calls":COUNTS["SLSQP_entered"],
    "recursive_objective_new_evaluations_counted":True,"inputs_before_after_verified":exit_code==0})
  publish(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(FILES),"manifest_excludes_itself":True})
  check({p.name for p in directory.iterdir()}=={x["name"] for x in FILES},"exact_namespace")
  check(exit_code!=0 or len(FILES)==8,"eight_complete_success_files");complete=True
 except Exception as e:status,reason,exit_code="UNKNOWN_PUBLICATION_PREFIX",type(e).__name__+":"+str(e),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":exit_code,"primary":primary,"publication_complete":complete,
   "files":len(FILES),"bytes":sum(x["bytes"] for x in FILES)},sort_keys=True),flush=True)
 return exit_code

if __name__=="__main__":
 raise SystemExit(main())
