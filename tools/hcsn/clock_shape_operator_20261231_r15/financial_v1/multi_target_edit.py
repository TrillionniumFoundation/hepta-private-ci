"""Fixed financial five-moment editing through the original clock operators."""
from fractions import Fraction as Q
from pathlib import Path
from types import MappingProxyType
import hashlib,math,os,struct,time
from tools.hcsn.clock_shape_operator_20261231_r15 import clock_shape as CLOCK
from tools.hcsn.clock_shape_operator_20261231_r15.financial_v1 import five_moment_core as CORE
BRANCH=(Q(-1,2),Q(1,2))
C_TARGETS=(Q(43,25),Q(7,4),Q(9,5))
RATE_TARGETS=(Q(37,100),Q(21,50),Q(47,100))
H=Q(1,5)
LIMITS={
 "five_moment_constructions":3,"branch_checks":2,"algebraic_inverse_calls":4,
 "quadratic_calls":3,"algebraic_sqrt_calls":3,"linear_inverse_calls":0,
 "shape_queries":40,"scale_proposals":18,"physical_observations":19,
 "interval_operations":5000,"interval_roundings":20000,
 "kernel_calls":3,"kernel_terms":150,"kernel_roundings":2048,
 "shape_encodings":6,"scale_encodings":18,"terminal_field_checks":18,
 "target_admissions":13,"negative_controls":8,
 "field_write_attempts":18,"field_writes_completed":18,
 "field_readbacks":18,"field_decode_reads":18,
}
EXPECTED={key:value for key,value in LIMITS.items() if key not in
          ("interval_operations","interval_roundings","kernel_roundings","shape_queries")}
EXPECTED["shape_queries"]=30

def need(condition,message):
    if not condition:raise ValueError(message)
def error_upper(interval,target):
    return max(abs(interval[0]-target),abs(interval[1]-target))

class Budget:
    def __init__(self,owner):
        self.owner=owner;self.started=owner.started;self.seconds=owner.seconds
        self.counts={key:0 for key in LIMITS};self.attempts={key:0 for key in LIMITS}
    def tick(self,key,amount=1):
        need(key in LIMITS and type(amount) is int and amount>=0,"Registered clock arithmetic budget")
        self.attempts[key]+=amount
        need(self.attempts[key]<=LIMITS[key],"Fixed clock operation cap: "+key)
        if time.monotonic()-self.started>self.seconds:raise TimeoutError("Shared financial clock science time")
        self.counts[key]+=amount

def encode(value,label):
    code="d" if label=="F64" else "f"
    native=float(value);need(math.isfinite(native),"Finite parameter encoding")
    raw=struct.pack("<"+code,native)
    decoded=struct.unpack("<"+code,raw)[0]
    need(math.isfinite(decoded),"Finite decoded parameter")
    return raw,Q.from_float(decoded)

def admit(rate,fano,budget):
    budget.tick("target_admissions")
    need(rate>0 and fano>0 and H*rate<1,"Attainable positive rate/Fano target")
    return fano/(1-H*rate)**2

def compile_targets(solution,moments,budget,output,result,checkpoint):
    need(solution["budget"] is budget.owner and
         any(solution is owned for owned in budget.owner._solutions)
         and tuple(moments[name] for name in CORE.NAMES)==solution["moment_intervals"],
         "Same constructed five-moment table")
    output=Path(output)
    result.update(status="started",accepted=False,cases=[],negative_controls=[],
        counts=budget.counts,attempts=budget.attempts,checks={},failures=[],
        actual_fields_qualified=0,runtime_adopted=False,new_ODE_solves=0,
        neighbor_float_searches=0,iterative_root_calls=0,bp_calls=0,
        gradient_descent_calls=0,parameter_abi=CLOCK.PARAMETER_ABI,
        fixed_branch=BRANCH,fixed_C_targets=C_TARGETS,fixed_rate_targets=RATE_TARGETS)
    checkpoint()
    def gate(name,value):
        result["checks"][name]=bool(value);checkpoint();need(value,name)
    def reject(name,operation):
        budget.tick("negative_controls")
        row={"name":name,"status":"started","rejected":False}
        result["negative_controls"].append(row);checkpoint()
        try:operation()
        except (ValueError,TypeError,ZeroDivisionError) as error:
            row.update(status="rejected",rejected=True,type=type(error).__name__,message=str(error))
        else:raise AssertionError("Negative control unexpectedly accepted: "+name)
        checkpoint()

    try:
        ar=CLOCK.Arithmetic(budget)
        determinant=ar.sub(ar.mul(moments["V00"],moments["V11"]),ar.square(moments["V01"]))
        result["covariance_determinant"]=determinant
        gate("positive_five_moments_and_covariance",
             all(moments[key][0]>0 for key in CORE.NAMES) and determinant[0]>0)
        branch=CLOCK.decreasing_branch(moments,BRANCH,budget)
        result["branch_proof"]=branch;gate("actual_financial_branch",True)
        degenerate={"m0":(Q(2),Q(2)),"m1":(Q(1),Q(1)),
                    "V00":(Q(3),Q(3)),"V01":(Q(3,2),Q(3,2)),
                    "V11":(Q(3,4),Q(3,4))}
        reject("constant_reward_nonidentifiable",lambda:CLOCK.decreasing_branch(degenerate,BRANCH,budget))
        reject("unreachable_C_target",lambda:CLOCK.invert_shape(moments,Q(100),branch,budget))
        reject("zero_Fano",lambda:admit(Q(2,5),Q(0),budget))
        reject("negative_Fano",lambda:admit(Q(2,5),Q(-1),budget))
        reject("zero_rate",lambda:admit(Q(0),Q(1),budget))
        reject("refractory_rate_limit",lambda:admit(Q(5),Q(1),budget))
        reject("nonpositive_scale",lambda:CLOCK.observe(moments,Q(0),Q(0),H,budget))
        reject("unit_shape_outside_domain",lambda:CLOCK.at_shape(moments,Q(1),budget))
        gate("eight_domain_controls",len(result["negative_controls"])==8
             and all(row["rejected"] for row in result["negative_controls"]))
        need(not output.exists(),"Exclusive actual-field directory")
        output.mkdir(parents=True)
        for ci,target in enumerate(C_TARGETS):
            case={"index":ci,"target_C":target,"status":"inverse_started","formats":[]}
            result["cases"].append(case);checkpoint()
            proposal=CLOCK.invert_shape(moments,target,branch,budget)
            case["proposal"]=proposal;checkpoint()
            need(proposal["true_root_distance_upper"]<=Q(1,10**10),"True branch root distance gate")
            for rate in RATE_TARGETS:
                need(admit(rate,(1-H*rate)**2*target,budget)==target,"Target normalization")
            for label,code,tolerance in (("F64","d",Q(1,10**9)),("F32","f",Q(1,10**7))):
                fmt={"format":label,"status":"shape_encoding_started","fields":[]}
                case["formats"].append(fmt);checkpoint()
                budget.tick("shape_encodings")
                theta_raw,theta=encode(proposal["proposal"],label)
                need(BRANCH[0]<=theta<=BRANCH[1],"Encoded theta inside original branch")
                shape=CLOCK.at_shape(moments,theta,budget)
                theta_error=error_upper(shape["C"],target)
                fmt.update(theta_bytes_hex=theta_raw.hex(),actual_theta=theta,
                           shape=shape,C_error_upper=theta_error,status="shape_encoded")
                checkpoint();need(theta_error<=tolerance,"Actual encoded shape target gate")
                for ri,rate in enumerate(RATE_TARGETS):
                    row={"rate_index":ri,"status":"scale_proposal_started","individual_pass":False,
                         "qualified_for_this_panel":False,"global_qualified":False}
                    fmt["fields"].append(row);checkpoint()
                    scale_proposal=CLOCK.scale_for_rate(shape,rate,H,budget)
                    row["scale_proposal"]=scale_proposal
                    budget.tick("scale_encodings")
                    scale_raw,scale=encode(scale_proposal,label)
                    payload=theta_raw+scale_raw
                    name="C%d_R%d_%s.bin"%(ci,ri,label)
                    row.update(status="field_write_started",write={"name":name,
                               "bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest()})
                    checkpoint()

                    budget.tick("field_write_attempts")
                    total=sum(p.stat().st_size for p in output.parent.rglob("*") if p.is_file())
                    need(total+len(payload)<=30*(1<<20),"Shared artifact space before field write")
                    path=output/name;pending=output/(name+".pending")
                    with pending.open("xb") as stream:
                        need(stream.write(payload)==len(payload),"Complete field write")
                        stream.flush();os.fsync(stream.fileno())
                    os.replace(pending,path)
                    budget.tick("field_readbacks")
                    need(path.read_bytes()==payload,"Actual field bytes readback")
                    budget.tick("field_writes_completed")
                    row["status"]="field_decode_started";checkpoint()
                    budget.tick("field_decode_reads")
                    actual_payload=path.read_bytes()
                    decoded=struct.unpack("<2"+code,actual_payload)
                    actual_theta,actual_scale=map(Q.from_float,decoded)
                    need((actual_theta,actual_scale)==(theta,scale),"Actual decoded fields match encodings")
                    budget.tick("terminal_field_checks")
                    row.update(status="observation_started",actual_bytes_hex=actual_payload.hex(),
                               vartheta=actual_theta,scale=actual_scale)
                    checkpoint()
                    physical=CLOCK.observe(moments,actual_theta,actual_scale,H,budget)
                    fano=(1-H*rate)**2*target
                    errors={"rate":error_upper(physical["rate"],rate),
                            "Fano":error_upper(physical["Fano"],fano),
                            "C":error_upper(physical["shape"]["C"],target)}
                    passed=all(value<=tolerance for value in errors.values())
                    row.update(status="completed",observation=physical,target_rate=rate,
                               target_Fano=fano,target_C=target,absolute_gate=tolerance,
                               errors_upper=errors,individual_pass=passed,
                               qualified_for_this_panel=passed)
                    checkpoint()
                fmt["status"]="completed";checkpoint()
            case["status"]="completed";checkpoint()
        gate("three_analytic_inverses",len(result["cases"])==3
             and all(case["status"]=="completed" and
                 case["proposal"]["iterative_root_calls"]==0 for case in result["cases"]))
        rows=[row for case in result["cases"] for fmt in case["formats"] for row in fmt["fields"]]
        gate("eighteen_actual_fields",len(rows)==18 and all(row["individual_pass"] for row in rows)
             and sum(row["write"]["bytes"] for row in rows)==216)
        gate("fixed_clock_operation_counts",
             all(budget.counts[key]==value for key,value in EXPECTED.items())
             and budget.counts==budget.attempts and budget.counts["kernel_roundings"]==1524)
        result.update(status="completed",accepted=True,actual_fields_qualified=18)
    except BaseException as error:
        result.update(status="failed",accepted=False,actual_fields_qualified=0)
        result["failures"].append({"type":type(error).__name__,"message":str(error)})
    checkpoint()
    return result
