"""Run exact checks under a fixed finite protocol, preserving partial failures."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random
import resource
import signal
import sys
import time
import traceback
from credit_exact import Dual,evaluate,adjoint,exact_offpolicy
from quantization import multiply,compare_path

ROOT=Path(__file__).resolve().parent

def fraction_tree(value):
    if isinstance(value,list): return [fraction_tree(v) for v in value]
    return F(value)

def printable(value):
    if isinstance(value,F): return str(value)
    if isinstance(value,dict): return {k:printable(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [printable(v) for v in value]
    return value

def check_credit(protocol,result):
    model=protocol["credit_model"]
    reward,transition,terminal,initial,behavior=[fraction_tree(model[k]) for k in ["reward","transition","terminal","initial","behavior"]]
    beta=F(model["continuation_linear"]); negative_unit=negative_linear=prefixes=0
    for horizon in model["horizons"]:
        for pair in model["theta_pairs"]:
            theta=tuple(map(F,pair))
            for gamma_string in model["continuation_quadratic"]:
                gamma=F(gamma_string)
                dual=[Dual(theta[0],(F(1),F(0))),Dual(theta[1],(F(0),F(1)))]
                unrolled=evaluate(dual,horizon,beta,gamma,reward,transition,terminal)[0]
                value=sum(initial[s]*unrolled[0][s] for s in range(2))
                gradient,values,factors=adjoint(theta,horizon,beta,gamma,reward,transition,terminal,initial)
                offpolicy,count=exact_offpolicy(theta,horizon,reward,transition,values,factors,initial,behavior)
                assert value.gradient==gradient==offpolicy
                wrong_unit=adjoint(theta,horizon,beta,gamma,reward,transition,terminal,initial,"unit")[0]
                wrong_linear=adjoint(theta,horizon,beta,gamma,reward,transition,terminal,initial,"linear_discount")[0]
                negative_unit+=wrong_unit!=gradient; negative_linear+=wrong_linear!=gradient; prefixes+=count
                result["credit_cases"].append({"horizon":horizon,"theta":theta,"gamma":gamma,
                    "utility":value.value,"gradient":gradient,"all_three_equal":True,
                    "wrong_unit_gradient":wrong_unit,"wrong_linear_gradient":wrong_linear,
                    "behavior_action_prefixes_enumerated":count})
    assert negative_unit>0 and negative_linear>0
    unsupported=[list(row) for row in behavior]; unsupported[0]=[F(1),F(0)]
    try:
        exact_offpolicy(theta,horizon,reward,transition,values,factors,initial,unsupported)
        raise AssertionError("Missing support was accepted")
    except ValueError as error:
        assert str(error)=="Behavior does not support target policy"
        result["missing_support_rejected"]=str(error)
    result["negative_controls"]={"unit_propagation_differs":negative_unit,
                                "fixed_linear_propagation_differs":negative_linear}
    result["enumerated_behavior_action_prefixes"]=prefixes

def check_quantization(protocol,result):
    exhaustive=0
    for scale in protocol["quantization"]["scales_for_exhaustive_one_step"]:
        lower,upper=-2*scale,3*scale
        for terminal in range(lower,upper+1):
            for discount in range(scale+1):
                for instant in range(lower,upper+1):
                    compare_path([instant],[discount],terminal,lower,upper,scale); exhaustive+=1
    result["exhaustive_one_step_paths"]=exhaustive
    scale=protocol["quantization"]["production_scale"]; low,high=-(1<<63),(1<<63)-1
    rng=random.Random(protocol["quantization"]["seed"]); internal=[]
    for horizon in protocol["quantization"]["path_horizons"]:
        for family in range(4):
            lower,upper=low,high
            if family==0:
                instants=[high if i%2==0 else low for i in range(horizon)]; discounts=[scale]*horizon; terminal=high
            elif family==1:
                instants=[0]*horizon; discounts=[scale-1]*horizon; terminal=scale//3
            elif family==2:
                instants=[1 if i%2==0 else -1 for i in range(horizon)]; discounts=[scale//2]*horizon; terminal=1
            else:
                instants=[rng.randint(low,high) for _ in range(horizon)]
                discounts=[rng.randint(0,scale) for _ in range(horizon)]; terminal=rng.randint(low,high)
            row=compare_path(instants,discounts,terminal,lower,upper,scale); internal.append(row)
            result["quantization_paths"].append({"horizon":horizon,"family":family,**row,
                "input_sha256":hashlib.sha256(json.dumps([instants,discounts,terminal,lower,upper],separators=(",",":")).encode()).hexdigest()})
    golden=compare_path([scale//2,scale//4],[3435973837]*2,scale,-2*scale,3*scale,scale)
    assert golden["values"]==[5755256177,4509715661,4294967296]
    result["NDU_GV_001"]=golden
    robust=0
    for a in internal:
        for b in internal:
            measured=F(a["raw"]-b["raw"],scale)
            if measured>a["envelope"]+b["envelope"]:
                assert a["real"]>b["real"]; robust+=1
    result["robust_positive_sign_pairs"]=robust
    toward_zero=F(0); exact=F(3,4*scale)
    assert abs(toward_zero-exact)>F(1,2*scale)
    assert multiply(1,3*scale//4,scale)==1
    result["toward_zero_half_quantum_negative_control"]={"arguments":[1,3*scale//4],
        "toward_zero_raw":0,"nearest_even_raw":1,"toward_zero_real_error":exact,"half_quantum":F(1,2*scale)}

def main():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(115,115))
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
    sys.set_int_max_str_digits(20000)
    protocol=json.loads((ROOT/"PROTOCOL.json").read_text())
    output=Path(sys.argv[1]); output.mkdir(parents=True,exist_ok=False)
    result={"schema":"hepta.cell.recursive-credit-bridge.result.v1","passed":False,
            "credit_cases":[],"quantization_paths":[],"native_invocations":0,"production_mutations":0}
    started=time.perf_counter(); cpu=time.process_time()
    def timeout(signum,frame):
        raise TimeoutError("120-second research execution bound")
    signal.signal(signal.SIGALRM,timeout); signal.alarm(protocol["execution"]["max_wall_seconds"])
    try:
        check_credit(protocol,result)
        check_quantization(protocol,result)
        result["passed"]=True
    except BaseException:
        result["failure"]=traceback.format_exc()
    finally:
        signal.alarm(0)
        result["cpu_seconds"]=time.process_time()-cpu; result["wall_seconds"]=time.perf_counter()-started
        result["source_sha256"]={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(ROOT.iterdir()) if p.is_file()}
        result["python"]=sys.version
        result["limits"]={name:list(resource.getrlimit(getattr(resource,name))) for name in ["RLIMIT_CORE","RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE"]}
        (output/"RESULT.json").write_text(json.dumps(printable(result),sort_keys=True,indent=2)+"\n")
        print(json.dumps({"passed":result["passed"],"credit_cases":len(result["credit_cases"]),
            "exhaustive_one_step_paths":result.get("exhaustive_one_step_paths"),
            "quantization_paths":len(result["quantization_paths"]),"cpu_seconds":result["cpu_seconds"],"failure":result.get("failure")}))
    raise SystemExit(0 if result["passed"] else 1)

if __name__=="__main__":
    main()
