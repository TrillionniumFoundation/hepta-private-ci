"""Exact saved-evidence sensitivity qualification; no solver, policy or PMF."""
from fractions import Fraction as F
from pathlib import Path
import argparse,hashlib,json,math,os,resource,signal,stat,struct,sys,time,traceback
Z=F(0)
HERE=Path(__file__).resolve().parent
C={"rational_decodes":0,"budget_axis_ratios":0,"reweighted_policy_law_pairs":0,
   "price_boundary_identities":0,"context_branch_bounds":0,"LP":0,"DP":0,"PMF":0,"new_policy":0,
   "model_forward":0,"backward":0,"new_world":0,"native":0}
P={}
def need(ok,why):
    if not ok:raise ValueError(why)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def parse(raw):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d,"duplicate JSON key");d[k]=v
        return d
    def bad(_):raise ValueError("nonfinite JSON token")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def regular(path):
    p=Path(path);need(p.is_absolute() and p.resolve()==p,"absolute regular path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);s=os.fstat(fd)
    if not(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=8<<20):
        os.close(fd);raise ValueError("bounded single-link input")
    return os.fdopen(fd,"rb")
def readpin(path):
    with regular(path) as f:return pin(f.read((8<<20)+1))
def read(role):
    item=P["inputs"][role]
    with regular(item["path"]) as f:raw=f.read((8<<20)+1)
    need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"identity:"+role)
    return parse(raw)
def allpins():
    out={}
    for name,item in P["inputs"].items():
        actual=readpin(item["path"])
        need(actual=={k:item[k] for k in ("bytes","sha256")},"before/after:"+name)
        out[name]=actual
    return out
def checked(q):
    need(type(q) is F and max(abs(q.numerator).bit_length(),q.denominator.bit_length())<=65536,
         "rational extent")
    return q
def qb(q):
    checked(q);n=abs(q.numerator);d=q.denominator
    a=n.to_bytes(max(1,(n.bit_length()+7)//8),"big")
    b=d.to_bytes(max(1,(d.bit_length()+7)//8),"big")
    return struct.pack(">BII",int(q<0),len(a),len(b))+a+b
def bounds(q):
    n,d=q.numerator<<64,q.denominator
    return [n//d,-((-n)//d)]
def decode(ref,dictionary=None):
    src=ref if "numerator_hex" in ref else dictionary[ref["sha256"]]
    need(type(src["negative"]) is bool,"rational sign")
    n,d=int(src["numerator_hex"],16),int(src["denominator_hex"],16)
    need(n>=0 and d>0 and math.gcd(n,d)==1 and not(n==0 and src["negative"]),
         "canonical rational")
    q=checked(F(-n if src["negative"] else n,d))
    need(hashlib.sha256(qb(q)).hexdigest()==ref["sha256"],"rational hash")
    if "Q64" in ref:
        need(len(ref["Q64"])==2 and all(type(v) in (str,int) for v in ref["Q64"])
             and [int(v) for v in ref["Q64"]]==bounds(q),"Q64 identity")
    C["rational_decodes"]+=1
    return q
def pairq(item):
    ref=item["reference"];src=item["fraction_record"]
    return decode(ref,{ref["sha256"]:src})
def rec(q):
    checked(q)
    return {"negative":q<0,"numerator_hex":format(abs(q.numerator),"x"),
            "denominator_hex":format(q.denominator,"x"),
            "sha256":hashlib.sha256(qb(q)).hexdigest(),
            "Q64":[str(v) for v in bounds(q)],"display":float(q)}
def ratio(a,b):
    need(b>0,"positive sensitivity denominator")
    C["budget_axis_ratios"]+=1
    return checked(a/b)
def write(path,value):
    raw=(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,
                    separators=(",",":"))+"\n").encode()
    need(len(raw)<=2<<20,"bounded output")
    with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)

def calculate():
    extract=read("multiplier_extract");coin_extract=read("coin_extract")
    need(extract["all_source_after_verified"] and coin_extract["all_source_after_verified"],
         "saved subtree source after")
    for key,item in extract["source_pins"].items():
        need(item==P["inputs"]["upstream."+key],"multiplier source pin")
    for key,item in coin_extract["source_pins"].items():
        need(item==P["inputs"]["coin."+key],"coin source pin")
    audit=read("root_audit")
    need(audit["status"]=="passed" and audit["all_before_after_verified"]
         and audit["counts"]["columns"]==8814,"completed independent certificate audit")
    dictionary=read("upstream.center_fractions")["fractions"]
    q1=read("q1_result")
    need(q1["experiment_completed"] and q1["eta_pair"]==[1,1],"original center result")
    for item in q1["baselines"]:
        need(decode(item["E6_budgets"]["calls"],dictionary)==7
             and decode(item["root_SUBMIT0"]["calls"],dictionary)==1,"structural call caps")
    names=P["budget_and_gain_order"]
    need(names==["mean_budget_0","risk_budget_0","call_budget_0","mean_budget_1",
                 "risk_budget_1","call_budget_1","fixed_hinge_gain_0",
                 "fixed_hinge_gain_1","proved_nonnegative_mass_at_most8"],"original row contract")
    weights={};rhs={};tail_weights={}
    for arm in ("low","high","center"):
        item=extract["multipliers"][arm]
        original=read("upstream.center_dual" if arm=="center" else "upstream."+arm+"_weights")
        array=original["w" if arm=="low" else "inequality_duals"]
        cert=read("upstream.center_dual" if arm=="center" else "upstream."+arm+"_certificate")
        need(item["bound"]["reference"]==cert["rhs" if arm=="low" else "bound"],"bound subtree")
        rhs[arm]=pairq(item["bound"])
        need(len(item["selected_weights"])==9 and len(item["remaining_interval_weights"])==(0 if arm=="center" else 4) and len(array)==(39 if arm=="center" else 43),
             "selected weight extent")
        weights[arm]={};tail_weights[arm]={}
        for i,row in enumerate(item["selected_weights"],30):
            need(row["row_index"]==i and row["label"]==names[i-30]
                 and row["reference"]==array[i],"weight subtree identity")
            weights[arm][row["label"]]=pairq(row)
        for i,row in enumerate(item["remaining_interval_weights"],39):
            need(row["row_index"]==i and row["reference"]==array[i],"tail weight identity")
            value=pairq(row);need(value>=0,"nonnegative tail multiplier")
            tail_weights[arm][i]=value
            if arm=="low":need(value==0,"low tail constraints unused")
    source_audits={row["arm"]:row for row in audit["arms"]}
    need(rhs["low"]==decode(source_audits["numerical"]["rhs_after"])<0
         and rhs["high"]==decode(source_audits["high"]["rhs_after"])<0,
         "original exact audit RHS")
    U=rhs["center"]
    need(U==decode(audit["conclusion"]["inherited_center"])
         ==decode(audit["conclusion"]["new_global_upper"])>=0,"inherited center upper")
    need(all(v>=0 for row in weights.values() for v in row.values()),"nonnegative selected inequality weights")
    need(all(weights["center"][k]==0 for k in names[:6]),"six center budget weights exactly zero")
    need([weights["low"][k]>0 for k in names[:6]]==[False,True,False,True,True,False],
         "three low budget sensitivities")
    need([weights["high"][k]>0 for k in names[:6]]==[False,True,False,False,False,False],
         "one high budget sensitivity")
    need(all(weights["low"][k]==0 for k in names[6:8]),"objective-independent Farkas ray")
    need([weights["high"][k] for k in names[6:8]]==[Z,F(1)],"high secondary gain coefficient exactly one")
    lam=[weights["center"][k] for k in names[6:8]]
    need(all(x>0 for x in lam) and sum(lam,Z)==1,"weighted objective support")
    deficit=-rhs["low"]
    axes={}
    for name in names[:6]:
        w=weights["low"][name]
        axes[name]={"weight":rec(w),"low_branch_necessary_slack":rec(ratio(deficit,w)) if w else None,
                    "zero_weight_axis_cannot_remove_this_low_certificate":w==0,
                    "sufficiency_claim":False}
    high_zero=ratio(-rhs["high"],weights["high"]["risk_budget_0"])
    screen=read("upstream.eta_screen")
    need(screen["completed"] and screen["retained_primary_ordinals"]==[184]
         and len(screen["rows"])==276,"inherited complete original eta screen")
    cap=decode(screen["secondary_risk_cap"])
    need(screen["rows"][192]["classification"]=="excluded_eta_above_risk_cap"
         and screen["rows"][192]["ordinal"]==192,"first newly admissible secondary atom")
    next_eta=F(screen["rows"][192]["eta"])
    gap=checked(next_eta-cap);need(gap>0,"strict support expansion threshold")
    small_secondary_risk=min(gap,deficit/weights["low"]["risk_budget_1"])

    write(HERE/"results_q1"/"BUDGET_PREFIX.private.json",{"low_deficit":rec(deficit),
        "low_axes":axes,"center_upper":rec(U),"high_zero_gain_boundary":rec(high_zero),
        "source_after_gate_completed":False})
    coin=read("coin.RESULT.json");cd=read("coin.FRACTIONS.private.json")["fractions"]
    need(coin["completed"] and coin["native_K32"]==427465620
         and coin["root_actions"]=={"SUBMIT_0":4,"WAIT":1},"frozen policy/root identity")
    probability=decode(coin["native_probability"],cd)
    need(probability==F(427465620,1<<32),"integer root coin")
    deltas={};saved_metrics={};eta_checks={}
    for law in ("primary","secondary"):
        row=coin["laws"][law];native=coin["native_K_assessment"][law]
        need(native["gate_vs_e6"]["all_three"] is True
             and coin["native_boundary"][law]["native_K_in_safe_interval"] is True,
             "original two-law budget acceptance")
        base={k:decode(v,cd) for k,v in row["stop_metrics"].items()}
        value={k:decode(v,cd) for k,v in native["metrics"].items()}
        need(set(base)==set(value)=={"mean","CVaR","calls","J"},"metric extent")
        need(base["CVaR"]==base["calls"]==1,"existing SUBMIT0 reference")
        for entry in (base,value):
            need(entry["J"]==entry["mean"]-entry["CVaR"]/4-entry["calls"]/100,
                 "unchanged original J identity")
        delta={k:checked(value[k]-base[k]) for k in value}
        need(delta["mean"]>0 and delta["CVaR"]>0 and delta["calls"]>0,
             "original fixed policy directions")
        valid=[]
        for i,segment in enumerate(row["risk_geometry"]["segments"]):
            left,right=decode(segment["left"],cd),decode(segment["right"],cd)
            if left<=probability<=right and decode(segment["eta"],cd)==1:
                intercept,slope=decode(segment["intercept"],cd),decode(segment["slope"],cd)
                need(intercept+slope*probability==value["CVaR"],"saved eta1 affine identity")
                valid.append(i)
        need(valid,"old eta1 certificate covers fixed native coin")
        eta_checks[law]={"saved_segment_indices":valid,"new_PMF_or_quantile_evaluation":False}
        deltas[law]=delta
        saved_metrics[law]={"root":{k:rec(v) for k,v in base.items()},
                            "fixed_native_policy":{k:rec(v) for k,v in value.items()}}
    d0,d1=deltas["primary"],deltas["secondary"]
    need(d0["J"]>U>=0 and d1["J"]<0,"fixed exposed target and adverse secondary")
    need(d0["calls"]==d1["calls"]==6*probability,"same logical call increase")
    deficit_gain=-d1["J"]
    call_reduction=checked(deficit_gain/d1["calls"])
    risk_reduction=checked(deficit_gain/d1["CVaR"])
    call_boundary=checked(F(1,100)-call_reduction)
    risk_boundary=checked(F(1,4)-risk_reduction)
    need(0<call_boundary<F(1,100) and 0<risk_boundary<F(1,4),"positive price frontiers")
    need(d1["mean"]-d1["CVaR"]/4-call_boundary*d1["calls"]==0,"call strict boundary")
    C["price_boundary_identities"]+=1
    need(d1["mean"]-risk_boundary*d1["CVaR"]-d1["calls"]/100==0,"risk strict boundary")
    C["price_boundary_identities"]+=1
    arms=[]
    prices=[("original",F(1,4),F(1,100)),("call_7_over_1000",F(1,4),F(7,1000)),
            ("risk_1_over_5",F(1,5),F(1,100))]
    need(P["price_arms"]==[[name,str(risk),str(call)] for name,risk,call in prices],
         "no post-result price arm changes")
    for name,risk,call in prices:
        gain={}
        for law,delta in deltas.items():
            g=checked(delta["mean"]-risk*delta["CVaR"]-call*delta["calls"])
            need(g==delta["J"]+(F(1,4)-risk)*delta["CVaR"]+(F(1,100)-call)*delta["calls"],
                 "fixed-PMF price identity")
            gain[law]=g;C["reweighted_policy_law_pairs"]+=1
        arms.append({"name":name,"risk_price":rec(risk),"logical_call_price":rec(call),
            "gains":{k:rec(v) for k,v in gain.items()},"minimum_gain":rec(min(gain.values())),
            "strictly_positive_in_both_laws":all(g>0 for g in gain.values()),
            "changed_objective":name!="original","new_policy_or_original_J_improvement":False})
    write(HERE/"results_q1"/"PRICE_ARMS_PREFIX.private.json",{"arms":arms,
        "call_zero_gain_boundary":rec(call_boundary),"risk_zero_gain_boundary":rec(risk_boundary),
        "source_after_gate_completed":False})
    weighted_gain=checked(lam[0]*d0["J"]+lam[1]*d1["J"])
    need(weighted_gain<=U,"old eta1 weighted supporting inequality on saved policy")
    target=d0["J"]
    concession=max(Z,checked((lam[0]*target-U)/lam[1]))
    need(-d1["J"]>=concession,"actual secondary concession above necessary one")
    critical_prior=checked(-d1["J"]/(d0["J"]-d1["J"]))
    need(0<critical_prior<1 and critical_prior*d0["J"]+(1-critical_prior)*d1["J"]==0,
         "per-law weighted-J frontier")
    # Source support endpoints are inherited from the original complete276 audit.
    last=screen["rows"][-1]
    need(last["ordinal"]==275,"inherited last source loss atom")
    loss_upper=F(last["eta"])
    need(-1<loss_upper<=3,"old terminal loss support")
    # Classify by the ACTUAL new-context policy's optimal eta. The reference
    # policy may have a different VaR outside the old192 support; never use that
    # reference VaR to select a branch. Both secondary tail RHS relax by TV.
    partition=P["secondary_eta_partition"]
    need(partition=={"low":["-1","2116691824864133/4503599627370496"],
         "center":"1","high":["580063632005319885/576460752303423488",
                             "75660473739824333/72057594037927936"]},
         "unchanged source interval endpoints")
    low_left,low_right=map(F,partition["low"])
    high_left,high_right=map(F,partition["high"])
    need([F(screen["rows"][i]["eta"]) for i in (0,183,184,185,191)]==
         [low_left,low_right,F(1),high_left,high_right],"source atom endpoints")
    need(low_left==-1<low_right<1<high_left<=high_right<=cap<next_eta<=loss_upper,
         "source losses and actual-policy branch coverage")
    span=checked(loss_upper-low_left);calls_span=F(6)
    def spans(left):
        hinge_span=checked(max(loss_upper-left,Z)-max(low_left-left,Z))
        return checked(20*hinge_span),checked(span+5*hinge_span+calls_span/100)
    low_risk_span,low_score_span=spans(low_left)
    center_risk_span,center_score_span=spans(F(1))
    high_risk_span,high_score_span=spans(high_left)
    high_secondary_tails=checked(tail_weights["high"][41]+tail_weights["high"][42])
    need(tail_weights["high"][41]==0 and tail_weights["high"][42]>0,
         "preserve nonzero high secondary inclusive-tail price")
    low_context_coefficient=checked(weights["low"]["mean_budget_1"]*span+
                                   weights["low"]["risk_budget_1"]*low_risk_span)
    center_context_coefficient=checked(lam[1]*center_score_span)
    high_context_coefficient=checked(high_score_span+high_secondary_tails)
    need(all(v>0 for v in (low_context_coefficient,center_context_coefficient,
                           high_context_coefficient)),"positive context sensitivity")
    low_context=checked(deficit/low_context_coefficient)
    center_context=checked((target-U)/center_context_coefficient)
    high_context=checked((target-rhs["high"])/high_context_coefficient)
    need(all(v>0 for v in (low_context,center_context,high_context)),"positive necessary TVs")
    context_global=checked(min(low_context,center_context,high_context))
    C["context_branch_bounds"]+=3
    primary_upper=decode(audit["conclusion"]["inherited_primary"])

    budgets={"low_deficit":rec(deficit),"low_axes":axes,
        "center_upper":rec(U),"center_budget_weights_all_exact_zero":True,
        "center_gain_weights":[rec(v) for v in lam],
        "high_upper":rec(rhs["high"]),"high_primary_risk_weight":rec(weights["high"]["risk_budget_0"]),
        "high_zero_gain_primary_risk_relaxation_boundary":rec(high_zero),
        "high_target_gain_primary_risk_relaxation_necessary":rec(checked((target-rhs["high"])/weights["high"]["risk_budget_0"])),
        "global_secondary_mean_only_necessary_for_gain_above_U":axes["mean_budget_1"]["low_branch_necessary_slack"],
        "old_secondary_cap":rec(cap),"first_new_secondary_eta":rec(next_eta),
        "secondary_support_expansion_gap":rec(gap),
        "global_secondary_risk_only_no_gain_above_U_below":rec(small_secondary_risk),
        "call_budget_relaxation_cannot_enlarge_seven_call_policy_class":True,
        "primary_budget_change_requires_revalidating_seven_constrained_eta_bounds":True,
        "necessary_conditions_are_not_feasibility_proofs":True}
    prices_out={"fixed_native_probability":rec(probability),"native_K32":427465620,
        "old_metrics":saved_metrics,"eta1_saved_identity_checks":eta_checks,
        "deltas":{law:{k:rec(v) for k,v in delta.items()} for law,delta in deltas.items()},
        "strict_price_frontier":{"secondary_deficit":rec(deficit_gain),
            "risk_reduction_coefficient":rec(d1["CVaR"]),"call_reduction_coefficient":rec(d1["calls"]),
            "call_only_reduction_infimum":rec(call_reduction),"call_only_price_zero_gain_boundary":rec(call_boundary),
            "risk_only_reduction_infimum":rec(risk_reduction),"risk_only_price_zero_gain_boundary":rec(risk_boundary),
            "boundary_is_zero_not_strict_improvement":True,
            "minimum_is_only_for_this_fixed_policy_and_price_family":True},
        "all_frozen_price_arms":arms,
        "weighted_tradeoff":{"weights":[rec(v) for v in lam],"fixed_policy_weighted_gain":rec(weighted_gain),
            "upper_minus_weighted_gain":rec(checked(U-weighted_gain)),
            "primary_target":rec(target),"necessary_secondary_concession":rec(concession),
            "actual_secondary_concession":rec(-d1["J"]),
            "concession_gap":rec(checked(-d1["J"]-concession)),
            "critical_prior_for_weighted_sum_of_per_law_J":rec(critical_prior),
            "not_CVaR_of_a_mixture_distribution":True,"not_a_learned_law_prior":True},
        "original_objective_common_gain_improved":False,"policy_or_weights_changed":False}
    context={"design_only":True,"actual_policy_eta_partition":partition,
        "classification_uses_actual_not_reference_VaR":True,
        "loss_lower":rec(low_left),"loss_upper_from_inherited_full_support":rec(loss_upper),
        "payoff_range_span":rec(span),"logical_calls_range_span":rec(calls_span),
        "actual_policy_original_budgets_and_objective_unchanged":True,
        "reference_primary_distribution_unchanged":True,
        "reference_secondary_whole_trajectory_TV_at_most_signal_TV":True,
        "reference_secondary_tail_RHS_slack_each": "delta",
        "fixed_eta1_terminal_score_width":rec(center_score_span),
        "low":{"risk_functional_span_bound":rec(low_risk_span),
            "score_span_bound_not_used_by_zero_gain_weights":rec(low_score_span),
            "Farkas_RHS_coefficient_of_TV":rec(low_context_coefficient),
            "necessary_TV":rec(low_context)},
        "center":{"risk_functional_span_bound":rec(center_risk_span),
            "gain_RHS_coefficient_of_TV":rec(center_context_coefficient),
            "necessary_TV_for_target":rec(center_context)},
        "high":{"risk_functional_span_bound":rec(high_risk_span),
            "gain_score_span_bound":rec(high_score_span),
            "secondary_strict_tail_multiplier":rec(tail_weights["high"][41]),
            "secondary_inclusive_tail_multiplier":rec(tail_weights["high"][42]),
            "secondary_tail_multiplier_sum":rec(high_secondary_tails),
            "upper_coefficient_of_TV_including_both_secondary_tails":rec(high_context_coefficient),
            "necessary_TV_for_target":rec(high_context)},
        "global_necessary_TV_for_target":rec(context_global),
        "target_gain":rec(target),"target_above_inherited_center_upper":True,
        "reference_policy_VaR_not_assumed_in_old_support":True,
        "requires_signal_independent_of_environment_conditional_on_law":True,
        "requires_original_T_and_K_conditional_on_full_canonical_history":True,
        "law_only_oracle_common_gain_upper_from_primary":rec(primary_upper),
        "secondary_single_law_positive_witness_not_established":True,
        "new_context_measured_or_acquired":False,"context_is_not_a_sufficient_construction":True,
        "TV_is_not_old_terminal_residual_D":True}
    need(C["budget_axis_ratios"]==4 and C["reweighted_policy_law_pairs"]==6
         and C["price_boundary_identities"]==2 and C["context_branch_bounds"]==3,"frozen algebra group counts")
    return {"budgets":budgets,"prices":prices_out,"context":context,
        "inherited_matrix_dual_validity":True,"new_matrix_or_dual_column_recomputation":False,
        "same_old_scope_and_all_after_required":True}

def main():
    global P
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--protocol",type=Path,required=True)
    ap.add_argument("--protocol-sha256",required=True)
    args=ap.parse_args()
    need(sys.flags.isolated,"isolated interpreter")
    raw=args.protocol.read_bytes()
    need(hashlib.sha256(raw).hexdigest()==args.protocol_sha256,"protocol pin")
    P=parse(raw)
    need(P["schema"]=="hepta.saved-dual-sensitivity-algebra.v1" and P["status"]=="frozen",
         "frozen protocol")
    need(args.protocol.absolute()==HERE/"PROTOCOL.json" and readpin(__file__)==P["source"],
         "owned source/protocol")
    os.umask(0o077);out=HERE/"results_q1";out.mkdir(mode=0o700,exist_ok=False)
    started,cpu=time.monotonic(),time.process_time();exit_code=1
    result={"schema":"hepta.saved-dual-sensitivity-result.v1","status":"running",
        "source":P["source"],"protocol":pin(raw),"counts":C,"calculation":None,
        "all_before_after_verified":False,"new_original_objective_gain_claim":False}
    try:
        resource.setrlimit(resource.RLIMIT_CPU,(10,15))
        resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
        resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        def expire(_s,_f):raise TimeoutError("saved-algebra deadline")
        signal.signal(signal.SIGALRM,expire);signal.signal(signal.SIGXCPU,expire);signal.alarm(20)
        result["resources"]={"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS":list(resource.getrlimit(resource.RLIMIT_AS)),"python":sys.version,
            "requested_outer":P["outer_requests"],"outer_enforcement_claim":False}
        def guard(event,_args):
            if event in ("socket.connect","socket.connect_ex","socket.bind","socket.getaddrinfo",
                         "subprocess.Popen","os.posix_spawn","os.fork","os.forkpty"):
                raise RuntimeError("NO_NETWORK_OR_CHILD:"+event)
        sys.addaudithook(guard)
        before=allpins();write(out/"INPUTS_BEFORE.json",before)
        calculation=calculate()
        write(out/"CALCULATION_BEFORE_AFTER_GATE.private.json",calculation)
        after=allpins()
        need(before==after and args.protocol.read_bytes()==raw and readpin(__file__)==P["source"],
             "inputs/source/protocol unchanged")
        write(out/"INPUTS_AFTER.json",after)
        result.update(status="completed_exact_saved_algebra",calculation=calculation,
                      all_before_after_verified=True)
        exit_code=0
    except BaseException as e:
        result.update(status="failed_preserved",calculation=None,
                      error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
    finally:
        signal.alarm(0)
        result["wall_seconds_before_result"]=time.monotonic()-started
        result["CPU_seconds_before_result"]=time.process_time()-cpu
        result["max_RSS_KiB"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        identity=write(out/"RESULT.json",result)
        print(json.dumps({"status":result["status"],"RESULT":identity,"counts":C,
            "wall_seconds_through_result":time.monotonic()-started,
            "CPU_seconds_through_result":time.process_time()-cpu,"automatic_retry":False},
            sort_keys=True),flush=True)
    return exit_code
if __name__=="__main__":raise SystemExit(main())
