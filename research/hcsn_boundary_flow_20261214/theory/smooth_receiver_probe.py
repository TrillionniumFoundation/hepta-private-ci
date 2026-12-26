"""Frozen value, derivative and connected-domain probes of the C1 receiver."""

import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "learning"))
from independent_review import IndependentField
from smooth_receiver import SmoothNoisyFlow, project_c1, source_manifest, WIDTH_FRACTION
from causal_network import AugmentedFlow, STATE_LOW, STATE_HIGH


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def difference(function, point, increments):
    columns=[]
    for index, step in enumerate(increments):
        direction=np.zeros_like(point)
        direction[index]=step
        columns.append((-function(point+2*direction)+8*function(point+direction)
                        -8*function(point-direction)+function(point-2*direction))/(12*step))
    return np.stack(columns,axis=-1)


def bisect_reference(function):
    lower,upper=-2.,.6
    if not function(lower)<0<function(upper):
        raise ValueError("strict independent inverse bracket required")
    for _ in range(64):
        middle=lower+(upper-lower)/2
        if function(middle)<0:
            lower=middle
        else:
            upper=middle
    return lower+(upper-lower)/2


def scalar_checks(protocol):
    candidate=SmoothNoisyFlow([[0.]])
    oracle=IndependentField(ROOT / "reference/liquidity_field_table_v1.json", [[0.]],4.)
    rows=[]
    for amplitude in protocol["amplitudes"]:
        theta=np.array([.3,.7,amplitude,2.])
        lower=float(candidate.boundary_differentials(np.array([-2.]),theta)[0][0])
        upper=float(candidate.boundary_differentials(np.array([.6]),theta)[0][0])
        width=WIDTH_FRACTION*(upper-lower)
        inputs=[lower-width,lower,lower+width/2,lower+width,(lower+upper)/2,
                upper-width,upper-width/2,upper,upper+width,-1e300,1e300]
        values,slopes,_=project_c1(np.array(inputs),lower,upper)
        received,_,_=candidate.inverse_smooth(values,np.array(amplitude))
        independent=[]
        for target in values:
            independent.append(bisect_reference(lambda z:oracle.channels(0.,z,amplitude)["b"]/.001-target))
        core_z=np.linspace(-.24,.4,protocol["core_points"])
        core_message=candidate.boundary_differentials(core_z,theta)[0]
        core_projected=project_c1(core_message,lower,upper)[0]
        core_received=candidate.inverse_smooth(core_projected,np.array(amplitude))[0]
        rows.append({"amplitude":amplitude,"lower":lower,"upper":upper,"width":width,
                     "projected_values":values.tolist(),"slopes":slopes.tolist(),
                     "received":received.tolist(),"independent_received":independent,
                     "value_range":bool(np.all(values>=lower+width/2) and np.all(values<=upper-width/2)),
                     "slope_range":bool(np.all(slopes>=0) and np.all(slopes<=1)),
                     "join_slopes_match":[float(slopes[j]) for j in (1,3,5,7)]==[0.,1.,1.,0.],
                     "hard_projection_difference":float(np.max(np.abs(values-np.clip(inputs,lower,upper)))),
                     "half_width":width/2,
                     "inverse_oracle_max_error":float(np.max(np.abs(received-independent))),
                     "core_projection_bit_identity":bool(np.array_equal(core_message,core_projected)),
                     "core_inverse_max_error":float(np.max(np.abs(core_received-core_z)))})
    return rows


def noise_for_branches(graph,state,theta,branches):
    clean=SmoothNoisyFlow(graph)
    z=state[2::4]
    emitted=clean.boundary_differentials(z,theta)[0]
    low=clean.boundary_differentials(np.full_like(z,-2.),theta)[0]
    high=clean.boundary_differentials(np.full_like(z,.6),theta)[0]
    width=WIDTH_FRACTION*(high-low)
    lookup={"lower_plateau":low-width,"lower_transition":low+width/2,
            "core":(low+high)/2,"upper_transition":high-width/2,"upper_plateau":high+width}
    target=np.array([lookup[name][i] for i,name in enumerate(branches)])
    return target-emitted


def local_checks(protocol):
    rows=[]
    state=np.array(protocol["gradient_initial_state"],dtype=np.float64).ravel()
    theta=np.array(protocol["gradient_theta"],dtype=np.float64)
    graph=np.array(protocol["graphs"][1]["matrix"])
    drive=np.array(protocol["drive"])
    for branches in protocol["gradient_branch_patterns"]:
        noise=noise_for_branches(graph,state,theta,branches)
        field=SmoothNoisyFlow(graph,noise)
        _,jy,jp=field.local_derivatives(state,theta,drive)
        yn=difference(lambda y:field.rhs(y,theta,drive),state,np.full(state.size,protocol["local_state_step"]))
        pn=difference(lambda p:field.rhs(state,p,drive),theta,np.array(protocol["local_parameter_steps"]))
        nn=difference(lambda n:SmoothNoisyFlow(graph,n).rhs(state,theta,drive),noise,
                      np.full(field.cells,protocol["local_noise_step"]))
        noise_j=field.noise_derivative(state,theta)
        rows.append({"branches":branches,"fixed_additive_noise":noise.tolist(),
                     "state_jacobian_max_error":float(np.max(np.abs(jy-yn))),
                     "parameter_scaled_jacobian_max_error":float(np.max(np.abs(jp-pn)*protocol["parameter_scales"])),
                     "noise_jacobian_max_error":float(np.max(np.abs(noise_j-nn))),
                     "inverse_residual":field.max_visited_inverse_residual})
    return rows


def domain_checks(protocol):
    corners=np.array(list(itertools.product(*zip(STATE_LOW,STATE_HIGH))),dtype=np.float64)
    initial=np.stack([np.roll(corners,cell,axis=0) for cell in range(4)],axis=1).reshape(16,16)
    rows=[]
    for graph in protocol["graphs"]:
        for theta_raw in protocol["domain_thetas"]:
            theta=np.array(theta_raw,dtype=np.float64)
            for amplitude in protocol["domain_noise_amplitudes"]:
                noise=amplitude*np.array([1.,-1.,1.,-1.])
                field=SmoothNoisyFlow(graph["matrix"],noise)
                state=initial.copy()
                digest=hashlib.sha256()
                low=np.full(4,np.inf)
                high=np.full(4,-np.inf)
                checks=0
                for _ in range(protocol["domain_steps"]):
                    state,_,_,stages=field.step(state,theta,drive=np.array(protocol["drive"]))
                    for stage in stages:
                        grouped=stage.reshape(-1,4)
                        low=np.minimum(low,grouped.min(axis=0))
                        high=np.maximum(high,grouped.max(axis=0))
                        digest.update(stage.tobytes())
                        checks+=len(stage)
                rows.append({"graph":graph["name"],"theta":theta.tolist(),"noise_amplitude":amplitude,
                             "batch_trajectories":len(initial),"steps_each":protocol["domain_steps"],
                             "stage_state_vectors_checked":checks,"stage_bytes_sha256":digest.hexdigest(),
                             "state_component_min":low.tolist(),"state_component_max":high.tolist(),
                             "all_stages_in_domain":bool(np.all(low>=STATE_LOW) and np.all(high<=STATE_HIGH)),
                             "inverse_evaluations":field.inverse_evaluations,
                             "maximum_inverse_residual":field.max_visited_inverse_residual,
                             "maximum_decoded_output":field.max_visited_decoded_output})
    return rows


def trajectory(field,initial,theta,protocol,derivatives=False):
    state=initial.copy()
    tangent=np.eye(state.size)
    parameters=np.zeros((state.size,4))
    for _ in range(protocol["trajectory_steps"]):
        state,a,b,_=field.step(state,theta,drive=np.array(protocol["drive"]),derivatives=derivatives)
        if derivatives:
            tangent=a@tangent
            parameters=a@parameters+b
    loss=float(field.terminal_loss(state,theta))
    if derivatives:
        gy,gp=field.terminal_derivatives(state,theta)
        return loss,gy@tangent,gy@parameters+gp,state
    return np.array(loss)


def trajectory_checks(protocol):
    rows=[]
    initial=np.array(protocol["gradient_initial_state"],dtype=np.float64).ravel()
    theta=np.array(protocol["gradient_theta"],dtype=np.float64)
    for graph in protocol["graphs"]:
        for noise_raw in protocol["trajectory_noises"]:
            field=SmoothNoisyFlow(graph["matrix"],np.array(noise_raw))
            loss,gy,gp,terminal=trajectory(field,initial,theta,protocol,True)
            yn=difference(lambda y:trajectory(field,y,theta,protocol),initial,
                          np.full(initial.size,protocol["trajectory_state_step"]))
            pn=difference(lambda p:trajectory(field,initial,p,protocol),theta,
                          np.array(protocol["trajectory_parameter_steps"]))
            rows.append({"graph":graph["name"],"noise":noise_raw,"terminal_loss":loss,
                         "terminal_state":terminal.tolist(),"state_gradient":gy.tolist(),
                         "parameter_gradient":gp.tolist(),"state_difference_gradient":yn.tolist(),
                         "parameter_difference_gradient":pn.tolist(),
                         "state_gradient_max_error":float(np.max(np.abs(gy-yn))),
                         "parameter_scaled_gradient_max_error":float(np.max(np.abs(gp-pn)*protocol["parameter_scales"])),
                         "inverse_residual":field.max_visited_inverse_residual})
    return rows


def core_equivalence(protocol):
    rows=[]
    state=np.array(protocol["core_initial_state"],dtype=np.float64).ravel()
    for graph in protocol["graphs"]:
        original=AugmentedFlow(graph["matrix"])
        smooth=SmoothNoisyFlow(graph["matrix"])
        theta=np.array(protocol["gradient_theta"],dtype=np.float64)
        v0,j0,p0=original.local_derivatives(state,theta,np.array(protocol["drive"]))
        v1,j1,p1=smooth.local_derivatives(state,theta,np.array(protocol["drive"]))
        rows.append({"graph":graph["name"],"rhs_max_error":float(np.max(np.abs(v0-v1))),
                     "state_jacobian_max_error":float(np.max(np.abs(j0-j1))),
                     "parameter_scaled_jacobian_max_error":float(np.max(np.abs(p0-p1)*protocol["parameter_scales"]))})
    return rows


def run(protocol,checkpoint):
    started=time.perf_counter()
    for relative,digest in protocol["source_sha256"].items():
        if sha(ROOT/relative)!=digest:
            raise ValueError("frozen source mismatch: "+relative)
    scalar=scalar_checks(protocol)
    checkpoint("scalar",scalar)
    local=local_checks(protocol)
    checkpoint("local_derivatives",local)
    domain=domain_checks(protocol)
    checkpoint("domain",domain)
    trajectories=trajectory_checks(protocol)
    checkpoint("trajectory_gradients",trajectories)
    core=core_equivalence(protocol)
    checkpoint("core_equivalence",core)
    limits=protocol["budgets"]
    checks={
        "scalar_projection_range_slopes_and_joins":all(r["value_range"] and r["slope_range"] and r["join_slopes_match"] for r in scalar),
        "projection_bias":all(r["hard_projection_difference"]<=r["half_width"]+limits["roundoff_slack"] for r in scalar),
        "independent_inverse":all(r["inverse_oracle_max_error"]<=limits["inverse_error"] for r in scalar),
        "core_identity":all(r["core_projection_bit_identity"] and r["core_inverse_max_error"]<=limits["inverse_error"] for r in scalar),
        "local_state_gradients":all(r["state_jacobian_max_error"]<=limits["local_derivative"] for r in local),
        "local_parameter_gradients":all(r["parameter_scaled_jacobian_max_error"]<=limits["local_derivative"] for r in local),
        "local_noise_gradients":all(r["noise_jacobian_max_error"]<=limits["local_derivative"] for r in local),
        "all_noisy_internal_stages_in_domain":all(r["all_stages_in_domain"] for r in domain),
        "full_trajectory_state_gradients":all(r["state_gradient_max_error"]<=limits["trajectory_derivative"] for r in trajectories),
        "full_trajectory_parameter_gradients":all(r["parameter_scaled_gradient_max_error"]<=limits["trajectory_derivative"] for r in trajectories),
        "core_value_and_derivative_equivalence":all(max(r["rhs_max_error"],r["state_jacobian_max_error"],r["parameter_scaled_jacobian_max_error"])<=limits["core_equivalence"] for r in core),
    }
    return {"schema":"hcsn-c1-saturating-receiver-probe-v1","status":"pass" if all(checks.values()) else "quality_fail",
            "checks":checks,"source_manifest":source_manifest(),"protocol_sha256":sha(Path(__file__).with_name("smooth_receiver_protocol_v1.json")),
            "probe_sha256":sha(__file__),"scalar":scalar,"local_derivatives":local,"domain":domain,
            "trajectory_gradients":trajectories,"core_equivalence":core,"seconds":time.perf_counter()-started,
            "scope":"Finite numerical checks; rational bounds and ideal/finite-inverse static conclusions are separate. No task learning or speed comparison."}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh output required")
    progress=args.output.with_suffix(".progress.jsonl")
    with progress.open("x"):
        pass
    def checkpoint(name,content):
        with progress.open("a") as stream:
            stream.write(json.dumps({"stage":name,"result":content},allow_nan=False)+"\n")
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"stage":name,"records":len(content)}),flush=True)
    protocol=json.loads(Path(__file__).with_name("smooth_receiver_protocol_v1.json").read_text())
    try:
        result=run(protocol,checkpoint)
    except Exception as exc:
        result={"schema":"hcsn-c1-saturating-receiver-probe-v1","status":"execution_fail",
                "error":str(exc),"traceback":traceback.format_exc(),"probe_sha256":sha(__file__)}
    result["progress_sha256"]=sha(progress)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:result.get(k) for k in ("status","checks","seconds","error")},indent=2))
    if result["status"]!="pass":
        raise SystemExit(1)


if __name__=="__main__":
    main()
