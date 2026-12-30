"""Independent R362 saved-data arithmetic audit.
Never imports/runs the candidate. No model/AD/training/sampling/root search.
Checks closed-form identities only at recorded iterates and saved interval endpoints.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter, OrderedDict
from functools import lru_cache
import ast, hashlib, json, time
SRC=Path("/workspace/scratch/282018167c22/root_ndu_recovery/r362_critic_actual")
PROJECT=Path("/workspace/scratch/282018167c22/critic_certificate_peer_v1")
DST=Path(__file__).resolve().parent
COUNTS=Counter()
CONTEXT={}
START=time.monotonic()
P=192
GRID=1<<P
EPS=F(1,1<<128)
TERMS=40
SOURCE_PIN={"bytes":31199,"sha256":"a1c132d8b9b74906276fc53b10a51f1aa82e34eaebc653148467e3f8094af8a0"}
EXPECTED_PINS={
"STARTED.json":(994,"faff8b939fb8a37055401441cccd2659dcce0a290d457a144b7328e3161d2523"),
"TRAINING_TRACE.jsonl":(679304,"12cdbe093ead95c355856d22406f913dbb3a54e6ed2add9dcfe1b9d974447fb9"),
"CERTIFICATES.jsonl":(68832,"f6c169e0d4987569f91fccc514dbb6cdef49ef7cdc836ec56a80628af57d01e0"),
"NEGATIVE_CASES.jsonl":(5695,"f9489745b2db505e3e16865b70c55672a668c5683d9842d520af64775964976d"),
"RESULT.json":(404,"2eca08a252e00b84e1abd9bed9e0163ed6d0a19d785bd6e72ffdc4f18dc7501d"),
"FAILURE.json":(102,"e36c1c807667f51ac1faa9072b0c9df467005138003f5ff48968a834be5c3475"),
"WORK.json":(780,"65917b2d9b866c649fd719b42de3eee522126e3dde9e05272def32f616250e96"),
"FINAL_RECEIPT.json":(1035,"48d384edf69f82698d3b265052d589b471d650b86d287153383326fca23295b1"),
"stdout":(1088,"047b50c064fc72f736830524497d1833ec041cc2cbb3708a7467f5b50c6afcbf"),
"stderr":(0,"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")}
def check(name,condition):
    COUNTS[name]+=1
    if not condition:raise AssertionError(json.dumps({"check":name,"context":CONTEXT},sort_keys=True))
    if sum(COUNTS.values())%256==0 and time.monotonic()-START>180:
        raise RuntimeError("saved-only arithmetic deadline")
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def encode(v):
    if isinstance(v,F):return str(v)
    if isinstance(v,dict):return {k:encode(x) for k,x in v.items()}
    if isinstance(v,(tuple,list)):return [encode(x) for x in v]
    return v
def canonical(v):return (json.dumps(encode(v),ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def fs(xs):return [F(x) for x in xs]
def pair(x):
    if isinstance(x,dict):return F(x["lo"]),F(x["hi"])
    if isinstance(x,tuple):return x
    v=F(x);return v,v
def plus(a,b):
    a,b=pair(a),pair(b)
    return a[0]+b[0],a[1]+b[1]
def minus(a,b):
    a,b=pair(a),pair(b)
    return a[0]-b[1],a[1]-b[0]
def times(a,b):
    products=[x*y for x in pair(a) for y in pair(b)]
    return min(products),max(products)
def over(a,b):
    b=pair(b)
    check("positive_interval_denominator",b[0]>0)
    return times(a,(1/b[1],1/b[0]))
def contains(a,b):
    a,b=pair(a),pair(b)
    return a[0]<=b[0]<=b[1]<=a[1]
def absup(a):return max(abs(v) for v in pair(a))
def round192(a):
    lo,hi=pair(a)
    return F((lo.numerator*GRID)//lo.denominator,GRID),F(-((-hi.numerator*GRID)//hi.denominator),GRID)
def pmul(a,b):return round192(times(a,b))
def padd(a,b):return round192(plus(a,b))
def pdiv(a,b):return round192(over(a,b))
def affine_at_saved(w,z):return w[0]+w[1]*z
def finite_affine_errors(w,t,r):
    return [max(abs(affine_at_saved(w,z)-affine_at_saved(t,z)) for z in (-r,r)),
            abs(w[1]-t[1]),abs(w[2]-t[2])]
@lru_cache(maxsize=8)
def hyperbolic_endpoint_witness(x):
    check("saved_endpoint_domain",0<=x<=1)
    x2=round192((x*x,x*x))
    tc,ts=(F(1),F(1)),(x,x)
    c,s=tc,ts
    for k in range(1,TERMS):
        tc=pdiv(pmul(tc,x2),F(2*k*(2*k-1)))
        ts=pdiv(pmul(ts,x2),F((2*k+1)*2*k))
        c=padd(c,tc);s=padd(s,ts)
    nc=pdiv(pmul(tc,x2),F(80*79))
    ns=pdiv(pmul(ts,x2),F(81*80))
    c=round192((c[0],c[1]+nc[1]/(1-F(1,82*81))))
    s=round192((s[0],s[1]+ns[1]/(1-F(1,83*82))))
    return c,s
def H_at_saved_endpoint(x):
    c,unused=hyperbolic_endpoint_witness(x)
    z=pdiv(minus(c,1),plus(c,1))
    check("atanh_polynomial_domain",0<=z[0]<=z[1]<1)
    z2=pmul(z,z)
    term,total=z,z
    for k in range(1,TERMS):
        term=pmul(term,z2)
        total=padd(total,pdiv(term,F(2*k+1)))
    nxt=pmul(term,z2)
    tail=2*nxt[1]/(81*(1-z[1]*z[1]))
    logc=round192((2*total[0],2*total[1]+tail))
    return plus(2*x,times(F(1,4),logc))
def scalar_interval_residual(saved,w,interval,label):
    exact=absup(minus(w,interval))
    observed=F(saved)
    check(label,exact<=observed<=exact+EPS)
    return observed
def check_backup(saved,values,k,g,label):
    CONTEXT.clear();CONTEXT.update(component=label)
    mu=sum(values,F(0))/2
    variance=sum((u*u for u in values),F(0))/2-mu*mu
    check("nonlinear_population_moments",F(saved["mu"])==mu and F(saved["variance"])==variance>=0)
    check("nonlinear_population_value_box",all(-1<=u<=0 for u in values))
    # R endpoints imply r endpoints. Squaring certifies sqrt enclosure;
    # no sqrt algorithm or new search is run.
    rlo=1+4*(mu-pair(saved["R"])[1])
    rhi=1+4*(mu-pair(saved["R"])[0])
    check("risk_saved_endpoint_square_witness",0<rlo<=rhi and rlo*rlo<=1+variance<=rhi*rhi)
    check("nonlinear_raw_from_risk",pair(saved["raw"])==plus(saved["R"],1))
    raw=pair(saved["raw"])
    A=plus(saved["V"],1)
    check("saved_inverse_domain",0<raw[0]<=raw[1]<=1 and 0<=A[0]<=A[1]<=1)
    left,right=H_at_saved_endpoint(A[0]),H_at_saved_endpoint(A[1])
    check("saved_inverse_lower_endpoint",left[1]<=raw[0])
    check("saved_inverse_upper_endpoint",right[0]>=raw[1])
    check("saved_inverse_width",A[1]-A[0]<=F(1,1<<80))
    clo,slo=hyperbolic_endpoint_witness(A[0])
    chi,shi=hyperbolic_endpoint_witness(A[1])
    d_expected=(1/(2+F(1,4)*shi[1]/chi[0]),1/(2+F(1,4)*slo[0]/clo[1]))
    check("saved_slope_endpoint_witness",contains(saved["d"],d_expected))
    check("saved_slope_discount_range",0<pair(saved["d"])[0]<=pair(saved["d"])[1]<=F(1,2))
    omega=saved["omega"]
    for u,om in zip(values,omega):
        delta=(u-mu)/4
        if delta==0:
            check("omega_zero_center",contains(om,1))
            continue
        den=minus(1,om) if delta>0 else minus(om,1)
        check("omega_sign",den[0]>0)
        low,high=abs(delta)/den[1],abs(delta)/den[0]
        check("omega_saved_endpoint_square_witness",0<low<=high and low*low<=1+variance<=high*high)
        check("omega_strict_positive",pair(om)[0]>0)
    mean=times(F(1,2),plus(omega[0],omega[1]))
    check("omega_mean_enclosure",contains(saved["omega_mean"],mean) and contains(saved["omega_mean"],1))
    gamma_k=times(F(1,2),plus(times(omega[0],k),times(omega[1],2*k)))
    gamma_g=times(F(1,2),plus(times(omega[0],g),times(omega[1],g+k)))
    check("complete_spatial_path_backup",contains(saved["K"],times(saved["d"],gamma_k)))
    check("complete_parameter_path_future_backup",contains(saved["G"],times(saved["d"],gamma_g)))
    return {"risk_sqrt_interval_from_saved_endpoints":(rlo,rhi),"A":A}

def check_training(traces,fit_index):
    groups=OrderedDict()
    for row in traces:
        name=row["frozen"]["name"] if "frozen" in row else row["name"]
        groups.setdefault(name,[]).append(row)
    expected_order=[]
    for n in (1,8,64):expected_order.extend(["C1_steps_"+str(n)+"/stage1","C1_steps_"+str(n)+"/stage0"])
    expected_order.extend(["C2/terminal","C2/root","C3/correct_score","C3/omitted_score"])
    check("all_ten_fits_in_order",list(groups)==expected_order and set(groups)==set(fit_index))
    total_steps=total_updates=0
    summaries={}
    for name,rows in groups.items():
        CONTEXT.clear();CONTEXT.update(fit=name)
        saved=fit_index[name]
        frozen=saved["frozen"]
        t,d=fs(frozen["target"]),fs(frozen["diagonal"])
        ridge,eta=F(frozen["ridge"]),F(frozen["eta"])
        steps=frozen["steps"]
        h=[a+ridge for a in d]
        mu=min(h)
        check("fixed_ridge_eta",ridge==F(1,16) and eta==F(1,2))
        check("strict_hessian_stability",mu>0 and eta*max(h)<=1)
        check("physical_parameter_frozen",frozen["physical_parameter_frozen"] is True)
        check("frozen_full_identity",digest(frozen)==saved["freeze_sha256"])
        check("trace_complete_iterations",len(rows)==steps+1 and [r["iteration"] for r in rows]==list(range(steps+1)))
        check("trace_initial_frozen_object",rows[0]["frozen"]==frozen and fs(rows[0]["w"])==[F(0)]*len(t))
        previous=None
        for row in rows:
            CONTEXT["iteration"]=row["iteration"]
            w,grad=fs(row["w"]),fs(row["gradient_at_this_w"])
            check("trace_frozen_identity",row["freeze_sha256"]==saved["freeze_sha256"])
            check("trace_dimension",len(w)==len(grad)==len(t)==len(d))
            # Direct scalar polynomial identities at this saved w; no AD/model call.
            objective=sum((a*(x-y)**2+ridge*x*x for x,y,a in zip(w,t,d)),F(0))/2
            normal=[a*x-b*y for a,b,x,y in zip(h,d,w,t)]
            check("objective_at_same_saved_w",F(row["loss"])==objective)
            check("gradient_at_same_saved_w",grad==normal)
            if previous is not None:
                pw,pg,ploss=previous
                check("saved_optimizer_step_identity",all(x==old-eta*oldg for x,old,oldg in zip(w,pw,pg)))
                check("saved_objective_nonincrease",objective<=ploss)
                total_steps+=1;total_updates+=len(w)
            previous=w,grad,objective
        w,normal,objective=previous
        check("certificate_final_iterate_join",fs(saved["w"])==w and fs(saved["normal_gradient"])==normal and F(saved["loss"])==objective)
        check("coefficient_full_identity",digest(saved["w"])==saved["coefficient_sha256"])
        optimum=[a*y/b for a,b,y in zip(d,h,t)]
        check("ridge_optimum_identity",fs(saved["optimum_reference"])==optimum and all(a*x-b*y==0 for a,b,x,y in zip(h,d,optimum,t)))
        normal_l1=sum(map(abs,normal),F(0))
        distance=sum((abs(x-y) for x,y in zip(w,optimum)),F(0))
        optimum_objective=sum((a*(x-y)**2+ridge*x*x for x,y,a in zip(optimum,t,d)),F(0))/2
        gap=objective-optimum_objective
        algebraic_gap=sum((g*g/a for g,a in zip(normal,h)),F(0))/2
        check("optimization_gap_algebraic_identity",gap==algebraic_gap==F(saved["actual_opt_gap_algebraic"])>=0)
        check("optimization_mu_and_distance",F(saved["mu"])==mu and F(saved["coefficient_error_l1"])==distance)
        check("optimization_bound_not_critic_bound",F(saved["coefficient_error_bound"])==normal_l1/mu>=distance and F(saved["opt_gap_bound"])==normal_l1**2/(2*mu)>=gap)
        summaries[name]={"iterations":steps,"dimensions":len(w),"normal_l1":normal_l1,
                         "coefficient_error_bound":normal_l1/mu,"optimization_gap":gap,
                         "frozen_sha256":saved["freeze_sha256"],"coefficient_sha256":saved["coefficient_sha256"]}
    check("observed_training_counts",len(groups)==10 and total_steps==402 and total_updates==1078 and len(traces)==412)
    return groups,summaries

def run():
    original_bytes={}
    original_pins={}
    for name,(size,sha) in EXPECTED_PINS.items():
        b=(SRC/name).read_bytes()
        check("ten_original_file_pins",len(b)==size and hashlib.sha256(b).hexdigest()==sha)
        original_bytes[name]=b;original_pins[name]=pin(b)
    check("ten_original_total_bytes",sum(x["bytes"] for x in original_pins.values())==758234)
    external=json.loads((SRC/"ORIGINAL_OUTPUT_PINS.json").read_text())
    check("root_output_pin_manifest",len(external)==10 and {r["name"]:{k:r[k] for k in ("bytes","sha256")} for r in external}==original_pins)
    started=json.loads(original_bytes["STARTED.json"])
    result=json.loads(original_bytes["RESULT.json"])
    failure=json.loads(original_bytes["FAILURE.json"])
    work=json.loads(original_bytes["WORK.json"])
    receipt=json.loads(original_bytes["FINAL_RECEIPT.json"])
    stdout=json.loads(original_bytes["stdout"])
    source=(PROJECT/"QUALIFY_CRITIC.py").read_bytes()
    check("candidate_source_pin",pin(source)==SOURCE_PIN==started["source"]==result["source"]==receipt["source"])
    adopted=(PROJECT/"THEORY_ADOPTED_ZH.md").read_bytes()
    check("adopted_theory_pin",pin(adopted)=={"bytes":16319,"sha256":"9e3dea70b4e2be2494ef406145244abf71c006b4f94743c7cae2ec2b8dba7ec7"})
    # Parse text only. No compile, exec, eval, importlib or candidate import.
    tree=ast.parse(source.decode())
    nonlinear=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="nonlinear_profile")
    order={}
    for node in nonlinear.body:
        if isinstance(node,ast.Assign):
            for target in node.targets:
                if isinstance(target,ast.Name):order[target.id]=node.lineno
    check("source_oracle_after_formed_bounds",order["population"]<order["target"]<order["root"]<order["local"]<order["bound"]<order["truth"])
    check("original_run_pass",result["status"]==receipt["status"]==stdout["status"]=="FINITE_CRITIC_MENU_PASS" and result["first_error"] is None and failure["first_error"] is None)
    check("scope_not_inflated",result["real_multimodal_or_continuous_domain_claim"] is False and result["S23_update_or_global_parameter_optimality_claim"] is False)
    for name,p in receipt["files_fully_read_back_before_receipt"].items():
        check("final_receipt_join",original_pins[name]==p)
    check("stdout_eight_original_join",len(stdout["files"])==8 and all(original_pins[n]==p for n,p in stdout["files"].items()) and stdout["total_bytes"]==sum(p["bytes"] for p in stdout["files"].values())==757146)
    cc=work["critic"];nc=work["numeric"]
    expected={"fits":10,"optimizer_steps":402,"coefficient_updates":1078,
              "objective_calls":412,"gradient_calls":412,"trace_rows":412,
              "certificate_rows":6,"negative_rows":12}
    check("original_work_critic_counts",all(cc[k]==v for k,v in expected.items()))
    check("original_work_physical_sampling_external_zero",all(cc[k]==0 for k in ("fresh_samples","physical_theta_updates","provider_calls","ref_writes")))
    check("original_work_numeric_counts",nc=={"checks":82071,"dyadic_round_attempts":105978,
          "inverse_attempts":2,"inverse_iterations":192,"inverse_returns":2,
          "max_operand_integer_bits":3366,"max_predicted_intermediate_bits":6694,
          "rational_primitive_attempts":230500,"sqrt_attempts":2,"sqrt_returns":2})
    check("original_budgets_met",nc["rational_primitive_attempts"]<=started["budgets"]["rational_attempts"] and nc["max_predicted_intermediate_bits"]<=started["budgets"]["integer_bits"])
    traces=[json.loads(line) for line in original_bytes["TRAINING_TRACE.jsonl"].splitlines()]
    certificates=[json.loads(line) for line in original_bytes["CERTIFICATES.jsonl"].splitlines()]
    negatives=[json.loads(line) for line in original_bytes["NEGATIVE_CASES.jsonl"].splitlines()]
    check("complete_record_counts",len(traces)==412 and len(certificates)==6 and len(negatives)==12)
    cdict={c["profile"]:c for c in certificates}
    check("complete_certificate_profiles",list(cdict)==["C1_steps_1","C1_steps_8","C1_steps_64","C2","C3_correct_score","C3_omitted_score"])
    fit_index={}
    for c in certificates:
        for key in ("child_fit","root_fit","terminal_fit","fit"):
            if key in c:
                f=c[key]
                check("fit_name_unique",f["frozen"]["name"] not in fit_index)
                fit_index[f["frozen"]["name"]]=f
        check("complete_population_flag",c["complete_finite_population"] is True and c["gradient_status"]=="BOUND_VALID")
    groups,fit_summaries=check_training(traces,fit_index)
    certificate_summaries={}

    # C1: independently derive both affine backups from terminal boundary coefficients.
    terminal_truth=[F(-1,2),F(1,8),F(1,16)]
    truth1=[-1+(terminal_truth[0]+1)/2,3*terminal_truth[1]/2,
            (terminal_truth[1]+terminal_truth[2])/2]
    truth0=[-1+(truth1[0]+1)/2,3*truth1[1]/2,(truth1[1]+truth1[2])/2]
    check("C1_true_affine_anchor",truth1==[F(-3,4),F(3,16),F(3,32)] and truth0==[F(-7,8),F(9,32),F(9,64)])
    for steps in (1,8,64):
        name="C1_steps_"+str(steps)
        CONTEXT.clear();CONTEXT.update(profile=name)
        c=cdict[name]
        child,root=c["child_fit"],c["root_fit"]
        w1,w0=fs(child["w"]),fs(root["w"])
        r0,r1=F(1,64),F(3,64)
        target0=[-1+(w1[0]+1)/2,3*w1[1]/2,(w1[1]+w1[2])/2]
        check("C1_terminal_boundary_labels",fs(child["frozen"]["target"])==truth1)
        check("C1_frozen_child_generates_root_labels",fs(root["frozen"]["target"])==target0)
        check("C1_complete_Sobolev_design",fs(child["frozen"]["diagonal"])==[1,1+r1*r1,1] and fs(root["frozen"]["diagonal"])==[1,1+r0*r0,1])
        check("C1_prespecified_training_lengths",child["frozen"]["steps"]==root["frozen"]["steps"]==steps)
        local1=finite_affine_errors(w1,truth1,r1)
        local0=finite_affine_errors(w0,target0,r0)
        bound=[local0[0]+local1[0]/2,local0[1]+3*local1[1]/2,
               local0[2]+(local1[1]+local1[2])/2]
        check("C1_full_population_residuals",fs(c["residual1"])==fs(c["E1"])==local1 and fs(c["residual0"])==local0)
        check("C1_triangular_bound_from_frozen_data",fs(c["E0"])==bound and all(v>0 for v in bound))
        # True root used below only to compare the bound assembled above.
        actual=finite_affine_errors(w0,truth0,r0)
        check("C1_actual_reference_and_bounds",fs(c["actual_errors_reference"])==actual and all(a<=b for a,b in zip(actual,bound)))
        check("C1_gradient_bounds_exact_here",actual[1:]==bound[1:])
        check("C1_transition_constants",F(c["alpha"])==F(1,2) and c["F_z"]==3 and c["F_theta"]==1 and F(c["spatial_factor"])==F(3,2)>1 and c["zeta"]==0)
        margins=[]
        for x in (-r0,r0):
            z1=3*x
            check("C1_value_boxes",-1<=affine_at_saved(w0,x)<=0 and -1<=affine_at_saved(w1,z1)<=0)
            margin=1+affine_at_saved(w1,z1)-local1[0]
            child_raw=1+terminal_truth[0]+terminal_truth[1]*(3*z1)
            check("C1_full_graph_strict_branch",margin>0 and child_raw>0)
            margins.append(margin)
        check("C1_all_encoder_initial_inputs",fs(c["inputs"])==[-r0,r0] and fs(c["input_probabilities"])==[F(1,2)]*2 and c["encoder_J"]==2 and c["theta"]==0)
        estimate=w0[2]+2*w0[1]
        etheta=bound[2]+2*bound[1]
        true_full=truth0[2]+2*truth0[1]
        check("C1_full_encoder_chain",F(c["estimated_full_gradient"])==estimate and F(c["E_theta"])==etheta and F(c["true_full_gradient_reference"])==true_full==F(45,64))
        check("C1_full_encoder_error_exact_here",abs(estimate-true_full)==etheta)
        check("C1_R361_interface_non_circular",F(c["R361_e0"])==local1[0] and F(c["R361_e1"])==local1[1] and F(c["R361_Lv"])==abs(w1[1])+local1[1] and F(c["R361_Gstar"])==abs(w1[2])+local1[2])
        certificate_summaries[name]={"root_error_bound":bound,"root_error_reference":actual,
            "encoder_error_bound":etheta,"encoder_error_reference":abs(estimate-true_full),
            "estimated_encoder_gradient":estimate,"true_encoder_gradient":true_full,
            "minimum_certified_branch_margin":min(margins),
            "root_normal_l1":sum(map(abs,fs(root["normal_gradient"])),F(0)),
            "root_population_residual":local0}

    # C2: all bound terms are assembled without using the root oracle.
    c=cdict["C2"]
    CONTEXT.clear();CONTEXT.update(profile="C2")
    tf,rf=c["terminal_fit"],c["root_fit"]
    wt,w=fs(tf["w"]),fs(rf["w"])
    terminal=[F(-1,2),F(1,4),F(1,8)]
    check("C2_terminal_boundary_labels",fs(tf["frozen"]["target"])==terminal and fs(tf["frozen"]["diagonal"])==[1,F(17,16),1])
    check("C2_training_design_and_length",fs(rf["frozen"]["diagonal"])==[1,1,1] and tf["frozen"]["steps"]==rf["frozen"]["steps"]==64)
    et=finite_affine_errors(wt,terminal,F(1,4))
    check("C2_terminal_nonzero_errors",fs(c["E_terminal"])==et and all(v>0 for v in et))
    values=[affine_at_saved(wt,x) for x in (F(-1,4),F(1,4))]
    pop=c["frozen_population_backup"]
    frozen_witness=check_backup(pop,values,wt[1],wt[2],"C2/frozen-backup")
    midpoint=[sum(pair(pop[k]),F(0))/2 for k in ("V","K","G")]
    check("C2_labels_from_actual_frozen_backup",fs(c["training_midpoints"])==fs(rf["frozen"]["target"])==midpoint)
    local=[]
    midpoint_residual=[]
    numerical_radius=[]
    for j,key in enumerate(("V","K","G")):
        delta=scalar_interval_residual(c["local_residual_enclosures"][j],w[j],pop[key],"C2_full_interval_local_residual")
        mid_res=abs(w[j]-midpoint[j])
        radius=(pair(pop[key])[1]-pair(pop[key])[0])/2
        check("C2_midpoint_not_zero_numeric_error",delta>=mid_res+radius and radius>0)
        local.append(delta);midpoint_residual.append(mid_res);numerical_radius.append(radius)
    ev,ek,eg=et
    z_k,z_g=2*abs(wt[1]),abs(wt[1])+abs(wt[2])
    zeta_k,zeta_g=F(17,32)*ev*z_k,F(17,32)*ev*z_g
    for stored,z,bound_z in ((c["zeta_K"],z_k,zeta_k),(c["zeta_G"],z_g,zeta_g)):
        check("C2_zeta_frozen_field_constants",F(stored["frozen_Z"])==z and F(stored["score_bound"])==0 and F(stored["eomega"])==ev and F(stored["eA"])==2*ev and F(stored["ed"])==ev/32 and F(stored["bound"])==bound_z)
    bound=[local[0]+ev/2,local[1]+zeta_k+ek,local[2]+zeta_g+(ek+eg)/2]
    check("C2_non_circular_triangular_bound",fs(c["E_root"])==bound)
    check("C2_population_branch_margin",pair(pop["raw"])[0]>ev)
    check("C2_current_root_and_terminal_box",-1<=w[0]<=0 and all(-1<=u<=0 for u in values))
    check("C2_R361_interface_non_circular",F(c["R361_e0"])==ev and F(c["R361_e1"])==ek and F(c["R361_Lv"])==abs(wt[1])+ek and F(c["R361_Gstar"])==abs(wt[2])+eg)
    estimate=w[2]+2*w[1]
    etheta=bound[2]+2*bound[1]
    check("C2_complete_encoder_chain",c["inputs"]==[0] and c["theta"]==0 and c["encoder_J"]==2 and F(c["estimated_full_gradient"])==estimate and F(c["E_theta"])==etheta)
    check("C2_numeric_residual_flag",c["numerical_error_in_residual_intervals"] is True)
    # Only now compare with saved root truth, independently validated at its endpoints.
    truth=c["truth_oracle_comparison_only"]
    true_values=[affine_at_saved(terminal,x) for x in (F(-1,4),F(1,4))]
    truth_witness=check_backup(truth,true_values,terminal[1],terminal[2],"C2/true-comparison")
    actual=[]
    for j,key in enumerate(("V","K","G")):
        actual.append(scalar_interval_residual(c["actual_errors_reference"][j],w[j],truth[key],"C2_comparison_error_enclosure"))
    check("C2_true_errors_within_preformed_bounds",all(a<=b for a,b in zip(actual,bound)))
    full_truth=plus(truth["G"],times(2,truth["K"]))
    check("C2_full_true_gradient_saved_sum",contains(c["true_full_gradient_reference"],full_truth))
    encoder_actual=absup(minus(estimate,c["true_full_gradient_reference"]))
    check("C2_encoder_true_comparison",encoder_actual<=etheta)
    check("C2_value_stability_comparison",absup(minus(pop["V"],truth["V"]))<=ev/2)
    check("C2_slope_coefficient_perturbation",absup(minus(pop["d"],truth["d"]))<=ev/32)
    check("C2_omega_coefficient_perturbation",all(absup(minus(a,b))<=ev for a,b in zip(pop["omega"],truth["omega"])))
    true_omega=truth["omega"]
    frozen_fields_true_k=times(truth["d"],times(F(1,2),plus(times(true_omega[0],wt[1]),times(true_omega[1],2*wt[1]))))
    frozen_fields_true_g=times(truth["d"],times(F(1,2),plus(times(true_omega[0],wt[2]),times(true_omega[1],wt[2]+wt[1]))))
    check("C2_zeta_actual_coefficient_comparison",absup(minus(pop["K"],frozen_fields_true_k))<=zeta_k and absup(minus(pop["G"],frozen_fields_true_g))<=zeta_g)
    stop=c["stop_negative"]
    frozen_raw=plus(pop["R"],F(1,2));true_raw=plus(truth["R"],F(1,2))
    check("C2_STOP_shifted_raw_identity",pair(stop["frozen_raw"])==frozen_raw and pair(stop["true_raw_reference"])==true_raw and F(stop["cost"])==F(1,2))
    check("C2_STOP_mismatch_withheld",true_raw[1]<0<frozen_raw[0]<=ev and F(stop["error_radius"])==ev and stop["gradient_status"]=="UNAVAILABLE_BRANCH")
    certificate_summaries["C2"]={"root_error_bound":bound,"root_error_reference":actual,
        "terminal_nonzero_errors":et,"encoder_error_bound":etheta,
        "encoder_error_reference_upper":encoder_actual,"estimated_encoder_gradient":estimate,
        "true_encoder_gradient_interval":pair(c["true_full_gradient_reference"]),
        "root_population_residual":local,"root_midpoint_residual":midpoint_residual,
        "backup_numerical_radius":numerical_radius,
        "root_normal_l1":sum(map(abs,fs(rf["normal_gradient"])),F(0)),
        "frozen_backup_saved_endpoint_witness":frozen_witness,
        "true_comparison_saved_endpoint_witness":truth_witness,
        "strict_continue_margin":pair(pop["raw"])[0]-ev}

    for suffix in ("correct_score","omitted_score"):
        name="C3_"+suffix
        CONTEXT.clear();CONTEXT.update(profile=name)
        c=cdict[name]
        theta=F(c["theta"])
        probabilities=fs(c["probabilities"]);score=fs(c["score_theta"]);outcomes=fs(c["outcomes"])
        check("C3_complete_differentiable_law",theta==F(1,2) and probabilities==[theta,1-theta] and score==[1/theta,-1/(1-theta)] and outcomes==[-1,0])
        mean=sum((p*u for p,u in zip(probabilities,outcomes)),F(0))
        derivative=sum((p*u*s for p,u,s in zip(probabilities,outcomes,score)),F(0))
        check("C3_score_zero_mean",sum((p*s for p,s in zip(probabilities,score)),F(0))==0)
        value=-1+(1+mean)/2
        credit=derivative/2
        check("C3_population_credit_includes_score",F(c["population_risk_derivative"])==derivative==-1 and F(c["correct_backup_value"])==value==F(-3,4) and F(c["correct_backup_credit"])==credit==F(-1,2))
        f=c["fit"]
        target_credit=credit if suffix=="correct_score" else F(0)
        check("C3_teacher_menu",fs(f["frozen"]["target"])==[value,target_credit] and fs(f["frozen"]["diagonal"])==[1,1] and f["frozen"]["steps"]==64)
        v,g=fs(f["w"])
        ev,eg=abs(v-value),abs(g-credit)
        check("C3_true_population_residual",F(c["E_value"])==ev and F(c["E_credit"])==F(c["E_theta"])==eg)
        check("C3_teacher_not_qualification_oracle",c["qualification_uses_training_teacher_score"] is False and c["small_error_claim"] is False and c["encoder_J"]==0 and -1<=v<=0)
        if suffix=="omitted_score":
            check("C3_omitted_score_wide_not_zero",g==0 and eg==F(1,2))
        certificate_summaries[name]={"value_error":ev,"parameter_credit_error":eg,"encoder_error_bound":eg,
            "estimated_credit":g,"true_credit":credit,
            "normal_l1":sum(map(abs,fs(f["normal_gradient"])),F(0)),
            "small_true_error_not_implied_by_optimization":True}
    correct_rows=groups["C3/correct_score"];omitted_rows=groups["C3/omitted_score"]
    check("C3_equal_value_trajectory_all_steps",len(correct_rows)==len(omitted_rows)==65 and all(a["w"][0]==b["w"][0] and a["gradient_at_this_w"][0]==b["gradient_at_this_w"][0] and F(b["w"][1])==0 for a,b in zip(correct_rows,omitted_rows)))

    neg={r["number"]:r for r in negatives}
    expected_names=["value_only_parameter_nullspace","finite_value_nullspace","Sobolev_average_spike",
        "wrong_spatial_contraction","missing_future_credit","omitted_score_teacher","post_freeze_refit",
        "STOP_mismatch","missing_encoder_initial_root","zero_normal_nonzero_true_error","unknown_not_zero","STOP_only_M_zero"]
    check("complete_twelve_negative_cases",list(neg)==list(range(1,13)) and [neg[n]["name"] for n in neg]==expected_names)
    CONTEXT.clear();CONTEXT.update(component="fixed-negatives")
    n=neg[1]
    check("negative_parameter_nullspace",n["current_value_error"]==0 and n["parameter_feature"]=="theta-theta0" and F(n["actual_credit_error"])==F(n["complete_credit_residual"])==256)
    a=F(1,64)
    null_values=[32*(z*z-a*a) for z in (-a,a)]
    null_slopes=[64*z for z in (-a,a)]
    check("negative_finite_value_nullspace",fs(neg[2]["values"])==null_values==[0,0] and fs(neg[2]["spatial_errors"])==null_slopes==[-1,1])
    for m,s in zip((2,4),neg[3]["scalings"]):
        h,amplitude=F(1,m**4),F(1,m**3)
        check("negative_Sobolev_bump_scaling",F(s["h"])==h and F(s["amplitude_scale"])==amplitude and F(s["gradient_sup_scale"])==amplitude/h==m and F(s["gradient_L2_squared_scale_d1"])==(amplitude/h)**2*h==F(1,m*m))
    linear=cdict["C1_steps_64"]
    wrong=F(linear["residual0"][1])+F(linear["E1"][1])/2
    true_error=abs(F(linear["root_fit"]["w"][1])-F(9,32))
    check("negative_wrong_alpha_only",F(neg[4]["wrong_bound"])==wrong<true_error==F(neg[4]["actual_error"])==F(neg[4]["correct_bound"])==F(linear["E0"][1]))
    check("negative_missing_future_or_path_term",F(neg[5]["true_G0"])==F(9,64)==(F(3,16)+F(3,32))/2 and F(neg[5]["only_Gnext"])==F(3,64)!=F(9,64) and F(neg[5]["only_pathwise_K"])==F(3,32)!=F(9,64))
    check("negative_omitted_score_exposed",F(neg[6]["correct_teacher_EG"])==F(cdict["C3_correct_score"]["E_credit"]) and F(neg[6]["omitted_teacher_EG"])==F(1,2)==F(cdict["C3_omitted_score"]["E_credit"]) and neg[6]["value_fits_equal"] is True)
    frozen={"theta":0,"feature":"affine-v1","w":linear["root_fit"]["w"]}
    changed={"theta":0,"feature":"affine-v1","w":[F(frozen["w"][0])+F(1,1024),*frozen["w"][1:]]}
    check("negative_freeze_identity",neg[7]["observed"]=="FROZEN_IDENTITY_CHANGED" and neg[7]["frozen_sha256"]==digest(frozen) and neg[7]["changed_sha256"]==digest(changed) and digest(frozen)!=digest(changed))
    check("negative_STOP_case_join",{k:v for k,v in neg[8].items() if k not in ("name","number")}==cdict["C2"]["stop_negative"])
    missing_value=16*(a+a)**2
    missing_slope=32*(a+a)
    check("negative_full_initial_encoder_gap",neg[9]["observed"]=="MISSING_INITIAL_INPUT" and F(neg[9]["missing_value_error"])==missing_value==F(1,64) and F(neg[9]["missing_spatial_error"])==missing_slope==1 and F(neg[9]["full_average_encoder_gradient_error"])==F(1,2)*2*missing_slope==1)
    optimum=F(-8,17)
    check("negative_optimum_not_population_credit",F(neg[10]["normal_residual"])==F(17,16)*optimum-F(-1,2)==0 and F(neg[10]["true_credit_error"])==abs(optimum+F(1,2))==F(1,34))
    check("negative_unknown_bound_unavailable",neg[11]["observed"]=="UNKNOWN_BOUND" and neg[11]["global_status"]=="UNAVAILABLE")
    n=neg[12]
    boundary=[abs(F(-1,2)+F(1,128)-F(-1,2)),abs(F(1,4)+F(1,16)-F(1,4)),abs(F(1,8)-F(1,32)-F(1,8))]
    check("negative_STOP_empty_boundary",n["M"]==0 and n["continuation_interfaces"]==[] and n["n_min"] is None and n["t"] is None and n["statistics_bypassed"] is True and n["local_feasible_set_fixed"] is True and fs(n["boundary_errors"])==boundary)

    public_bytes=(SRC/"NORMAL_COLLECTION.public.json").read_bytes()
    public=json.loads(public_bytes)
    check("public_normal_receipt_pin",pin(public_bytes)=={"bytes":3586,"sha256":"68bd80b2a91fb4c8459c1119b30fe8dcfff3804e1fad86c39e78affa00226b44"})
    check("public_normal_receipt_source_and_outputs",public["source"]==SOURCE_PIN and public["output_bytes"]==758234 and {r["name"]:{k:r[k] for k in ("bytes","sha256")} for r in public["output_pins"]}==original_pins)
    check("public_normal_receipt_work_join",public["task_work"]==work and public["root_output_byte_readback_pass"] is True)
    check("public_normal_collected_release",public["normal_state"]=="COLLECTED" and public["compute_succeeded"] is True and public["cloud_execution_stopped"] is True and public["local_only_cancel"] is False and public["release_status"]=="confirmed" and public["release_phase"]=="released")
    check("public_normal_unique_submit",public["scientific_submit_attempts"]==public["runtime_submit_attempts"]==public["kernel_submit_attempts"]==public["release_submit_attempts"]==1)

    display={}
    for key,summary in certificate_summaries.items():
        display[key]={k:([float(x) for x in v] if isinstance(v,list) else float(v))
                      for k,v in summary.items() if k in ("root_error_bound","root_error_reference",
                      "encoder_error_bound","encoder_error_reference","encoder_error_reference_upper",
                      "estimated_encoder_gradient","root_normal_l1","value_error",
                      "parameter_credit_error","normal_l1")}
    return {"schema":"hepta.r362.independent-saved-peer-review.v1","status":"SAVED_CRITIC_ARITHMETIC_PASS",
        "scope":"Complete declared finite training traces and population certificates at recorded parameter points; saved-data arithmetic only.",
        "original_file_pins":original_pins,"original_total_bytes":758234,
        "source_pin":SOURCE_PIN,"source_blob":"f029e33b7a149074675ef1518e28648641e5c7f8",
        "adopted_theory_pin":pin(adopted),"adopted_theory_blob":"58a4afddd049d2f19807e06f289e57b2b0403ef7",
        "original_work":work,"recorded_fits":10,"recorded_optimizer_steps":402,
        "recorded_coefficient_updates":1078,"recorded_trace_rows":412,"certificates":6,"negative_cases":12,
        "fit_summaries":fit_summaries,"certificate_summaries":certificate_summaries,
        "display_approximations_only":display,
        "checks":dict(COUNTS),"check_total":sum(COUNTS.values()),
        "unique_saved_H_endpoints":hyperbolic_endpoint_witness.cache_info().currsize,
        "endpoint_witness_precision_bits":P,"endpoint_witness_series_terms":TERMS,
        "candidate_imports":0,"new_model_forward_backward_or_AD":0,
        "new_training_optimizer_steps":0,"new_sampling":0,"new_sqrt_calls":0,
        "new_root_searches":0,"new_inverse_calls":0,"new_provider_calls":0,"ordinary_ref_writes":0,
        "private_control_body_read":False,"new_live_resource_observation":False,
        "public_normal_receipt_pin":pin(public_bytes),
        "resource_status_from_parent_live_observation":"COLLECTED; release confirmed",
        "resource_observation_attribution":"Root performed live normal collection; this peer verified the saved public receipt bytes and scientific joins only.",
        "nonzero_finite_critic_training_qualification":True,
        "S23_physical_update_or_global_parameter_optimality":False,
        "real_multimodal_or_continuous_all_initial_domain":False,
        "elapsed_seconds":time.monotonic()-START}
if __name__=="__main__":
    try:report=run()
    except Exception as error:
        report={"schema":"hepta.r362.independent-saved-peer-review.v1","status":"SAVED_REVIEW_FAILED_OR_INCOMPLETE",
                "first_error":{"type":type(error).__name__,"message":str(error),"context":CONTEXT},
                "checks":dict(COUNTS),"check_total":sum(COUNTS.values()),
                "candidate_imports":0,"new_model_forward_backward_or_AD":0,
                "new_training_optimizer_steps":0,"new_sampling":0,"new_sqrt_calls":0,
                "new_root_searches":0,"new_inverse_calls":0,"new_provider_calls":0,"ordinary_ref_writes":0}
    b=(json.dumps(encode(report),ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    with (DST/"SAVED_REVIEW_RESULT.json").open("xb") as out:out.write(b)
    assert (DST/"SAVED_REVIEW_RESULT.json").read_bytes()==b
    print(json.dumps({k:v for k,v in encode(report).items() if k not in ("original_file_pins","fit_summaries","certificate_summaries","checks","original_work")},ensure_ascii=False,sort_keys=True))
    raise SystemExit(0 if report["status"]=="SAVED_CRITIC_ARITHMETIC_PASS" else 1)
