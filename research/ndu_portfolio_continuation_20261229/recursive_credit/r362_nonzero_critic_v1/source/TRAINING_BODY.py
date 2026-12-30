# Training and qualification body; numerical definitions are copied as text.
CRITIC = {"fits":0,"optimizer_steps":0,"coefficient_updates":0,"objective_calls":0,
          "gradient_calls":0,"trace_rows":0,"certificate_rows":0,"negative_rows":0,
          "fresh_samples":0,"physical_theta_updates":0,"provider_calls":0,"ref_writes":0}
def encode(v):
    if isinstance(v, Fraction): return str(v)
    if isinstance(v, Interval): return {"lo":str(v.lo),"hi":str(v.hi)}
    if isinstance(v, dict): return {k:encode(x) for k,x in v.items()}
    if isinstance(v, (tuple,list)): return [encode(x) for x in v]
    return v
def payload(v):
    return (json.dumps(encode(v),ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
def digest(v):
    return hashlib.sha256(payload(v)).hexdigest()
class Output:
    def __init__(self):
        self.root=Path.cwd()/RUN_DIRECTORY
        self.root.mkdir(mode=0o700,exist_ok=False)
        self.total=0
        self.pins={}
        self.sizes={}
        self.streams={}
        for n in ("TRAINING_TRACE.jsonl","CERTIFICATES.jsonl","NEGATIVE_CASES.jsonl"):
            self.streams[n]=(self.root/n).open("xb")
            self.sizes[n]=0
    def append(self,n,v):
        deadline()
        data=payload(v)
        require(self.sizes[n]+len(data)<=FILE_CAP and self.total+len(data)<=TOTAL_CAP,"OUTPUT_CAP")
        self.streams[n].write(data)
        self.streams[n].flush()
        os.fsync(self.streams[n].fileno())
        self.total+=len(data)
        self.sizes[n]+=len(data)
        key={"TRAINING_TRACE.jsonl":"trace_rows","CERTIFICATES.jsonl":"certificate_rows",
             "NEGATIVE_CASES.jsonl":"negative_rows"}[n]
        CRITIC[key]+=1
    def pin(self,n):
        with (self.root/n).open("rb") as stream: data=stream.read(FILE_CAP+1)
        require(len(data)<=FILE_CAP,"READ_CAP")
        self.pins[n]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
        return data
    def close(self):
        for n,s in self.streams.items():
            s.flush()
            os.fsync(s.fileno())
            s.close()
            require(len(self.pin(n))==self.sizes[n],"STREAM_SIZE")
    def write(self,n,v):
        deadline(final=True)
        data=payload(v)
        require(0<len(data)<=FILE_CAP and self.total+len(data)<=TOTAL_CAP,"OUTPUT_CAP")
        with (self.root/n).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        self.total+=len(data)
        require(self.pin(n)==data,"FULL_READBACK")
def sumq(xs):
    total=f(0)
    for x in xs: total=add(total,x)
    return total
def objective(w,t,d,kappa):
    CRITIC["objective_calls"]+=1
    return div(sumq(add(mul(a,mul(sub(x,y),sub(x,y))),mul(kappa,mul(x,x)))
                    for x,y,a in zip(w,t,d)),2)
def gradient(w,t,d,kappa):
    CRITIC["gradient_calls"]+=1
    return [sub(mul(add(a,kappa),x),mul(a,y)) for x,y,a in zip(w,t,d)]
def fit(out,name,target,diagonal,steps):
    CRITIC["fits"]+=1
    kappa,eta=f(1,16),f(1,2)
    require(len(target)==len(diagonal),"FIT_DIMENSION")
    hessian=[add(d,kappa) for d in diagonal]
    mu,high=min(hessian),max(hessian)
    require(mu>0 and mul(eta,high)<=1,"FIT_STABILITY")
    frozen={"name":name,"target":target,"diagonal":diagonal,"ridge":kappa,
            "eta":eta,"steps":steps,"physical_parameter_frozen":True}
    pin=digest(frozen)
    w=[f(0) for unused in target]
    loss=objective(w,target,diagonal,kappa)
    grad=gradient(w,target,diagonal,kappa)
    out.append("TRAINING_TRACE.jsonl",{"frozen":frozen,"freeze_sha256":pin,
               "iteration":0,"w":w,"loss":loss,"gradient_at_this_w":grad})
    for j in range(1,steps+1):
        deadline()
        CRITIC["optimizer_steps"]+=1
        updated=[]
        for x,h in zip(w,grad):
            CRITIC["coefficient_updates"]+=1
            updated.append(sub(x,mul(eta,h)))
        w=updated
        next_loss=objective(w,target,diagonal,kappa)
        require(next_loss<=loss,"LOSS_INCREASE")
        loss=next_loss
        grad=gradient(w,target,diagonal,kappa)
        out.append("TRAINING_TRACE.jsonl",{"name":name,"freeze_sha256":pin,
                   "iteration":j,"w":w,"loss":loss,"gradient_at_this_w":grad})
    optimum=[div(mul(d,t),h) for d,t,h in zip(diagonal,target,hessian)]
    normal_l1=sumq(abs(x) for x in grad)
    actual_l1=sumq(abs(sub(x,y)) for x,y in zip(w,optimum))
    error_bound=div(normal_l1,mu)
    gap=div(sumq(div(mul(x,x),h) for x,h in zip(grad,hessian)),2)
    gap_bound=div(mul(normal_l1,normal_l1),mul(2,mu))
    require(actual_l1<=error_bound and gap<=gap_bound,"NORMAL_BOUND")
    require(digest(frozen)==pin,"TRAINING_FREEZE_CHANGED")
    return {"w":w,"frozen":frozen,"freeze_sha256":pin,"coefficient_sha256":digest(w),
            "normal_gradient":grad,"loss":loss,"mu":mu,"optimum_reference":optimum,
            "actual_opt_gap_algebraic":gap,"opt_gap_bound":gap_bound,
            "coefficient_error_l1":actual_l1,"coefficient_error_bound":error_bound}
def affine(w,z):
    return add(w[0],mul(w[1],z))
def errors(w,target,radius):
    return [max(abs(sub(affine(w,z),affine(target,z))) for z in (-radius,radius)),
            abs(sub(w[1],target[1])),abs(sub(w[2],target[2]))]
def box(w,nodes):
    for z in nodes: require(-1<=affine(w,z)<=0,"VALUE_BOX")
def check_bounds(actual,bounds,code):
    require(len(actual)==len(bounds) and all(a<=b for a,b in zip(actual,bounds)),code)


def linear_profiles(out):
    last=None
    alpha,m0,m1=f(1,2),f(1,64),f(3,64)
    truth1=[f(-3,4),f(3,16),f(3,32)]
    truth0=[f(-7,8),f(9,32),f(9,64)]
    for steps in (1,8,64):
        name="C1_steps_"+str(steps)
        child=fit(out,name+"/stage1",truth1,[f(1),add(1,mul(m1,m1)),f(1)],steps)
        w1=child["w"]
        target0=[add(f(-1,2),div(w1[0],2)),mul(f(3,2),w1[1]),div(add(w1[1],w1[2]),2)]
        root=fit(out,name+"/stage0",target0,[f(1),add(1,mul(m0,m0)),f(1)],steps)
        w0=root["w"]
        box(w1,(-m1,m1))
        box(w0,(-m0,m0))
        r1=errors(w1,truth1,m1)
        r0=errors(w0,target0,m0)
        e0=[add(r0[0],mul(alpha,r1[0])),add(r0[1],mul(f(3,2),r1[1])),
            add(r0[2],mul(alpha,add(r1[1],r1[2])))]
        actual=errors(w0,truth0,m0)
        check_bounds(actual,e0,"C1_TRIANGULAR")
        require(actual[1:]==e0[1:],"C1_PROPAGATION_EQUALITY")
        for x in (-m0,m0):
            z1=mul(3,x)
            require(add(1,affine(w1,z1))>r1[0],"C1_ROOT_MARGIN")
            terminal=add(f(-1,2),div(mul(3,z1),8))
            require(add(1,terminal)>0,"C1_CHILD_MARGIN")
        estimate=add(w0[2],mul(2,w0[1]))
        full_bound=add(e0[2],mul(2,e0[1]))
        require(abs(sub(estimate,f(45,64)))==full_bound,"C1_ENCODER_EQUALITY")
        require(all(x>0 for x in e0),"C1_NONZERO_ERRORS")
        row={"profile":name,"theta":0,"inputs":[-m0,m0],"input_probabilities":[alpha,alpha],
             "encoder_J":2,"child_fit":child,"root_fit":root,"residual1":r1,"residual0":r0,
             "E1":r1,"E0":e0,"actual_errors_reference":actual,"true_full_gradient_reference":f(45,64),
             "estimated_full_gradient":estimate,"E_theta":full_bound,"alpha":alpha,"F_z":3,"F_theta":1,
             "spatial_factor":f(3,2),"zeta":0,"R361_e0":r1[0],"R361_e1":r1[1],
             "R361_Lv":add(abs(w1[1]),r1[1]),"R361_Gstar":add(abs(w1[2]),r1[2]),
             "gradient_status":"BOUND_VALID","complete_finite_population":True}
        out.append("CERTIFICATES.jsonl",row)
        last=row
    return last
def midpoint(x):
    return div(add(x.lo,x.hi),2)
def nonlinear_backup(values,k,g):
    beta,lam=f(1,4),f(1,4)
    probabilities=[f(1,2),f(1,2)]
    fz,ft=[f(1),f(2)],[f(0),f(1)]
    mu=sumq(mul(p,u) for p,u in zip(probabilities,values))
    m2=sumq(mul(p,mul(u,u)) for p,u in zip(probabilities,values))
    variance=sub(m2,mul(mu,mu))
    require(variance>=0 and all(-1<=u<=0 for u in values),"NONLINEAR_VALUE_LAW")
    r=square_root(add(1,variance))
    risk=Interval(mu)-beta*(r-1)
    raw=risk+1
    advantage,slope=inverse_and_slope(raw,lam)
    require(slope is not None,"NONLINEAR_CONTINUE")
    omega=[Interval(1)-beta*(Interval(sub(u,mu))/r) for u in values]
    mean=sum((p*w for p,w in zip(probabilities,omega)),Interval(0))
    require(mean.lo<=1<=mean.hi,"OMEGA_NORMALIZATION_ENCLOSURE")
    gamma_k=sum((p*w*mul(a,k) for p,w,a in zip(probabilities,omega,fz)),Interval(0))
    gamma_g=sum((p*w*add(g,mul(b,k)) for p,w,b in zip(probabilities,omega,ft)),Interval(0))
    return {"mu":mu,"variance":variance,"R":risk,"raw":raw,"V":advantage-1,
            "K":slope*gamma_k,"G":slope*gamma_g,"d":slope,"omega":omega,"omega_mean":mean}
def zeta(v,z,score=0,gg=0,gc=0):
    beta,lam,alpha=f(1,4),f(1,4),f(1,2)
    ew=mul(mul(2,beta),mul(v,2))
    ea=mul(v,add(1,mul(4,beta)))
    ed=mul(mul(lam,f(1,8)),v)
    lb=add(1,div(beta,2))
    bound=add(mul(ed,add(add(gg,gc),add(z,mul(lb,score)))),
              mul(alpha,add(mul(ew,z),mul(ea,score))))
    return {"bound":bound,"eomega":ew,"eA":ea,"ed":ed,"frozen_Z":z,"score_bound":score}
def nonlinear_profile(out):
    radius=f(1,4)
    terminal_truth=[f(-1,2),f(1,4),f(1,8)]
    terminal=fit(out,"C2/terminal",terminal_truth,[f(1),f(17,16),f(1)],64)
    wt=terminal["w"]
    box(wt,(-radius,radius))
    et=errors(wt,terminal_truth,radius)
    population=nonlinear_backup([affine(wt,-radius),affine(wt,radius)],wt[1],wt[2])
    target=[midpoint(population[key]) for key in ("V","K","G")]
    root=fit(out,"C2/root",target,[f(1),f(1),f(1)],64)
    w=root["w"]
    box(w,(f(0),))
    local=[(Interval(a)-population[key]).abs_upper() for a,key in zip(w,("V","K","G"))]
    ev,ek,eg=et
    require(population["raw"].lo>ev,"C2_BRANCH_UNPROVED")
    zk=zeta(ev,mul(2,abs(wt[1])))
    zg=zeta(ev,add(abs(wt[1]),abs(wt[2])))
    bound=[add(local[0],div(ev,2)),add(add(local[1],zk["bound"]),ek),
           add(add(local[2],zg["bound"]),div(add(ek,eg),2))]
    # Truth oracle enters only after certificate terms have been formed.
    truth=nonlinear_backup([affine(terminal_truth,-radius),affine(terminal_truth,radius)],
                           terminal_truth[1],terminal_truth[2])
    actual=[(Interval(a)-truth[key]).abs_upper() for a,key in zip(w,("V","K","G"))]
    check_bounds(actual,bound,"C2_TRIANGULAR")
    estimate=add(w[2],mul(2,w[1]))
    full_truth=truth["G"]+2*truth["K"]
    full_bound=add(bound[2],mul(2,bound[1]))
    require((Interval(estimate)-full_truth).abs_upper()<=full_bound,"C2_ENCODER")
    require(ev>0 and ek>0 and eg>0 and zk["ed"]>0 and zk["eomega"]>0,"C2_NONZERO_COEFFICIENT_ERRORS")
    frozen_raw=population["R"]+f(1,2)
    true_raw=truth["R"]+f(1,2)
    require(true_raw.hi<0 and frozen_raw.lo>0 and frozen_raw.lo<=ev
            and add(frozen_raw.hi,ev)>=0,"C2_STOP_NEGATIVE")
    row={"profile":"C2","theta":0,"inputs":[0],"encoder_J":2,"terminal_fit":terminal,"root_fit":root,
         "E_terminal":et,"frozen_population_backup":population,"training_midpoints":target,
         "local_residual_enclosures":local,"zeta_K":zk,"zeta_G":zg,"E_root":bound,
         "truth_oracle_comparison_only":truth,"actual_errors_reference":actual,
         "E_theta":full_bound,"estimated_full_gradient":estimate,"true_full_gradient_reference":full_truth,
         "R361_e0":ev,"R361_e1":ek,"R361_Lv":add(abs(wt[1]),ek),"R361_Gstar":add(abs(wt[2]),eg),
         "gradient_status":"BOUND_VALID","complete_finite_population":True,
         "numerical_error_in_residual_intervals":True,
         "stop_negative":{"cost":f(1,2),"frozen_raw":frozen_raw,"true_raw_reference":true_raw,
                          "error_radius":ev,"gradient_status":"UNAVAILABLE_BRANCH"}}
    out.append("CERTIFICATES.jsonl",row)
    return row


def score_profiles(out):
    rows=[]
    probabilities=[f(1,2),f(1,2)]
    outcomes=[f(-1),f(0)]
    score=[f(2),f(-2)]
    require(sumq(probabilities)==1 and sumq(mul(p,s) for p,s in zip(probabilities,score))==0,
            "C3_LAW_SCORE_NORMALIZATION")
    mean=sumq(mul(p,u) for p,u in zip(probabilities,outcomes))
    risk_derivative=sumq(mul(mul(p,u),s) for p,u,s in zip(probabilities,outcomes,score))
    backup_value=add(-1,div(add(mean,1),2))
    backup_credit=div(risk_derivative,2)
    require(backup_value==f(-3,4) and backup_credit==f(-1,2),"C3_POPULATION_SCORE_ANCHOR")
    for name,tg in (("correct_score",backup_credit),("omitted_score",f(0))):
        trained=fit(out,"C3/"+name,[backup_value,tg],[f(1),f(1)],64)
        v,g=trained["w"]
        ev,eg=abs(sub(v,backup_value)),abs(sub(g,backup_credit))
        require(-1<=v<=0,"C3_VALUE_BOX")
        if name=="omitted_score": require(g==0 and eg==f(1,2),"C3_MISSING_SCORE_EXPOSED")
        row={"profile":"C3_"+name,"theta":f(1,2),"fit":trained,"outcomes":[-1,0],
             "probabilities":probabilities,"score_theta":score,"encoder_J":0,
             "population_risk_derivative":risk_derivative,
             "correct_backup_value":backup_value,"correct_backup_credit":backup_credit,
             "E_value":ev,"E_credit":eg,"E_theta":eg,"gradient_status":"BOUND_VALID",
             "small_error_claim":False,"qualification_uses_training_teacher_score":False,
             "complete_finite_population":True}
        out.append("CERTIFICATES.jsonl",row)
        rows.append(row)
    require(rows[0]["fit"]["w"][0]==rows[1]["fit"]["w"][0],"C3_IDENTICAL_VALUE_FITS")
    return rows
def validate_identity(frozen,actual):
    require(digest(frozen)==digest(actual),"FROZEN_IDENTITY_CHANGED")
def validate_inputs(required,covered):
    require(set(required)==set(covered),"MISSING_INITIAL_INPUT")
def validate_bounds(bounds):
    require(all(x is not None for x in bounds.values()),"UNKNOWN_BOUND")
def expected_error(call,code):
    actual=None
    try: call()
    except QualificationError as error: actual=error.code
    require(actual==code,"NEGATIVE_GATE_FAILED",code)
    return actual
def boundary_errors(v,k,g,true_v,true_k,true_g):
    return [abs(sub(v,true_v)),abs(sub(k,true_k)),abs(sub(g,true_g))]
def negatives(out,linear,nonlinear,scores):
    def record(number,name,evidence):
        out.append("NEGATIVE_CASES.jsonl",{"number":number,"name":name,**evidence})
    true_g=f(9,64)
    wrong_g=add(true_g,256)
    residual=abs(sub(wrong_g,true_g))
    require(residual==256,"PARAMETER_NULLSPACE")
    record(1,"value_only_parameter_nullspace",{"current_value_error":0,"parameter_feature":"theta-theta0",
            "actual_credit_error":residual,"complete_credit_residual":residual})
    a,c=f(1,64),f(32)
    values=[mul(c,sub(mul(z,z),mul(a,a))) for z in (-a,a)]
    slopes=[mul(mul(2,c),z) for z in (-a,a)]
    require(values==[0,0] and slopes==[-1,1],"SPATIAL_NULLSPACE")
    record(2,"finite_value_nullspace",{"values":values,"spatial_errors":slopes})
    scales=[]
    for m in (2,4):
        h=f(1,m**4)
        amplitude=f(1,m**3)
        slope=div(amplitude,h)
        squared_integral_scale=mul(mul(slope,slope),h)
        require(slope==m and squared_integral_scale==f(1,m*m),"BUMP_SCALING")
        scales.append({"h":h,"amplitude_scale":amplitude,"gradient_sup_scale":slope,
                       "gradient_L2_squared_scale_d1":squared_integral_scale})
    record(3,"Sobolev_average_spike",{"scalings":scales,
            "scope":"Scaling of one fixed smooth bump, no sampled integral or embedding claim"})
    wrong=add(linear["residual0"][1],div(linear["E1"][1],2))
    actual=linear["actual_errors_reference"][1]
    require(wrong<actual,"ALPHA_ONLY_NOT_EXPOSED")
    record(4,"wrong_spatial_contraction",{"wrong_bound":wrong,"actual_error":actual,
            "correct_bound":linear["E0"][1]})
    g1,k1,g0=f(3,32),f(3,16),f(9,64)
    require(div(add(k1,g1),2)==g0 and div(g1,2)!=g0 and div(k1,2)!=g0,"MISSING_FUTURE_TERM")
    record(5,"missing_future_credit",{"true_G0":g0,"only_Gnext":div(g1,2),"only_pathwise_K":div(k1,2)})
    record(6,"omitted_score_teacher",{"correct_teacher_EG":scores[0]["E_credit"],
            "omitted_teacher_EG":scores[1]["E_credit"],"value_fits_equal":True,
            "result":"Valid wide certificate, no zero-error statement"})
    frozen={"theta":0,"feature":"affine-v1","w":linear["root_fit"]["w"]}
    changed={**frozen,"w":[add(frozen["w"][0],f(1,1024)),*frozen["w"][1:]]}
    observed=expected_error(lambda:validate_identity(frozen,changed),"FROZEN_IDENTITY_CHANGED")
    record(7,"post_freeze_refit",{"observed":observed,"frozen_sha256":digest(frozen),"changed_sha256":digest(changed)})
    record(8,"STOP_mismatch",nonlinear["stop_negative"])
    qminus=mul(16,mul(add(-a,a),add(-a,a)))
    qplus=mul(16,mul(add(a,a),add(a,a)))
    slopeplus=mul(32,add(a,a))
    require(qminus==0 and qplus==f(1,64) and slopeplus==1,"UNCOVERED_ENCODER_ROOT")
    observed=expected_error(lambda:validate_inputs(["minus","plus"],["minus"]),"MISSING_INITIAL_INPUT")
    record(9,"missing_encoder_initial_root",{"observed":observed,"missing_value_error":qplus,
            "missing_spatial_error":slopeplus,"full_average_encoder_gradient_error":1})
    optimum=f(-8,17)
    normal=sub(mul(f(17,16),optimum),f(-1,2))
    error=abs(add(optimum,f(1,2)))
    require(normal==0 and error==f(1,34),"OPTIMUM_NOT_TRUE_CREDIT")
    record(10,"zero_normal_nonzero_true_error",{"normal_residual":normal,"true_credit_error":error})
    observed=expected_error(lambda:validate_bounds({"F_z":None,"encoder_J_error":0}),"UNKNOWN_BOUND")
    record(11,"unknown_not_zero",{"observed":observed,"global_status":"UNAVAILABLE"})
    before=[WORK["sqrt_attempts"],WORK["inverse_attempts"]]
    e=boundary_errors(add(f(-1,2),f(1,128)),add(f(1,4),f(1,16)),sub(f(1,8),f(1,32)),
                      f(-1,2),f(1,4),f(1,8))
    require(e==[f(1,128),f(1,16),f(1,32)],"STOP_BOUNDARY_RESIDUAL")
    require(before==[WORK["sqrt_attempts"],WORK["inverse_attempts"]],"EMPTY_GRAPH_NUMERIC_ENTRY")
    record(12,"STOP_only_M_zero",{"M":0,"continuation_interfaces":[],"boundary_errors":e,
            "n_min":None,"t":None,"statistics_bypassed":True,"local_feasible_set_fixed":True})


def main():
    global START
    START=time.monotonic()
    with Path(__file__).open("rb") as stream: source=stream.read(256*1024+1)
    require(len(source)<=256*1024,"SOURCE_CAP")
    source_pin={"bytes":len(source),"sha256":hashlib.sha256(source).hexdigest()}
    out=Output()
    failure=None
    status="FAILED_OR_INCOMPLETE"
    try:
        out.write("STARTED.json",{"version":VERSION,"source":source_pin,
            "numeric_parent_sha256":NUMERIC_PARENT_SHA256,
            "scope":"Finite affine critic training and deterministic population qualification",
            "python":sys.version,"executable":sys.executable,
            "normal_provider_task_cost_join_required":True,
            "expected":{"fits":10,"optimizer_steps":402,"objective_calls":412,"gradient_calls":412,
                        "coefficient_updates":1078,"trace_rows":412,"certificates":6,"negative_cases":12,
                        "inverse_calls":2,"inverse_iterations":192,"sqrt_calls":2},
            "budgets":{"rational_attempts":RATIONAL_ATTEMPTS,"integer_bits":INTEGER_BITS,
                       "science_seconds":SCIENCE_SECONDS,"finalization_seconds":FINALIZATION_SECONDS,
                       "outer_seconds":OUTER_WALL_SECONDS,"threads":1,
                       "file_bytes":FILE_CAP,"total_bytes":TOTAL_CAP},
            "resource_limits":"Inherited, never altered","fresh_sampling":False,
            "physical_theta_update":False,"keep_fixed_failures":True})
        linear=linear_profiles(out)
        nonlinear=nonlinear_profile(out)
        scores=score_profiles(out)
        negatives(out,linear,nonlinear,scores)
        expected={"fits":10,"optimizer_steps":402,"coefficient_updates":1078,"objective_calls":412,
                  "gradient_calls":412,"trace_rows":412,"certificate_rows":6,"negative_rows":12}
        require(all(CRITIC[k]==v for k,v in expected.items()),"TRAINING_MENU_COUNTS")
        require(WORK["inverse_attempts"]==WORK["inverse_returns"]==2
                and WORK["inverse_iterations"]==192
                and WORK["sqrt_attempts"]==WORK["sqrt_returns"]==2,"NUMERIC_MENU_COUNTS")
        with Path(__file__).open("rb") as stream: after=stream.read(256*1024+1)
        require(after==source,"SOURCE_CHANGED")
        status="FINITE_CRITIC_MENU_PASS"
    except Exception as error:
        failure={"type":type(error).__name__,"code":getattr(error,"code","UNEXPECTED"),
                 "detail":str(error)[:4096],"critic_prefix":dict(CRITIC)}
    try:
        out.close()
        out.write("RESULT.json",{"status":status,"source":source_pin,"first_error":failure,
            "scope":"Declared finite populations, current parameter and complete declared input sets",
            "real_multimodal_or_continuous_domain_claim":False,
            "S23_update_or_global_parameter_optimality_claim":False,
            "small_error_not_required_for_wrong_teacher":True})
        out.write("FAILURE.json",{"first_error":failure,"completed_prefix_preserved":True,
                                "no_retraining_resampling_solver_retries":True})
        out.write("WORK.json",{"critic":CRITIC,"numeric":WORK,"elapsed_before_receipt":time.monotonic()-START,
            "counter_scope":"Named critic objective/gradient, coefficient updates, rational primitives and inverse/enclosure operations; not all Python/system instructions",
            "actual_provider_cost":"External normal receipt required"})
        out.write("FINAL_RECEIPT.json",{"status":status,"source":source_pin,
            "files_fully_read_back_before_receipt":dict(out.pins),
            "normal_provider_task_cost_join_required":True,
            "receipt_self_pin":"External final full readback"})
        print(json.dumps({"status":status,"directory":str(out.root),"files":out.pins,
                          "total_bytes":out.total},sort_keys=True))
    except Exception as error:
        print(json.dumps({"status":"FINALIZATION_FAILED","first_error":failure,"detail":str(error)[:4096],
                          "directory":str(out.root),"pins":out.pins},sort_keys=True))
        return 2
    return 0 if status=="FINITE_CRITIC_MENU_PASS" else 1
if __name__=="__main__":
    raise SystemExit(main())
