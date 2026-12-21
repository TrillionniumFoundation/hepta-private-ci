"""Fixed 32-update native learning chain with independent exact rational verification."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import resource
import struct
import time
import traceback

from build import sha,write,require,source_manifest
from controls import run as run_controls,FWD,VJP,LOSS,UPDATE
from native_runtime import NativeGroup
from reference import (S,Q,P,TICKS,TARGET,Y,SENSITIVITY,BOUNDS,ratio,upward,norm2,
    matrix,solve,shadow_states,shadow_loss_gradient,forward_integer,loss_adjoint_integer,vjp_integer,update_integer)

def trajectory(native,drive,label):
    states=[bytes(8)];u=struct.unpack("<hh",drive)
    for index,ticks in enumerate(TICKS):
        workspace=struct.pack("<QQHh",ticks,1,256,128)+drive
        output=native.call(FWD,states[-1],b"\x6d"*8,workspace,f"{label}/forward-{index}")
        expected=forward_integer(struct.unpack("<ii",states[-1]),u,ticks)
        require(output==struct.pack("<ii",*expected),"forward integer oracle")
        states.append(output)
    return states

def terminal(native,state,label):
    output=native.call(LOSS,state+struct.pack("<ii",*TARGET),b"\x6d"*16,b"",label+"/terminal")
    require(output==struct.pack("<iiQ",*loss_adjoint_integer(struct.unpack("<ii",state))),"loss/adjoint integer oracle")
    return output

def assess(states,drive,loss):
    v=tuple(F(x,P) for x in struct.unpack("<hh",drive))
    shadow=shadow_states(v)
    for i,state in enumerate(states):
        actual=tuple(F(x,S) for x in struct.unpack("<ii",state))
        require(norm2(tuple(a-b for a,b in zip(actual,shadow[i])))<=BOUNDS["state"][i]**2,"forward error recurrence")
    objective,gradient=shadow_loss_gradient(v)
    observed=F(struct.unpack("<iiQ",loss)[2],2*S*S)
    terminal_value=tuple(F(x,S) for x in struct.unpack("<ii",states[-1]))
    require(observed==norm2(tuple(a-b for a,b in zip(terminal_value,Y)))/2,"exact native loss")
    require(abs(observed-objective)<=BOUNDS["loss_gap"],"native/shadow loss gap")
    return v,shadow,objective,gradient,observed

def reverse(native,states,loss,shadow,label):
    adjoint=loss[:8]
    exact_adjoint=tuple(a-b for a,b in zip(shadow[-1],Y))
    parts=[];gradient=(F(),F());rows=[]
    for reverse_index,index in enumerate(range(3,-1,-1)):
        ticks=TICKS[index]
        output=native.call(VJP,states[index+1]+adjoint,b"\x6d"*24,
            struct.pack("<QQHh",ticks,1,256,128),f"{label}/vjp-{index}")
        values=struct.unpack("<6i",output)
        expected=vjp_integer(struct.unpack("<ii",states[index+1]),struct.unpack("<ii",adjoint),ticks)
        require(values==expected,"VJP exact staged integer oracle")
        exact_beta=solve(tuple(zip(*matrix(ticks))),exact_adjoint)
        exact_part=tuple(F(ticks,256)*x for x in exact_beta)
        beta_error=norm2(tuple(F(x,Q)-y for x,y in zip(values[:2],exact_beta)))
        part_error=norm2(tuple(F(x,Q)-y for x,y in zip(values[4:],exact_part)))
        bound=BOUNDS["reverse"][reverse_index]
        require(beta_error<=bound["adjoint"]**2 and part_error<=bound["drive_contribution"]**2,"reverse staged error recurrence")
        rows.append({"time_index":index,"beta_error_squared":ratio(beta_error),"drive_error_squared":ratio(part_error),
            "beta_bound":ratio(bound["adjoint"]),"drive_bound":ratio(bound["drive_contribution"])})
        gradient=tuple(a+b for a,b in zip(gradient,exact_part))
        parts.append(output);adjoint=output[:8];exact_adjoint=exact_beta
    return parts,gradient,rows

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args();source=Path(__file__).resolve().parent;out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False);started=time.perf_counter_ns();cpu=time.process_time_ns()
    report={"schema":"hepta.native-shared-drive-learning.v1","status":"FAIL","updates_planned":32,
        "finite_training_fixture_only":True,"generalization_claim":False,"RSI_claim":False,"adoptions":0}
    native=None;timeline=None;completed=0
    try:
        frozen=source_manifest(source)
        write(out/"SOURCE_MANIFEST.json",{"files":frozen,"build_result_sha256":sha(args.build/"BUILD_RESULT.json")})
        design=json.loads((source/"DESIGN_RATIONALS.json").read_text())["values"]
        checks={"gradient_error":BOUNDS["gradient"],"effective_gradient_error":BOUNDS["effective"],
            "terminal_forward_error":BOUNDS["state"][-1],"max_forward_error":max(BOUNDS["state"]),
            "update_noise":BOUNDS["update_noise"],"uniform_drive_norm_bound":BOUNDS["drive_norm"],"uniform_loss_gap":BOUNDS["loss_gap"]}
        for name,value in checks.items():
            require(all(type(x) is str for x in design[name]["ratio"]),"decimal rational strings")
            require(F(*map(int,design[name]["ratio"]))==value and F.from_float(design[name]["bound_float_upward"])>=value,"sealed design bound")
        require(F(*map(int,design["s_a"]["ratio"]))==SENSITIVITY[0][0] and F(*map(int,design["s_b"]["ratio"]))==SENSITIVITY[1][0],"sealed exact sensitivity")
        native=NativeGroup(args.build,out/"NATIVE_TRACE.jsonl")
        controls=run_controls(native)
        drive=bytes(4);states=trajectory(native,drive,"iteration-0")
        loss=terminal(native,states[-1],"iteration-0")
        initial_loss=F(struct.unpack("<iiQ",loss)[2],2*S*S)
        timeline=(out/"LEARNING_TRACE.jsonl").open("x")
        changed=guaranteed=decreases=nonincreases=0;maximum_gradient_error=F()
        for iteration in range(32):
            start_call=native.calls
            v,shadow,objective,g,observed=assess(states,drive,loss)
            parts,reverse_gradient,reverse_rows=reverse(native,states,loss,shadow,f"iteration-{iteration}")
            require(reverse_gradient==g,"full shared-parameter gradient identity")
            output=native.call(UPDATE,b"".join(parts),b"\x6d"*24,struct.pack("<HH",4,0)+drive,f"iteration-{iteration}/update")
            gradients=[struct.unpack("<6i",part)[4:] for part in parts]
            following,total=update_integer(struct.unpack("<hh",drive),gradients)
            require(output==struct.pack("<hhIqq",*following,0,*total),"native sum/update integer oracle")
            require(sum(x*x for x in following)<=(P//4)**2,"candidate domain")
            native_g=tuple(F(x,Q) for x in total)
            gradient_error_squared=norm2(tuple(a-b for a,b in zip(native_g,g)))
            require(gradient_error_squared<=BOUNDS["gradient"]**2,"full gradient error")
            next_drive=output[:4]
            next_states=trajectory(native,next_drive,f"iteration-{iteration+1}")
            next_loss=terminal(native,next_states[-1],f"iteration-{iteration+1}")
            next_v,next_shadow,next_objective,next_g,next_observed=assess(next_states,next_drive,next_loss)
            rounding_error=norm2(tuple(b-(a-c/2) for a,b,c in zip(v,next_v,native_g)))
            effective_error=norm2(tuple(2*(a-b)-c for a,b,c in zip(v,next_v,g)))
            require(rounding_error<=F(1,P)**2 and effective_error<=BOUNDS["effective"]**2,"Q12 update error")
            smooth_gain=(norm2(g)-BOUNDS["effective"]**2)/4
            require(next_objective<=objective-smooth_gain,"conditional shadow descent")
            bound_guarantees=smooth_gain>2*BOUNDS["loss_gap"]
            if bound_guarantees:require(next_observed<observed,"bound-supported native descent")
            changed+=next_drive!=drive;guaranteed+=bound_guarantees
            decreases+=next_observed<observed;nonincreases+=next_observed<=observed
            maximum_gradient_error=max(maximum_gradient_error,gradient_error_squared)
            row={"iteration":iteration,"native_call_start_exclusive":start_call,"native_call_end":native.calls,
                "drive_q12":list(struct.unpack("<hh",drive)),"next_drive_q12":list(following),
                "sum_gradient_q16":list(total),"shadow_gradient":[ratio(x) for x in g],
                "gradient_error_squared":ratio(gradient_error_squared),"gradient_bound":ratio(BOUNDS["gradient"]),
                "parameter_rounding_error_squared":ratio(rounding_error),"effective_gradient_error_squared":ratio(effective_error),
                "effective_gradient_bound":ratio(BOUNDS["effective"]),"native_loss":ratio(observed),"next_native_loss":ratio(next_observed),
                "shadow_loss":ratio(objective),"next_shadow_loss":ratio(next_objective),"loss_gap_bound":ratio(BOUNDS["loss_gap"]),
                "guaranteed_shadow_gain":ratio(smooth_gain),"bound_guarantees_native_descent":bound_guarantees,
                "native_loss_decreased":next_observed<observed,"reverse_checks":reverse_rows}
            timeline.write(json.dumps(row,sort_keys=True,allow_nan=False)+"\n");timeline.flush()
            drive,states,loss=next_drive,next_states,next_loss;completed+=1
        expected={FWD:132,LOSS:33,VJP:128,UPDATE:32}
        require(native.counts["scientific"]==expected and native.calls==359,"actual native call registry")
        require(completed==32 and changed>0 and guaranteed>0,"finite learning path")
        native.final_checks();require(frozen==source_manifest(source),"frozen learning source")
        final_loss=F(struct.unpack("<iiQ",loss)[2],2*S*S)
        report.update(status="PASS",updates_completed=completed,scientific_native_calls=325,control_native_calls=34,
            native_calls=native.calls,native_counts=native.counts,native_ns=native.native_ns,controls=controls,
            initial_native_loss=ratio(initial_loss),final_native_loss=ratio(final_loss),final_drive_q12=list(struct.unpack("<hh",drive)),
            drive_changed_updates=changed,bound_supported_native_descents=guaranteed,
            observed_native_strict_descents=decreases,observed_native_nonincreasing_steps=nonincreases,
            max_gradient_error_squared=ratio(maximum_gradient_error),gradient_error_bound=ratio(BOUNDS["gradient"]),
            effective_gradient_error_bound=ratio(BOUNDS["effective"]),native_loss_gap_bound=ratio(BOUNDS["loss_gap"]),
            bounds_upward={name:upward(value) for name,value in checks.items()},source_files=frozen,
            build_result_sha256=sha(args.build/"BUILD_RESULT.json"),source_unchanged=True)
    except BaseException:
        report["error"]=traceback.format_exc();raise
    finally:
        if timeline:timeline.close()
        if native:
            native.trace.close();report["observed_call_prefix"]=native.counts;report["native_ns_prefix"]=native.native_ns
        report["completed_update_prefix"]=completed
        report["wall_ns"]=time.perf_counter_ns()-started;report["process_cpu_ns"]=time.process_time_ns()-cpu
        report["peak_process_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        write(out/"RESULT.json",report)
        print(json.dumps({k:report[k] for k in ("status","updates_completed","native_calls","wall_ns","error") if k in report}))
if __name__=="__main__":main()
