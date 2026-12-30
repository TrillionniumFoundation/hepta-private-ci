"""R363 independent saved-only arithmetic verifier, prepared before actual results.
No candidate imports, model/AD calls, training, samples, sqrt or root search.
Only recorded rationals and saved interval endpoints are checked.
P192/40-term witnesses follow the already reviewed independent R362 verifier,
blob 5b89d02bfc9f93e5654ae35b7256da2510cfe432, not candidate code.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
from functools import lru_cache
import hashlib,json,sys,time
P=192
GRID=1<<P
EPS=F(1,1<<128)
COUNTS=Counter()
CONTEXT={}
START=None
SOURCE_PIN={"bytes":51847,"sha256":"72f19c0c9ef17617f29dc90ec639630328ee80d1351a7837e3aaa14ef822317e"}
PARENT_PIN={"bytes":18183,"sha256":"be8ac2cb36157900d65c4f80403546d1b44daff1c14a5efb96c358bedaf7c1a2"}
NAMES=["STARTED.json","CERTIFICATES.jsonl","UPDATE_TRACE.jsonl","COMPARISONS.jsonl",
       "NEGATIVE_CASES.jsonl","RESULT.json","FAILURE.json","WORK.json",
       "FINAL_RECEIPT.json","stdout","stderr"]
EXPECTED={"encoder_evaluations":8,"transition_outcomes":16,"boundary_value_evaluations":16,
 "frozen_terminal_value_evaluations":4,"frozen_root_value_evaluations":2,"qualification_backups":2,
 "truth_objective_points":6,"physical_parameter_updates":2,"critic_training_steps":0,
 "critic_coefficient_updates":0,"AD_calls":0,"fresh_samples":0,"provider_calls":0,
 "ordinary_ref_writes":0,"certificate_rows":4,"update_trace_rows":4,"comparison_rows":2,"negative_rows":14}
def check(name,condition):
    COUNTS[name]+=1
    if not condition:
        raise AssertionError(json.dumps({"check":name,"context":CONTEXT},sort_keys=True))
    if START is not None and time.monotonic()-START>180:
        raise RuntimeError("saved-only arithmetic deadline")
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def encode(x):
    if isinstance(x,F):return str(x)
    if isinstance(x,dict):return {k:encode(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [encode(v) for v in x]
    return x
def canonical(x):return (json.dumps(encode(x),ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def fs(x):return [F(v) for v in x]
def iv(x):
    if isinstance(x,dict):return F(x["lo"]),F(x["hi"])
    if isinstance(x,tuple):return x
    return F(x),F(x)
def plus(a,b):
    a,b=iv(a),iv(b);return a[0]+b[0],a[1]+b[1]
def minus(a,b):
    a,b=iv(a),iv(b);return a[0]-b[1],a[1]-b[0]
def times(a,b):
    p=[x*y for x in iv(a) for y in iv(b)];return min(p),max(p)
def over(a,b):
    b=iv(b);check("positive_denominator",b[0]>0)
    return times(a,(1/b[1],1/b[0]))
def contains(a,b):
    a,b=iv(a),iv(b);return a[0]<=b[0]<=b[1]<=a[1]
def absup(a):return max(abs(x) for x in iv(a))
def rnd(a):
    lo,hi=iv(a)
    return F((lo.numerator*GRID)//lo.denominator,GRID),F(-((-hi.numerator*GRID)//hi.denominator),GRID)
def padd(a,b):return rnd(plus(a,b))
def pmul(a,b):return rnd(times(a,b))
def pdiv(a,b):return rnd(over(a,b))
@lru_cache(maxsize=32)
def saved_hyperbolic_witness(x):
    check("saved_endpoint_domain",0<=x<=1)
    x2=rnd(x*x);tc,ts=(F(1),F(1)),(x,x);c,s=tc,ts
    for k in range(1,40):
        tc=pdiv(pmul(tc,x2),F(2*k*(2*k-1)))
        ts=pdiv(pmul(ts,x2),F((2*k+1)*2*k))
        c=padd(c,tc);s=padd(s,ts)
    nc=pdiv(pmul(tc,x2),F(80*79));ns=pdiv(pmul(ts,x2),F(81*80))
    c=rnd((c[0],c[1]+nc[1]/(1-F(1,82*81))))
    s=rnd((s[0],s[1]+ns[1]/(1-F(1,83*82))))
    return c,s
def saved_H_witness(x):
    c,_=saved_hyperbolic_witness(x)
    z=pdiv(minus(c,1),plus(c,1))
    check("atanh_domain",0<=z[0]<=z[1]<1)
    z2=pmul(z,z);term,total=z,z
    for k in range(1,40):
        term=pmul(term,z2);total=padd(total,pdiv(term,F(2*k+1)))
    tail=2*pmul(term,z2)[1]/(81*(1-z[1]*z[1]))
    return plus(2*x,times(F(1,4),rnd((2*total[0],2*total[1]+tail))))

def check_backup(b,values,k=None,g=None):
    mu=sum(values,F(0))/2
    var=sum((u*u for u in values),F(0))/2-mu*mu
    check("saved_population_moments",F(b["mu"])==mu and F(b["variance"])==var>=0)
    check("saved_value_box",len(values)==2 and all(-1<=u<=0 for u in values))
    r=iv(b["r"])
    check("saved_sqrt_by_squares",0<r[0]<=r[1] and r[0]**2<=1+var<=r[1]**2)
    check("saved_sqrt_width_and_grid",r[1]-r[0]<=EPS and all((z/EPS).denominator==1 for z in r))
    exact_R=minus(mu,times(F(1,4),minus(r,1)))
    check("risk_interval_identity",contains(b["R"],exact_R))
    check("raw_risk_identity",iv(b["raw"])==plus(b["R"],1))
    raw=iv(b["raw"]);A=plus(b["V"],1)
    check("inverse_saved_domain",0<raw[0]<=raw[1]<=1 and 0<=A[0]<=A[1]<=1)
    check("inverse_left_endpoint_witness",saved_H_witness(A[0])[1]<=raw[0])
    check("inverse_right_endpoint_witness",saved_H_witness(A[1])[0]>=raw[1])
    check("inverse_saved_width",A[1]-A[0]<=F(1,1<<80))
    cl,sl=saved_hyperbolic_witness(A[0]);ch,sh=saved_hyperbolic_witness(A[1])
    ds=(1/(2+F(1,4)*sh[1]/ch[0]),1/(2+F(1,4)*sl[0]/cl[1]))
    check("slope_saved_endpoint_witness",contains(b["d"],ds))
    check("slope_discount",0<iv(b["d"])[0]<=iv(b["d"])[1]<=F(1,2))
    if k is not None:
        om=b["omega"]
        check("complete_two_omega",len(om)==2)
        for u,w in zip(values,om):
            check("omega_from_saved_sqrt",contains(w,minus(1,over((u-mu)/4,r))))
            check("omega_positive",iv(w)[0]>0)
        check("omega_mean_normalized",contains(b["omega_mean"],times(F(1,2),plus(om[0],om[1])))
              and contains(b["omega_mean"],1))
        gammaK=times(F(1,2),plus(times(om[0],k),times(om[1],2*k)))
        gammaG=times(F(1,2),plus(times(om[0],g),times(om[1],g+k)))
        check("spatial_full_path",contains(b["K"],times(b["d"],gammaK)))
        check("parameter_full_future_and_path",contains(b["G"],times(b["d"],gammaG)))
    return A

def scope_expected(name,xs,ps,theta,wr,wt):
    return encode({"name":name,"inputs":xs,"probabilities":ps,"theta":theta,
        "parent_C2_sha256":PARENT_PIN["sha256"],"root_weights_sha256":digest(wr),
        "terminal_weights_sha256":digest(wt),"encoder":"x+2*theta","law":[F(1,2),F(1,2)],
        "physical_parameter_in_encoder_transition_boundary":True})
def check_region(r):
    # Check constants from the independently reviewed analytic rectangle proof.
    # This does not infer a continuous supremum from sampled points.
    rx,rt=F(1,64),F(1,16)
    hlo,hhi=F(1,16)-rx/8-3*rt/8,F(1,16)+rx/8+3*rt/8
    qlo=F(1,2)-3*rx/8-rt-hhi*hhi/8
    qhi=F(1,2)+3*rx/8+rt
    expected={"input_domain":[-rx,rx],"theta_domain":[-rt,rt],
      "h_interval":[hlo,hhi],"terminal_value_box":[F(-155,256),F(-11,32)],
      "individual_terminal_boxes":[[F(-155,256),F(-133,256)],[F(-17,32),F(-11,32)]],
      "root_state_box":[F(-9,64),F(9,64)],"terminal_state_box":[F(-25,64),F(19,32)],
      "raw_lower":qlo,"raw_upper":qhi,"Qtheta_lower":1-F(3,32)*hhi,
      "Qtheta_upper":1,"Qtheta2_abs":F(9,256),"Hprime_lower":2,"Hsecond_upper":F(1,4),
      "LJ":F(25,512),"proof_scope":"Entire rectangle; analytic derivatives and sqrt(1+h^2)<=1+h^2/2",
      "branch":"strict_continue","single_continuation_action":True,"fixed_root_STOP_value":-1,
      "continue_STOP_gap_lower":4*qlo/9,"terminal_layer":"g(y,theta) boundary; no continuation action"}
    check("whole_rectangle_record",r==encode(expected))
    check("independent_rectangle_constants",hlo==F(19,512) and hhi==F(45,512)
          and qlo==F(903191,2097152)>0 and qhi==F(291,512)<1)
    check("whole_segment_Hessian_decomposition",F(9,256)/2+F(1,4)/8==F(25,512))
    check("whole_rectangle_STOP_margin",F(r["continue_STOP_gap_lower"])==F(903191,4718592)>0)
    return expected

def check_certificates(rows,parent,wr,wt):
    check("four_certificate_order",[r["profile"] for r in rows]==[
        "A_original_input","B_full_two_inputs/node","B_full_two_inputs/node","B_full_two_inputs"])
    A,B=rows[0],rows[3]
    ghat=wr[2]+2*wr[1]
    node_errors=[]
    for node,x in zip(rows[1:3],(F(-1,64),F(1,64))):
        CONTEXT.clear();CONTEXT.update(component="B_certificate",input=str(x))
        theta,z=F(node["theta"]),F(node["z"])
        check("B_actual_basepoint",F(node["x"])==x and theta==0 and z==x)
        ys=fs(node["terminal_states"])
        check("B_saved_transition_identity",ys==[z-F(1,4),2*z+theta+F(1,4)])
        frozen=fs(node["frozen_terminal_values"]);boundary=fs(node["boundary_values_for_residual"])
        check("B_saved_frozen_label_identity",frozen==[wt[0]+wt[1]*y+wt[2]*theta for y in ys])
        check("B_saved_boundary_identity",boundary==[F(-1,2)+y/4+theta/8 for y in ys])
        ev=max(abs(a-b) for a,b in zip(frozen,boundary))
        ek,eg=abs(wt[1]-F(1,4)),abs(wt[2]-F(1,8))
        check("B_full_terminal_errors",fs(node["terminal_errors"])==[ev,ek,eg])
        backup=node["population_backup"];check_backup(backup,frozen,wt[1],wt[2])
        v=wr[0]+wr[1]*z+wr[2]*theta
        check("B_current_value_domain",-1<=v<=0 and all(-1<=u<=0 for u in boundary))
        local=fs(node["local_residuals"])
        for val,field,observed in zip((v,wr[1],wr[2]),("V","K","G"),local):
            exact=absup(minus(val,backup[field]))
            check("B_population_residual_numeric_enclosure",exact<=observed<=exact+EPS)
        check("B_true_current_branch_from_error",F(backup["raw"]["lo"])>ev)
        zk=F(17,32)*ev*2*abs(wt[1])
        zg=F(17,32)*ev*(abs(wt[1])+abs(wt[2]))
        check("B_non_circular_coefficient_perturbation",fs(node["coefficient_perturbations"])==[zk,zg])
        bounds=[local[0]+ev/2,local[1]+zk+ek,local[2]+zg+(ek+eg)/2]
        check("B_true_residual_stability_bounds",fs(node["root_bounds"])==bounds)
        err=bounds[2]+2*bounds[1]
        check("B_full_encoder_error",F(node["encoder_error_bound"])==err and err>0)
        check("B_qualification_not_root_oracle",node["no_root_truth_oracle_in_qualification"] is True)
        node_errors.append(err)
    for cert,xs,ps,err in [
        (A,[F(0)],[F(1)],F(parent["E_theta"])),
        (B,[F(-1,64),F(1,64)],[F(1,2),F(1,2)],sum(node_errors,F(0))/2)]:
        CONTEXT.clear();CONTEXT.update(component=cert["profile"])
        check("certificate_complete_inputs",fs(cert["inputs"])==xs and fs(cert["probabilities"])==ps and sum(ps)==1)
        check("certificate_base_theta",F(cert["base_theta"])==0)
        check("certificate_encoder_and_estimate",cert["encoder_J"]==2 and cert["encoder_J_error"]==0
              and F(cert["gbar"])==ghat)
        check("certificate_true_error_not_optimization",F(cert["Etheta"])==err>0)
        check("certificate_full_frozen_identity",
              cert["scope"]==scope_expected(cert["profile"],xs,ps,F(0),wr,wt))
    return A,B,node_errors

def check_proposal(p,cert):
    check_region(p["strict_segment_certificate"])
    theta,step,target=F(p["base_theta"]),F(p["requested_displacement"]),F(p["target_theta"])
    check("proposal_actual_basepoint_and_fixed_step",theta==0 and step==F(1,16) and target==theta+step)
    check("proposal_scope_identity",p["base_certificate_scope_sha256"]==digest(cert["scope"]))
    check("proposal_complete_input_support",p["complete_input_set"]==cert["inputs"])
    L=F(p["LJ_entire_segment"])
    check("proposal_whole_segment_curvature",L==F(25,512))
    linear=F(cert["gbar"])*step
    penalty=F(cert["Etheta"])*abs(step)
    curve=L*step*step/2
    lower=linear-penalty-curve
    check("S23_nonzero_error_arithmetic",F(p["linear_term"])==linear
          and F(p["gradient_error_penalty"])==penalty and F(p["curvature_penalty"])==curve)
    check("S23_strict_positive_lower",F(p["S23_lower"])==lower>0)
    check("S23_segment_inside_rectangle",F(-1,16)<=theta<=target<=F(1,16)
          and all(F(-1,64)<=x<=F(1,64) for x in fs(cert["inputs"])))
    return lower

def check_objective(saved,cert,theta):
    check("objective_parameter_identity",F(saved["theta"])==theta)
    pts=saved["points"];xs,ps=fs(cert["inputs"]),fs(cert["probabilities"])
    check("objective_complete_population",len(pts)==len(xs))
    weighted=(F(0),F(0))
    for row,x,p in zip(pts,xs,ps):
        check("objective_input_identity",F(row["x"])==x and F(row["probability"])==p
              and F(row["theta"])==theta)
        z=F(row["encoder_output"]);ys=fs(row["terminal_states"]);u=fs(row["terminal_values"])
        # Algebraic identities on stored fields; no candidate/model call.
        check("actual_encoder_parameter_identity",z==x+2*theta)
        check("actual_transition_parameter_identity",ys==[z-F(1,4),2*z+theta+F(1,4)])
        check("actual_boundary_parameter_identity",u==[F(-1,2)+y/4+theta/8 for y in ys])
        mu=F(-1,2)+3*x/8+theta;h=F(1,16)+x/8+3*theta/8
        b=row["backup"];check_backup(b,u)
        check("complete_encoder_curve_identity",F(b["mu"])==mu and F(b["variance"])==h*h)
        weighted=plus(weighted,times(p,b["V"]))
    check("conditional_NDU_mean_target",contains(saved["J"],weighted))
    sj=iv(saved["J"]);n=len(xs)
    check("weighted_interval_rounding_budget",0<=weighted[0]-sj[0]<=2*n*EPS
          and 0<=sj[1]-weighted[1]<=2*n*EPS)
    check("objective_comparison_only_role",
          saved["role"]=="Comparison after proposal formed; never a training label")
    return sj

def check_updates(traces,comparisons,certs,parent):
    expected=[(c["profile"],phase) for c in certs for phase in ("before","after")]
    check("complete_saved_parameter_trace",[(r["profile"],r["phase"]) for r in traces]==expected)
    check("complete_two_comparisons",[r["profile"] for r in comparisons]==[c["profile"] for c in certs])
    summary=[]
    for i,(cert,comp) in enumerate(zip(certs,comparisons)):
        CONTEXT.clear();CONTEXT.update(component=cert["profile"])
        before_row,after_row=traces[2*i:2*i+2]
        check("frozen_critics_through_update",before_row["critic_weights_changed"] is False
              and after_row["critic_weights_changed"] is False)
        lower=check_proposal(before_row["proposal"],cert)
        check("actual_physical_displacement",F(before_row["physical_theta"])==0
              and F(after_row["physical_theta"])==F(1,16)
              and F(after_row["actual_displacement"])==F(1,16))
        check("old_point_certificate_explicitly_stale",after_row["old_certificate_not_current_after_update"] is True)
        jb=check_objective(comp["before"],cert,F(0))
        ja=check_objective(comp["after"],cert,F(1,16))
        gain=minus(ja,jb)
        check("actual_saved_gain_arithmetic",iv(comp["actual_gain"])==gain)
        check("actual_gain_exceeds_independent_S23",gain[0]>=lower>0 and F(comp["S23_lower"])==lower
              and comp["gain_exceeds_bound"] is True)
        check("no_oracle_feedback_to_proposal",comp["no_true_gradient_used_by_proposal"] is True
              and comp["no_oracle_training_labels"] is True)
        if i==0:
            check("actual_A_base_value_original_R362_join",
                  iv(comp["before"]["points"][0]["backup"]["V"])==iv(parent["truth_oracle_comparison_only"]["V"]))
        summary.append({"profile":cert["profile"],"gbar":F(cert["gbar"]),
            "Etheta":F(cert["Etheta"]),"LJ":F(25,512),"actual_displacement":F(1,16),
            "S23_lower":lower,"actual_gain":gain,"complete_inputs":cert["inputs"],
            "target":"fixed weighted mean of conditional NDU, not mixed-law NDU"})
    return summary

def check_negatives(rows,parent,wr,certs,comparisons):
    names=["missing_encoder_term","stale_basepoint_after_update","fixed_wrong_direction",
      "outside_certified_segment","unknown_whole_segment_curvature","post_freeze_refit",
      "missing_input_in_weighted_distribution","positive_endpoints_negative_interior",
      "point_hessian_not_segment_bound","critic_change_not_parameter_update","unknown_encoder_error",
      "optimization_residual_not_credit_error","cost_change_crosses_STOP_boundary","changed_conditional_law"]
    codes=["MISSING_ENCODER_CHAIN","STALE_PARAMETER_CERTIFICATE","S23_NONPOSITIVE",
      "SEGMENT_DOMAIN","UNKNOWN_SEGMENT_LJ","FROZEN_IDENTITY_CHANGED","MISSING_INITIAL_INPUT",
      "UNPROVED_BRANCH_SEGMENT","UNKNOWN_SEGMENT_LJ","ACTUAL_DISPLACEMENT_MISMATCH",
      "UNKNOWN_ENCODER_CHAIN",None,"UNPROVED_BRANCH_SEGMENT","FROZEN_LAW_CHANGED"]
    check("all_fourteen_negative_records",len(rows)==14 and [r["number"] for r in rows]==list(range(1,15))
          and [r["name"] for r in rows]==names)
    for r,c in zip(rows,codes):
        if c is not None:check("typed_negative_gate",r["observed"]==c)
    truth=iv(parent["true_full_gradient_reference"]);A,B=certs
    a=rows[0]
    check("negative_missing_encoder",F(a["incorrect_estimate"])==wr[2]
          and F(a["incorrect_error"])==F(parent["E_root"][2])
          and iv(a["full_gradient_reference"])==truth and truth[0]-wr[2]>F(a["incorrect_error"]))
    a=rows[1]
    check("negative_stale_parameter",F(a["base_theta"])==0 and F(a["actual_theta"])==F(1,16))
    a=rows[2];step=F(a["displacement"])
    false_bound=F(A["gbar"])*step-F(A["Etheta"])*abs(step)-F(25,1024)*step*step
    check("negative_wrong_direction",step==F(-1,16) and false_bound<0 and a["mutated"] is False)
    check("negative_outside_segment",F(rows[3]["displacement"])==F(1,8)>F(1,16) and rows[3]["mutated"] is False)
    check("negative_unknown_L_no_mutation",rows[4]["mutated"] is False)
    changed=[wr[0]+F(1,1024),*wr[1:]]
    check("negative_refit_identity",rows[5]["frozen_sha256"]==digest(wr)
          and rows[5]["changed_sha256"]==digest(changed)!=digest(wr))
    check("negative_missing_population_input",rows[6]["required"]==B["inputs"]
          and rows[6]["covered"]==B["inputs"][:1] and len(B["inputs"])==2)
    a=rows[7];v=F(a["a"]);ep=v*v/2
    check("negative_branch_endpoints_insufficient",v==F(1,32) and fs(a["endpoint_raw"])==[ep,ep]
          and F(a["interior_raw"])==-ep<0<ep and a["separate_counterexample"] is True
          and a["curve"]=="Q(t)=(t-a)^2-a^2/2 on [0,2a]")
    a=rows[8];step=F(1,16)
    check("negative_point_Hessian",a["curve"]=="j(t)=t-512*t^3" and a["point_jsecond"]==0
          and F(a["false_lower_with_L0"])==step and F(a["actual_gain"])==step-512*step**3==-step
          and F(a["true_segment_L"])==3072*step==192 and a["separate_counterexample"] is True)
    a=rows[9]
    check("negative_fake_physical_update",F(a["theta_before"])==F(a["theta_after"])==0
          and F(a["claimed_step"])==F(1,16))
    check("negative_unknown_encoder_not_zero",rows[10]["filled_with_zero"] is False)
    normal=sum((abs(F(g)) for g in parent["root_fit"]["normal_gradient"]),F(0))
    err=truth[0]-F(A["gbar"]);a=rows[11]
    check("negative_ridge_floor_not_optimization",F(a["normal_l1"])==normal<F(1,1<<60)
          and F(a["actual_full_gradient_error_lower"])==err>F(1,32) and a["no_extra_training"] is True)
    raw0=plus(comparisons[0]["before"]["points"][0]["backup"]["R"],F(1,2))
    raw1=plus(comparisons[0]["after"]["points"][0]["backup"]["R"],F(1,2))
    a=rows[12]
    check("negative_changed_cost_STOP_crossing",F(a["cost"])==F(1,2) and iv(a["raw_before"])==raw0
          and iv(a["raw_after"])==raw1 and raw0[1]<0<raw1[0]
          and a["stored_risk_reused_no_new_inverse"] is True and a["mutated"] is False)
    a=rows[13]
    check("negative_changed_conditional_law",fs(a["frozen_law"])==[F(1,2),F(1,2)]
          and fs(a["changed_law"])==[F(3,4),F(1,4)])

def audit(src,manifest_path,parent_path):
    raw_manifest=json.loads(manifest_path.read_text())
    if isinstance(raw_manifest,list):
        expected={r["name"]:{"bytes":r["bytes"],"sha256":r["sha256"]} for r in raw_manifest}
        check("unique_external_manifest_names",len(expected)==len(raw_manifest))
    else:
        expected={n:{"bytes":p["bytes"],"sha256":p["sha256"]} for n,p in raw_manifest.items()}
    check("eleven_external_scientific_files",set(expected)==set(NAMES))
    originals={}
    pins={}
    for n in NAMES:
        path=src/n
        check("original_local_file",path.is_file() and path.resolve().parent==src.resolve())
        b=path.read_bytes()
        check("original_size_cap",len(b)<=4*1024*1024)
        check("external_complete_file_pin",pin(b)==expected[n])
        originals[n]=b;pins[n]=pin(b)
    check("original_total_cap",sum(p["bytes"] for p in pins.values())<=9*1024*1024)
    parent_bytes=parent_path.read_bytes()
    check("actual_R362_C2_full_original_pin",pin(parent_bytes)==PARENT_PIN)
    parent=json.loads(parent_bytes)
    check("parent_current_scope",parent["profile"]=="C2" and parent["theta"]==0 and parent["inputs"]==[0]
          and parent["encoder_J"]==2 and parent["complete_finite_population"] is True
          and parent["gradient_status"]=="BOUND_VALID")
    wr,wt=fs(parent["root_fit"]["w"]),fs(parent["terminal_fit"]["w"])
    check("parent_coefficient_dimensions",len(wr)==len(wt)==3)
    for name in ("root_fit","terminal_fit"):
        fit=parent[name]
        check("actual_parent_frozen_coefficients",digest(fit["w"])==fit["coefficient_sha256"])
        check("actual_parent_frozen_object",digest(fit["frozen"])==fit["freeze_sha256"])
    check("parent_nonzero_encoder_error",F(parent["E_theta"])==F(parent["E_root"][2])+2*F(parent["E_root"][1])>0)
    check("parent_full_gradient_estimate",F(parent["estimated_full_gradient"])==wr[2]+2*wr[1])
    started=json.loads(originals["STARTED.json"])
    result=json.loads(originals["RESULT.json"])
    failure=json.loads(originals["FAILURE.json"])
    work=json.loads(originals["WORK.json"])
    receipt=json.loads(originals["FINAL_RECEIPT.json"])
    stdout=json.loads(originals["stdout"])
    for obj in (started,result,receipt):
        check("fixed_candidate_source_identity",obj["source"]==SOURCE_PIN)
    check("fixed_version",started["version"]=="r363-c2-s23-fixed-v1")
    check("parent_source_join",started["parent_C2_row"]==PARENT_PIN and
          started["parent_source"]=={"bytes":31199,"sha256":"a1c132d8b9b74906276fc53b10a51f1aa82e34eaebc653148467e3f8094af8a0"})
    check("started_fixed_menu",started["expected"]==EXPECTED and started["numeric_expected"]==
          {"sqrt_calls":8,"inverse_calls":8,"inverse_iterations":768})
    check("started_no_training_or_sampling",started["new_critic_training"] is False and
          started["oracle_training_labels"] is False and started["fresh_sampling"] is False
          and started["fixed_step"]=="1/16")
    check("original_run_success",all(x["status"]=="FINITE_C2_S23_MENU_PASS" for x in (result,receipt,stdout))
          and result["first_error"] is None and failure["first_error"] is None)
    check("no_retries_and_full_prefix",failure["completed_prefix_preserved"] is True and
          failure["no_solver_retries_resampling_or_retraining"] is True)
    check("no_broader_claim",result["real_multimodal_encoder_claim"] is False and
          result["global_parameter_optimality_claim"] is False and result["critic_weights_updated"] is False
          and result["no_oracle_training_labels"] is True
          and result["reuse_after_update_requires_new_basepoint_certificate"] is True)
    receipt_names=set(NAMES)-{"FINAL_RECEIPT.json","stdout","stderr"}
    check("receipt_complete_eight_originals",receipt["files_fully_read_back_before_receipt"]==
          {n:pins[n] for n in receipt_names})
    science_names=set(NAMES)-{"stdout","stderr"}
    check("stdout_complete_nine_originals",stdout["files"]=={n:pins[n] for n in science_names}
          and stdout["total_bytes"]==sum(pins[n]["bytes"] for n in science_names))
    check("empty_stderr",originals["stderr"]==b"")
    check("finite_menu_work_account",work["finite_model"]==EXPECTED)
    numeric=work["numeric"]
    check("reported_fixed_numeric_menu",numeric["inverse_attempts"]==numeric["inverse_returns"]==8
          and numeric["inverse_iterations"]==768 and numeric["sqrt_attempts"]==numeric["sqrt_returns"]==8)
    check("reported_numeric_caps",0<=numeric["rational_primitive_attempts"]<=2000000
          and 0<=numeric["max_operand_integer_bits"]<=32768
          and 0<=numeric["max_predicted_intermediate_bits"]<=32768)
    def rows(name):return [json.loads(line) for line in originals[name].splitlines()]
    certrows=rows("CERTIFICATES.jsonl");traces=rows("UPDATE_TRACE.jsonl")
    comparisons=rows("COMPARISONS.jsonl");negatives=rows("NEGATIVE_CASES.jsonl")
    check("four_stream_counts",[len(certrows),len(traces),len(comparisons),len(negatives)]==[4,4,2,14])
    A,B,node_errors=check_certificates(certrows,parent,wr,wt)
    summaries=check_updates(traces,comparisons,(A,B),parent)
    check_negatives(negatives,parent,wr,(A,B),comparisons)
    check("unchanged_all_original_bytes",all((src/n).read_bytes()==originals[n] for n in NAMES))
    public=src/"NORMAL_COLLECTION.public.json"
    public_pin=pin(public.read_bytes()) if public.is_file() else None
    return {"status":"SAVED_R363_ARITHMETIC_PASS",
      "scope":"Only the two fixed finite conditional-NDU input means and two independently based scalar parameter updates",
      "original_file_pins":pins,"parent_C2_pin":PARENT_PIN,"source_pin":SOURCE_PIN,
      "summaries":summaries,"B_node_encoder_errors":node_errors,
      "all_14_negatives_preserved_and_checked":True,
      "actual_work_report":work,
      "work_limit":"Internal primitive counters are checked for source/menu consistency; no independent replay of solver iterations",
      "whole_segment_limit":"Analytic fixed-rectangle proof independently reviewed; constants checked without grid extrapolation",
      "point_error_limit":"Current theta0 certificates only; no stale certificate reused at theta=1/16",
      "provider_status_limit":"No live provider query; any public normal receipt is pinned only, interpretation belongs to Root",
      "public_normal_receipt_pin":public_pin,
      "saved_endpoint_polynomial_witnesses":saved_hyperbolic_witness.cache_info().misses,
      "saved_sqrt_enclosures_checked_by_squares":COUNTS["saved_sqrt_by_squares"],
      "new_scientific_operations":{"candidate_imports":0,"model_forward":0,"model_backward":0,
          "AD":0,"critic_training":0,"sampling":0,"new_sqrt":0,"new_root_or_Bellman_inverse":0,
          "provider_calls":0,"ordinary_ref_writes":0},
      "saved_identity_arithmetic_only":True}

def main():
    global START
    if len(sys.argv)!=5:
        raise SystemExit("usage: VERIFY_SAVED_R363.py ACTUAL_DIR ORIGINAL_OUTPUT_PINS.json PARENT_C2_JSON NEW_AUDIT_OUTPUT.json")
    src=Path(sys.argv[1]).resolve();manifest=Path(sys.argv[2]);parent=Path(sys.argv[3]);dst=Path(sys.argv[4]).resolve()
    if dst.parent==src or dst.exists():
        raise SystemExit("Audit destination must be a new file outside original-data directory.")
    START=time.monotonic()
    try:
        result=audit(src,manifest,parent)
        code=0
    except Exception as e:
        result={"status":"SAVED_AUDIT_FAILED_OR_INCOMPLETE","error_type":type(e).__name__,
                "error":str(e),"context":dict(CONTEXT),"no_originals_modified":True}
        code=1
    result["assertions"]=sum(COUNTS.values())
    result["check_counts"]=dict(COUNTS)
    result["elapsed_saved_arithmetic_seconds"]=time.monotonic()-START
    result["verifier_pin"]=pin(Path(__file__).read_bytes())
    dst.parent.mkdir(parents=True,exist_ok=True)
    with dst.open("x") as out:out.write(json.dumps(encode(result),ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(encode(result),ensure_ascii=False))
    return code
if __name__=="__main__":
    raise SystemExit(main())
