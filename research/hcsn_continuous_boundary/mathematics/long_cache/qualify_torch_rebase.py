"""Cloud CPU qualification of the already implemented FIFO rebase.

No million-step autograd graph is built. Finite-horizon gradients are
checked against the original complete-age model; long runs use inference.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import time

import torch

import neuron_rebased

base=neuron_rebased.base
ROOT=Path(__file__).resolve().parent


def scalar(net,x,cotangent):
    return (net(x)*cotangent).sum()


def gradient_parity():
    records=[]
    generator=torch.Generator().manual_seed(20261208317)
    for dtype in [torch.float64,torch.float32]:
        for arm in ['qvi','frozen']:
            for length in [80,83]:
                direct=base.Network(arm,271,dtype=dtype)
                rebased=neuron_rebased.Network(arm,271,dtype=dtype)
                rebased.load_state_dict(direct.state_dict())
                x=(.4*torch.randn((2,length,5),generator=generator,dtype=dtype)).requires_grad_(True)
                cot=torch.randn((2,10),generator=generator,dtype=dtype)
                reference=direct(x);actual=rebased(x)
                gd=torch.autograd.grad((reference*cot).sum(),tuple(direct.parameters())+(x,))
                gr=torch.autograd.grad((actual*cot).sum(),tuple(rebased.parameters())+(x,))
                errors=[float((a-b).abs().max()) for a,b in zip(gd,gr)]
                tolerance=2e-10 if dtype==torch.float64 else 5e-5
                assert max(errors)<tolerance and float((reference-actual).abs().max())<tolerance
                records.append(dict(dtype=str(dtype),arm=arm,length=length,
                    forward_error=float((reference-actual).abs().max().detach()),
                    seven_parameter_arrays_plus_input_errors=errors,tolerance=tolerance))
    net=neuron_rebased.Network('qvi',577,dtype=torch.float64)
    x=(.4*torch.randn((1,83,5),generator=generator,dtype=torch.float64)).requires_grad_(True)
    cot=torch.randn((1,10),generator=generator,dtype=torch.float64)
    gradients=torch.autograd.grad(scalar(net,x,cot),tuple(net.parameters())+(x,))
    eps=1e-5;group_errors={};coordinate_count=0
    for (name,param),grad in zip(net.named_parameters(),gradients[:-1]):
        errors=[]
        with torch.no_grad():
            view=param.view(-1)
            for index in range(view.numel()):
                original=view[index].item()
                view[index]=original+eps;plus=float(scalar(net,x,cot))
                view[index]=original-eps;minus=float(scalar(net,x,cot))
                view[index]=original
                errors.append(abs((plus-minus)/(2*eps)-float(grad.view(-1)[index])))
                coordinate_count+=1
        group_errors[name]=max(errors)
    input_errors=[]
    for _ in range(4):
        direction=torch.randn(x.shape,generator=generator,dtype=x.dtype)
        direction/=direction.norm()
        analytic=float((gradients[-1]*direction).sum())
        with torch.no_grad():fd=float((scalar(net,x+eps*direction,cot)-scalar(net,x-eps*direction,cot))/(2*eps))
        input_errors.append(abs(fd-analytic))
    assert coordinate_count==166
    assert max(group_errors.values())<2e-8 and max(input_errors)<2e-8
    return dict(parity=records,coordinate_finite_difference=dict(epsilon=eps,
        coordinates=coordinate_count,per_group_max_error=group_errors,
        input_direction_errors=input_errors))


def long_forward():
    records=[]
    length=16000
    t=torch.arange(length,dtype=torch.float64)*base.DT
    signal=torch.stack((torch.sin(.13*t),torch.cos(.17*t),torch.sin(.23*t),
                        torch.cos(.31*t),torch.sin(.07*t)),dim=-1)[None]*.3
    for dtype in [torch.float64,torch.float32]:
        direct=base.Network('qvi',911,dtype=dtype)
        rebased=neuron_rebased.Network('qvi',911,dtype=dtype)
        rebased.load_state_dict(direct.state_dict())
        x=signal.to(dtype=dtype)
        tic=time.perf_counter()
        with torch.inference_mode():
            reference=direct(x,diagnostics=True)
        direct_time=time.perf_counter()-tic
        tic=time.perf_counter()
        with torch.inference_mode():
            actual=rebased(x,diagnostics=True)
        rebase_time=time.perf_counter()-tic
        errors={name:float((actual[name]-reference[name]).abs().max())
            for name in ['logits','features','boundary','active','age','escape','event_count']}
        tolerance=2e-9 if dtype==torch.float64 else 2e-3
        assert max(errors.values())<tolerance
        assert all(torch.isfinite(value).all() for value in actual.values() if isinstance(value,torch.Tensor))
        records.append(dict(dtype=str(dtype),steps=length,physical_horizon=length*base.DT,
            direct_seconds=direct_time,rebase_seconds=rebase_time,errors=errors,tolerance=tolerance,
            maximum_rebase_mass_discrepancy=float(actual['maximum_rebase_mass_discrepancy']),
            maximum_rebase_weighted_discrepancy=float(actual['maximum_rebase_weighted_discrepancy']),
            final_mass_observer_discrepancy=float(actual['final_mass_observer_discrepancy']),
            final_weighted_observer_discrepancy=float(actual['final_weighted_observer_discrepancy']),
            final_true_mass_error=float(actual['final_true_mass_error']),
            maximum_escape=float(actual['escape'].max()),rebase_count=actual['age_rebase_count']))
        print(json.dumps(dict(stage='long_forward',**records[-1])),flush=True)
    return records


def main():
    began=time.perf_counter()
    torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
    gradient=gradient_parity()
    (ROOT/'TORCH_REBASE_GRADIENT.json').write_text(json.dumps(gradient,indent=2)+'\n')
    print(json.dumps(dict(stage='gradient',coordinate=gradient['coordinate_finite_difference'])),flush=True)
    forward=long_forward()
    result=dict(schema='hcsn.existing-periodic-fifo-rebase-torch.v1',success=True,
        scope='Independent qualification of the existing unchanged rebased fast source, against the original full-age model. Not a newly claimed production repair; no long autograd graph.',
        device='cpu',torch=torch.__version__,python=platform.python_version(),
        gradients=gradient,long_forward=forward,runtime_seconds=time.perf_counter()-began,
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__),ROOT/'neuron_rebased.py',ROOT/'upstream/neuron.py']})
    (ROOT/'TORCH_REBASE_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(stage='complete',seconds=result['runtime_seconds'])),flush=True)


if __name__=='__main__':main()
