"""Cloud qualification before any task training; no benchmark test data read."""
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import torch

import neuron
import numpy_oracle

HERE=Path(__file__).resolve().parent


def load_qvi():
    path=HERE/"upstream/qvi_model.py"
    if not path.exists():
        path=HERE.parent/"new_free_boundary/model.py"
    spec=importlib.util.spec_from_file_location("_temporal_qvi_oracle",path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module,path


def flat_parameters(net):
    return torch.cat([p.detach().flatten() for p in net.parameters()])


def set_flat(net,flat):
    offset=0
    with torch.no_grad():
        for p in net.parameters():
            p.copy_(flat[offset:offset+p.numel()].reshape(p.shape))
            offset+=p.numel()


def directional_check(arm,rng):
    net=neuron.Network(arm,seed=96301,dtype=torch.float64)
    inputs=torch.tensor(rng.normal(0,.7,(3,20,5)),dtype=torch.float64,requires_grad=True)
    cot=torch.tensor(rng.normal(size=(3,10)),dtype=torch.float64)
    objective=(net(inputs)*cot).sum()
    gradients=torch.autograd.grad(objective,tuple(net.parameters())+(inputs,))
    gradient=torch.cat([g.flatten() for g in gradients[:-1]])
    original=flat_parameters(net)
    rows=[]
    for index in range(6):
        direction=torch.tensor(rng.normal(size=len(original)),dtype=torch.float64)
        direction/=torch.linalg.vector_norm(direction)
        exact=float(gradient@direction)
        for h in (1e-4,1e-5):
            with torch.no_grad():
                set_flat(net,original+h*direction); plus=float((net(inputs)*cot).sum())
                set_flat(net,original-h*direction); minus=float((net(inputs)*cot).sum())
                set_flat(net,original)
            fd=(plus-minus)/(2*h)
            rows.append(dict(direction=index,step=h,analytic=exact,finite_difference=fd,
                             absolute_error=abs(fd-exact),
                             relative_error=abs(fd-exact)/max(abs(exact),1e-10)))
    input_direction=torch.tensor(rng.normal(size=inputs.shape),dtype=torch.float64)
    input_direction/=torch.linalg.vector_norm(input_direction)
    exact=float((gradients[-1]*input_direction).sum())
    with torch.no_grad():
        h=1e-4
        fd=float(((net(inputs+h*input_direction)-net(inputs-h*input_direction))*cot).sum())/(2*h)
    input_row=dict(analytic=exact,finite_difference=fd,absolute_error=abs(fd-exact),
                   relative_error=abs(fd-exact)/max(abs(exact),1e-10))
    cut_logits=net(inputs,cut=True)
    cut_gradient=torch.autograd.grad(cut_logits.sum(),inputs)[0]
    return dict(arm=arm,parameters=net.parameter_count,parameter_directions=rows,
                input_direction=input_row,
                cut_logit_spread=float(torch.max(cut_logits.max(0).values-cut_logits.min(0).values)),
                cut_input_gradient=float(torch.max(torch.abs(cut_gradient))))


def main():
    began=time.perf_counter()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if torch.cuda.is_available():
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
    rng=np.random.default_rng(96302)
    rows=[directional_check(arm,rng) for arm in ("qvi","frozen","memory")]
    oracle_rows=[]
    for arm in ("qvi","frozen","memory"):
        candidate=neuron.Network(arm,seed=96311,dtype=torch.float64)
        trial=rng.normal(0,.7,(2,20,5))
        parameters={name:p.detach().numpy() for name,p in candidate.named_parameters()}
        independent=numpy_oracle.forward(parameters,trial,arm)
        actual=candidate(torch.tensor(trial,dtype=torch.float64),diagnostics=True)
        keys=["logits","features","boundary","contract_cost"]
        if arm!="memory":keys+=["active","age","escape","event_count"]
        errors={key:float(np.max(np.abs(actual[key].detach().numpy()-independent[key]))) for key in keys}
        oracle_rows.append(dict(arm=arm,field_maximum_errors=errors,maximum_error=max(errors.values())))
    qvi,qvi_path=load_qvi()
    net=neuron.Network("qvi",seed=96303)
    b=torch.linspace(neuron.BOUNDARY_LOW,neuron.BOUNDARY_HIGH,21,dtype=torch.float64)
    costs=net.contract_cost(b)
    boundary_error=0.
    for boundary,cost in zip(b.tolist(),costs.tolist()):
        sol=qvi.Solution(qvi.Contract(drift=neuron.DRIFT,volatility=neuron.VOLATILITY,
                         discount=neuron.DISCOUNT,reward_slope=neuron.REWARD,
                         reset_cost=cost,reset_level=neuron.RESET,delay=neuron.DELAY))
        boundary_error=max(boundary_error,abs(sol.boundary-boundary))
    # A pure release must retain physical first moment a after the wall moves.
    base_b=torch.linspace(-.42,-.08,8,dtype=torch.float64)[None,:]
    velocity=torch.linspace(-.5,.5,8,dtype=torch.float64)[None,:]
    p=torch.zeros((1,8,net.grid),dtype=torch.float64)
    age=torch.zeros((1,8,net.ages),dtype=torch.float64)
    age[:,:,0]=1.
    escaped=torch.zeros((1,8),dtype=torch.float64)
    released,_,_,_=net.law_step(p,age,escaped,base_b,velocity)
    physical_mean=(released*(base_b[...,None]+net.dt*velocity[...,None]+net.centers)).sum(-1)
    reset_mean_error=float(torch.max(torch.abs(physical_mean-neuron.RESET)))
    # The original erroneous old-wall injection is retained as a negative control.
    wrong=(net.reset_deposition(base_b)*(base_b[...,None]+net.dt*velocity[...,None]+net.centers)).sum(-1)
    wrong_reset_mean_error=float(torch.max(torch.abs(wrong-neuron.RESET)))
    sequence=torch.tensor(rng.normal(0,.7,(32,80,5)),dtype=torch.float64)
    reference=net(sequence,diagnostics=True)
    low=neuron.Network("qvi",seed=96303,dtype=torch.float32)
    low.load_state_dict({k:v.to(torch.float32) if v.is_floating_point() else v for k,v in net.state_dict().items()})
    low_result=low(sequence.to(torch.float32),diagnostics=True)
    precision=dict(maximum_logit_error=float(torch.max(torch.abs(reference["logits"]-low_result["logits"].double()))),
                   reference_mass_error=float(reference["maximum_mass_error"]),
                   fp32_mass_error=float(low_result["maximum_mass_error"]),
                   reference_minimum_probability=float(reference["minimum_probability"]),
                   fp32_minimum_probability=float(low_result["minimum_probability"]),
                   maximum_escape=float(reference["escape"].max()),
                   total_events_mean=float(reference["event_count"].mean()),
                   argmax_disagreements=int((reference["logits"].argmax(-1)!=low_result["logits"].argmax(-1)).sum()))
    # Explicit finite-h refinement is separate from autograd correctness.
    refinement=[]
    with torch.no_grad():
        constant=sequence[:2,:8].repeat_interleave(10,dim=1)
        old=None
        for spacing,ages,factor in ((.05,8,1),(.025,32,4),(.0125,128,16)):
            fine=neuron.Network("qvi",seed=96303,spacing=spacing,age_cells=ages)
            for (_,target),(_,source) in zip(fine.named_parameters(),net.named_parameters()):
                target.copy_(source)
            fine_result=fine(constant.repeat_interleave(factor,dim=1),diagnostics=True)
            row=dict(spacing=spacing,dt=fine.dt,steps=constant.shape[1]*factor,
                     mass_error=float(fine_result["maximum_mass_error"]),
                     maximum_escape=float(fine_result["escape"].max()),
                     mean_events=float(fine_result["event_count"].mean()),
                     boundary=fine_result["boundary"].tolist(),
                     logits=fine_result["logits"].tolist())
            if old is not None:
                row["logit_change_from_coarser"]=float(torch.max(torch.abs(fine_result["logits"]-old)))
            old=fine_result["logits"]
            refinement.append(row)
    device="cuda" if torch.cuda.is_available() else "cpu"
    bench=neuron.Network("qvi",seed=96303,dtype=torch.float32,device=device)
    bench_input=sequence.to(dtype=torch.float32,device=device)
    labels=torch.arange(32,device=device)%10
    if device=="cuda":torch.cuda.synchronize()
    start=time.perf_counter()
    loss=torch.nn.functional.cross_entropy(bench(bench_input),labels)
    loss.backward()
    if device=="cuda":torch.cuda.synchronize()
    execution_seconds=time.perf_counter()-start
    all_finite=all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in bench.parameters())
    passed=(boundary_error<1e-12 and reset_mean_error<1e-13 and wrong_reset_mean_error>1e-3
            and max(row["maximum_error"] for row in oracle_rows)<1e-12
            and precision["maximum_logit_error"]<1e-4 and precision["fp32_mass_error"]<1e-4
            and precision["fp32_minimum_probability"]>=-1e-7 and all_finite)
    for row in rows:
        passed &= (max(x["absolute_error"] for x in row["parameter_directions"])<2e-8
                   and row["input_direction"]["absolute_error"]<2e-8
                   and row["cut_logit_spread"]<1e-13 and row["cut_input_gradient"]==0.)
    result=dict(success=bool(passed),scope="Exact discrete BP and invariants; finite-volume approximation with continuum error and refinement reported separately",
                domain=neuron.constants(),directional_checks=rows,independent_dense_oracle=oracle_rows,
                optimal_boundary_inverse_error=boundary_error,reset_physical_mean_error=reset_mean_error,
                old_wall_reset_negative_control_error=wrong_reset_mean_error,precision=precision,
                refinement=refinement,runtime=dict(python=platform.python_version(),torch=torch.__version__,
                    device=device,device_name=torch.cuda.get_device_name(0) if device=="cuda" else platform.processor(),
                    float32_forward_backward_seconds_batch32_steps80=execution_seconds,
                    all_parameter_gradients_finite=all_finite),
                source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in (HERE/"neuron.py",HERE/"qualify.py",HERE/"numpy_oracle.py",qvi_path)},
                elapsed_seconds=time.perf_counter()-began)
    out=HERE/"qualification"
    out.mkdir(exist_ok=True)
    (out/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(dict(success=bool(passed),runtime=result["runtime"],precision=precision,
                         elapsed_seconds=result["elapsed_seconds"])),flush=True)
    if not passed:
        raise ArithmeticError("Temporal-network qualification failed; task training is forbidden")


if __name__=="__main__":
    main()
