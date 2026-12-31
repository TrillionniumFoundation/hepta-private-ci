"""Exact outward global bound for full-first-layer plus readout anchored edits."""
import os, resource, signal, time
START, CPU_START=time.monotonic(),time.process_time()
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
resource.setrlimit(resource.RLIMIT_CPU,(30,30))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.umask(0o077)
def alarm(signum,frame): raise TimeoutError("60 second exact comparison deadline")
signal.signal(signal.SIGALRM,alarm);signal.alarm(60)
import argparse,ast,hashlib,io,json,math,struct,sys,zipfile
from fractions import Fraction
from pathlib import Path
sys.dont_write_bytecode=True
PARENTS=("configured_parent","latest_retained")
COUNTS={k:0 for k in ("verified_npz","verified_parent_bindings","scanned_training_pairs",
    "pair_upper_bounds_returned","integer_comparisons_returned","model_loads","model_forwards")}
def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(value):return hashlib.sha256(value).hexdigest()
def strict_json(raw):
    def unique(pairs):
        d={}
        for key,value in pairs:
            if key in d:raise ValueError("Duplicate JSON key")
            d[key]=value
        return d
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def rational(value):
    value=float(value)
    if not math.isfinite(value):raise ValueError("Nonfinite stored scalar")
    return Fraction.from_float(value)
def record(value):
    return {"numerator":str(value.numerator),"denominator":str(value.denominator),
            "approximation":float(value)}
def sqrt_upper(squared,denominator=1<<40):
    """Integer version of the previously reviewed R3 outward norm bound."""
    if squared<0 or denominator<1:raise ValueError("Invalid outward square root")
    numerator=squared.numerator*denominator*denominator;divisor=squared.denominator
    m=math.isqrt(numerator//divisor)
    if m*m*divisor<numerator:m+=1
    upper=Fraction(m,denominator)
    if upper*upper<squared or (m and Fraction(m-1,denominator)**2>=squared):
        raise ArithmeticError("Outward square root verification failed")
    return upper
def norm_upper(values):
    return sqrt_upper(sum((v*v for v in values),Fraction(0)))
class FrozenNPZ:
    def __init__(self,raw):
        self.archive=zipfile.ZipFile(io.BytesIO(raw));infos=self.archive.infolist()
        if (len(infos)>100 or len({i.filename for i in infos})!=len(infos)
            or sum(i.file_size for i in infos)>32*1024**2):
            raise ValueError("Invalid NPZ entry or unpacked-size bound")
    def array(self,key,shape=None,descr=None):
        raw=self.archive.read(key+".npy")
        if raw[:6]!=b"\x93NUMPY":raise ValueError("NPY magic")
        version=tuple(raw[6:8])
        if version==(1,0):header_bytes=struct.unpack_from("<H",raw,8)[0];start=10
        elif version in ((2,0),(3,0)):header_bytes=struct.unpack_from("<I",raw,8)[0];start=12
        else:raise ValueError("NPY version")
        if header_bytes>65536:raise ValueError("NPY header bound")
        header=ast.literal_eval(raw[start:start+header_bytes].decode("utf8"))
        if set(header)!={"descr","fortran_order","shape"} or header["fortran_order"] is not False:
            raise ValueError("NPY layout")
        actual_shape=header["shape"];dtype=header["descr"]
        if dtype not in {"<f4","<f8","<i8","|u1"}:raise ValueError("NPY dtype")
        if not isinstance(actual_shape,tuple) or any(type(n)is not int or n<0 for n in actual_shape):
            raise ValueError("NPY shape")
        if shape is not None and actual_shape!=shape:raise ValueError("Stored shape differs")
        if descr is not None and dtype!=descr:raise ValueError("Stored dtype differs")
        payload=raw[start+header_bytes:]
        size={"<f4":4,"<f8":8,"<i8":8,"|u1":1}[dtype]
        if len(payload)!=math.prod(actual_shape)*size:raise ValueError("NPY payload length")
        return payload,actual_shape
    def binding(self):
        raw,shape=self.array("binding_json",descr="|u1")
        if len(shape)!=1 or len(raw)>131200:raise ValueError("Binding size")
        value=strict_json(raw)
        if canonical(value)!=raw:raise ValueError("Noncanonical binding")
        return value
def poly_add(a,b,scale=1):
    out=[Fraction(0)]*max(len(a),len(b))
    for i,v in enumerate(a):out[i]+=v
    for i,v in enumerate(b):out[i]+=scale*v
    while len(out)>1 and out[-1]==0:out.pop()
    return out
def poly_mul(a,b):
    out=[Fraction(0)]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):out[i+j]+=x*y
    while len(out)>1 and out[-1]==0:out.pop()
    return out
def derivative(a):return [i*a[i] for i in range(1,len(a))]
def verify_lipschitz_lemma():
    # For Mills ratio R'=xR-1, r=P6/Q6 has (xr-1-r')=-720/Q6^2.
    P=[0,33,0,14,0,1];Q=[15,0,45,0,15,0,1]
    identity=poly_add(poly_add(poly_mul([0]+P,Q),poly_mul(Q,Q),-1),
                      poly_mul(derivative(P),Q),-1)
    identity=poly_add(identity,poly_mul(P,derivative(Q)))
    if identity!=[-720]:raise ArithmeticError("Mills polynomial identity failed")
    e_lower=sum((Fraction(1,math.factorial(n)) for n in range(6)),Fraction(0))
    pi_lower=16*(Fraction(1,5)-Fraction(1,375))-4*Fraction(1,239)
    sqrt_pi_lower=Fraction(177,100)
    if not pi_lower>sqrt_pi_lower**2:raise ArithmeticError("Rational pi lower bound failed")
    maximum_upper=1+Fraction(108,173)/(e_lower*sqrt_pi_lower)
    L=Fraction(113,100)
    if not maximum_upper<L:raise ArithmeticError("Rational GELU derivative bound failed")
    return {"L":record(L),"mills_polynomial_residual":-720,
        "e_lower":record(e_lower),"pi_lower":record(pi_lower),
        "sqrt_pi_lower":record(sqrt_pi_lower),"derivative_maximum_upper":record(maximum_upper),
        "strict_rational_constant_comparison":True,
        "analytic_steps":"Mills ODE integral; exact Machin identity and alternating arctan bounds; GELU derivative extrema",
        "erf_or_transcendental_numeric_evaluation_used":False}
def check_parent(parent,data,heads,terminal,plan):
    binding=data.binding();head_binding=heads.binding()
    expected=plan["parents"][parent]
    if digest(canonical(binding))!=expected["binding_sha256"]:
        raise ValueError("Parent binding SHA differs")
    if binding!=head_binding[parent] or binding!=terminal["baselines"][parent]:
        raise ValueError("Head/features/terminal binding differs")
    for key in ("candidate_id","adapter_sha256"):
        if binding[key]!=expected[key]:raise ValueError("Parent identity differs: "+key)
    for key,value in plan["common_binding_fields"].items():
        if binding.get(key)!=value:raise ValueError("Common source/data/base binding differs: "+key)
    if (binding["development_labels_read"] is not False or
        binding["independent_evaluation_qualified"] is not False):
        raise ValueError("Label or evaluation scope changed")
    if {key:len(value) for key,value in binding["partition_row_ids"].items()}!={"training":32,"protection":16,"development":1}:
        raise ValueError("Partition counts differ")
    profile=binding["profile"]
    if profile["per_layer_relative_limit"]!=.005 or profile["global_relative_limit"]!=.0025:
        raise ValueError("Original physical budget changed")
    if binding["norm_reference"]["global_relative_l2"]!=0:
        raise ValueError("Norm reference is already edited")
    prefix=parent+"__"
    raw,_=heads.array(prefix+"parent_layer_base_squared",(3,),"<f8")
    norms=list(map(rational,struct.unpack("<3d",raw)))
    for value,layer in zip(norms,("scorer.1","scorer.3","act_head.2")):
        if value<=0 or value!=rational(binding["norm_reference"]["layers"][layer]["base_squared"]):
            raise ValueError("Physical norm denominator differs")
    labels_raw,_=data.array("training_labels",(32,),"<i8")
    labels=list(struct.unpack("<32q",labels_raw))
    raw_training,_=data.array("training_raw_input_json",descr="|u1")
    if digest(raw_training)!=binding["input_sha256"]["training"]:
        raise ValueError("Training input bytes differ")
    training=strict_json(raw_training)
    if labels!=[row["target_class"] for row in training] or any(y not in range(7) for y in labels):
        raise ValueError("Training labels differ")
    for name in data.archive.namelist():
        if name.startswith(("protection_","development_")) and ("label" in name or "target" in name):
            raise ValueError("Forbidden protection/development label array")
    COUNTS["verified_parent_bindings"]+=1
    return norms,labels,binding
def compare_parent(parent,data,heads,terminal,plan,target):
    norms,labels,binding=check_parent(parent,data,heads,terminal,plan)
    logits_raw,_=data.array("training_logits",(32,7),"<f4")
    logits=list(map(rational,struct.unpack("<224f",logits_raw)))
    best=None
    for i,y in enumerate(labels):
        for k in range(7):
            if k==y:continue
            actual=logits[7*i+y]-logits[7*i+k];required=target-actual
            COUNTS["scanned_training_pairs"]+=1
            if best is None or required>best[0]:best=(required,i,y,k,actual)
    required,i,y,k,actual=best
    u_raw,_=data.array("training_scorer1_input",(32,7,768),"<f4")
    h_raw,_=data.array("training_features",(32,7,768),"<f4")
    def option(raw,j):
        return list(map(rational,struct.unpack_from("<768f",raw,(i*7+j)*768*4)))
    uy,uk,hy,hk=option(u_raw,y),option(u_raw,k),option(h_raw,y),option(h_raw,k)
    base_raw,_=heads.array("base_scorer3_weight",(1,768),"<f4")
    a_raw,_=heads.array(parent+"__scorer3_A",(1,768),"<f4")
    b_raw,_=heads.array(parent+"__scorer3_B",(1,1),"<f4")
    factor=rational(struct.unpack("<f",b_raw)[0])
    w=[rational(base)+factor*rational(a) for base,a in zip(struct.unpack("<768f",base_raw),struct.unpack("<768f",a_raw))]
    layer,global_=rational(.005),rational(.0025)
    squared_caps={"first_layer":layer**2*norms[0],"readout":layer**2*norms[1],
                  "joint":global_**2*sum(norms,Fraction(0))}
    first_squared=min(squared_caps["first_layer"],squared_caps["joint"])
    last_squared=min(squared_caps["readout"],squared_caps["joint"])
    R1,R3=sqrt_upper(first_squared),sqrt_upper(last_squared)
    uy_norm,uk_norm=norm_upper(uy),norm_upper(uk)
    s=uy_norm+uk_norm;d=norm_upper(a-b for a,b in zip(hy,hk));wnorm=norm_upper(w)
    L=Fraction(113,100)
    first=L*R1*wnorm*s;readout=R3*d;cross=L*R1*R3*s
    upper=first+readout+cross
    if upper!=L*R1*(wnorm+R3)*s+R3*d:raise ArithmeticError("Joint cross term identity")
    COUNTS["pair_upper_bounds_returned"]+=1
    gap=required-upper;excluded=gap.numerator>0
    COUNTS["integer_comparisons_returned"]+=1
    return {"construction_index":i,"correct_choice":y,"rival_choice":k,
        "target_margin":record(target),"actual_parent_margin":record(actual),
        "required_increase":record(required),"parent_candidate_id":binding["candidate_id"],
        "parent_adapter_sha256":binding["adapter_sha256"],
        "reference_squared_caps":{name:record(value) for name,value in squared_caps.items()},
        "outward_radius_bounds":{"R1":record(R1),"R3":record(R3)},
        "norm_upper_bounds":{"u_correct":record(uy_norm),"u_rival":record(uk_norm),
            "u_sum":record(s),"full_parent_readout":record(wnorm),"captured_feature_difference":record(d)},
        "upper_terms":{"first_layer":record(first),"readout":record(readout),"cross":record(cross)},
        "exact_upper":record(upper),"exact_gap":record(gap),
        "strict_positive_gap_verified_by_integers":excluded,
        "full_first_matrix_and_readout_anchored_target_excluded_in_original_reference_ball":excluded,
        "rank_two_subfamilies_excluded_in_same_anchored_model":excluded,
        "independent_radius_bounds_enclose_original_joint_ball":True,
        "original_budget_for_acceptance_changed":False,
        "ideal_unanchored_model_excluded":False,"fp32_program_excluded":False,
        "larger_budget_or_other_ports_excluded":False}
def execute(args,report):
    raw=Path(args.protocol).read_bytes()
    if len(raw)>128*1024 or digest(raw)!=args.protocol_sha256:raise ValueError("Protocol identity")
    plan=strict_json(raw)
    if plan["schema"]!="pft.full-first-layer-joint-global-bound.v1":raise ValueError("Protocol schema")
    if digest(Path(__file__).read_bytes())!=plan["source_sha256"]:raise ValueError("Frozen source mismatch")
    if (plan["lipschitz_rational"]!={"numerator":"113","denominator":"100"} or
        plan["norm_upper_denominator"]!=1<<40 or
        plan["pair_selection_rule"]!="maximum_exact_required_gap_first_lexicographic_tie"):
        raise ValueError("Frozen analytic policy differs")
    if (plan["per_layer_coefficient_hex"]!=(.005).hex() or
        plan["global_coefficient_hex"]!=(.0025).hex() or
        plan["target_margin_hex"]!=(.01-1e-5).hex()):
        raise ValueError("Original numerical gates changed")
    target=rational(float.fromhex(plan["target_margin_hex"]))
    names={parent+".features.private.npz" for parent in PARENTS}|{"head_weights.private.npz","terminal.private.json"}
    if set(plan["artifacts"])!=names or sum(a["bytes"] for a in plan["artifacts"].values())>8*1024**2:
        raise ValueError("Artifact inventory or total size")
    blobs={}
    for name,spec in plan["artifacts"].items():
        if spec["bytes"]>4*1024**2:raise ValueError("Individual input bound")
        with (Path(args.input)/name).open("rb") as stream:blob=stream.read(4*1024**2+1)
        if len(blob)!=spec["bytes"] or digest(blob)!=spec["sha256"]:raise ValueError("Input SHA/size differs: "+name)
        blobs[name]=blob
    terminal=strict_json(blobs["terminal.private.json"])
    if terminal["status"]!="COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION" or set(terminal["baselines"])!=set(PARENTS):
        raise ValueError("Actual extraction terminal status or parents")
    if {a["name"]:{k:a[k] for k in ("bytes","sha256")} for a in terminal["artifacts"]}!={n:a for n,a in plan["artifacts"].items() if n!="terminal.private.json"}:
        raise ValueError("Terminal artifacts differ from protocol")
    bundles={}
    for name,blob in blobs.items():
        if name.endswith(".npz"):bundles[name]=FrozenNPZ(blob);COUNTS["verified_npz"]+=1
    heads=bundles["head_weights.private.npz"]
    if set(heads.binding())!=set(PARENTS):raise ValueError("Head binding parent set")
    report["lipschitz_lemma"]=verify_lipschitz_lemma()
    report["source_sha256"]=plan["source_sha256"];report["original_exact_source_sha256"]=plan["original_exact_source_sha256"]
    report["input_artifacts"]=plan["artifacts"];report["common_binding_fields"]=plan["common_binding_fields"]
    for parent in PARENTS:
        report["parents"][parent]=compare_parent(parent,bundles[parent+".features.private.npz"],heads,terminal,plan,target)
    for bundle in bundles.values():bundle.archive.close()
    if "numpy" in sys.modules or "torch" in sys.modules:raise ValueError("Unexpected numerical-library import")
    report["all_two_parent_anchored_targets_excluded"]=all(
        value["strict_positive_gap_verified_by_integers"] for value in report["parents"].values())
    report["status"]="EXACT_RATIONAL_GLOBAL_COMPARISON_COMPLETE"
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("input","protocol","protocol-sha256","output"):parser.add_argument("--"+name,required=True)
    args=parser.parse_args();out=Path(args.output).resolve();root=Path(args.input).resolve()
    if out==root or root in out.parents:raise ValueError("Output must be independent of input")
    out.mkdir(mode=0o700,exist_ok=False)
    report={"schema":"pft.full-first-layer-joint-global-result.v1","status":"STARTED",
        "protocol_sha256":args.protocol_sha256,"parents":{},"work_counts":COUNTS,
        "scope":"captured-feature-anchored continuous real GELU; arbitrary full first-layer matrix plus readout row; fixed encoder and biases",
        "no_svd_optimizer_or_transcendental_numeric_evaluation_used":True,
        "full_first_layer_base_weight_loaded":False,"development_labels_read":False,
        "ideal_unanchored_model_excluded":False,"fp32_program_excluded":False,
        "larger_budget_or_other_ports_excluded":False,"production_adopted":False,
        "python_version":sys.version}
    code=0
    try:execute(args,report)
    except Exception as error:
        report.update(status="FAILED_OR_UNRESOLVED",error_type=type(error).__name__,error=str(error)[:1000]);code=1
    report["numpy_imported"]="numpy" in sys.modules;report["torch_imported"]="torch" in sys.modules
    report["limits"]={"RLIMIT_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
        "RLIMIT_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),"wall_seconds":60,
        "affinity":sorted(os.sched_getaffinity(0)),"threads":len(list(Path("/proc/self/task").iterdir()))}
    report["cost"]={"cpu_seconds":time.process_time()-CPU_START,"wall_seconds":time.monotonic()-START,
        "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    try:
        raw=canonical(report)+b"\n"
        if len(raw)>1024**2:raise ValueError("Output bound")
        with (out/"EXACT_GLOBAL_BOUND_RESULTS.private.json").open("xb") as stream:
            if stream.write(raw)!=len(raw):raise OSError("Short terminal write")
        print(json.dumps({"status":report["status"],"work_counts":COUNTS,"cost":report["cost"],
            "result_sha256":digest(raw),"result_bytes":len(raw),"parents":{
                name:{"required":r["required_increase"]["approximation"],"upper":r["exact_upper"]["approximation"],
                    "gap":r["exact_gap"]["approximation"],"excluded":r["strict_positive_gap_verified_by_integers"]}
                for name,r in report["parents"].items()}},sort_keys=True))
    except Exception as error:
        os.write(2,b"PFT_EXACT_GLOBAL_TERMINAL "+canonical({"status":"TERMINAL_WRITE_FAILED",
            "observed_status":report["status"],"work_counts":COUNTS,"error_type":type(error).__name__})+b"\n");code=1
    return code
if __name__=="__main__":raise SystemExit(main())
