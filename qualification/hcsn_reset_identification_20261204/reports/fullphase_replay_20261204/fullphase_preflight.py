"""Actual Torch checks and synthetic workload timing; no dataset labels.

CPU full checks include FP64 price tables and end-to-end directional finite
differences. Each GPU job repeats actual-device FP32 price checks, FP64/FP32
canonical checks, all-model finite gradients, and synthetic budget measurement.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback

import numpy as np
import torch
from torch.nn import functional as F

import operators as op


def sync(device):
    if device=='cuda':torch.cuda.synchronize()


def digest(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def pair_gradient(value,drive):
    return torch.stack([torch.autograd.grad(value[...,j].sum(),drive,retain_graph=True)[0] for j in range(2)],dim=-1)


def operator_checks(fixture,device):
    results={}
    for dtype,label in [(torch.float64,'float64'),(torch.float32,'float32')]:
        row={};coeff_key='native_coeff64' if dtype==torch.float64 else 'native_coeff32'
        inverse_key='inverse_coeff64' if dtype==torch.float64 else 'inverse_coeff32'
        if coeff_key in fixture:
            coeff=torch.as_tensor(fixture[coeff_key],device=device,dtype=dtype)
            inverse=torch.as_tensor(fixture[inverse_key],device=device,dtype=dtype)
            x=torch.tensor(fixture['native_x'],device=device,dtype=dtype,requires_grad=True)
            a,l=op.native_prices(x,coeff)
            da,=torch.autograd.grad(a.sum(),x,retain_graph=True)
            dl,=torch.autograd.grad(l.sum(),x)
            got=torch.stack((a,l,da,dl),dim=1).detach().cpu().numpy()
            gold=fixture['native_gold']
            value_error=float(abs(got[:,:2]-gold[:,:2]).max());derivative_error=float(abs(got[:,2:]-gold[:,2:]).max())
            assert value_error<(1e-11 if dtype==torch.float64 else 2e-6)
            assert derivative_error<(2e-8 if dtype==torch.float64 else 2e-5)
            z=torch.tensor(fixture['inverse_z'],device=device,dtype=dtype,requires_grad=True)
            f=op.inverse_price(z,inverse);df,=torch.autograd.grad(f.sum(),z)
            got=torch.stack((f,df),dim=1).detach().cpu().numpy()
            gold=fixture['inverse_gold']/op.R
            inverse_value_error=float(abs(got[:,0]-gold[:,0]).max());inverse_derivative_error=float(abs(got[:,1]-gold[:,1]).max())
            assert inverse_value_error<(1e-8 if dtype==torch.float64 else 2e-6)
            assert inverse_derivative_error<(2e-7 if dtype==torch.float64 else 2e-5)
            row['native_price']=dict(value_max_error=value_error,derivative_max_error=derivative_error)
            row['inverse_price_normalized']=dict(value_max_error=inverse_value_error,derivative_max_error=inverse_derivative_error)
        else:
            coeff=inverse=None
            row['price_scope']='FP64 table check performed in full CPU preflight; this GPU fixture stores actual FP32 tables only'
        state=torch.as_tensor(fixture['state'],device=device,dtype=dtype)
        for suffix,duration in [('long',op.TOKEN_DURATION),('short',.2)]:
            drive=torch.tensor(fixture['drive'],device=device,dtype=dtype,requires_grad=True)
            p,q=op.advance(state[:,0],state[:,1],drive,duration)
            value=op.exact_embedding(p,q);slope=pair_gradient(value,drive)
            got=value.detach().cpu().numpy();grad=slope.detach().cpu().numpy()
            error=float(abs(got-fixture['exact_'+suffix]).max());gradient_error=float(abs(grad-fixture['exact_d_'+suffix]).max())
            assert torch.isfinite(slope).all()
            assert error<(1e-10 if dtype==torch.float64 else 2e-6)
            assert gradient_error<(1e-8 if dtype==torch.float64 else 2e-5)
            hp,hq=op.advance(state[:,0],state[:,1],drive,duration/2)
            hp,hq=op.advance(hp,hq,drive,duration/2)
            semigroup_error=float((op.exact_embedding(hp,hq)-value).abs().max().item())
            assert semigroup_error<(1e-11 if dtype==torch.float64 else 2e-6)
            rec=dict(value_max_error=error,drive_gradient_max_error=gradient_error,
                     whole_vs_two_half_steps_error=semigroup_error,critical_drive_gradients_finite=True)
            if inverse is not None:
                price_value=op.exact_embedding(p,q,inverse);price_slope=pair_gradient(price_value,drive)
                price_error=float(abs(price_value.detach().cpu().numpy()-fixture['price_'+suffix]).max())
                price_gradient_error=float(abs(price_slope.detach().cpu().numpy()-fixture['price_d_'+suffix]).max())
                assert torch.isfinite(price_slope).all()
                assert price_error<(1e-10 if dtype==torch.float64 else 2e-6)
                assert price_gradient_error<(1e-8 if dtype==torch.float64 else 2e-5)
                rec['price_value_max_error']=price_error;rec['price_drive_gradient_max_error']=price_gradient_error
            row[suffix]=rec
        if coeff is not None:
            phase=torch.as_tensor(fixture['phase'],device=device,dtype=dtype)
            drive=torch.as_tensor(fixture['drive'],device=device,dtype=dtype)
            for native,key in [(False,'plain_rk4_23'),(True,'native_rk4_23')]:
                value=op.rk4(phase,drive,23,coeff if native else None)
                error=float(abs(value.detach().cpu().numpy()-fixture[key]).max())
                assert error<(1e-10 if dtype==torch.float64 else 2e-5)
                row[key]=dict(phase_error_against_independent_numpy_same_scheme=error)
        results[label]=row
    return results


def model_checks(fixture,device,full):
    dtype=torch.float64 if full else torch.float32
    suffix='64' if full else '32'
    native=torch.as_tensor(fixture['native_coeff'+suffix],dtype=dtype)
    inverse=torch.as_tensor(fixture['inverse_coeff'+suffix],dtype=dtype)
    x=torch.linspace(-1,1,64,device=device,dtype=dtype).reshape(4,8,2)
    y=torch.tensor([0,3,6,9],device=device)
    results={};circle_hashes={};rnn_weights={};initial_logits={}
    for arm in op.ARMS:
        model=op.make(arm,65091,native,inverse,device,dtype)
        params=list(model.parameters())
        initial_logits[arm]=model(x).detach().cpu().numpy()
        loss=F.cross_entropy(model(x),y)
        gradients=torch.autograd.grad(loss,params)
        assert all(torch.isfinite(g).all() for g in gradients)
        norm=float(torch.sqrt(sum(g.square().sum() for g in gradients)).item())
        assert norm>0
        if not arm.startswith('tanh_'):
            circle_hashes[arm]=digest(np.concatenate([p.detach().cpu().numpy().ravel() for p in params]))
        else:
            rnn_weights[arm]={name:digest(p.detach().cpu().numpy()) for name,p in model.named_parameters() if name!='state_bias'}
        record=dict(loss=float(loss.item()),gradient_norm=norm,parameter_count=sum(p.numel() for p in params),gradient_finite=True)
        if full:
            rng=np.random.default_rng(65101)
            raw=rng.normal(size=sum(p.numel() for p in params));raw/=np.linalg.norm(raw)
            directions=[];offset=0
            for p in params:
                directions.append(torch.as_tensor(raw[offset:offset+p.numel()].reshape(tuple(p.shape)),device=device,dtype=dtype))
                offset+=p.numel()
            tangent=float(sum((g*d).sum() for g,d in zip(gradients,directions)).item())
            saved=[p.detach().clone() for p in params];values=[]
            with torch.no_grad():
                for sign in (1,-1):
                    for p,old,d in zip(params,saved,directions):p.copy_(old+sign*1e-6*d)
                    values.append(float(F.cross_entropy(model(x),y).item()))
                for p,old in zip(params,saved):p.copy_(old)
            error=abs((values[0]-values[1])/2e-6-tangent)
            assert error<1e-7, (arm,error)
            record['directional_finite_difference_error']=error
        for p,g in zip(params,gradients):p.grad=g.detach().clone()
        torch.optim.Adam(model.parameters(),lr=.003).step()
        assert all(torch.isfinite(p).all() for p in params)
        record['adam_smoke_finite']=True
        results[arm]=record
    assert len(set(circle_hashes.values()))==1
    assert rnn_weights['tanh_tied_bias']==rnn_weights['tanh_full_bias']
    rnn_error=float(abs(initial_logits['tanh_tied_bias']-initial_logits['tanh_full_bias']).max())
    assert rnn_error==0
    return dict(rows=results,circle_parameter_sha256=circle_hashes,rnn_common_weight_sha256=rnn_weights,
                tied_vs_full_bias_initial_logits_difference=rnn_error)


def synthetic_timing(fixture,device):
    """No dataset rows/labels: fixed synthetic inputs and dummy class indices."""
    rng=np.random.default_rng(65107)
    x=torch.as_tensor(rng.normal(size=(192,8,2)).astype(np.float32),device=device)
    y=torch.arange(192,device=device)%10
    test=torch.as_tensor(rng.normal(size=(512,8,2)).astype(np.float32),device=device)
    native=torch.as_tensor(fixture['native_coeff32']);inverse=torch.as_tensor(fixture['inverse_coeff32'])
    rows=[]
    for arm in op.ARMS:
        model=op.make(arm,65109,native,inverse,device)
        optimizer=torch.optim.Adam(model.parameters(),lr=.003)
        times=[]
        for i in range(5):
            sync(device);begin=time.perf_counter()
            optimizer.zero_grad(set_to_none=True)
            loss=F.cross_entropy(model(x),y);loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
            optimizer.step();sync(device)
            if i>=2:times.append(time.perf_counter()-begin)
            assert torch.isfinite(loss)
        with torch.no_grad():
            model(test);sync(device);begin=time.perf_counter()
            value=model(test);sync(device)
            inference_seconds=time.perf_counter()-begin
            assert torch.isfinite(value).all()
        # 6 validation checkpoints (ceil750/512=2), final test (7 blocks), and
        # double-cost half-step validation/test for the two RK4 models.
        eval_blocks=19+(18 if arm in ('plain_RK4','additive_native_RK4') else 0)
        predicted=128*max(times)+eval_blocks*inference_seconds
        rows.append(dict(arm=arm,warmup_updates=2,timed_update_seconds=times,
                         inference_512_seconds=inference_seconds,estimated_128_update_plus_evaluation_seconds=predicted))
    raw=sum(r['estimated_128_update_plus_evaluation_seconds'] for r in rows)
    return dict(device=device,synthetic_only=True,dataset_labels_read=False,rows=rows,
                raw_estimate_seconds=raw,safety_multiplier=2.,fixed_shared_reserve_seconds=60.,
                conservative_total_seconds=2*raw+60.,fits_600_seconds=2*raw+60.<600.,
                note='Synthetic timing estimate, not a deterministic runtime bound. CPU estimate is not evidence of GPU runtime.')


def run_checks(fixture,device,full=True,timing=True):
    begin=time.perf_counter()
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision('highest')
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    if device=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA requested but unavailable; no CPU fallback')
    a=torch.arange(1024,device=device,dtype=torch.float32).reshape(32,32)
    product=float((a@a.T)[0,0].item());assert product==10416
    report=dict(schema='hcsn-fullphase-torch-preflight-v1',device=device,actual_matrix_product=product,
                accelerator=torch.cuda.get_device_name(0) if device=='cuda' else platform.processor(),
                torch=str(torch.__version__),python=platform.python_version(),numpy=np.__version__,full_cpu_contract=full,
                source_sha256={name:hashlib.sha256(Path(path).read_bytes()).hexdigest() for name,path in [('preflight',__file__),('operators',op.__file__)] if not path.startswith('<frozen:')})
    report['operators']=operator_checks(fixture,device)
    report['models']=model_checks(fixture,device,full)
    if timing:report['synthetic_budget']=synthetic_timing(fixture,device)
    sync(device);report['elapsed_seconds']=time.perf_counter()-begin;report['all_numeric_checks_pass']=True
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--fixture',type=Path,default=Path(__file__).with_name('torch_math_fixture.npz'))
    parser.add_argument('--device',choices=('cpu','cuda'),default='cpu')
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('torch_cpu_preflight.json'))
    parser.add_argument('--no-timing',action='store_true')
    args=parser.parse_args()
    loaded=np.load(args.fixture,allow_pickle=False);fixture={k:loaded[k] for k in loaded.files}
    try:result=run_checks(fixture,args.device,full='native_coeff64' in fixture,timing=not args.no_timing)
    except Exception as error:
        result=dict(all_numeric_checks_pass=False,error_type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        args.output.write_text(json.dumps(result,indent=2)+'\n');raise
    result['fixture_sha256']=hashlib.sha256(args.fixture.read_bytes()).hexdigest()
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,indent=2))
