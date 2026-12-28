"""Exact fixed99 replay on saved current H and actual saved terminals; no model execution."""
import hashlib,json,math,os,resource,struct,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path
SCHEMA="hepta.currenth-fixed99-explicit-error-budget.v1"
CPU0=time.process_time();WALL0=time.monotonic()
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def rat(d):return F(int(d["numerator"]),int(d["denominator"]))
def clean(x):
    if isinstance(x,F):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [clean(v) for v in x]
    return x
def save(path,value):
    raw=(json.dumps(clean(value),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    need(len(raw)<=4<<20,"bounded output")
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {"name":path.name,"bytes":len(raw),"sha256":sha(raw)}
def bound():
    need(time.process_time()-CPU0<8 and time.monotonic()-WALL0<25,"frozen replay budget")
def inputs(protocol,root):
    need(set(protocol["files"])=={"BP4","R","H","MASK","LABEL","ROW","IDS","MARGINALS",
      "ORIGINAL_PROOF","AGGREGATION","HEAD_RESULT","HEAD_ROWS","HEAD_Q",
      "PROFILE_BEFORE","PROFILE_AFTER","HEAD_PROTOCOL","READERS"},"complete input roles")
    out={}
    for role,item in protocol["files"].items():
        name=item["name"];need(Path(name).name==name and name not in (".",".."),"input leaf")
        p=root/name;need(p.is_file() and not p.is_symlink(),"regular input")
        b=p.read_bytes()
        need(len(b)==item["bytes"]<=4<<20 and sha(b)==item["sha256"],"input pin "+role)
        out[role]=b
    need(sum(map(len,out.values()))<=8<<20,"input total")
    return out
def checked_limits():
    expected={resource.RLIMIT_CPU:(10,11),resource.RLIMIT_AS:(256<<20,256<<20),
      resource.RLIMIT_FSIZE:(4<<20,4<<20),resource.RLIMIT_NOFILE:(64,64)}
    need(all(resource.getrlimit(k)==v for k,v in expected.items()),"process limits")
    need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"affinity nice")
    return {str(k):list(resource.getrlimit(k)) for k in expected}
def sqrt_upper(x):
    need(x>=0,"nonnegative square root")
    a=math.isqrt((x.numerator<<160)//x.denominator)
    lo=F(a,1<<80);hi=lo if lo*lo==x else F(a+1,1<<80)
    need(lo*lo<=x<=hi*hi,"outward square root")
    return hi

def calculate(d,protocol):
    namespace={"__name__":"_fixed_numeric_readers_not_main","__file__":"pinned_reader_source"}
    need(sha(d["READERS"])=="41cbd97fbb8315b866aaeb1ace1dab4bc35c57ecfdf704b8c136259ea5040a6b","reader source")
    exec(compile(d["READERS"],"pinned_original_numeric_readers","exec"),namespace)
    npz=namespace["npz"];tensors=namespace["tensors"]
    # The old check() and main() are defined by the original source but never called.
    bp4,bits=tensors(d["BP4"]);ref,rbits=tensors(d["R"])
    need(all(bits[k]==rbits[k] for k in ("network.w1","network.b1")),"common fixed body")
    proof=json.loads(d["ORIGINAL_PROOF"]);agg=json.loads(d["AGGREGATION"])
    need(proof["schema"]=="closed2288-exact-necessary-outer-ball-certificate.v1","original proof")
    ids=npz(d["IDS"],{"comparison_rows":("<i4",(5760,5)),"fixed_rows":("<i4",(1822,5)),
      "changed_state_rows":("<i4",(21,))})["comparison_rows"]
    marg=npz(d["MARGINALS"],{"marginals":("<f8",(5760,))})["marginals"]
    positive=proof["positive_indices"];weights=[rat(v) for v in proof["positive_weights"]]
    need(len(positive)==len(weights)==99 and len(set(positive))==99 and positive==sorted(positive)
      and all(type(i) is int and 0<=i<5760 for i in positive),"original99 support")
    maximum=rat(proof["normalization_positive_maximum"]);need(maximum>0,"normalizer")
    declared=dict(zip(positive,weights))
    for i,v in enumerate(marg):
        observed=max(F(0),-F(v))/maximum
        need(observed==declared.get(i,F(0)) and observed<=1,"unchanged multiplier word")
    need(any(v==1 for v in weights) and all(v>0 for v in weights),"positive normalization")
    need(len(d["H"])==2288*48*8 and len(d["MASK"])==2288*6 and len(d["LABEL"])==2288,"full arrays")
    hflat=struct.unpack("<109824d",d["H"]);masks=d["MASK"];labels=d["LABEL"]
    need(all(math.isfinite(v) and abs(v)<=1 for v in hflat),"finite saved H")
    need(all(v in (0,1) for v in masks),"Boolean mask")
    rows=json.loads(d["ROW"])["rows"];need(len(rows)==2288,"state identities")
    rebuilt=[]
    for s in range(2288):
        w=labels[s];need(w<6 and masks[6*s+w],"legal label")
        for a in range(6):
            if a==w or not masks[6*s+a]:continue
            if w in (1,2,3) or a in (1,2,3):rebuilt.append((s,w,a,int(a<w)))
    need(len(rebuilt)==5760,"comparison count")
    for i,row in enumerate(rebuilt):
        need(row==tuple(ids[5*i:5*i+4]) and ids[5*i+4] in (0,1),"original order")

    head=json.loads(d["HEAD_RESULT"]);hp=json.loads(d["HEAD_PROTOCOL"])
    need(head["schema"]=="hepta.current-saved-H-head50-result.v1" and head["exit_code"]==0 and
      head["qualified_only_as_this_finite_saved_H_head_readback"] is True and
      head["inputs_unchanged_after_run"] is True and head["current_head_profile_unchanged"] is True,
      "qualified finite50")
    need(head["protocol_sha256"]==sha(d["HEAD_PROTOCOL"]),"head protocol")
    need(head["body_or_full_Actor_executed"] is False and head["model_quality_improvement_claimed"] is False,
      "finite saved-H scope")
    positions=head["completed_state_positions"]
    need(len(positions)==len(set(positions))==50 and positions==hp["frozen_state_positions"],"fixed50")
    for field,count in (("row_heads_started",50),("row_heads_completed",50),("sigmoid_started",50),
      ("sigmoid_completed",50),("terminal_expressions_started",100),("terminal_expressions_completed",100),
      ("row_records_completed",50),("saved_score_words_compared",300),("actual_legal_action_readbacks",50)):
        need(head["counts"][field]==count,"complete counts")
    need(d["PROFILE_BEFORE"]==d["PROFILE_AFTER"],"unchanged profile")
    output_pins={x["path"]:x for x in head["outputs"]}
    for role,name in (("HEAD_ROWS","ROW_READBACKS.jsonl"),("HEAD_Q","ACTUAL_SCORES_Q6.f64le"),
      ("PROFILE_BEFORE","CURRENT_HEAD_PROFILE_BEFORE.json"),("PROFILE_AFTER","CURRENT_HEAD_PROFILE_AFTER.json")):
        pin=output_pins[name]
        need(pin["bytes"]==len(d[role]) and pin["sha256"]==sha(d[role]),"head output "+role)
    head_input={x["name"]:x for x in hp["files"]}
    for role,name in (("BP4","BP4.safetensors"),("H","CURRENT_H48.f64le"),("MASK","MASKS.uint8"),
      ("LABEL","LABELS.uint8"),("ROW","ROW_IDENTITIES.json"),("AGGREGATION","TERMINAL_COEFFICIENT_RESULT.json")):
        pin=head_input[name]
        need(pin["bytes"]==len(d[role]) and pin["sha256"]==sha(d[role]),"head input "+role)
    need(len(d["HEAD_Q"])==50*6*8,"complete actual score bytes")
    actual=struct.unpack("<300d",d["HEAD_Q"])
    need(all(math.isfinite(v) for v in actual),"finite actual scores")
    records=[json.loads(line) for line in d["HEAD_ROWS"].splitlines()]
    need(len(records)==50,"complete row records")
    terminal={}
    for k,s in enumerate(positions):
        row=records[k];qraw=d["HEAD_Q"][k*48:(k+1)*48]
        need(row["state_position"]==s and row["identity"]==rows[s],"actual state")
        need(row["saved_H_row_sha256"]==sha(d["H"][s*384:(s+1)*384]),"saved H row")
        need(row["q6_f64le_hex"]==[qraw[j:j+8].hex() for j in range(0,48,8)],"saved terminal words")
        need(row["legal_actions"]==[a for a in range(6) if masks[6*s+a]] and
          row["existing_requested_label"]==labels[s],"action metadata")
        need(actual[k*6]==0,"STOP zero")
        terminal[s]={4:F(actual[k*6+4]),5:F(actual[k*6+5])}
    entries=agg["all_state_coefficients"];need(len(entries)==98,"original98")
    aggregate_comparisons={}
    for entry in entries:
        s=entry["state_position"];ident=rows[s]
        need({0:"design161",1:"fresh128"}[entry["domain"]]==ident["domain"] and
          entry["world_index"]==ident["world_index"] and entry["local_state"]==ident["state"],"support identity")
        for row in entry["comparisons"]:
            j=row["comparison_index"];need(j not in aggregate_comparisons,"unique support")
            aggregate_comparisons[j]=row
    need(sorted(aggregate_comparisons)==positive,"same aggregation support")
    supported={rebuilt[j][0] for j in positive}
    terminal_states={s for j in positive for s,w,a,_ in [rebuilt[j]] if w in (4,5) or a in (4,5)}
    need(len(supported)==98 and terminal_states==set(positions),"exact required terminals")
    for j in positive:
        need(aggregate_comparisons[j]["state_position"]==rebuilt[j][0],"original support state")
    r=tuple(F(x) for row in ref[:3] for x in row)
    fixed_b=sum(((F(x)-F(y))**2 for x,y in zip(bp4[3],ref[3])),F(0))
    rho2=F(16)-fixed_b
    need(rho2>0 and rho2==rat(proof["remaining_Q_radius_squared"]),"same Q radius")
    normal=[F(0)]*147;weighted_d=F(0);wq=F(0);wt=F(0);details=[]
    for j,lam in zip(positive,weights):
        bound();s,w,a,strict=rebuilt[j]
        h=tuple(F(x) for x in hflat[s*48:(s+1)*48])+(F(1),)
        fixed=F(0);mq=0;mt=0
        for sign,action in ((1,w),(-1,a)):
            if action in (1,2,3):
                mq+=1;start=(action-1)*49
                for k,v in enumerate(h):normal[start+k]+=lam*sign*v
            elif action in (4,5):
                mt+=1;fixed+=sign*terminal[s][action]
            else:need(action==0,"closed action domain")
        need(mq in (1,2) and mt in (0,1),"error multiplicities")
        weighted_d+=lam*fixed;wq+=lam*mq;wt+=lam*mt
        details.append({"comparison_index":j,"state_position":s,"identity":rows[s],"winner":w,
          "competitor":a,"strict_relaxed_to_weak":bool(strict),"lambda":lam,
          "actual_nonQ_difference":fixed,"Q_error_multiplicity":mq,"terminal_error_multiplicity":mt})
    dot=sum((a*b for a,b in zip(normal,r)),F(0));norm2=sum((x*x for x in normal),F(0))
    t0=-weighted_d-dot;support=sqrt_upper(rho2*norm2);margin=t0-support
    polynomial=t0>0 and t0*t0>rho2*norm2
    need(wq>0 and wt>0,"positive error weights")
    if margin>0:need(polynomial,"gap implies separation")
    return {"schema":SCHEMA,"mathematical_replay_completed":True,
      "reference_score_relaxation_excluded":polynomial,"positive_error_budget_lower_bound":margin>0,
      "actual_all_candidate_FP_error_bound_qualified":False,"actual_FP_domain_exclusion_admitted":False,
      "new_model_head_H_Actor_DP_optimizer_training_weight_or_lambda_search":0,
      "same_original_positive_comparisons":99,"current_supported_H_rows":98,"actual_saved_terminal_rows":50,
      "original_numeric_reader_check_and_main_called":False,
      "remaining_Q_radius_squared":rho2,"fixed_B_distance_squared":fixed_b,
      "weighted_terminal_constant":weighted_d,"normal_dot_R":dot,"summed_normal":normal,
      "summed_normal_norm_squared":norm2,"T0":t0,"ball_support_rational_upper":support,
      "strict_gap_rational_lower":margin,"Q_error_weight":wq,"terminal_error_weight":wt,
      "uniform_Q_error_threshold_lower_if_terminal_exact":margin/wq if margin>0 else None,
      "error_budget_rule":"W_Q * epsilon_Q + W_T * epsilon_T < strict_gap_rational_lower",
      "strict_gap_float_display_only":float(margin),"supported_comparisons":details,
      "scope":"Fixed saved current H, unchanged BP4 Belief, original R4 ball and original99 lambda. Actual implementation exclusion requires all-candidate total score-error bounds. No full Actor, NDU or alternative policy conclusion."}

def main():
    need(len(sys.argv)==4,"protocol path SHA and input directory")
    raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],"protocol SHA")
    p=json.loads(raw)
    need(p["schema"]==SCHEMA and sha(Path(__file__).read_bytes())==p["worker_sha256"],"worker source")
    root=Path(sys.argv[3]).resolve();out=Path.cwd()
    need(out!=root and not any(out.iterdir()),"fresh separate output")
    save(out/"INTENT.json",{"schema":SCHEMA,"protocol_sha256":sha(raw),"automatic_retry":False,"maximum_replays":1})
    result={"schema":SCHEMA,"mathematical_replay_completed":False};exit_code=2
    try:
        limits=checked_limits();data=inputs(p,root);result.update(calculate(data,p))
        inputs(p,root);need(sha(Path(sys.argv[1]).read_bytes())==sha(raw),"unchanged protocol")
        result.update(inputs_unchanged_after=True,observed_limits=limits);exit_code=0
    except BaseException as exc:
        result.update(error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
    result.update(exit_code=exit_code,CPU_seconds=time.process_time()-CPU0,
      wall_seconds=time.monotonic()-WALL0,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    identity=save(out/"RESULT.json",result)
    print(json.dumps({"exit_code":exit_code,"result":identity,
      "mathematical_replay_completed":result["mathematical_replay_completed"],
      "actual_FP_domain_exclusion_admitted":False},sort_keys=True),flush=True)
    return exit_code
if __name__=="__main__":raise SystemExit(main())
