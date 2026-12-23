"""Post hoc exact norm-dual certificate for two already accepted P/P+ candidates.
No search, edited checkpoint output, neural forward, policy-value DP, or training.
No new optimizer or forward/path/value evaluation; exact existing words only.
"""
import sys
import time
ENTRY = time.monotonic()
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import traceback
from fractions import Fraction as F

ENTRY_CHILD_USAGE = resource.getrusage(resource.RUSAGE_CHILDREN)
ENTRY_CHILD_CPU = ENTRY_CHILD_USAGE.ru_utime + ENTRY_CHILD_USAGE.ru_stime

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def unique(pairs):
    out = {}
    for k,v in pairs:
        need(k not in out, "duplicate JSON key")
        out[k] = v
    return out

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def exact_word(w):
    e = (w >> 52) & 2047
    need(e != 2047, "finite F64 word")
    m = w & ((1 << 52)-1)
    k = -1074 if e == 0 else e - 1075
    if e: m |= 1 << 52
    if w >> 63: m = -m
    return F(m << k) if k >= 0 else F(m,1 << -k)

def word(x):
    need(type(x) is float and math.isfinite(x), "typed finite F64")
    return struct.unpack("<Q",struct.pack("<d",x))[0]

def exact_float(x):
    return exact_word(word(x))

def ratio(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}

def dyadic(x):
    if not x: return {"coefficient_hex":"0","exponent":0}
    n,d = x.numerator,x.denominator
    need(d & (d-1) == 0, "dyadic result")
    k = (abs(n) & -abs(n)).bit_length()-1
    return {"coefficient_hex":("-" if n<0 else "")+format(abs(n)>>k,"x"),
            "exponent":k-(d.bit_length()-1)}

def unscalar(x):
    need(set(x)=={"coefficient_hex","exponent"}, "exact scalar schema")
    n,k = int(x["coefficient_hex"],16),x["exponent"]
    return F(n << k) if k >= 0 else F(n,1 << -k)

def typed(a,b):
    if type(a) is not type(b): return False
    if type(a) is float: return word(a)==word(b)
    if type(a) is list: return len(a)==len(b) and all(typed(x,y) for x,y in zip(a,b))
    if type(a) is dict: return set(a)==set(b) and all(typed(a[k],b[k]) for k in a)
    return a==b

def stable_read(path, expected):
    flags = os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(path,flags)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1, "regular unique input")
        chunks=[]
        while True:
            b=os.read(fd,1<<20)
            if not b: break
            chunks.append(b)
        raw=b"".join(chunks)
        after=os.fstat(fd)
        current=os.stat(path,follow_symlinks=False)
        signature=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(signature(before)==signature(after)==signature(current), "changed input")
        need(pin(raw)==expected,"complete input pin")
        return raw, {"path":str(path),"version":list(signature(after)),**pin(raw)}
    finally: os.close(fd)

def save(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    need(len(raw)<=3*(1<<20),"fixed complete report cap")
    with path.open("xb") as f:
        need(f.write(raw)==len(raw),"complete output")
        f.flush();os.fsync(f.fileno())
    need(path.read_bytes()==raw,"complete output readback")
    return pin(raw)

def head(model):
    net=model["network"]
    need(len(net["w2"])==len(net["b2"])==4 and all(len(x)==48 for x in net["w2"]),"fixed 4x49 head")
    return [word(v) for r,b in zip(net["w2"],net["b2"]) for v in [*r,b]]

def timeout(signum,frame):
    raise TimeoutError("fixed posthoc dual certificate watchdog")


def decoded_problem(raw_hex, expected_sha):
    raw=bytes.fromhex(raw_hex)
    need(sha(raw)==expected_sha and raw[:8]==b"HNPLAN01","pinned original problem wire")
    dimensions,rows=struct.unpack("<II",raw[8:16])
    need(dimensions==147 and 0<rows<=2048 and len(raw)==16+rows*148*8,"complete problem extent")
    words=list(struct.iter_unpack("<148Q",raw[16:]))
    rhs=[exact_word(row[0]) for row in words]
    matrix=[[exact_word(w) for w in row[1:]] for row in words]
    return raw,rhs,matrix,words

def inspect_world(world, report, overall, parent, work):
    prior=next(w for w in overall["worlds"] if w["world"]==world)
    final_raw=bytes.fromhex(report["final_checkpoint_hex"])
    need(report["accepted"] is True and sha(final_raw)==report["final_sha256"]==prior["candidate_sha256"],"accepted full candidate identity")
    candidate=parse(final_raw)
    old_words=head(parent);new_words=head(candidate)
    protected=copy.deepcopy(candidate)
    protected["network"]["w2"][:3]=copy.deepcopy(parent["network"]["w2"][:3])
    protected["network"]["b2"][:3]=parent["network"]["b2"][:3]
    need(typed(protected,parent) and new_words[147:]==old_words[147:],"all non-Q typed fields protected")
    delta=[exact_word(b)-exact_word(a) for a,b in zip(old_words[:147],new_words[:147])]
    radius=sum((exact_word(w)**2 for w in old_words[:147]),F(0))/4
    upper=sum((v*v for v in delta),F(0));work["norm_square_products"]+=294
    need(upper==unscalar(prior["exact_budget"]["distance"]) and upper<=radius,"original exact upper and radius")
    semantic=report["generated_summary"]
    numerical=report["numerical_planning"]
    solver=report["composed"]["planning"]["solver"]
    p_raw,b,c,p_words=decoded_problem(semantic["problem_wire_hex"],prior["semantic_problem_sha256"])
    pp_raw,bp,cp,pp_words=decoded_problem(numerical["numerical_problem_wire_hex"],prior["numerical_problem_sha256"])
    need(len(b)==prior["complete_unique_rows"] and len(b)==len(bp) and c==cp,"original matrix and full row order")
    need(solver["input_problem_sha256"]==sha(pp_raw),"solver actually used pinned numerical Pplus")
    multipliers=[F(0)]*len(b);seen=set()
    for item in solver["nonzero_multipliers"]:
        need(set(item)=={"row","word"} and type(item["row"]) is int,"typed sparse multiplier")
        i=item["row"]
        need(0<=i<len(b) and i not in seen and type(item["word"]) is str and len(item["word"])==16,"unique complete multiplier support")
        v=exact_word(int(item["word"],16));need(v>0,"every sparse nonzero multiplier is finite and strictly positive")
        multipliers[i]=v;seen.add(i)
    need(len(set(solver["active_rows"]))==len(solver["active_rows"]) and all(type(i) is int and 0<=i<len(b) for i in solver["active_rows"]),"original active-row list")
    need(seen.issubset(set(solver["active_rows"])),"nonzero multiplier belongs to saved active set")
    point_words=solver["point_words"]
    need(len(point_words)==147 and all(type(w) is str and len(w)==16 for w in point_words),"complete original proposal words")
    point=[exact_word(int(w,16)) for w in point_words]
    u=[F(0)]*147
    for i in sorted(seen):
        for j in range(147):
            u[j]+=multipliers[i]*c[i][j];work["dual_vector_products"]+=1
    u2=sum((x*x for x in u),F(0));work["norm_square_products"]+=147
    lambda_b=sum((multipliers[i]*b[i] for i in sorted(seen)),F(0))
    lambda_bp=sum((multipliers[i]*bp[i] for i in sorted(seen)),F(0))
    work["rhs_dual_products"]+=2*len(seen)
    dual=2*lambda_b-u2
    numerical_dual=2*lambda_bp-u2
    slacks=[];numerical_slacks=[]
    row_descriptions=[]
    for i in range(len(b)):
        value=sum((c[i][j]*delta[j] for j in range(147)),F(0));work["primal_row_products"]+=147
        slack=value-b[i];slackp=value-bp[i]
        slacks.append(slack);numerical_slacks.append(slackp)
        zero_common=all(c[i][j]+c[i][49+j]+c[i][98+j]==0 for j in range(49))
        row_descriptions.append({"row":i,"common_null":zero_common,"positive_multiplier":i in seen,
                                 "slack":dyadic(slack),"numerical_slack_diagnostic":dyadic(slackp),
                                 "multiplier":dyadic(multipliers[i])})
    need(all(s>=0 for s in slacks),"actual stored delta feasible for every original semantic row")
    negative_pplus=[i for i,s in enumerate(numerical_slacks) if s<0]
    need(negative_pplus==prior["exact_halfspaces"]["numerical_Pplus_negative_rows_diagnostic_only"],"original Pplus negative-row diagnostic identity")
    stationarity=sum(((delta[j]-u[j])**2 for j in range(147)),F(0));work["norm_square_products"]+=147
    complementary=sum((multipliers[i]*slacks[i] for i in sorted(seen)),F(0));work["complementarity_products"]+=len(seen)
    gap=upper-dual
    need(gap==stationarity+2*complementary and stationarity>=0 and complementary>=0 and gap>=0,"exact dual gap decomposition")
    lower=max(F(0),dual);tight_gap=upper-lower
    need(0<=lower<=upper,"valid complete exact norm interval")
    common_sums=[delta[j]+delta[49+j]+delta[98+j] for j in range(49)]
    u_common_sums=[u[j]+u[49+j]+u[98+j] for j in range(49)]
    common_energy=sum((v*v for v in common_sums),F(0))/3;work["norm_square_products"]+=49
    active_common_null=all(row_descriptions[i]["common_null"] for i in seen)
    if active_common_null:need(all(v==0 for v in u_common_sums),"dual active-row common-null implication")
    return {
      "world":world,"candidate_sha256":prior["candidate_sha256"],
      "semantic_problem_sha256":sha(p_raw),"numerical_problem_sha256":sha(pp_raw),
      "rows":len(b),"dimensions":147,"positive_dual_multipliers":len(seen),"saved_active_rows":solver["active_rows"],
      "exact_original_P_primal_feasible":True,"original_radius_squared":dyadic(radius),
      "minimum_squared_norm_lower_bound":dyadic(lower),"stored_candidate_squared_norm_upper_bound":dyadic(upper),
      "unclamped_original_P_dual":dyadic(dual),"exact_upper_minus_lower":dyadic(tight_gap),
      "dual_gap_identity":{"upper_minus_unclamped_dual":dyadic(gap),"stationarity_squared_residual":dyadic(stationarity),
                           "twice_complementarity":dyadic(2*complementary),"verified":True},
      "distance_to_unique_real_P_minimizer_squared_upper_bound":dyadic(tight_gap),
      "numerical_Pplus_dual_lower_bound_only":dyadic(numerical_dual),
      "stored_candidate_is_Pplus_feasible":not negative_pplus,"numerical_Pplus_negative_rows":negative_pplus,
      "Pplus_candidate_is_not_used_as_feasible_upper":True,
      "row_common_null_count":sum(x["common_null"] for x in row_descriptions),
      "all_positive_dual_rows_common_null":active_common_null,
      "stored_delta_common_squared_energy":ratio(common_energy),
      "common_null_does_not_assert_all_constraints_are_gauge_invariant":True,
      "approximate_display":{"lower":float(lower),"upper":float(upper),"gap":float(tight_gap),
                             "relative_gap_to_upper":float(tight_gap/upper) if upper else None,
                             "distance_to_real_minimizer_upper":math.sqrt(float(tight_gap)),
                             "unclamped_dual":float(dual),"Pplus_dual":float(numerical_dual),
                             "stationarity_squared":float(stationarity),"twice_complementarity":float(2*complementary)},
      "all_rows":row_descriptions,"old_Q147_words":[format(w,"016x") for w in old_words[:147]],
      "candidate_Q147_words":[format(w,"016x") for w in new_words[:147]],
      "stored_delta":[dyadic(v) for v in delta],"dual_vector":[dyadic(v) for v in u],
      "original_point_words":point_words,"original_sparse_multiplier_words":solver["nonzero_multipliers"],
      "semantic_P_wire_hex":p_raw.hex(),"numerical_Pplus_wire_hex":pp_raw.hex(),
      "norm_scope":"unique real minimum over the fixed original compiled sufficient polyhedron P; radius added without changing this minimum because the stored candidate is feasible",
      "global_policy_or_original_all_weights_optimality_claim":False,
      "new_QR_or_weight_proposal":False
    }

def main():
    need(sys.flags.optimize==0 and len(sys.argv)==3,"frozen unoptimized invocation")
    protocol_path=Path(sys.argv[1]);protocol_raw=protocol_path.read_bytes()
    need(sha(protocol_raw)==sys.argv[2],"complete frozen protocol SHA")
    p=parse(protocol_raw)
    need(p["status"]=="FROZEN_POSTHOC_DUAL_CERTIFICATE","frozen certificate scope")
    need(pin(Path(__file__).read_bytes())==p["source"],"exact source bytes")
    need(protocol_path.parent==Path(p["remote_owner_root"]),"new fixed isolated owner")
    need(Path(sys.executable).resolve()==Path(p["python"]["path"]),"actual Python path")
    need(pin(Path(sys.executable).read_bytes())==p["python"]["pin"],"complete Python identity")
    resource.setrlimit(resource.RLIMIT_CPU,(8,9))
    resource.setrlimit(resource.RLIMIT_AS,(384*(1<<20),384*(1<<20)))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.signal(signal.SIGALRM,timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.001,24-(time.monotonic()-ENTRY)))
    out=protocol_path.parent/"actual_v1";out_owned=False;reserve=out/"RECEIPT_RESERVE.bin";reserve_owned=False
    work={"norm_square_products":0,"dual_vector_products":0,"rhs_dual_products":0,"primal_row_products":0,"complementarity_products":0}
    result={"status":"FAILED_RETAINED","complete":False,"protocol_sha256":sha(protocol_raw),
            "new_neural_forward":0,"new_policy_value_DP":0,"new_QR":0,"new_training":0,
            "new_graphs":0,"new_model_files":0,"hypotheses_chosen_after_original_results":True,
            "population_inference":False,"global_policy_optimality_claim":False}
    failure=None
    worlds=[]
    try:
        out.mkdir();out_owned=True
        with reserve.open("xb") as f:
            reserve_owned=True
            f.write(hashlib.shake_256(b"hepta.posthoc.q147.dual-certificate.v1").digest(1<<20));f.flush();os.fsync(f.fileno())
        blobs={};bindings=[]
        for name,spec in p["inputs"].items():
            raw,binding=stable_read(Path(spec["path"]),spec["pin"]);blobs[name]=raw;bindings.append(binding)
        parent=parse(blobs["parent"]);overall=parse(blobs["original_result"])
        need(overall["accepted_candidates"]==2 and overall["protocol_sha256"]==p["original_protocol_sha256"],"bound original successful pair")
        for name in ["IID_000","IID_001"]:
            w=inspect_world(name,parse(blobs[name+"/report"]),overall,parent,work)
            w["parent_sha256"]=sha(blobs["parent"]);worlds.append(w)
        for binding in bindings:
            st=os.stat(binding["path"],follow_symlinks=False)
            need([st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns]==binding["version"],"unchanged independent input at end")
        complete={"scope":p["scope"],"input_bindings":bindings,"work":work,"worlds":worlds}
        data_pin=save(out/"COMPLETE_CERTIFICATE.private.json",complete)
        excluded={"semantic_P_wire_hex","numerical_Pplus_wire_hex","all_rows","old_Q147_words","candidate_Q147_words","stored_delta","dual_vector","original_point_words","original_sparse_multiplier_words"}
        safe={"scope":p["scope"],"complete_certificate":data_pin,"work":work,
              "worlds":[{k:v for k,v in w.items() if k not in excluded} for w in worlds]}
        safe_pin=save(out/"SAFE_SUMMARY.json",safe)
        result.update(status="PASS_EXACT_FIXED_POLYHEDRON_NORM_INTERVALS",complete=True,complete_certificate=data_pin,safe_summary=safe_pin,work=work)
    except BaseException:
        failure=traceback.format_exc();result.update(error=failure,work_completed_prefix=work)
        if out_owned:
            if reserve_owned and reserve.exists():reserve.unlink()
            result["completed_worlds_prefix"]=save(out/"INCOMPLETE_CERTIFICATE_PREFIX.private.json",{
                "complete":False,"worlds":worlds,"work_completed_prefix":work,
                "unreturned_current_world_work_unknown":True})
    finally:
        if reserve_owned and reserve.exists():reserve.unlink()
    u=resource.getrusage(resource.RUSAGE_SELF);ch=resource.getrusage(resource.RUSAGE_CHILDREN)
    child_delta=ch.ru_utime+ch.ru_stime-ENTRY_CHILD_CPU
    result["cost"]={"self_CPU_seconds":u.ru_utime+u.ru_stime,"child_CPU_at_entry":ENTRY_CHILD_CPU,
                    "child_CPU_delta_seconds":child_delta,"combined_CPU_seconds":u.ru_utime+u.ru_stime+child_delta,
                    "entry_wall_seconds":time.monotonic()-ENTRY,
                    "scope":"full process/imports, all exact proof arithmetic, input verification, output fsync/readback; final small RESULT/stdout/exit excluded"}
    if child_delta!=0 or result["cost"]["combined_CPU_seconds"]>8 or result["cost"]["entry_wall_seconds"]>24:
        result.update(complete=False,status="FAILED_COMPLETE_COST_GATE")
    if out_owned:save(out/"RESULT.json",result)
    signal.setitimer(signal.ITIMER_REAL,0)
    print(json.dumps(result,sort_keys=True))
    return 0 if result["complete"] and failure is None else 1

if __name__=="__main__":
    try:exit_code=main()
    except BaseException:
        u=resource.getrusage(resource.RUSAGE_SELF);ch=resource.getrusage(resource.RUSAGE_CHILDREN)
        print(json.dumps({"status":"FAILED_SETUP_OR_UNHANDLED_STDOUT_ONLY","complete":False,
          "error":traceback.format_exc(),"self_CPU_seconds":u.ru_utime+u.ru_stime,"child_CPU_at_entry":ENTRY_CHILD_CPU,
          "child_CPU_delta_seconds":ch.ru_utime+ch.ru_stime-ENTRY_CHILD_CPU,"entry_wall_seconds":time.monotonic()-ENTRY,
          "partial_diagnostic_work_not_assigned_zero":True}),flush=True)
        exit_code=1
    sys.exit(exit_code)

