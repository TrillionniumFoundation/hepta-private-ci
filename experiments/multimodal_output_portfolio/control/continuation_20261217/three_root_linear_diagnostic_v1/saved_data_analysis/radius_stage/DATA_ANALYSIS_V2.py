"""Audit saved diagnostic bytes only. No model imports, forwards, optimization, or AST."""
from pathlib import Path
from fractions import Fraction
import hashlib
import itertools
import json
import math
import os
import stat
import struct
import time

ROOT = Path("/tmp/hepta_ndu_20261217/geometry_originals")
OUT = Path("/tmp/hepta_ndu_20261217/runtime_geometry_analysis_v2")
EXPECTED_RESULT = "7ce63cb4973f8fd84413512880cb9d1202506fe3265120550f53390091e8a449"
START = time.monotonic()
OBS = []
RAW = {}

def identity_read(name, size, sha):
    path = ROOT / name
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        assert stat.S_ISREG(a.st_mode) and a.st_size == size
        pieces = []
        left = size + 1
        while left:
            b = os.read(fd, min(left, 1048576))
            if not b:
                break
            pieces.append(b)
            left -= len(b)
        data = b"".join(pieces)
        b = os.fstat(fd)
        version = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        assert version(a) == version(b)
        assert len(data) == size and hashlib.sha256(data).hexdigest() == sha
        OBS.append({"name": name, "bytes": size, "sha256": sha,
                    "local_before_after_version": list(version(a))})
        return data
    finally:
        os.close(fd)

RRAW = identity_read("RESULT.json", 21249, EXPECTED_RESULT)
R = json.loads(RRAW)
assert R["complete"] and R["reconstructed_trial_matches_original_commitments"]
OUT.mkdir(mode=0o700, parents=True, exist_ok=False)

def read(name):
    if name not in RAW:
        pin = R["completed_files"][name]
        RAW[name] = identity_read(name, pin["bytes"], pin["sha256"])
    return RAW[name]

def saved(name, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()
    with (OUT / name).open("xb") as stream:
        stream.write(data)
    return {"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def rat(x):
    return [str(x.numerator), str(x.denominator)]

def power(k):
    return Fraction(1 << k, 1) if k >= 0 else Fraction(1, 1 << (-k))

def floats(name, width):
    raw = read(name)
    mb, eb, base = (23, 8, -149) if width == 32 else (52, 11, -1074)
    form = "<I" if width == 32 else "<Q"
    vals, common = [], None
    for (word,) in struct.iter_unpack(form, raw):
        exp = (word >> mb) & ((1 << eb) - 1)
        mant = word & ((1 << mb) - 1)
        assert exp != (1 << eb) - 1
        value = mant if exp == 0 else ((1 << mb) | mant) << (exp - 1)
        value = -value if word >> (mb + eb) else value
        vals.append(value)
        if value:
            trailing = (abs(value) & -abs(value)).bit_length() - 1
            common = trailing if common is None else min(common, trailing)
    common = common or 0
    return [x >> common for x in vals], base + common

Zflat, EZ = floats("soft_features_Z.f32le", 32)
S, ES = floats("soft_head25_parameters.f32le", 32)
assert len(Zflat) == 408 and len(S) == 109225
Z = [Zflat[i*17:(i+1)*17] for i in range(24)]
assert all(Fraction(row[16]) * power(EZ) == 1 for row in Z)
assert all(-4 <= Fraction(x)*power(ES) <= 4 for x in S)
C = json.loads(read("constraints.json"))
GROUPS = [tuple(row) for row in C["groups"]]
assert len(GROUPS) == 369 and len(set(GROUPS)) == 369
assert GROUPS == sorted(GROUPS, key=lambda row: (row[0], row[1]))
assert C["competitors_exclude_target"] and C["competitor_count"] == 66027
LEGAL = {0: C["legal_first"], 1: C["legal_other"]}
for row in LEGAL.values():
    assert row == sorted(set(row)) and all(type(x) is int and 0 <= x <= 256 for x in row)
assert LEGAL[0] == list(range(128)) + list(range(194,245))
assert LEGAL[1] == LEGAL[0] + [256]

def logits(parameters):
    assert len(parameters) == 109225
    scores = [0] * (24*25*257)
    for p in range(25):
        for token in range(257):
            b = parameters[(p*257+token)*17:(p*257+token+1)*17]
            for v, z in enumerate(Z):
                scores[(v*25+p)*257+token] = sum(a*c for a,c in zip(b,z))
    return scores

SS = logits(S)
E_SCORE = ES + EZ
NZ = [sum(x*x for x in z) for z in Z]

def index(p,v,t):
    return (v*25+p)*257+t

def best_record(old, candidate):
    if old is None or candidate["num"]*old["den"] > old["num"]*candidate["den"]:
        return candidate
    return old

def public_record(row):
    value = Fraction(row["num"],row["den"]) * power(2*ES)
    keep = {k:v for k,v in row.items() if k not in ("num","den")}
    keep["q_integer_at_score_exponent"] = str(keep["q_integer_at_score_exponent"])
    keep["lower_squared_exact"] = rat(value)
    keep["lower_squared_point"] = float(value)
    return keep, value

def radius_bounds(beta):
    gamma = beta / power(E_SCORE)
    assert gamma.denominator == 1
    gamma = gamma.numerator
    singles = [None]*25
    pairs = [None]*25
    n_single = n_pair = 0
    zero_conflicts = []
    box_failures = []
    for p,v,t in GROUPS:
        menu = LEGAL[int(p>0)]
        assert t in menu
        target = SS[index(p,v,t)]
        for rival in menu:
            if rival == t:
                continue
            n_single += 1
            q = max(gamma-target+SS[index(p,v,rival)],0)
            cand = {"kind":"single","slot":p,"view":v,"target":t,"rival":rival,
                    "q_integer_at_score_exponent":q,"num":q*q,"den":2*NZ[v]}
            singles[p] = best_record(singles[p],cand)
    for p in range(25):
        rows = [row for row in GROUPS if row[0] == p]
        for (_,i,a),(_,k,b) in itertools.combinations(rows,2):
            if a == b:
                continue
            assert a in LEGAL[int(p>0)] and b in LEGAL[int(p>0)]
            n_pair += 1
            d = [x-y for x,y in zip(Z[i],Z[k])]
            n = sum(x*x for x in d)
            base_gap = SS[index(p,i,a)]-SS[index(p,i,b)]-SS[index(p,k,a)]+SS[index(p,k,b)]
            q = max(2*gamma-base_gap,0)
            if not n:
                if q:
                    zero_conflicts.append([p,i,k,a,b])
                continue
            if 2*beta > 8*sum(abs(x) for x in d)*power(EZ):
                box_failures.append([p,i,k,a,b])
            cand = {"kind":"opposite_targets_pair","slot":p,"views":[i,k],"targets":[a,b],
                    "q_integer_at_score_exponent":q,"num":q*q,"den":2*n}
            pairs[p] = best_record(pairs[p],cand)
    assert n_single == 66027 and n_pair == 2826
    total = Fraction(0)
    output = []
    for p in range(25):
        a, va = public_record(singles[p])
        b, vb = public_record(pairs[p]) if pairs[p] is not None else (None,Fraction(0))
        selected = b if vb>va else a
        total += max(va,vb)
        output.append({"slot":p,"single_max":a,"pair_max":b,"selected":selected})
    return {"beta":rat(beta),"score_integer_exponent":E_SCORE,"parameter_integer_exponent":ES,
            "feature_integer_exponent":EZ,"single_constraints_checked":n_single,
            "pair_constraints_checked":n_pair,"slots":output,
            "global_lower_squared":rat(total),"global_lower_squared_point":float(total),
            "global_lower_norm_point":math.sqrt(float(total)),
            "strictly_excludes_radius8_in_exact_affine_problem":total>64,
            "zero_feature_pair_conflicts":zero_conflicts,"necessary_box_pair_failures":box_failures,
            "same_slot_bounds_not_summed":True,"actual_F32_infeasibility_claimed":False}

BOUND = {"schema":"hepta.saved-linear-data.physical-radius-bounds.v1",
         "actual_result_sha256":EXPECTED_RESULT,"model_or_candidate_executions":0,
         "analysis":"Exact integer/Fraction arithmetic on saved data, no solver",
         "rows":[radius_bounds(Fraction(1,256)),radius_bounds(Fraction(1,128))],
         "input_observations":OBS[:],"elapsed_data_seconds":time.monotonic()-START}
pin = saved("RADIUS_BOUNDS.json",BOUND)
print(json.dumps({"phase":"bounds_saved","output":pin,"summaries":[
    {k:row[k] for k in ("beta","global_lower_squared_point","global_lower_norm_point",
       "strictly_excludes_radius8_in_exact_affine_problem","zero_feature_pair_conflicts",
       "necessary_box_pair_failures")} for row in BOUND["rows"]]},allow_nan=False),flush=True)

T, ET = floats("reconstructed_trial_head25_parameters.f32le",32)
B, EB = floats("generated_head25_parameters.f64le",64)
AV, EA = floats("reconstructed_trial_logits25.f32le",32)
DGV, EDG = floats("generated_logits25.f64le",64)
DCV, EDC = floats("cast_parameters_logits25.f64le",64)
assert len(T)==len(B)==109225
assert len(AV)==len(DGV)==len(DCV)==154200
GC = logits(B)
CC = logits(T)
E = min(EB+EZ,ET+EZ,EA,EDG,EDC)
stage = {
    "generated_exact_affine":[x << (EB+EZ-E) for x in GC],
    "cast_exact_affine":[x << (ET+EZ-E) for x in CC],
    "actual_F32":[x << (EA-E) for x in AV],
    "saved_generated_F64_point":[x << (EDG-E) for x in DGV],
    "saved_cast_F64_point":[x << (EDC-E) for x in DCV],
}
gamma = Fraction(1,256)/power(E)
assert gamma.denominator==1
gamma=gamma.numerator
ERRORS = {
    "parameter_cast":("cast_exact_affine","generated_exact_affine"),
    "F32_kernel":("actual_F32","cast_exact_affine"),
    "F64_generated_dot":("saved_generated_F64_point","generated_exact_affine"),
    "F64_cast_dot":("saved_cast_F64_point","cast_exact_affine"),
    "total_actual_minus_generated":("actual_F32","generated_exact_affine"),
}
def error_record(value, flat):
    v,rem=divmod(flat,25*257)
    p,t=divmod(rem,257)
    return {"absolute_integer":str(value),"common_exponent":E,
            "absolute_exact":rat(Fraction(value)*power(E)),
            "absolute_point":math.ldexp(float(value),E),"view":v,"slot":p,"token":t}

global_errors={}
for name,(left,right) in ERRORS.items():
    best=(0,0)
    for flat,(a,b) in enumerate(zip(stage[left],stage[right])):
        delta=abs(a-b)
        if delta>best[0]:
            best=(delta,flat)
    global_errors[name]=error_record(*best)
counts={name:{"negative":0,"zero":0,"positive":0,"gamma_passed":0,
             "generation_2gamma_passed":0} for name in stage}
groups=[]
minimum={name:None for name in stage}
legal_errors={name:(0,0) for name in ERRORS}
active_errors={name:(0,0) for name in ERRORS}
DGF=struct.unpack("<154200d",read("generated_logits25.f64le"))
DCF=struct.unpack("<154200d",read("cast_parameters_logits25.f64le"))
AF=struct.unpack("<154200f",read("reconstructed_trial_logits25.f32le"))
point_threshold_disagreements=[]
pr=json.loads(read("precision.json"))
prrows={(r[0],r[1]):r for r in pr["rows"]}
assert len(prrows)==369
for p,v,t in GROUPS:
    legal=LEGAL[int(p>0)]
    competitors=[r for r in legal if r!=t]
    margins,rivals={},{}
    for name,values in stage.items():
        rival=max(competitors,key=lambda r:(values[index(p,v,r)],-r))
        g=values[index(p,v,t)]-values[index(p,v,rival)]
        rivals[name]=rival
        margins[name]=g
        counts[name]["negative" if g<0 else "zero" if g==0 else "positive"]+=1
        counts[name]["gamma_passed"]+=g>=gamma
        counts[name]["generation_2gamma_passed"]+=g>=2*gamma
        if minimum[name] is None or g<minimum[name]["value"]:
            minimum[name]={"value":g,"slot":p,"view":v,"target":t,"rival":rival}
    errors={}
    for name,(left,right) in ERRORS.items():
        best=max((abs(stage[left][index(p,v,r)]-stage[right][index(p,v,r)]),index(p,v,r))
                 for r in legal)
        errors[name]=best[0]
        if best[0]>legal_errors[name][0]:
            legal_errors[name]=best
    assert margins["actual_F32"]>=margins["generated_exact_affine"]-2*(errors["parameter_cast"]+errors["F32_kernel"])
    for name,(left,right) in ERRORS.items():
        full_best=max((abs(stage[left][index(p,v,r)]-stage[right][index(p,v,r)]),index(p,v,r)) for r in range(257))
        if full_best[0]>active_errors[name][0]:
            active_errors[name]=full_best
    prior=prrows[(p,v)]
    assert prior[2]==t and prior[3]==rivals["saved_generated_F64_point"]
    assert prior[5]==rivals["saved_cast_F64_point"] and prior[7]==rivals["actual_F32"]
    assert Fraction(margins["actual_F32"])*power(E)==Fraction(int(prior[8]),1<<149)
    parameter_point=max(abs(DGF[index(p,v,r)]-DCF[index(p,v,r)]) for r in range(257))
    kernel_point=max(abs(DCF[index(p,v,r)]-AF[index(p,v,r)]) for r in range(257))
    assert struct.pack(">d",parameter_point).hex()==prior[9]
    assert struct.pack(">d",kernel_point).hex()==prior[10]
    assert struct.pack(">d",DGF[index(p,v,t)]-DGF[index(p,v,prior[3])]).hex()==prior[4]
    assert struct.pack(">d",DCF[index(p,v,t)]-DCF[index(p,v,prior[5])]).hex()==prior[6]
    if (margins["generated_exact_affine"]>=2*gamma)!=(margins["saved_generated_F64_point"]>=2*gamma):
        point_threshold_disagreements.append({"slot":p,"view":v,"target":t,
          "exact_gap":rat(Fraction(margins["generated_exact_affine"])*power(E)),
          "point_gap":rat(Fraction(margins["saved_generated_F64_point"])*power(E))})
    groups.append({"slot":p,"view":v,"target":t,"rivals":rivals,
        "margins_integer_at_common_exponent":{k:str(x) for k,x in margins.items()},
        "max_legal_logit_error_integer":{k:str(x) for k,x in errors.items()},
        "actual_vs_exact_error_inequality_verified":True})

def edit_stats(parameters, exponent):
    ex=min(ES,exponent)
    delta=[(a<<(exponent-ex))-(b<<(ES-ex)) for a,b in zip(parameters,S)]
    total=sum(x*x for x in delta)
    bias=sum(x*x for j,x in enumerate(delta) if j%17==16)
    norm=Fraction(total)*power(2*ex)
    return {"norm_squared_exact":rat(norm),"norm_point":math.sqrt(float(norm)),
            "box_verified":all(-4<=Fraction(x)*power(exponent)<=4 for x in parameters),
            "radius8_verified":norm<=64,"bias_edit_energy_fraction":rat(Fraction(bias,total)),
            "bias_edit_energy_fraction_point":float(Fraction(bias,total))}
edit={"generated_F64_words":edit_stats(B,EB),"trial_F32_words":edit_stats(T,ET)}
assert Fraction(*map(int,edit["trial_F32_words"]["norm_squared_exact"])) == Fraction(
    int(R["actual_reconstructed_f32_edit_squared_units_2pow_minus298"]),1<<298)

def dual_witness(bound):
    beta=Fraction(*map(int,bound["beta"]))
    support=[]
    for slot in bound["slots"]:
        row=slot["selected"]
        q=int(row["q_integer_at_score_exponent"])
        if not q:
            continue
        p=row["slot"]
        if row["kind"]=="single":
            v,t,r=row["view"],row["target"],row["rival"]
            denom=2*NZ[v]
            spec=[(p,v,t,r)]
        else:
            i,k=row["views"]
            a,b=row["targets"]
            denom=2*sum((x-y)**2 for x,y in zip(Z[i],Z[k]))
            spec=[(p,i,a,b),(p,k,b,a)]
        lam=Fraction(q,denom)*power(ES-EZ)
        assert lam>0
        support.extend((p,v,t,r,lam) for p,v,t,r in spec)
    y,c={},Fraction(0)
    for p,v,t,r,lam in support:
        assert (p,v,t) in GROUPS and r in LEGAL[int(p>0)] and r!=t
        c+=lam*(beta-(SS[index(p,v,t)]-SS[index(p,v,r)])*power(E_SCORE))
        for j,z in enumerate(Z[v]):
            x=lam*z*power(EZ)
            kt,kr=(p*257+t)*17+j,(p*257+r)*17+j
            y[kt]=y.get(kt,Fraction(0))+x
            y[kr]=y.get(kr,Fraction(0))-x
    halfnorm,dotprod,ynorm,boxsupport=Fraction(0),Fraction(0),Fraction(0),Fraction(0)
    clipped=0
    for i,a in y.items():
        low,high=-4-S[i]*power(ES),4-S[i]*power(ES)
        v=min(max(a,low),high)
        clipped+=v!=a
        halfnorm+=v*v/2
        dotprod+=a*v
        ynorm+=a*a
        boxsupport+=a*(high if a>=0 else low)
    dual=c+halfnorm-dotprod
    plain=c-ynorm/2
    expected=Fraction(*map(int,bound["global_lower_squared"]))/2
    assert plain==expected and dual>=plain
    return {"beta":rat(beta),"support":[{"slot":p,"view":v,"target":t,"rival":r,
             "lambda":rat(lam)} for p,v,t,r,lam in support],
            "nonzero_support_count":len(support),"c":rat(c),"y_norm_squared":rat(ynorm),
            "box_support":rat(boxsupport),"box_support_contradiction":c>boxsupport,
            "unboxed_dual":rat(plain),"boxed_dual":rat(dual),
            "physical_squared_radius_lower":rat(max(Fraction(0),2*dual)),
            "physical_squared_radius_lower_point":float(max(Fraction(0),2*dual)),
            "strict_R8_contradiction":2*dual>64,"active_clip_coordinates":clipped,
            "new_model_parameters_produced":False}

duals=[dual_witness(row) for row in BOUND["rows"]]
dualpin=saved("EXACT_DUAL_WITNESSES.json",{"schema":"hepta.saved-linear-data.closed-form-dual.v1",
    "source":"closed-form scaling of already selected necessary-bound rows; no iterative solver",
    "actual_result_sha256":EXPECTED_RESULT,"witnesses":duals})
for name,record in minimum.items():
    record["gap_exact"]=rat(Fraction(record.pop("value"))*power(E))
    record["gap_point"]=float(Fraction(*map(int,record["gap_exact"])))
REPORT={"schema":"hepta.saved-linear-data.exact-affine-vs-saved-kernel.v1",
    "actual_result_sha256":EXPECTED_RESULT,"common_logit_integer_exponent":E,
    "stage_counts":counts,"minimum_margins":minimum,"parameter_edit":edit,
    "all_saved_logits_error_maxima":global_errors,
    "constraint_legal_logits_error_maxima":{name:error_record(*x) for name,x in legal_errors.items()},
    "active_group_all257_logits_error_maxima":{name:error_record(*x) for name,x in active_errors.items()},
    "saved_precision_rows_point_fields_reproduced":369,
    "generated_exact_vs_saved_point_2gamma_disagreements":point_threshold_disagreements,
    "groups":groups,"input_observations":OBS[:],
    "scope":{"saved_reconstruction_not_historical_unsaved_F64":True,"model_executions":0,
      "candidate_optimizer_executions":0,"AST":False,"H_calls":0,"all_group_error_inequalities_exact":True,
      "uniform_future_kernel_error_bound_claimed":False,"exact_affine_infeasibility_implies_F32_infeasibility":False},
    "elapsed_data_seconds":time.monotonic()-START}
precisionpin=saved("EXACT_G_C_A.json",REPORT)
print(json.dumps({"phase":"exact_data_complete","dual_output":dualpin,"precision_output":precisionpin,
    "stage_counts":counts,"minimum_margins":minimum,
    "legal_error_points":{name:error_record(*x)["absolute_point"] for name,x in legal_errors.items()},
    "edit":edit,"dual_lower_squared":[x["physical_squared_radius_lower_point"] for x in duals],
    "input_files_read":len(OBS),"data_elapsed_seconds":time.monotonic()-START},allow_nan=False),flush=True)

