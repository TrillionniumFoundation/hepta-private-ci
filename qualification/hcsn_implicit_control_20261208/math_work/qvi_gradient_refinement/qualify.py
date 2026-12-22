"""Source-pinned adjoint refinement and native CUDA arithmetic qualification.

This task uses synthetic inputs only. Refinement is an empirical diagnostic,
not a proof of continuous-adjoint convergence or a task training experiment.
"""
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np
import torch

import neuron

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "fb9560c4d7d194a40c99e6728cd5a2f4c9161174c3db0b24dc0d76c30d8ac13c"
SEED = 96317
GRIDS = ((.05,8,1),(.025,32,4),(.0125,128,16),(.00625,512,64))


def flatten(groups):
    return np.concatenate([value.reshape(-1) for value in groups.values()])


def forward_adjoint(spacing,ages,factor,inputs,cotangent,device="cpu",dtype=torch.float64):
    started = time.perf_counter()
    network = neuron.Network("qvi",seed=SEED,spacing=spacing,age_cells=ages,device=device,dtype=dtype)
    data = torch.tensor(np.repeat(inputs,factor,axis=1),device=device,dtype=dtype,requires_grad=True)
    cot = torch.tensor(cotangent,device=device,dtype=dtype)
    output = network(data,diagnostics=True)
    loss = torch.sum(output["logits"]*cot)
    gradients = torch.autograd.grad(loss,tuple(network.parameters())+(data,))
    groups = {name:gradient.detach().cpu().double().numpy()
              for (name,_),gradient in zip(network.named_parameters(),gradients[:-1])}
    # The refined input repeats the same coarse value factor times. Sum its
    # adjoints to differentiate the same fixed piecewise-constant input.
    coarse_gradient = gradients[-1].reshape(len(inputs),inputs.shape[1],factor,5).sum(2)
    input_gradient = coarse_gradient.reshape(len(inputs),8,10,5).sum(2).detach().cpu().double().numpy()
    if device=="cuda":torch.cuda.synchronize()
    row = dict(spacing=spacing,dt=network.dt,steps=data.shape[1],device=device,dtype=str(dtype),
               objective=float(loss.detach()),elapsed_seconds=time.perf_counter()-started,
               maximum_mass_error=float(output["maximum_mass_error"].detach()),
               minimum_probability=float(output["minimum_probability"].detach()),
               maximum_escape=float(output["escape"].max().detach()),
               gradient_norm_by_group={key:float(np.linalg.norm(value)) for key,value in groups.items()},
               input_gradient_norm=float(np.linalg.norm(input_gradient)),
               all_gradients_finite=all(np.isfinite(value).all() for value in groups.values()) and bool(np.isfinite(input_gradient).all()))
    arrays = dict(logits=output["logits"].detach().cpu().double().numpy(),
                  boundary=output["boundary"].detach().cpu().double().numpy(),
                  input_gradient=input_gradient,**{"gradient_"+key:value for key,value in groups.items()})
    return row,arrays


def benchmark(arm,inputs,device="cuda"):
    network = neuron.Network(arm,seed=SEED,dtype=torch.float32,device=device)
    data = torch.tensor(inputs,device=device,dtype=torch.float32)
    target = torch.arange(len(inputs),device=device)%10
    times=[]
    for iteration in range(4):
        network.zero_grad(set_to_none=True)
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()
        began=time.perf_counter()
        loss=torch.nn.functional.cross_entropy(network(data),target)
        loss.backward()
        torch.cuda.synchronize()
        if iteration:
            times.append(dict(seconds=time.perf_counter()-began,
                              peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                              loss=float(loss.detach())))
    return dict(arm=arm,batch=len(inputs),steps=inputs.shape[1],parameters=network.parameter_count,
                warmup_iterations=1,measured_iterations=times,
                median_seconds=float(np.median([row["seconds"] for row in times])),
                scope="One forward/backward with no optimizer, kernel compilation, or training-quality comparison")


def main():
    started=time.perf_counter()
    if hashlib.sha256(Path(neuron.__file__).read_bytes()).hexdigest()!=SOURCE_SHA:
        raise RuntimeError("The sealed temporal neuron changed")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if not torch.cuda.is_available():
        raise RuntimeError("This separate native-GPU qualification requires a CUDA device")
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    rng=np.random.default_rng(SEED+1)
    # Eight fixed spatial feature blocks, ten base clock ticks per block.
    inputs=np.repeat(rng.normal(0,.7,(2,8,5)),10,axis=1)
    cotangent=rng.normal(size=(2,10))
    output=HERE/"results"
    output.mkdir(exist_ok=False)
    protocol=dict(schema="hcsn.qvi-adjoint-refinement.v1",seed=SEED,
                  grids=[dict(spacing=h,ages=m,input_repeat=f) for h,m,f in GRIDS],
                  physical_horizon=1.,input_blocks=8,base_ticks_per_block=10,batch=2,
                  synthetic_only=True,task_training=False,
                  convergence_claim="Observed finite-grid derivative differences only; no asserted theorem or order gate",
                  gpu_gates=dict(logit_absolute=2e-6,parameter_scaled=2e-5,input_scaled=2e-6,mass=1e-4,minimum=-1e-7),
                  neuron_sha256=SOURCE_SHA,
                  qualifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (output/"PROTOCOL.json").write_text(json.dumps(protocol,indent=2)+"\n")
    rows=[]
    arrays=[]
    for h,m,factor in GRIDS:
        row,values=forward_adjoint(h,m,factor,inputs,cotangent)
        if arrays:
            row["change_from_coarser_by_field"]={key:dict(maximum_absolute=float(np.max(abs(value-arrays[-1][key]))),
                  euclidean=float(np.linalg.norm(value-arrays[-1][key]))) for key,value in values.items()}
        np.savez_compressed(output/f"grid_{m}.npz",**values)
        arrays.append(values);rows.append(row)
        (output/"REFINEMENT_PROGRESS.json").write_text(json.dumps(rows,indent=2)+"\n")
        print(json.dumps(row),flush=True)
    gpu,gpu_arrays=forward_adjoint(.05,8,1,inputs,cotangent,device="cuda",dtype=torch.float32)
    np.savez_compressed(output/"native_gpu_fp32.npz",**gpu_arrays)
    differences={key:dict(maximum_absolute=float(np.max(abs(value-arrays[0][key]))),
                     maximum_scaled=float(np.max(abs(value-arrays[0][key])/np.maximum(1.,abs(arrays[0][key])))))
                 for key,value in gpu_arrays.items()}
    benchmark_inputs=np.repeat(rng.normal(0,.7,(256,8,5)),10,axis=1)
    timing=[benchmark(arm,benchmark_inputs) for arm in ("qvi","memory")]
    checks=dict(gpu_logit=differences["logits"]["maximum_absolute"]<2e-6,
                gpu_parameter=max(value["maximum_scaled"] for key,value in differences.items() if key.startswith("gradient_"))<2e-5,
                gpu_input=differences["input_gradient"]["maximum_scaled"]<2e-6,
                gpu_mass=gpu["maximum_mass_error"]<1e-4,
                gpu_positive=gpu["minimum_probability"]>=-1e-7,
                reference_mass=max(row["maximum_mass_error"] for row in rows)<1e-10,
                reference_positive=min(row["minimum_probability"] for row in rows)>=-1e-14,
                finite=all(row["all_gradients_finite"] for row in rows+[gpu]))
    result=dict(success=all(checks.values()),gates=checks,protocol=protocol,refinement=rows,
                native_gpu=gpu,gpu_vs_cpu_fp64=differences,benchmarks=timing,
                runtime=dict(python=platform.python_version(),torch=torch.__version__,
                             cuda=torch.version.cuda,device=torch.cuda.get_device_name(0),
                             capability=torch.cuda.get_device_capability(0)),
                elapsed_seconds=time.perf_counter()-started)
    (output/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(dict(success=result["success"],gates=checks,elapsed_seconds=result["elapsed_seconds"])),flush=True)
    if not result["success"]:raise ArithmeticError("Native-GPU qualification failed")


if __name__=="__main__":main()
