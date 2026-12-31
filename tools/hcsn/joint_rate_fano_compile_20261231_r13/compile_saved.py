"""Compile two previously bounded drift encodings using saved moments; no ODE."""
from fractions import Fraction as F
from pathlib import Path
import argparse, base64, hashlib, json, math, os, resource, signal, struct, sys
import time, traceback, uuid, zlib
GRID = 1 << 192
REQUEST = "hcsn-joint-rate-fano-compile-r13-20261231-v1"
PINS = {
 "r11": (179016,"3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa"),
 "newton": (597456,"38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d")}
R11_GATES = ("source_resource_and_saved_point_preflight",
 "three_constant_four_state_and_physical_closed_controls",
 "nineteen_input_rejections_without_science","degenerate_J_control_rejects",
 "financial_numeric_and_ideal_moment_gates","same_input_R8_mean_sensitivity_reused_identity",
 "point_J_isolated_no_finite_radius_claim","physical_rate_Fano_Jacobian_and_clock_elimination",
 "fixed_all_counts","source_identity_before_after","inputs_identity_after","scientific_180_seconds")
NG = ("same_R12_target","positive_point_derivative","positive_whole_old_domain_J",
 "actual_encoded_segments_inside_old_domain","F64_normalized_residual_at_most_1e_minus_10",
 "one_analytic_proposal_two_actual_encodings")
DG = ("fixed_radius_and_drift_box","uniform_negative_drift","at_least_half_original_J_gap",
 "positive_mean_domain","nonempty_normalized_target_domain","nonempty_rate_domain",
 "radius_expansion_exceeds_1000","normalized_width_expansion_exceeds_1000",
 "old_normalized_domain_inside_new","frozen_common_rate_in_both")
def require(ok, message):
    if not ok: raise ValueError(message)
def fraction(value):
    require(type(value) in (str,int,F), "Exact native rational required")
    return F(value)
def down(v):
    v=F(v); return F((v.numerator*GRID)//v.denominator,GRID)
def up(v):
    v=F(v); return F(-((-v.numerator*GRID)//v.denominator),GRID)
def box(lo,hi=None):
    lo,hi=F(lo),F(lo if hi is None else hi)
    require(lo<=hi,"Reversed interval"); return (down(lo),up(hi))
def add(a,b): return box(a[0]+b[0],a[1]+b[1])
def neg(a): return (-a[1],-a[0])
def sub(a,b): return add(a,neg(b))
def mul(a,b):
    v=[x*y for x in a for y in b]; return box(min(v),max(v))
def inv(a):
    require(a[0]>0,"Positive denominator required"); return box(1/a[1],1/a[0])
def square(a):
    require(a[0]>=0,"Nonnegative square required"); return box(a[0]**2,a[1]**2)
def distance(a,t): return up(max(abs(a[0]-t),abs(a[1]-t)))
def wire(v):
    if isinstance(v,F): return str(v)
    if isinstance(v,dict): return {str(k):wire(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)): return [wire(x) for x in v]
    return v

def checkpoint(path,result):
    raw=(json.dumps(wire(result),indent=2,allow_nan=False)+"\n").encode()
    require(len(raw)<=1024**2,"Result exceeds fixed one-MiB bound")
    temporary=path.with_suffix(".pending")
    with temporary.open("wb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    os.replace(temporary,path)
    require(path.read_bytes()==raw,"Result checkpoint readback failed")
    return raw

def write_parameter(path,raw,result,output):
    row=dict(name=path.name,kind="qualified_copy" if path.name.startswith("QUALIFIED") else "proposal",
        bytes_expected=len(raw),sha256_expected=hashlib.sha256(raw).hexdigest(),
        stage="attempted",completed=False,eligible_for_use=False)
    require(result["counts"]["parameter_write_attempts"]<4,"Parameter write limit")
    result["writes"].append(row)
    result["counts"]["parameter_write_attempts"]+=1
    checkpoint(output/"RESULTS.json",result)
    try:
        with path.open("xb") as f:
            row["stage"]="opened"
            f.write(raw); row["stage"]="written"
            f.flush(); os.fsync(f.fileno()); row["stage"]="fsynced"
        stored=path.read_bytes()
        require(stored==raw,"Actual stored parameter bytes changed")
        row.update(stage="readback_verified",completed=True,bytes_readback=len(stored),
                   sha256_readback=hashlib.sha256(stored).hexdigest())
        result["counts"]["parameter_write_completions"]+=1
        if row["kind"]=="qualified_copy": result["qualified_copies_written"]+=1
        checkpoint(output/"RESULTS.json",result)
        return stored
    except BaseException as error:
        row["failure"]=dict(type=type(error).__name__,message=str(error))
        if path.exists():
            partial=path.read_bytes()
            row["partial_bytes"]=len(partial)
            row["partial_sha256"]=hashlib.sha256(partial).hexdigest()
        raise

def read_pinned(path,label,result):
    result["counts"]["input_read_attempts"]+=1
    require(path.is_file() and not path.is_symlink(),"Regular pinned input required")
    raw=path.read_bytes(); size,digest=PINS[label]
    require(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,"Pinned input changed: "+label)
    result["inputs"][label]=dict(path=str(path),bytes=size,sha256=digest)
    result["counts"]["inputs_read"]+=1
    return json.loads(raw)

def gates(document,names):
    return set(document)==set(names) and all(document[n] is True for n in names)

def compile_saved(r11,parent,result,output):
    checks=result["checks"]
    checks["frozen_inputs_and_original_12_plus_16_gates"]=False
    require(r11["accepted"] is True and gates(r11["checks"],R11_GATES),"Original R11 not admitted")
    require(parent["accepted"] is True and parent["status"]=="completed"
            and parent["input_sha256"]==PINS["r11"][1],"Parent proof identity")
    n=parent["saved_newton"]
    require(n["accepted"] is True and n["status"]=="completed"
            and gates(n["gates"],NG) and gates(parent["domain"]["gates"],DG),"Parent 16 gates")
    require(parent["analytic_root_proposals"]==1 and parent["encoded_candidates_bounded"]==2
            and parent["new_ODE_solves"]==0 and parent["parameter_fields_written"]==0
            and parent["adopted_by_runtime"] is False,"Saved proposal provenance")
    checks["frozen_inputs_and_original_12_plus_16_gates"]=True
    checks["same_ideal_field_and_old_domain_mean_curvature"]=False
    c0=fraction(r11["financial"]["c"])
    q=r11["financial"]["query"]
    require(c0==fraction(n["point_c"])==fraction(q["c"])
            and fraction(q["x"])==F(17,20) and q["field"]=="financial","Same reset context")
    require(r11["inputs"]["field_sha256"]==
            "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6","Same ideal field")
    rho,beta=fraction(n["old_domain_radius"]),fraction(n["old_domain_beta"])
    require(rho>0 and beta==-c0-rho and beta>0,"Monotone beta on original small interval")
    mcc=2*F(17,20)/beta**3
    require(mcc==fraction(n["mean_cc_upper"]) and 0<mcc<22,"Uniform mean second derivative bound")
    checks["same_ideal_field_and_old_domain_mean_curvature"]=True
    m0=box(*map(fraction,q["ideal_intervals"]["r"]))
    mc0=box(*map(fraction,q["ideal_intervals"]["z"]))
    require(m0[0]>0 and mc0[0]>0,"Positive saved ideal mean/sensitivity")
    checks["unchanged_R12_rate_and_Fano_target"]=False
    rt,ct,ft=fraction(n["rate_target"]),fraction(n["normalized_target"]),fraction(n["fano_target"])
    h=F(1,5)
    require(rt==F(21,50) and ct>0 and ft==ct*(1-h*rt)**2,"Unchanged exact target")
    checks["unchanged_R12_rate_and_Fano_target"]=True
    result["target"]=dict(rate=rt,normalized=ct,fano=ft,physical_refractory=h)
    result["mean_basis"]=dict(c0=c0,old_radius_q192=box(rho),beta_q192=box(beta),
        mean=m0,mean_c=mc0,mean_cc_upper_q192=up(mcc),remainder_coefficient=11)
    candidates=n["encoded_candidates"]
    require(len(candidates)==2 and [x["format"] for x in candidates]==["F64","F32"],"Exactly two encodings")
    formats={}
    for saved in candidates:
        label=saved["format"]; fmt="<d" if label=="F64" else "<f"; width=8 if label=="F64" else 4
        row=dict(format=label,status="started",eligible_for_use=False,
            clock_proposal_computed=False,clock_encoding_attempted=False,clock_encoding_completed=False)
        result["formats"].append(row)
        result["counts"]["format_attempts"]+=1
        checks[label+"_actual_drift_bytes_and_segment"]=False
        checkpoint(output/"RESULTS.json",result)
        cbytes=bytes.fromhex(saved["bytes_hex"])
        require(len(cbytes)==width and cbytes.hex()==saved["bytes_hex"],"Canonical drift bytes")
        decoded=struct.unpack(fmt,cbytes)[0]
        require(math.isfinite(decoded),"Finite actual drift")
        c=F.from_float(decoded); d=c-c0
        require(c==fraction(saved["actual_c"]) and d==fraction(saved["step"])
                and abs(d)<rho and saved["segment_inside_old_domain"] is True,
                "Actual drift segment not covered by old proof")
        require(saved["status"]=="completed" and saved["actual_moments_queried"] is False
                and saved["clock_written"] is False and saved["adopted"] is False,
                "Parent candidate is not the unchanged saved proposal")
        eps=fraction(saved["normalized_residual_upper"])
        require(eps>=0 and (label!="F64" or eps<=F(1,10**10)),"Saved C residual")
        checks[label+"_actual_drift_bytes_and_segment"]=True
        row.update(actual_c=c,actual_c_bytes_hex=cbytes.hex(),step=d,
            source_C_error_json_pointer="/saved_newton/encoded_candidates/"+str(len(result["formats"])-1)+"/normalized_residual_upper",
            source_C_error_upper_q192=up(eps))
        checks[label+"_positive_mean_C_clock"]=False
        mean=add(add(m0,mul(mc0,box(d))),box(0,11*d*d))
        normalized=box(ct-eps,ct+eps)
        require(mean[0]>0 and normalized[0]>0,"Positive mean/C enclosures")
        result["counts"]["mean_enclosures"]+=1
        midpoint=(mean[0]+mean[1])/2
        clock_proposed=(1/rt-h)/midpoint
        row.update(mean_interval=mean,normalized_interval=normalized,mean_midpoint=midpoint,
            proposed_clock=clock_proposed,clock_proposal_computed=True,stage="clock_proposal_computed")
        result["counts"]["clock_proposals_computed"]+=1
        checkpoint(output/"RESULTS.json",result)
        row.update(clock_encoding_attempted=True,stage="clock_encoding_attempted")
        result["counts"]["clock_encoding_attempts"]+=1
        checkpoint(output/"RESULTS.json",result)
        proposed_native=float(clock_proposed)
        require(math.isfinite(proposed_native) and proposed_native>0,"Finite positive proposed clock")
        # F32 may round through binary64; every conclusion uses decoded stored bytes.
        raw=cbytes+struct.pack(fmt,proposed_native)
        result["counts"]["clock_encodings_completed"]+=1
        row.update(clock_encoding_completed=True,stage="clock_encoding_completed")
        actual=write_parameter(output/("PROPOSED_"+label+".bin"),raw,result,output)
        require(actual[:width]==cbytes,"Protected drift bytes changed")
        actual_c,actual_clock=struct.unpack("<dd" if label=="F64" else "<ff",actual)
        stored_clock=F.from_float(actual_clock)
        require(F.from_float(actual_c)==c and math.isfinite(actual_clock)
                and F(1)<=stored_clock<=F(3,2),"Actual stored field outside contract")
        checks[label+"_positive_mean_C_clock"]=True
        checks[label+"_stored_joint_error_gate"]=False
        rate=inv(add(box(h),mul(box(stored_clock),mean)))
        active_fraction=sub(box(1),mul(box(h),rate))
        require(0<active_fraction[0]<=active_fraction[1]<1,"Physical active fraction")
        fano=mul(normalized,square(active_fraction))
        er,ef=distance(rate,rt),distance(fano,ft)
        tolerance=F(1,10**9 if label=="F64" else 10**7)
        result["counts"]["observation_enclosures"]+=1
        row.update(actual_clock=stored_clock,stage="stored_observations_enclosed",
            actual_field_bytes_hex=actual.hex(),rate_interval=rate,fano_interval=fano,
            rate_error_upper=er,fano_error_upper=ef,tolerance=tolerance,
            rate_pass=er<=tolerance,fano_pass=ef<=tolerance)
        checks[label+"_stored_joint_error_gate"]=er<=tolerance and ef<=tolerance
        checkpoint(output/"RESULTS.json",result)
        require(checks[label+"_stored_joint_error_gate"],"Actual stored rate/Fano gate failed")
        row["status"]="completed"; result["counts"]["formats_completed"]+=1
        formats[label]=actual
        checkpoint(output/"RESULTS.json",result)
    checks["qualified_copies_and_protected_bytes"]=False
    for label in ("F64","F32"):
        actual=write_parameter(output/("QUALIFIED_"+label+".bin"),formats[label],result,output)
        require(actual==formats[label],"Qualified copy differs")
    checks["qualified_copies_and_protected_bytes"]=True
    require(result["qualified_copies_written"]==2,"Incomplete qualified copy prefix")

def execute(args):
    output=Path(args.output).resolve()
    require(not output.exists(),"Output exists; recover the original execution")
    output.mkdir(parents=True)
    began=time.monotonic()
    result=dict(schema="hepta.hcsn.r13.saved-joint-field.v1",request_id=REQUEST,
        execution_id=str(uuid.uuid4()),accepted=False,status="started",
        source_commit=args.source_commit,source_sha256_expected=args.source_sha256,
        checks={},inputs={},formats=[],writes=[],qualified_copies_written=0,
        parameter_fields_valid_for_use=False,runtime_adopted=False,
        new_ODE_solves=0,new_financial_calls=0,new_field_builds=0,
        new_root_calls=0,new_Newton_proposals=0,new_forward_calls=0,
        backprop_calls=0,gradient_descent_calls=0,finite_difference_calls=0,
        counts=dict(input_read_attempts=0,inputs_read=0,postflight_input_hash_attempts=0,postflight_inputs_verified=0,
            format_attempts=0,formats_completed=0,mean_enclosures=0,
            observation_enclosures=0,clock_proposals_computed=0,clock_encoding_attempts=0,clock_encodings_completed=0,
            parameter_write_attempts=0,parameter_write_completions=0),
        scope="Two already bounded actual drift encodings; saved-data arithmetic only",
        postflight_failures=[])
    timer_set=False
    source=Path(__file__).resolve()
    inputs={"r11":Path(args.r11).resolve(),"newton":Path(args.newton).resolve()}
    try:
        require(0 in os.sched_getaffinity(0),"Declared CPU0 unavailable")
        os.sched_setaffinity(0,{0})
        resource.setrlimit(resource.RLIMIT_AS,(192*1024**2,192*1024**2))
        resource.setrlimit(resource.RLIMIT_CPU,(20,25))
        resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
        def timed_out(signum,frame):
            raise TimeoutError("R13 twenty-second saved-arithmetic budget")
        signal.signal(signal.SIGALRM,timed_out)
        signal.setitimer(signal.ITIMER_REAL,20.0,0.0); timer_set=True
        sys.set_int_max_str_digits(200000)
        require(sys.float_info.radix==2 and sys.float_info.mant_dig==53
                and struct.calcsize("<d")==8 and struct.calcsize("<f")==4,
                "Declared binary64/binary32 representation")
        space=os.statvfs(output)
        require(space.f_bavail*space.f_frsize>=16*1024**2,"Persistent output space below 16MiB")
        result["resources"]=dict(affinity=sorted(os.sched_getaffinity(0)),
            rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),
            rlimit_fsize=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            available_output_bytes=space.f_bavail*space.f_frsize,
            outer_wall_limit_seconds_required=25,internal_timer_seconds=20,
            worker_address_space_limit_mib=192,parent_address_space_soft_limit_mib=64,
            total_concurrent_address_space_soft_limit_mib=256,
            persistent_output_directory=str(output))
        require(len(args.source_sha256)==64 and all(c in "0123456789abcdef" for c in args.source_sha256)
                and len(args.source_commit)==40 and all(c in "0123456789abcdef" for c in args.source_commit),
                "Explicit frozen source identity required")
        actual_source=hashlib.sha256(source.read_bytes()).hexdigest()
        result["source_sha256_before"]=actual_source
        require(actual_source==args.source_sha256,"Compiler source changed")
        checkpoint(output/"RESULTS.json",result)
        r11=read_pinned(inputs["r11"],"r11",result)
        parent=read_pinned(inputs["newton"],"newton",result)
        compile_saved(r11,parent,result,output)
        expected=dict(input_read_attempts=2,inputs_read=2,postflight_input_hash_attempts=0,postflight_inputs_verified=0,
            format_attempts=2,formats_completed=2,mean_enclosures=2,
            observation_enclosures=2,clock_proposals_computed=2,clock_encoding_attempts=2,clock_encodings_completed=2,
            parameter_write_attempts=4,parameter_write_completions=4)
        result["checks"]["fixed_compilation_and_write_counts"]=result["counts"]==expected
        require(result["checks"]["fixed_compilation_and_write_counts"],"Fixed count identity")
        result["status"]="completed"
    except BaseException as error:
        result["failure"]=dict(type=type(error).__name__,message=str(error),
                              traceback=traceback.format_exc())
        result["status"]="failed"
    finally:
        if timer_set: signal.setitimer(signal.ITIMER_REAL,0.0,0.0)
        result["checks"]["inputs_unchanged_after"]=False
        try:
            for label,path in inputs.items():
                result["counts"]["postflight_input_hash_attempts"]+=1
                raw=path.read_bytes()
                require(len(raw)==PINS[label][0] and hashlib.sha256(raw).hexdigest()==PINS[label][1],
                        "Input changed after compilation: "+label)
                result["counts"]["postflight_inputs_verified"]+=1
            result["checks"]["inputs_unchanged_after"]=True
        except BaseException as error:
            result["postflight_failures"].append(dict(stage="inputs",type=type(error).__name__,message=str(error)))
        result["checks"]["source_unchanged_after"]=False
        try:
            actual_source=hashlib.sha256(source.read_bytes()).hexdigest()
            result["source_sha256_after"]=actual_source
            require(actual_source==args.source_sha256,"Compiler changed after execution")
            result["checks"]["source_unchanged_after"]=True
        except BaseException as error:
            result["postflight_failures"].append(dict(stage="source",type=type(error).__name__,message=str(error)))
        result["seconds_before_final_write"]=time.monotonic()-began
        result["checks"]["declared_resources_and_twenty_seconds"]=(
            result["seconds_before_final_write"]<=20 and os.sched_getaffinity(0)=={0}
            and resource.getrlimit(resource.RLIMIT_AS)==(192*1024**2,192*1024**2))
        usage=resource.getrusage(resource.RUSAGE_SELF)
        result["rusage"]=dict(user_seconds=usage.ru_utime,system_seconds=usage.ru_stime,
            maximum_rss_bytes=usage.ru_maxrss*1024)
    expected=dict(input_read_attempts=2,inputs_read=2,postflight_input_hash_attempts=2,postflight_inputs_verified=2,
        format_attempts=2,formats_completed=2,mean_enclosures=2,
        observation_enclosures=2,clock_proposals_computed=2,clock_encoding_attempts=2,clock_encodings_completed=2,
        parameter_write_attempts=4,parameter_write_completions=4)
    result["checks"]["fixed_compilation_and_write_counts"]=result["counts"]==expected
    transported=[]
    try:
        for row in result["writes"]:
            if not row["completed"]: continue
            raw=(output/row["name"]).read_bytes()
            require(len(raw)==row["bytes_expected"] and hashlib.sha256(raw).hexdigest()==row["sha256_expected"],
                    "Parameter file changed before final transport")
            transported.append(dict(name=row["name"],bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                                    base64=base64.b64encode(raw).decode()))
    except BaseException as error:
        result["checks"]["qualified_copies_and_protected_bytes"]=False
        result["postflight_failures"].append(dict(stage="parameter_transport",type=type(error).__name__,message=str(error)))
    names={"frozen_inputs_and_original_12_plus_16_gates","same_ideal_field_and_old_domain_mean_curvature",
        "unchanged_R12_rate_and_Fano_target","qualified_copies_and_protected_bytes",
        "fixed_compilation_and_write_counts","inputs_unchanged_after","source_unchanged_after",
        "declared_resources_and_twenty_seconds","bounded_result_transport"}
    names.update(label+"_"+suffix for label in ("F64","F32")
                 for suffix in ("actual_drift_bytes_and_segment","positive_mean_C_clock","stored_joint_error_gate"))
    result["checks"]["bounded_result_transport"]=True
    result["expected_gate_count"]=len(names)
    result["accepted"]=(result["status"]=="completed" and not result["postflight_failures"]
                        and set(result["checks"])==names and all(result["checks"].values()))
    result["parameter_fields_valid_for_use"]=result["accepted"]
    for row in result["writes"]: row["eligible_for_use"]=result["accepted"] and row["completed"]
    for row in result["formats"]: row["eligible_for_use"]=result["accepted"] and row["status"]=="completed"
    raw=(json.dumps(wire(result),indent=2,allow_nan=False)+"\n").encode()
    if len(raw)>1024**2 or len(zlib.compress(raw,9))>49152:
        result["accepted"]=result["parameter_fields_valid_for_use"]=False
        result["checks"]["bounded_result_transport"]=False
        result["failure"]=dict(type="RuntimeError",message="Bounded immediate result transport failed")
        for row in result["writes"]: row["eligible_for_use"]=False
        for row in result["formats"]: row["eligible_for_use"]=False
    if not result["accepted"]: result["status"]="failed"
    raw=checkpoint(output/"RESULTS.json",result)
    compressed=zlib.compress(raw,9)
    envelope=dict(request_id=REQUEST,execution_id=result["execution_id"],
        accepted=result["accepted"],runtime_adopted=False,
        result_bytes=len(raw),result_sha256=hashlib.sha256(raw).hexdigest(),
        compressed_bytes=len(compressed),compressed_sha256=hashlib.sha256(compressed).hexdigest(),
        result_zlib_base64=base64.b64encode(compressed).decode() if len(compressed)<=49152 else None,
        actual_parameter_files=transported,whole_seconds=time.monotonic()-began,
        source_sha256=result.get("source_sha256_after"),
        require_both_this_terminal_and_RESULT_acceptance=True)
    print(json.dumps(envelope,allow_nan=False),flush=True)
    return 0 if result["accepted"] else 1

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--r11",required=True)
    parser.add_argument("--newton",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--source-sha256",required=True)
    parser.add_argument("--source-commit",required=True)
    return execute(parser.parse_args())
if __name__=="__main__":
    raise SystemExit(main())
