"""Independent saved-data arithmetic review. No candidate/core import, sampling or root search."""
from fractions import Fraction as F
from pathlib import Path
from math import comb
from collections import Counter,defaultdict
from functools import lru_cache
import hashlib,json,time
SRC=Path("/workspace/scratch/282018167c22/root_ndu_recovery/r361_finite_actual")
DST=Path(__file__).resolve().parent
EXPECTED_ROWS=(2373636,"6698917a67d95f4f30490079c40c1dceb1005766af6826d02fc73efcd0fffb18")
COUNTS=Counter()
CONTEXT={}
START=time.monotonic()
P=192
GRID=1<<P
SERIES_TERMS=40
FIXED_ENDPOINT_REQUESTS=0
def check(name,condition):
    COUNTS[name]+=1
    if not condition: raise AssertionError(json.dumps({"check":name,"context":CONTEXT},sort_keys=True))
    if sum(COUNTS.values())%512==0 and time.monotonic()-START>180:
        raise RuntimeError("saved-only arithmetic deadline")
def pin(data):return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def frac(x):return x if isinstance(x,F) else F(x)
def pair(x):
    if isinstance(x,dict) and "lo" in x and "hi" in x:return F(x["lo"]),F(x["hi"])
    if isinstance(x,tuple):return x
    q=frac(x);return q,q
def plus(a,b):
    a,b=pair(a),pair(b)
    return a[0]+b[0],a[1]+b[1]
def minus(a,b):
    a,b=pair(a),pair(b)
    return a[0]-b[1],a[1]-b[0]
def times(a,b):
    a,b=pair(a),pair(b)
    x=[u*v for u in a for v in b]
    return min(x),max(x)
def over(a,b):
    b=pair(b)
    check("positive_denominator",b[0]>0)
    return times(a,(1/b[1],1/b[0]))
def upper_abs(x):
    x=pair(x);return max(abs(x[0]),abs(x[1]))
def contains(outer,inner):
    o,i=pair(outer),pair(inner)
    return o[0]<=i[0]<=i[1]<=o[1]
def rounded(x):
    a,b=pair(x)
    return F((a.numerator*GRID)//a.denominator,GRID),F(-((-b.numerator*GRID)//b.denominator),GRID)
def padd(a,b):return rounded(plus(a,b))
def pmul(a,b):return rounded(times(a,b))
def pdiv(a,b):return rounded(over(a,b))
@lru_cache(maxsize=2048)
def hyperbolic_polynomial_enclosures(x):
    # Forward rational witnesses only, at already-saved endpoints.
    check("saved_endpoint_domain",0<=x<=1)
    x2=rounded((x*x,x*x))
    tc,ts=(F(1),F(1)),(x,x)
    c,s=tc,ts
    for k in range(1,SERIES_TERMS):
        tc=pdiv(pmul(tc,x2),F((2*k)*(2*k-1)))
        ts=pdiv(pmul(ts,x2),F((2*k+1)*(2*k)))
        c=padd(c,tc);s=padd(s,ts)
    nc=pdiv(pmul(tc,x2),F(80*79))
    ns=pdiv(pmul(ts,x2),F(81*80))
    c=rounded((c[0],c[1]+nc[1]/(1-F(1,82*81))))
    s=rounded((s[0],s[1]+ns[1]/(1-F(1,83*82))))
    return c,s
def log_cosh_witness(x):
    c,unused=hyperbolic_polynomial_enclosures(x)
    z=pdiv(minus(c,1),plus(c,1))
    check("atanh_witness_domain",0<=z[0]<=z[1]<1)
    z2=pmul(z,z)
    term,total=z,z
    for k in range(1,SERIES_TERMS):
        term=pmul(term,z2)
        total=padd(total,pdiv(term,F(2*k+1)))
    nxt=pmul(term,z2)
    tail=2*nxt[1]/(81*(1-z[1]*z[1]))
    return rounded((2*total[0],2*total[1]+tail))
@lru_cache(maxsize=2048)
def H_witness_at_saved_endpoint(x,lam):
    return plus(2*x,times(lam,log_cosh_witness(x)))
def validate_saved_inverse(stat,lam):
    global FIXED_ENDPOINT_REQUESTS
    raw,a=pair(stat["raw_advantage"]),pair(stat["advantage"])
    check("value_advantage_link",contains(stat["V"],minus(a,1)))
    if raw[1]<=0:
        check("STOP_zero_advantage",a==(0,0) and stat["d"] is None)
        return
    check("strict_saved_inverse_domain",0<raw[0]<=raw[1]<=1 and 0<=a[0]<=a[1]<=1)
    if lam==0:
        check("linear_inverse_exact_or_outward",contains(a,times(F(1,2),raw)))
        check("linear_slope",pair(stat["d"])==(F(1,2),F(1,2)))
        return
    FIXED_ENDPOINT_REQUESTS+=2
    left=H_witness_at_saved_endpoint(a[0],lam)
    right=H_witness_at_saved_endpoint(a[1],lam)
    # No midpoint selection, iteration or search. Test existing endpoint witnesses.
    check("saved_inverse_lower_witness",left[1]<=raw[0])
    check("saved_inverse_upper_witness",right[0]>=raw[1])
    check("saved_inverse_width",a[1]-a[0]<=F(1,1<<80))
    clo,slo=hyperbolic_polynomial_enclosures(a[0])
    chi,shi=hyperbolic_polynomial_enclosures(a[1])
    tanh_lower=slo[0]/clo[1]
    tanh_upper=shi[1]/chi[0]
    expected=(1/(2+lam*tanh_upper),1/(2+lam*tanh_lower))
    check("saved_slope_monotone_witness",contains(stat["d"],expected))
def validate_stat(stat,beta,lam,cost=F(0)):
    mu,m2,a1,a2=(F(stat[k]) for k in ("mu","m2","a1","a2"))
    variance=m2-mu*mu
    check("saved_variance_exact",F(stat["variance"])==variance and variance>=0)
    r=pair(stat["r"])
    check("sqrt_by_squaring_only",1<=r[0]<=r[1] and r[0]*r[0]<=1+variance<=r[1]*r[1])
    expected_risk=(mu-beta*(r[1]-1),mu-beta*(r[0]-1))
    check("risk_contains_rational_image",contains(stat["R"],expected_risk))
    coeff=beta*(mu*a1-a2/2)
    gamma=plus(a1,over(coeff,r))
    check("score_path_gradient_rational_image",contains(stat["Gamma"],gamma))
    check("raw_advantage_rational_image",contains(stat["raw_advantage"],plus(stat["R"],1-cost)))
    validate_saved_inverse(stat,lam)
def scalar(x):
    a,b=pair(x)
    check("exact_scalar_interval",a==b)
    return a


def run():
    raw=(SRC/"ROWS.jsonl").read_bytes()
    check("rows_full_identity",(len(raw),hashlib.sha256(raw).hexdigest())==EXPECTED_ROWS)
    rows=[json.loads(line) for line in raw.splitlines()]
    inventory=Counter(r["kind"] for r in rows)
    check("full_inventory",inventory=={"Q1":516,"Q2":18,"BOUNDARY":2,"REJECTION":12})
    result=json.loads((SRC/"RESULT.json").read_text())
    work=json.loads((SRC/"WORK.json").read_text())
    receipt=json.loads((SRC/"FINAL_RECEIPT.json").read_text())
    manifest=json.loads((SRC/"ARTIFACT_MANIFEST.json").read_text())
    indexed_manifest={r["path"]:r for r in manifest["files"]}
    originals=["STARTED.json","ROWS.jsonl","RESULT.json","FAILURE.json","WORK.json",
               "FINAL_RECEIPT.json","stdout.log","stderr.log"]
    original_pins={}
    for name in originals:
        found=pin((SRC/name).read_bytes())
        expected=indexed_manifest[name]
        check("eight_original_file_pins",found=={"bytes":expected["bytes"],"sha256":expected["sha256"]})
        original_pins[name]=found
    for name,expected in receipt["files_fully_read_back_before_this_receipt"].items():
        check("final_receipt_joins_files",original_pins[name]==expected)
    check("bytes_before_receipt",sum(original_pins[n]["bytes"] for n in receipt["files_fully_read_back_before_this_receipt"])==receipt["bytes_before_this_receipt"])
    source_pin=pin((SRC/"QUALIFY_R361.py").read_bytes())
    check("source_identity",source_pin==receipt["source"]=={"bytes":36669,"sha256":"9434f0806751289ef488fd7b6691da2d4fa49c5365c7603d84ff9504aeb77c99"})
    check("original_no_failure",json.loads((SRC/"FAILURE.json").read_text())["first_error"] is None)
    check("original_pass",result["status"]=="FINITE_MENU_PASS" and result["all_rows_complete"])
    observed=work["observed"]
    check("actual_inverse_work",observed["inverse_attempts"]==observed["inverse_returns"]==131 and observed["inverse_iterations"]==12576)
    check("actual_sqrt_work",observed["sqrt_attempts"]==observed["sqrt_returns"]==582)
    check("actual_rational_work",observed["rational_primitive_attempts"]==14064747 and observed["max_operand_integer_bits"]==390 and observed["max_predicted_intermediate_bits"]==514)
    check("zero_model_sampling_optimization",all(observed[k]==0 for k in ("fresh_samples","model_forward_calls","model_backward_calls","optimizer_steps","provider_calls_by_candidate","ordinary_ref_writes","child_processes","network_calls")))
    q1=[r for r in rows if r["kind"]=="Q1"]
    table={(r["profile"],r["k"]):r for r in q1}
    profiles={"Q1-A":(F(0),F(0)),"Q1-B":(F(1,16),F(0)),
              "Q1-C":(F(1,4),F(0)),"Q1-D":(F(1,16),F(1,4))}
    adopted=Counter()
    accepted_k=defaultdict(list)
    unavailable=0
    decision_count=0
    true_center={}
    exact_tail=sum((F(comb(128,k),1<<128) for k in range(129) if not 40<=k<=88),F(0))
    check("exact_tail_probability",exact_tail==F(result["Q1"]["exact_event_tail"]) and exact_tail<=F(1,32))
    for name in profiles:
        check("all_type_keys",set(k for label,k in table if label==name)==set(range(129)))
        check("complete_probability_total",sum((F(table[name,k]["exact_weight"]) for k in range(129)),F(0))==1)
    for row in q1:
        CONTEXT.clear();CONTEXT.update(kind="Q1",profile=row["profile"],k=row["k"])
        name,k=row["profile"],row["k"]
        beta,lam=profiles[name]
        q=F(k,128)
        t=F(3,16)
        check("profile_and_count",row["n"]==128 and F(row["beta"])==beta and F(row["lambda"])==lam)
        check("binomial_weight",F(row["exact_weight"])==F(comb(128,k),1<<128))
        st=row["empirical"];truth=row["true_at_center"]
        check("empirical_four_moments",[F(st[x]) for x in ("mu","m2","a1","a2")]==[-q,q,-2*q,2*q])
        check("population_four_moments",[F(truth[x]) for x in ("mu","m2","a1","a2")]==[F(-1,2),F(1,2),F(-1),F(1)])
        validate_stat(st,beta,lam);validate_stat(truth,beta,lam)
        if name in true_center:check("same_frozen_population",truth==true_center[name])
        else:true_center[name]=truth
        check("center_matches_saved_type_value",truth["advantage"]==table[name,64]["empirical"]["advantage"])
        event=40<=k<=88
        check("uniform_event_membership",row["moment_event"]==event)
        er=(1+F(3,2)*beta)*t
        egamma=(4+F(17,2)*beta)*t
        ed=lam*er/8
        xi=egamma/2+ed*(2+beta)
        check("error_constants",tuple(F(row[x]) for x in ("e_R","e_Gamma","e_dstat","xi"))==(er,egamma,ed,xi))
        strict=pair(st["raw_advantage"])[0]>er
        check("branch_gate",row["branch_gate"]==("strict_continue" if strict else "value_only_unproved"))
        if event:
            check("risk_event_bound",upper_abs(minus(st["R"],truth["R"]))<=er)
            check("gradient_event_bound",upper_abs(minus(st["Gamma"],truth["Gamma"]))<=egamma)
            check("variance_event_bound",abs(F(st["variance"])-F(1,4))<=3*t)
            check("psi_event_bound",upper_abs(minus(st["advantage"],truth["advantage"]))<=er/2)
            check("slope_event_bound",strict and upper_abs(minus(st["d"],truth["d"]))<=ed)
        expected_choices={(F(-5,8),F(-1,16)),(F(-5,8),F(1,16)),(F(1,2),F(-1,16)),(F(1,2),F(1,16))}
        check("all_four_decisions",{(F(d["Gbar"]),F(d["actual_displacement"])) for d in row["decisions"]}==expected_choices)
        for d in row["decisions"]:
            decision_count+=1
            gbar,step=F(d["Gbar"]),F(d["actual_displacement"])
            gain=pair(d["actual_gain"])
            target_k=56 if step<0 else 72
            target_a=pair(table[name,target_k]["empirical"]["advantage"])
            center_a=pair(truth["advantage"])
            # Same Bernoulli mu,m2 at theta=7/16 or 9/16; values are already saved.
            check("true_gain_from_saved_value_table",contains(gain,minus(target_a,center_a)))
            available=event and strict and st["d"] is not None
            check("availability_exact",d["global_bound_available"]==available)
            if not available:unavailable+=1
            if st["d"] is None:
                check("boundary_derivative_withheld",d["E_theta_upper"] is None and d["raw_backward_residual_upper"] is None and d["raw_S23_expression"] is None and d["certified_S23_lower"] is None and not d["adopt"])
                continue
            residual_exact_image=upper_abs(minus(gbar,times(st["d"],st["Gamma"])))
            stored_residual=F(d["raw_backward_residual_upper"])
            check("residual_rounding_enclosure",residual_exact_image<=stored_residual<=residual_exact_image+F(1,1<<128))
            error=stored_residual+xi
            check("error_assembly",F(d["E_theta_upper"])==error)
            lj=5*beta/8+lam*(1+beta/2)**2/8
            lower=gbar*step-error*abs(step)-lj*step*step/2
            check("actual_segment_LJ",F(d["LJ_entire_segment"])==lj)
            check("S23_expression",F(d["raw_S23_expression"])==lower)
            check("no_false_adoption",d["adopt"]==bool(available and lower>0))
            if available:
                check("published_bound_identity",F(d["certified_S23_lower"])==lower)
                check("true_gradient_in_ball",upper_abs(minus(gbar,times(truth["d"],truth["Gamma"])))<=error)
                check("gain_exceeds_lower",gain[0]>=lower)
            else:check("unavailable_certificate_null",d["certified_S23_lower"] is None)
            if d["adopt"]:
                check("actual_gain_positive",gain[0]>0)
                adopted[name]+=1;accepted_k[name].append(k)
    check("aggregate_decisions",decision_count==2064 and unavailable==1280)
    check("aggregate_adoption",dict(adopted)=={"Q1-A":40,"Q1-B":34,"Q1-C":13,"Q1-D":30} and sum(adopted.values())==result["Q1"]["adopted_decisions"]==117)


    graph_rows=[r for r in rows if r["kind"]=="Q2"]
    expected_keys={(critic,a,b) for critic in ("exact","perturbed") for a in (2032,2048,2064) for b in (2032,2048,2064)}
    check("complete_graph_menu",{(r["critic"],r["root_count"],r["child_count"]) for r in graph_rows}==expected_keys)
    for row in graph_rows:
        CONTEXT.clear();CONTEXT.update(kind="Q2",critic=row["critic"],root_count=row["root_count"],child_count=row["child_count"])
        gc,gr=F(row["Gbar_C"]),F(row["Gbar_R"])
        qr,qc=F(row["root_count"],4096),F(row["child_count"],4096)
        expected_critic=(F(-1,2),F(-1,8)) if row["critic"]=="exact" else (F(-9,16),F(-9,64))
        check("frozen_critic_values",(gc,gr)==expected_critic)
        critic_text={"name":row["critic"],"Gc":str(gc),"Gr":str(gr),"K":0,
                     "V_C":"-3/4","V_S":"-7/8","V_R":"-29/32"}
        serialized=(json.dumps(critic_text,sort_keys=True,separators=(",",":"))+"\n").encode()
        check("critic_full_identity",hashlib.sha256(serialized).hexdigest()==row["critic_frozen_sha256"])
        child,ra,rb=row["child"],row["root_a"],row["root_b"]
        check("child_moments",[F(child[x]) for x in ("mu","m2","a1","a2")]==[-qc,qc,-2*qc,2*qc])
        mu=qr*F(-3,4)+(1-qr)*F(-7,8)
        m2=qr*F(9,16)+(1-qr)*F(49,64)
        a1=qr*gc;a2=2*qr*F(-3,4)*gc
        for stat,cost in ((child,F(0)),(ra,F(0)),(rb,F(1,8))):
            validate_stat(stat,F(0),F(0),cost)
        check("both_root_joint_moments",all([F(s[x]) for x in ("mu","m2","a1","a2")]==[mu,m2,a1,a2] for s in (ra,rb)))
        rc,rr=abs(gc+qc),abs(gr-qr*gc/2)
        xi=F(41,512)
        e1=rc+xi;e0=rr+xi+e1/2
        check("full_future_D",[F(x) for x in row["full_D_root"]]==[gc,F(0)] and row["M_complete"]==3)
        check("graph_residuals",(F(row["rG_C"]),F(row["rG_R"]))==(rc,rr))
        check("graph_local_xi",F(row["xi_C"])==F(row["xi_R"])==xi)
        check("graph_credit_recurrence",(F(row["EG1"]),F(row["EG0"]),F(row["direct_unrolled_EG0"]))==(e1,e0,e0))
        check("graph_true_credit_errors",abs(gc+F(1,2))<=e1 and abs(gr+F(1,8))<=e0)
        rv1=abs(F(-3,4)-scalar(child["V"]))
        rv0=abs(F(-29,32)-scalar(ra["V"]))
        ev1=rv1+F(1,64);ev0=rv0+F(1,64)+ev1/2
        check("graph_value_recurrence",(F(row["rV_C"]),F(row["rV_R"]),F(row["EV1"]),F(row["EV0"]))==(rv1,rv0,ev1,ev0))
        check("complete_action_margin",scalar(ra["V"])-scalar(rb["V"])==F(1,16)==F(row["actions"]["gap"])
              and row["actions"]["strict"] and row["actions"]["winner"]=="a")
        check("no_nonzero_critic_scope_inflation",row["e0_known_from_finite_oracle"]==row["e1_spatial"]==row["eC"]==row["eQ"]==0
              and not row["fresh_iid_collection_claim"])
    rejections={r["name"]:r for r in rows if r["kind"]=="REJECTION"}
    check("negative_menu_complete",len(rejections)==12)
    for r in rejections.values():
        if "expected" in r:check("typed_rejection_preserved",r["expected"]==r["observed"])
    check("negative_variance_not_clamped",rejections["negative_exact_variance"]["observed"]=="NEGATIVE_EXACT_VARIANCE"
          and not rejections["negative_exact_variance"]["clamped"])
    stale=rejections["stale_parameter_gradient_identity"]
    check("stale_derivative_counterexample",F(stale["false_lower_if_E0_lie"])==F(7,512)
          and F(stale["actual_gain"])==F(-9,512) and F(stale["correct_segment_LJ"])==1)
    check("unknown_encoder_withheld",rejections["unknown_spatial_or_encoder_error"]["scope"]=={"moments":True,"global_gradient":False,"S23":False})
    check("unknown_segment_withheld",rejections["missing_segment_LJ_or_legality"]["scope"]=={"moments":True,"global_gradient":True,"S23":False})
    check("tie_scope_preserved",not rejections["raw_stop_tie"]["slope_published"]
          and not rejections["identical_action_gap_zero"]["gate"]["strict"]
          and not rejections["identical_action_gap_zero"]["true_nondifferentiability_claim"])
    boundaries={r["name"]:r for r in rows if r["kind"]=="BOUNDARY"}
    a=boundaries["nonterminal_all_stop_stage"]
    check("STOP_only_nonzero_derivative",a["stage1_continuation_interfaces"]==[] and F(a["b1"])==F(a["u1"])==0
          and F(a["STOP_gradient_nonzero"])==F(1,8) and F(a["root_gradient"])==F(1,16))
    b=boundaries["entire_M_zero_exact_boundary"]
    check("M_zero_no_statistic",b["M"]==0 and b["n_min"] is None and b["t"] is None
          and b["statistics_bypassed_before_concentration"] and F(b["gradient"])==F(3,8))
    public=json.loads((SRC/"NORMAL_COLLECTION.public.json").read_text())
    check("saved_normal_collection_identity",public["source"]==source_pin and public["provider_terminal_state"]=="succeeded"
          and public["cloud_execution_stopped"] and public["scientific_submit_attempts"]==1
          and public["scientific_replay_count"]==0)
    check("saved_release_pending_not_success",public["state"]=="RELEASE_PENDING"
          and not public["collection_verification"]["released"] and public["release_blocker"]=="FIXED_RUNTIME_NOT_FOUND")
    return {"schema":"hepta.r361.independent-peer-saved-review.v1","status":"SAVED_ARITHMETIC_PASS",
            "rows":len(rows),"decisions":decision_count,"adopted_by_profile":dict(adopted),
            "accepted_k":dict(accepted_k),"unavailable_decisions":unavailable,"exact_tail":str(exact_tail),
            "original_file_pins":original_pins,"source_pin":source_pin,
            "checks":dict(COUNTS),"check_total":sum(COUNTS.values()),
            "fixed_saved_endpoint_requests":FIXED_ENDPOINT_REQUESTS,
            "unique_H_polynomial_witnesses":H_witness_at_saved_endpoint.cache_info().currsize,
            "unique_cosh_sinh_endpoint_witnesses":hyperbolic_polynomial_enclosures.cache_info().currsize,
            "endpoint_witness_precision_bits":P,"endpoint_witness_series_terms":SERIES_TERMS,
            "new_root_searches":0,"new_inverse_calls":0,"candidate_imports":0,
            "model_forward_backward_or_training":0,"fresh_samples":0,"provider_calls":0,"ordinary_ref_writes":0,
            "elapsed_seconds":time.monotonic()-START,
            "scope":"Saved full bytes, exact rational arithmetic, binomial identities and polynomial inequalities at existing saved interval endpoints only. No new roots or candidate/model execution.",
            "resource_state_from_saved_public_receipt":"RELEASE_PENDING",
            "release_error_from_saved_public_receipt":"FIXED_RUNTIME_NOT_FOUND",
            "new_live_resource_observation":False,
            "public_collection_file_pin":pin((SRC/"NORMAL_COLLECTION.public.json").read_bytes()),
            "nonzero_value_spatial_critic_actual_qualification":False}
if __name__=="__main__":
    try:report=run()
    except Exception as error:
        report={"schema":"hepta.r361.independent-peer-saved-review.v1","status":"SAVED_REVIEW_INCOMPLETE_OR_FAILED",
                "first_error":{"type":type(error).__name__,"message":str(error),"context":CONTEXT},
                "checks":dict(COUNTS),"check_total":sum(COUNTS.values()),
                "new_inverse_calls":0,"candidate_imports":0,"model_forward_backward_or_training":0}
    raw=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    with (DST/"SAVED_REVIEW_RESULT.json").open("xb") as stream:stream.write(raw)
    assert (DST/"SAVED_REVIEW_RESULT.json").read_bytes()==raw
    print(json.dumps({k:v for k,v in report.items() if k not in ("original_file_pins","checks","accepted_k")},ensure_ascii=False,sort_keys=True))
    raise SystemExit(0 if report["status"]=="SAVED_ARITHMETIC_PASS" else 1)
