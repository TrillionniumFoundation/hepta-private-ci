"""Independent Fraction identities on saved sensitivity records; no solver or policy."""
import hashlib,json,math,os,resource,signal,struct,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path
COUNT={"decoded_distinct_rationals":0,"encoded_occurrences":0,"exact_identities":0,"compact_bounds":0}
R={}
def need(ok,msg):
    if not ok: raise ValueError(msg)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(d):
    p=Path(d["path"])
    need(p.is_absolute() and not p.is_symlink(),"INPUT_PATH")
    with p.open("rb") as f:b=f.read((1<<20)+1)
    need(pin(b)=={k:d[k] for k in ("bytes","sha256")},"INPUT_IDENTITY")
    return b
def ident(a,b,name):
    need(a==b,name);COUNT["exact_identities"]+=1
def q(x):
    key=x["sha256"]
    n,d=int(x["numerator_hex"],16),int(x["denominator_hex"],16)
    need(type(x["negative"]) is bool and d>0 and n>=0 and math.gcd(n,d)==1
         and not(n==0 and x["negative"]),"CANONICAL_RATIONAL")
    a=n.to_bytes(max(1,(n.bit_length()+7)//8),"big")
    b=d.to_bytes(max(1,(d.bit_length()+7)//8),"big")
    need(hashlib.sha256(struct.pack(">BII",int(x["negative"]),len(a),len(b))+a+b).hexdigest()==key,
         "RATIONAL_HASH")
    value=F(-n if x["negative"] else n,d)
    if key not in R:
        R[key]=value
        COUNT["decoded_distinct_rationals"]+=1
    else:
        need(R[key]==value,"REPEATED_RATIONAL_ENCODING_IDENTITY")
    y=R[key];n=y.numerator<<64;d=y.denominator
    need([int(v) for v in x["Q64"]]==[n//d,-((-n)//d)],"Q64_ENCLOSURE")
    COUNT["encoded_occurrences"]+=1
    return y
def walk(x):
    if isinstance(x,dict):
        if "numerator_hex" in x:q(x)
        else:
            for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
def compact_walk(x):
    if isinstance(x,dict):
        if "outward_decimal_interval" in x:
            need(x["sha256"] in R,"COMPACT_RATIONAL_SOURCE")
            value=R[x["sha256"]];lo,hi=map(int,x["Q64"])
            dl,du=map(F,x["outward_decimal_interval"])
            need(dl<=F(lo,1<<64)<=value<=F(hi,1<<64)<=du,"OUTWARD_DECIMAL_SERIALIZATION")
            COUNT["compact_bounds"]+=1
        else:
            for v in x.values():compact_walk(v)
    elif isinstance(x,list):
        for v in x:compact_walk(v)
def write(path,x):
    b=(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(b)
def main():
    start,cp=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(10,15));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    def expire(*_):raise TimeoutError("FROZEN_AUDIT_DEADLINE")
    signal.signal(signal.SIGALRM,expire);signal.alarm(20)
    protocol=Path(sys.argv[1]);pr=protocol.read_bytes()
    need(hashlib.sha256(pr).hexdigest()==sys.argv[2],"PROTOCOL_PIN")
    p=json.loads(pr);out=Path(sys.argv[3]);out.mkdir(mode=0o700,exist_ok=False)
    result={"schema":"hepta.root-saved-sensitivity-independent-audit.v1","passed":False,
            "counts":COUNT,"new_LP":0,"new_DP":0,"new_PMF":0,"new_model":0,"new_world":0,"new_training":0,
            "scope":"Exact internal identities and serialized bounds of pinned retained results; upstream dual/matrix validity inherited."}
    status=1
    try:
        need(pin(Path(__file__).read_bytes())==p["source"],"SOURCE_PIN")
        raw={k:read(v) for k,v in p["inputs"].items()}
        obj=json.loads(raw["result"]);compact=json.loads(raw["compact"])
        need(obj["status"]=="completed_exact_saved_algebra" and obj["all_before_after_verified"]
             and not obj["new_original_objective_gain_claim"],"ORIGINAL_RESULT_STATUS")
        walk(obj)
        b=obj["calculation"]["budgets"];z=obj["calculation"]["prices"];c=obj["calculation"]["context"]
        U=q(b["center_upper"]);UH=q(b["high_upper"]);deficit=q(b["low_deficit"])
        w0,w1=map(q,b["center_gain_weights"]);ident(w0+w1,F(1),"CENTER_WEIGHT_SUM")
        need(w0>0 and w1>0 and U>=0 and UH<0 and deficit>0,"DUAL_SIGNS")
        for name,axis in b["low_axes"].items():
            w=q(axis["weight"]);t=axis["low_branch_necessary_slack"]
            if w:ident(w*q(t),deficit,"LOW_RATIO_"+name)
            else:need(t is None and axis["zero_weight_axis_cannot_remove_this_low_certificate"],"ZERO_AXIS")
        gap=q(b["first_new_secondary_eta"])-q(b["old_secondary_cap"])
        ident(gap,q(b["secondary_support_expansion_gap"]),"SECONDARY_ETA_GAP")
        ident(q(b["global_secondary_mean_only_necessary_for_gain_above_U"]),
              q(b["low_axes"]["mean_budget_1"]["low_branch_necessary_slack"]),"MEAN_GLOBAL_NECESSITY")
        ident(q(b["global_secondary_risk_only_no_gain_above_U_below"]),
              min(gap,q(b["low_axes"]["risk_budget_1"]["low_branch_necessary_slack"])),"RISK_OLD_SUPPORT_SCOPE")
        ident(q(z["fixed_native_probability"]),F(z["native_K32"],1<<32),"NATIVE_FIXED_COIN")
        for law in ("primary","secondary"):
            old=z["old_metrics"][law];delta=z["deltas"][law]
            for name in ("root","fixed_native_policy"):
                v=old[name];ident(q(v["J"]),q(v["mean"])-q(v["CVaR"])/4-q(v["calls"])/100,"ORIGINAL_NDU_"+law)
            for name in ("mean","CVaR","calls","J"):
                ident(q(delta[name]),q(old["fixed_native_policy"][name])-q(old["root"][name]),"DELTA_"+law+"_"+name)
        g0=q(z["deltas"]["primary"]["J"]);g1=q(z["deltas"]["secondary"]["J"])
        need(g0>0>g1,"ORIGINAL_OPPOSITE_SIGN_GAINS")
        target=q(c["target_gain"]);ident(target,g0,"FIXED_TARGET")
        h=q(b["high_primary_risk_weight"])
        ident(q(b["high_zero_gain_primary_risk_relaxation_boundary"])*h+UH,F(0),"HIGH_ZERO_BOUNDARY")
        ident(q(b["high_target_gain_primary_risk_relaxation_necessary"])*h+UH,target,"HIGH_TARGET_BOUNDARY")

        expected_prices=[("original",F(1,4),F(1,100)),("call_7_over_1000",F(1,4),F(7,1000)),
                         ("risk_1_over_5",F(1,5),F(1,100))]
        need(len(z["all_frozen_price_arms"])==3,"PRICE_ARMS")
        for row,(name,risk,call) in zip(z["all_frozen_price_arms"],expected_prices):
            need(row["name"]==name,"PREDECLARED_PRICE_ORDER")
            ident(q(row["risk_price"]),risk,"RISK_PRICE");ident(q(row["logical_call_price"]),call,"CALL_PRICE")
            gs=[]
            for law in ("primary","secondary"):
                delta=z["deltas"][law]
                gain=q(delta["mean"])-risk*q(delta["CVaR"])-call*q(delta["calls"])
                ident(q(row["gains"][law]),gain,"REWEIGHTED_GAIN")
                gs.append(gain)
            ident(q(row["minimum_gain"]),min(gs),"MINIMUM_GAIN")
            need(row["strictly_positive_in_both_laws"]==all(v>0 for v in gs),"GAIN_SIGNS")
        sf=z["strict_price_frontier"];ident(q(sf["secondary_deficit"]),-g1,"SECONDARY_DEFICIT")
        for prefix,price,delta_name in (("call",F(1,100),"calls"),("risk",F(1,4),"CVaR")):
            reduction=q(sf[prefix+"_only_reduction_infimum"]);coef=q(z["deltas"]["secondary"][delta_name])
            ident(reduction*coef,-g1,"PRICE_FRONTIER_ZERO")
            ident(q(sf[prefix+"_only_price_zero_gain_boundary"])+reduction,price,"PRICE_COMPLEMENT")
        tr=z["weighted_tradeoff"]
        ident(q(tr["fixed_policy_weighted_gain"]),w0*g0+w1*g1,"WEIGHTED_GAIN")
        ident(q(tr["necessary_secondary_concession"]),(w0*target-U)/w1,"DUAL_CONCESSION")
        ident(q(tr["actual_secondary_concession"]),-g1,"ACTUAL_CONCESSION")
        ident(q(tr["concession_gap"]),-g1-q(tr["necessary_secondary_concession"]),"CONCESSION_GAP")
        ident(q(tr["critical_prior_for_weighted_sum_of_per_law_J"]),-g1/(g0-g1),"CRITICAL_PRIOR")
        lo,hi=q(c["loss_lower"]),q(c["loss_upper_from_inherited_full_support"])
        Rspan=hi-lo;N=F(6);ident(q(c["payoff_range_span"]),Rspan,"PAYOFF_SPAN")
        ident(q(c["logical_calls_range_span"]),N,"CALL_SPAN")
        bounds={}
        for arm in ("low","center","high"):
            lower=F(c["actual_policy_eta_partition"][arm][0]) if arm!="center" else F(1)
            B=20*(max(hi-lower,0)-max(lo-lower,0));W=Rspan+B/4+N/100
            ident(q(c[arm]["risk_functional_span_bound"]),B,"RISK_SPAN_"+arm)
            if arm=="low":
                ident(q(c[arm]["score_span_bound_not_used_by_zero_gain_weights"]),W,"LOW_SCORE_SPAN")
                coeff=q(b["low_axes"]["mean_budget_1"]["weight"])*Rspan+q(b["low_axes"]["risk_budget_1"]["weight"])*B
                ident(q(c[arm]["Farkas_RHS_coefficient_of_TV"]),coeff,"LOW_TV_COEFFICIENT")
                bounds[arm]=deficit/coeff;ident(q(c[arm]["necessary_TV"]),bounds[arm],"LOW_TV_NECESSITY")
            elif arm=="center":
                ident(q(c["fixed_eta1_terminal_score_width"]),W,"CENTER_SCORE_SPAN")
                coeff=w1*W;ident(q(c[arm]["gain_RHS_coefficient_of_TV"]),coeff,"CENTER_TV_COEFFICIENT")
                bounds[arm]=(target-U)/coeff
                ident(q(c[arm]["necessary_TV_for_target"]),bounds[arm],"CENTER_TV_NECESSITY")
            else:
                ident(q(c[arm]["gain_score_span_bound"]),W,"HIGH_SCORE_SPAN")
                tails=q(c[arm]["secondary_strict_tail_multiplier"])+q(c[arm]["secondary_inclusive_tail_multiplier"])
                ident(q(c[arm]["secondary_tail_multiplier_sum"]),tails,"BOTH_SECONDARY_TAILS")
                coeff=W+tails
                ident(q(c[arm]["upper_coefficient_of_TV_including_both_secondary_tails"]),coeff,"HIGH_TV_COEFFICIENT")
                bounds[arm]=(target-UH)/coeff
                ident(q(c[arm]["necessary_TV_for_target"]),bounds[arm],"HIGH_TV_NECESSITY")
        ident(q(c["global_necessary_TV_for_target"]),min(bounds.values()),"GLOBAL_TV_NECESSITY")
        need(c["classification_uses_actual_not_reference_VaR"] and c["reference_policy_VaR_not_assumed_in_old_support"]
             and c["context_is_not_a_sufficient_construction"] and not c["new_context_measured_or_acquired"],
             "CONDITIONAL_SCOPE")
        compact_walk(compact)
        need(not compact["old_NDU_common_gain_improved"] and compact["original_RESULT"]==pin(raw["result"]),
             "COMPACT_SCOPE")
        need(all(read(p["inputs"][k])==v for k,v in raw.items()) and protocol.read_bytes()==pr
             and pin(Path(__file__).read_bytes())==p["source"],"ALL_BEFORE_AFTER")
        result.update(passed=True,inputs={k:pin(v) for k,v in raw.items()},source=p["source"],protocol=pin(pr),
                      all_before_after_equal=True,original_NDU_opposite_signs_preserved=True,
                      both_high_secondary_tail_terms_included=True,actual_policy_VaR_partition=True)
        status=0
    except BaseException as e:
        result.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
    finally:
        signal.alarm(0);result["CPU_seconds"]=time.process_time()-cp;result["wall_seconds"]=time.monotonic()-start
        result["max_RSS_KiB"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        receipt=write(out/"RESULT.json",result)
    print(json.dumps({"passed":result["passed"],"result":receipt,"counts":COUNT,"error":result.get("error")},sort_keys=True))
    return status
if __name__=="__main__":sys.exit(main())
