"""Synthetic all-network parity checks; no task training/data import."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
import torch

import neuron_fast

base = neuron_fast.base
HERE = Path(__file__).resolve().parent


def load_numpy_oracle():
    path = HERE/'upstream/numpy_oracle.py'
    manifest = json.loads((HERE/'UPSTREAM_MANIFEST.json').read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != manifest['files']['upstream/numpy_oracle.py']['sha256']:
        raise RuntimeError('Changed pinned independent NumPy oracle')
    spec = importlib.util.spec_from_file_location('_fast_age_dense_numpy_oracle',path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def float_error(a,b):
    return float(torch.max(torch.abs(a.detach().double()-b.detach().double())).cpu())


def paired(spec,seed,dtype,device):
    kwargs = dict(arm=spec['arm'],dtype=dtype,device=device,
                  spacing=spec['spacing'],age_cells=spec['ages'])
    original = base.Network(seed=seed,**kwargs)
    fast = neuron_fast.Network(seed=seed+1,**kwargs)
    fast.load_state_dict(original.state_dict(),strict=True)
    if list(original.state_dict()) != list(fast.state_dict()):
        raise AssertionError('Fast Network changed the state_dict schema')
    if original.parameter_count != 166 or fast.parameter_count != 166:
        raise AssertionError('Parameter count changed')
    return original,fast


def fields_to_compare(arm):
    keys = ['logits','features','boundary','contract_cost']
    if arm != 'memory':
        keys += ['active','age','escape','event_count']
    return keys


def gradient_case(spec,seed,dtype,device,rng):
    original,fast = paired(spec,seed,dtype,device)
    array = rng.normal(0,.7,(spec['batch'],spec['steps'],5))
    xo = torch.tensor(array,dtype=dtype,device=device,requires_grad=True)
    xf = torch.tensor(array,dtype=dtype,device=device,requires_grad=True)
    old = original(xo,diagnostics=True)
    new = fast(xf,diagnostics=True)
    cot = torch.tensor(rng.normal(size=old['logits'].shape),dtype=dtype,device=device)
    objective_old = (old['logits']*cot).sum()/spec['batch']
    objective_new = (new['logits']*cot).sum()/spec['batch']
    if spec['arm'] != 'memory':
        for name,scale in (('active',.03),('age',.05),('escape',.01)):
            direction = torch.tensor(rng.normal(size=old[name].shape),dtype=dtype,device=device)
            objective_old = objective_old+scale*(old[name]*direction).sum()/spec['batch']
            objective_new = objective_new+scale*(new[name]*direction).sum()/spec['batch']
    gradients_old = torch.autograd.grad(objective_old,tuple(original.parameters())+(xo,))
    gradients_new = torch.autograd.grad(objective_new,tuple(fast.parameters())+(xf,))
    names = [name for name,_ in original.named_parameters()]+['all_inputs']
    gradients = []
    for name,a,b in zip(names,gradients_old,gradients_new):
        difference = a.detach().double()-b.detach().double()
        reference_norm = float(torch.linalg.vector_norm(a.detach().double()).cpu())
        gradients.append({'name':name,'shape':list(a.shape),'entries':a.numel(),
            'maximum_absolute_error':float(torch.max(abs(difference)).cpu()),
            'relative_l2_error':float(torch.linalg.vector_norm(difference).cpu())/max(reference_norm,1e-12),
            'reference_l2_norm':reference_norm,
            'finite':bool(torch.isfinite(a).all() and torch.isfinite(b).all())})
    # Only logits here: lower-law diagnostic cotangents would intentionally
    # retain input gradients even after cutting lower-to-upper links.
    cut_x = xf.detach().clone().requires_grad_(True)
    cut_logits = fast(cut_x,cut=True)
    cut_gradient = torch.autograd.grad(cut_logits.sum(),cut_x)[0]
    result = dict(spec=spec,dtype=str(dtype),device=str(device),parameters=fast.parameter_count,
        forward_errors={key:float_error(old[key],new[key]) for key in fields_to_compare(spec['arm'])},
        gradients=gradients,cut_input_gradient=float(torch.max(abs(cut_gradient)).cpu()),
        cut_batch_logit_spread=float(torch.max(cut_logits.max(0).values-cut_logits.min(0).values).detach().cpu()))
    if spec['arm'] != 'memory':
        result['maximum_rebase_mass_discrepancy'] = float(new['maximum_rebase_mass_discrepancy'].detach().cpu())
        result['maximum_rebase_weighted_discrepancy'] = float(new['maximum_rebase_weighted_discrepancy'].detach().cpu())
    return result


def primitive_checks(rng,device):
    spec=dict(arm='qvi',spacing=.05,ages=8,batch=2,steps=1)
    original,fast=paired(spec,202612081503,torch.float64,device)
    combined=torch.tensor(rng.uniform(size=(2,8,original.grid+original.ages)),dtype=torch.float64,device=device)
    combined=combined/combined.sum(-1,keepdim=True)
    active,age=combined[...,:original.grid],combined[...,original.grid:]
    b=torch.tensor(rng.uniform(-.4,-.1,(2,8)),dtype=torch.float64,device=device)
    bdot=torch.tensor(rng.uniform(-.5,.5,(2,8)),dtype=torch.float64,device=device)
    escape=torch.zeros((2,8),dtype=torch.float64,device=device)
    oa,_,oe,oh=original.law_step(active,age,escape,b,bdot)
    fa,fe,fh=fast._law_step_release(active,escape,b,bdot,age[...,0])
    amplitude,call_age,risk_age=original.local_fields(b)
    amp,I,U,R=fast._local_age_coefficients(b)
    M=age.sum(-1);W=(age*original.wait).sum(-1)
    call_old=active@original.active_call+(age*call_age).sum(-1)
    call_new=active@fast.active_call+(U*W-I*M)/fast.call_scale
    risk_old=amplitude*(active@original.active_psi)+(age*risk_age).sum(-1)
    risk_new=amp*(active@fast.active_psi)+R*W
    zeros=torch.zeros_like(active)
    injected,_,_=fast._law_step_release(zeros,escape,b,bdot,torch.ones_like(b))
    mean=(injected*(b[...,None]+fast.dt*bdot[...,None]+fast.centers)).sum(-1)
    return dict(active_update_error=float_error(oa,fa),escape_update_error=float_error(oe,fe),
        hit_update_error=float_error(oh,fh),call_observation_error=float_error(call_old,call_new),
        risk_observation_error=float_error(risk_old,risk_new),
        physical_reset_mean_error=float(torch.max(abs(mean-base.RESET)).cpu()))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--device',default='auto',choices=('auto','cpu','cuda'))
    parser.add_argument('--profile',action='store_true')
    args=parser.parse_args()
    device=('cuda' if torch.cuda.is_available() else 'cpu') if args.device=='auto' else args.device
    if device=='cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA qualification requested but no CUDA device is available')
    began=time.perf_counter()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if device=='cuda':
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
    protocol=json.loads((HERE/'PROTOCOL.json').read_text())
    q=protocol['torch_qualification']
    rng=np.random.default_rng(q['seed'])
    gradients=[]
    for index,spec in enumerate(q['full_gradient_cases']):
        gradients.append(gradient_case(spec,q['seed']+index,torch.float64,device,rng))
        print(json.dumps({'completed_gradient_case':index,'spec':spec}),flush=True)
    samebatch=gradient_case(q['fp32_samebatch_gradient'],q['seed']+10,torch.float32,device,rng)
    print(json.dumps({'completed_samebatch_gradient':q['fp32_samebatch_gradient']}),flush=True)
    primitives=primitive_checks(rng,device)
    short=[]
    for length in q['extra_short_lengths']:
        spec=dict(arm='qvi',spacing=.05,ages=8,batch=2,steps=length)
        original,fast=paired(spec,q['seed']+20,torch.float64,device)
        inputs=torch.tensor(rng.normal(0,.7,(2,length,5)),dtype=torch.float64,device=device)
        with torch.no_grad():
            old=original(inputs,diagnostics=True);new=fast(inputs,diagnostics=True)
        short.append({'steps':length,'errors':{key:float_error(old[key],new[key]) for key in fields_to_compare('qvi')}})
    independent=load_numpy_oracle()
    oracle_checks=[]
    for arm in q['independent_numpy_oracle']['arms']:
        spec=dict(arm=arm,spacing=.05,ages=8,batch=2,steps=17)
        _,fast=paired(spec,q['seed']+30,torch.float64,device)
        data=rng.normal(0,.7,(2,17,5))
        parameters={name:p.detach().cpu().numpy() for name,p in fast.named_parameters()}
        reference=independent.forward(parameters,data,arm)
        with torch.no_grad():
            actual=fast(torch.tensor(data,dtype=torch.float64,device=device),diagnostics=True)
        oracle_checks.append({'arm':arm,'errors':{key:float(np.max(abs(actual[key].detach().cpu().numpy()-reference[key])))
                             for key in fields_to_compare(arm)}})
    spec=q['fp32_long'];original,fast=paired(spec,q['seed']+40,torch.float32,device)
    data=torch.tensor(rng.normal(0,.7,(spec['batch'],spec['steps'],5)),dtype=torch.float32,device=device)
    with torch.no_grad():
        old=original(data,diagnostics=True);new=fast(data,diagnostics=True)
    long=dict(spec=spec,errors={key:float_error(old[key],new[key]) for key in fields_to_compare('qvi')},
        original_mass_error=float(old['maximum_mass_error'].cpu()),
        fast_observer_mass_error=float(new['maximum_mass_error'].cpu()),
        fast_final_true_mass_error=float(new['final_true_mass_error'].cpu()),
        minimum_probability=float(new['minimum_probability'].cpu()),
        rebase_mass_discrepancy=float(new['maximum_rebase_mass_discrepancy'].cpu()),
        rebase_weighted_discrepancy=float(new['maximum_rebase_weighted_discrepancy'].cpu()))
    print(json.dumps({'completed_fp32_long':long}),flush=True)
    gates={
        'float64_forward':max(v for x in gradients for v in x['forward_errors'].values())<q['float64_forward_absolute_gate'],
        'float64_all_gradients':all(x['finite'] and x['maximum_absolute_error']<q['float64_all_gradient_absolute_gate'] for row in gradients for x in row['gradients']),
        'short_queue_end_frames':max(v for row in short for v in row['errors'].values())<q['float64_forward_absolute_gate'],
        'independent_numpy_oracle':max(v for row in oracle_checks for v in row['errors'].values())<q['float64_forward_absolute_gate'],
        'active_and_reset_primitives':max(primitives.values())<q['float64_forward_absolute_gate'],
        'fp32_samebatch_forward':max(samebatch['forward_errors'].values())<q['fp32_long_field_absolute_gate'],
        'fp32_samebatch_gradients':all(x['finite'] and x['maximum_absolute_error']<q['float32_samebatch_gradient_absolute_gate'] and x['relative_l2_error']<q['float32_samebatch_gradient_relative_l2_gate'] for x in samebatch['gradients']),
        'fp32_long_fields':max(long['errors'].values())<q['fp32_long_field_absolute_gate'],
        'fp32_mass':max(long['original_mass_error'],long['fast_observer_mass_error'],long['fast_final_true_mass_error'])<q['fp32_mass_gate'],
        'fp32_positivity':long['minimum_probability']>=q['fp32_minimum_probability_gate'],
        'cut_input_gradient':all(x['cut_input_gradient']==0 for x in gradients+[samebatch])}
    report={'status':'PASS' if all(gates.values()) else 'FAILED','qualification_gates':gates,
        'scope':protocol['scope'],'runtime':{'python':platform.python_version(),'torch':torch.__version__,
            'device':device,'device_name':torch.cuda.get_device_name(0) if device=='cuda' else platform.processor()},
        'all_parameter_and_input_gradient_checks':gradients,'fp32_samebatch_gradient':samebatch,
        'primitive_checks':primitives,'short_end_frame_checks':short,
        'independent_numpy_oracle':oracle_checks,'fp32_long':long,
        'elapsed_seconds_before_optional_profile':time.perf_counter()-began,
        'source_sha256':{name:hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                        for name in ('neuron_fast.py','qualify_cloud.py','PROTOCOL.json','UPSTREAM_MANIFEST.json')}}
    output=HERE/'cloud_results';output.mkdir(exist_ok=True)
    path=output/('QUALIFICATION.json' if all(gates.values()) else 'QUALIFICATION_FAILED.json')
    if path.exists():
        raise RuntimeError('Refusing to overwrite '+str(path))
    path.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'status':report['status'],'gates':gates,'runtime':report['runtime']}),flush=True)
    if not all(gates.values()):
        raise SystemExit(1)
    if args.profile:
        from profile_gpu import profile
        profile(device=device,protocol=protocol)


if __name__=='__main__':
    try:
        main()
    except Exception as error:
        directory=HERE/'cloud_results';directory.mkdir(exist_ok=True)
        failure=directory/'EXCEPTION.json'
        if failure.exists():failure=directory/('EXCEPTION_'+str(time.time_ns())+'.json')
        failure.write_text(json.dumps({'status':'EXCEPTION','type':type(error).__name__,
            'message':str(error),'traceback':traceback.format_exc(),
            'source_sha256':{name:hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                            for name in ('neuron_fast.py','qualify_cloud.py','profile_gpu.py','PROTOCOL.json')}},indent=2)+'\n')
        raise
