"""Offline Kaggle payload body; build.py appends frozen public data and entry().

All six encoders use BP, the same 1138 parameters, and the same fixed minibatches.
The native circular cell uses a declared C1 Hermite price approximation.
"""
import argparse
import base64
import hashlib
import io
import json
from math import exp, pi
from pathlib import Path
import platform
import time
import zlib

STARTED=time.perf_counter()
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

IMPORT_SECONDS=time.perf_counter()-STARTED
R,ALPHA,BETA=.8,.2,.4
I_CRIT=.28537425643360936
RATE_SCALE=1.1787339592588628
WIDTH,UPDATES,BATCH=24,128,192
SEEDS=(64003,64019,64037)
ARMS=('circle_native','circle_plain','circle_plain_rate','hard_phase','tanh_rnn','lif_surrogate')
CHECKPOINTS=(0,16,32,64,96,128)


def sync(device):
    if device=='cuda':
        torch.cuda.synchronize()


def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def price(x,coeff):
    p=(x*(1024/R)).clamp(0,1024)
    index=p.long().clamp(max=1023)
    t=(p-index.to(p.dtype)).unsqueeze(-1)
    c=coeff[index]
    value=((c[...,3]*t+c[...,2])*t+c[...,1])*t+c[...,0]
    return value.unbind(-1)


def phase_field(phi,drive,coeff,plain=False,speed=1.):
    cosine=torch.cos(phi*.5).square()
    intrinsic=drive
    if not plain:
        a,loss=price(R*cosine,coeff)
        intrinsic=drive+I_CRIT+BETA*loss-ALPHA*a
    return speed*(2*torch.sin(phi*.5).square()+2*cosine*intrinsic)


def phase_step(phi,drive,coeff,substeps,plain=False,speed=1.):
    h=.2/substeps
    for _ in range(substeps):
        k1=phase_field(phi,drive,coeff,plain,speed)
        k2=phase_field(phi+h*.5*k1,drive,coeff,plain,speed)
        k3=phase_field(phi+h*.5*k2,drive,coeff,plain,speed)
        k4=phase_field(phi+h*k3,drive,coeff,plain,speed)
        phi=phi+(h/6)*(k1+2*k2+2*k3+k4)
    return phi


class Surrogate(torch.autograd.Function):
    @staticmethod
    def forward(ctx,shift):
        ctx.save_for_backward(shift)
        return (shift>=0).to(shift.dtype)

    @staticmethod
    def backward(ctx,gradient):
        shift,=ctx.saved_tensors
        return gradient/(1+10*shift.abs()).square()


class Net(nn.Module):
    def __init__(self,arm,coeff):
        super().__init__()
        self.arm=arm
        self.substeps=4
        self.input=nn.Linear(2,WIDTH)
        self.recurrent=nn.Linear(WIDTH,WIDTH,bias=False)
        self.head=nn.Linear(2*WIDTH,10)
        self.register_buffer('coeff',coeff.clone() if arm=='circle_native' else coeff.new_empty((0,2,4)))
        nn.init.xavier_uniform_(self.input.weight)
        nn.init.zeros_(self.input.bias)
        nn.init.orthogonal_(self.recurrent.weight,gain=.2)
        nn.init.xavier_uniform_(self.head.weight)
        nn.init.zeros_(self.head.bias)

    def encode(self,x,diagnostic=False):
        n=len(x)
        r=x.new_zeros((n,WIDTH))
        total=torch.zeros_like(r)
        phi=torch.zeros_like(r)
        voltage=torch.zeros_like(r)
        trace=torch.zeros_like(r)
        counts=torch.zeros_like(r)
        drives=[]
        for token in x.unbind(1):
            p=self.input(token)+self.recurrent(r)
            if self.arm=='tanh_rnn':
                r=p.tanh()
            else:
                drive=1.4*p.sigmoid()-.2
                if diagnostic:
                    drives.append(drive.detach())
                if self.arm.startswith('circle_'):
                    phi=phase_step(phi,drive,self.coeff,self.substeps,self.arm!='circle_native',
                                   RATE_SCALE if self.arm=='circle_plain_rate' else 1.)
                    r=torch.sin(phi*.5).square()
                elif self.arm=='hard_phase':
                    current=.5+drive
                    free=current+(voltage-current)*exp(-.2)
                    hit=free>=.5
                    safe_current=torch.where(hit,current,torch.ones_like(current))
                    safe_voltage=torch.where(hit,voltage,torch.zeros_like(voltage))
                    residual=.2-torch.log((safe_current-safe_voltage)/(safe_current-.5))
                    voltage=torch.where(hit,-safe_current*torch.expm1(-residual),free)
                    trace=trace*exp(-.2)+torch.where(hit,torch.exp(-residual),torch.zeros_like(trace))
                    phase=(2*voltage).clamp(0,1)
                    bump=torch.exp(4-1/(phase*(1-phase)).clamp(min=1e-7))
                    r=(trace+phase+.2*bump)/3.6
                    if diagnostic:
                        counts=counts+hit.to(x.dtype)
                else:
                    current=.5+drive
                    for _ in range(4):
                        free=current+(voltage-current)*exp(-.05)
                        spike=Surrogate.apply(free-.5)
                        voltage=free*(1-spike.detach())
                        trace=trace*exp(-.05)+spike
                        if diagnostic:
                            counts=counts+spike.detach()
                    r=(trace+2*voltage)/3.4
            total=total+r
        features=torch.cat((total/x.shape[1],r),dim=1)
        features=F.layer_norm(features,(2*WIDTH,))
        aux=None
        if diagnostic and self.arm!='tanh_rnn':
            if self.arm.startswith('circle_'):
                counts=torch.floor((phi.detach()+pi)/(2*pi))
            all_drives=torch.stack(drives)
            aux=dict(counts=counts.detach(),drive_min=all_drives.min().detach(),drive_max=all_drives.max().detach())
            if self.arm.startswith('circle_'):
                aux.update(phase_min=phi.min().detach(),phase_max=phi.max().detach())
        return features,aux

    def forward(self,x):
        features,_=self.encode(x)
        return self.head(features)


def make(arm,seed,coeff,device,dtype=torch.float32):
    torch.manual_seed(seed)
    model=Net(arm,coeff.cpu()).to(device=device,dtype=dtype)
    assert sum(p.numel() for p in model.parameters())==1138
    return model


def snapshot(model):
    result={}
    for name,p in model.named_parameters():
        a=p.detach().cpu().numpy().astype('<f4',copy=False)
        raw=a.tobytes()
        result[name]=dict(shape=list(a.shape),dtype='float32_le',sha256=hashlib.sha256(raw).hexdigest(),
                          data_base64=base64.b64encode(raw).decode())
    return result


def evaluate(model,x,y,device):
    sync(device)
    start=time.perf_counter()
    logits=[];counts=[];drive_min=[];drive_max=[];phase_min=[];phase_max=[]
    with torch.no_grad():
        for block in x.split(512):
            features,aux=model.encode(block,diagnostic=True)
            logits.append(model.head(features))
            if aux is not None:
                counts.append(aux['counts'])
                drive_min.append(aux['drive_min']);drive_max.append(aux['drive_max'])
                if 'phase_min' in aux:
                    phase_min.append(aux['phase_min']);phase_max.append(aux['phase_max'])
        value=torch.cat(logits)
        if not torch.isfinite(value).all():
            raise ArithmeticError('Nonfinite evaluation logits')
        correct=int((value.argmax(1)==y).sum().item())
        loss=float(F.cross_entropy(value,y).item())
        array=value.cpu().numpy()
        diagnostic={}
        if counts:
            all_counts=torch.cat(counts)
            diagnostic=dict(total_crossings=float(all_counts.sum().item()),
                            neuron_sequences=int(all_counts.numel()),
                            zero_crossing_fraction=float((all_counts==0).float().mean().item()),
                            max_crossings_per_neuron=float(all_counts.max().item()),
                            drive_min=float(torch.stack(drive_min).min().item()),drive_max=float(torch.stack(drive_max).max().item()))
            if phase_min:
                diagnostic.update(phase_min=float(torch.stack(phase_min).min().item()),phase_max=float(torch.stack(phase_max).max().item()))
    sync(device)
    return dict(n=len(y),correct=correct,accuracy=correct/len(y),cross_entropy=loss,
                seconds=time.perf_counter()-start,logits_sha256=digest(array),diagnostic=diagnostic),array


def preflight(fixture,device):
    start=time.perf_counter()
    checks={}
    for dtype,name,tol_v,tol_g in ((torch.float64,'float64',2e-11,2e-8),(torch.float32,'float32',2e-6,2e-5)):
        coeff=torch.as_tensor(fixture['coeff64'] if dtype==torch.float64 else fixture['coeff32'],device=device,dtype=dtype)
        x=torch.tensor(fixture['price_check_x'],device=device,dtype=dtype,requires_grad=True)
        a,loss=price(x,coeff)
        da,=torch.autograd.grad(a.sum(),x,retain_graph=True)
        dl,=torch.autograd.grad(loss.sum(),x)
        got=torch.stack((a,loss,da,dl),dim=1).detach().cpu().numpy()
        gold=fixture['price_check_gold']
        value_error=float(abs(got[:,:2]-gold[:,:2]).max());gradient_error=float(abs(got[:,2:]-gold[:,2:]).max())
        assert value_error<tol_v and gradient_error<tol_g
        p=torch.as_tensor(fixture['phase_check_start'],device=device,dtype=dtype)
        d=torch.as_tensor(fixture['phase_check_drive'],device=device,dtype=dtype)
        phase_errors={}
        for plain,speed,key in ((False,1.,'phase_native_reference'),(True,1.,'phase_plain_reference'),
                                (True,RATE_SCALE,'phase_plain_rate_reference')):
            value=phase_step(p,d,coeff,4,plain,speed).detach().cpu().numpy()
            error=float(abs(value-fixture[key]).max())
            assert error<(2e-11 if dtype==torch.float64 else 2e-6)
            phase_errors[key]=error
        checks[name]=dict(price_value_max_error=value_error,price_gradient_max_error=gradient_error,phase_rk4_max_error=phase_errors)
    x=torch.linspace(-1,1,64,device=device,dtype=torch.float64).reshape(4,8,2)
    y=torch.tensor([0,3,6,9],device=device)
    coeff=torch.as_tensor(fixture['coeff64'],dtype=torch.float64)
    gradient_checks={}
    initial_hashes={}
    for arm in ARMS:
        model=make(arm,64111,coeff,device,torch.float64)
        params=list(model.parameters())
        initial_hashes[arm]=digest(np.concatenate([p.detach().cpu().numpy().ravel() for p in params]))
        value=F.cross_entropy(model(x),y)
        grads=torch.autograd.grad(value,params)
        assert all(torch.isfinite(g).all() for g in grads)
        norm=float(torch.sqrt(sum(g.square().sum() for g in grads)).item())
        assert norm>0
        rec=dict(loss=float(value.item()),gradient_norm=norm)
        if arm!='lif_surrogate':
            rng=np.random.default_rng(64123)
            raw=rng.normal(size=sum(p.numel() for p in params));raw/=np.linalg.norm(raw)
            directions=[];offset=0
            for p in params:
                directions.append(torch.as_tensor(raw[offset:offset+p.numel()].reshape(tuple(p.shape)),device=device,dtype=p.dtype))
                offset+=p.numel()
            tangent=float(sum((g*d).sum() for g,d in zip(grads,directions)).item())
            values=[]
            originals=[p.detach().clone() for p in params]
            with torch.no_grad():
                for sign in (1,-1):
                    for p,original,direction in zip(params,originals,directions):
                        p.copy_(original+sign*1e-5*direction)
                    values.append(float(F.cross_entropy(model(x),y).item()))
                for p,original in zip(params,originals): p.copy_(original)
            error=abs((values[0]-values[1])/2e-5-tangent)
            assert error<2e-7
            rec['directional_finite_difference_error']=error
        else:
            rec['derivative_contract']='declared surrogate; not finite difference of a hard step'
        for p,g in zip(params,grads): p.grad=g.detach().clone()
        torch.optim.Adam(model.parameters(),lr=.003).step()
        assert all(torch.isfinite(p).all() for p in params)
        rec['adam_smoke_finite']=True
        gradient_checks[arm]=rec
    assert len(set(initial_hashes.values()))==1
    sync(device)
    return dict(seconds=time.perf_counter()-start,table_and_step=checks,gradient_checks=gradient_checks,
                matched_initial_parameters_sha256=initial_hashes)


def fit(arm,seed,coeff,data,batches,device,predictions,smoke=False):
    sync(device)
    start=time.perf_counter()
    model=make(arm,seed,coeff,device)
    optimizer=torch.optim.Adam(model.parameters(),lr=.003)
    init_seconds=time.perf_counter()-start
    if device=='cuda':
        torch.cuda.reset_peak_memory_stats()
    train_x,train_y,val_x,val_y,test_x,test_y=data
    checkpoints=[]
    thresholds={str(t):dict(reached=False,right_censored=True) for t in (.80,.85)}
    update_wall=update_cuda=0.
    gradient_norm_max=0.
    training_losses=[]
    final_arrays={}
    steps=2 if smoke else UPDATES
    chosen=(0,steps) if smoke else CHECKPOINTS
    for update in range(steps+1):
        if update in chosen:
            validation,validation_logits=evaluate(model,val_x,val_y,device)
            cumulative=time.perf_counter()-start
            item=dict(update=update,validation=validation,cumulative_method_seconds=cumulative,
                      cumulative_update_wall_seconds=update_wall,cumulative_update_cuda_seconds=update_cuda if device=='cuda' else None,
                      parameter_state=snapshot(model))
            predictions[f'{seed}_{arm}_{update}_validation_pred']=validation_logits.argmax(1).astype(np.uint8)
            for threshold in (.80,.85):
                if not thresholds[str(threshold)]['reached'] and validation['accuracy']>=threshold:
                    thresholds[str(threshold)]=dict(reached=True,right_censored=False,update=update,
                        cumulative_method_seconds=cumulative,cumulative_update_wall_seconds=update_wall)
            if update in ((steps,) if smoke else (64,128)):
                test,test_logits=evaluate(model,test_x,test_y,device)
                item['official_test']=test
                predictions[f'{seed}_{arm}_{update}_test_logits']=test_logits
                final_arrays=dict(validation=validation_logits,test=test_logits)
            checkpoints.append(item)
        if update==steps:
            break
        index=batches[update]
        sync(device)
        before=time.perf_counter()
        if device=='cuda':
            begin,end=torch.cuda.Event(enable_timing=True),torch.cuda.Event(enable_timing=True)
            begin.record()
        optimizer.zero_grad(set_to_none=True)
        loss=F.cross_entropy(model(train_x[index]),train_y[index])
        if not torch.isfinite(loss):
            raise ArithmeticError('Nonfinite training loss')
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        optimizer.step()
        if device=='cuda':
            end.record()
        sync(device)
        update_wall+=time.perf_counter()-before
        if device=='cuda': update_cuda+=begin.elapsed_time(end)/1000
        gradient_norm_max=max(gradient_norm_max,float(norm.item()))
        training_losses.append(float(loss.item()))
    fit_seconds=time.perf_counter()-start
    for v in thresholds.values():
        if not v['reached']: v.update(update_budget=steps,cumulative_method_seconds=fit_seconds)
    verification=None
    if arm.startswith('circle_'):
        before=time.perf_counter()
        model.substeps=8
        verification={}
        for name,xx,yy in [('validation',val_x,val_y),('test',test_x,test_y)]:
            scored,refined=evaluate(model,xx,yy,device)
            coarse=final_arrays[name]
            predictions[f'{seed}_{arm}_final_h2_{name}_logits']=refined
            old=checkpoints[-1]['validation' if name=='validation' else 'official_test']
            verification[name]=dict(refined=scored,logits_max_abs_difference=float(abs(refined-coarse).max()),
                                     logits_rms_difference=float(np.sqrt(np.mean((refined-coarse)**2))),
                                     prediction_disagreements=int((refined.argmax(1)!=coarse.argmax(1)).sum()),
                                     cross_entropy_difference=scored['cross_entropy']-old['cross_entropy'],
                                     accuracy_difference=scored['accuracy']-old['accuracy'])
        verification['seconds']=time.perf_counter()-before
        verification['same_final_weights']=True
        model.substeps=4
    sync(device)
    return dict(arm=arm,seed=seed,parameter_count=1138,initialization_seconds=init_seconds,
                fit_including_evaluations_seconds=fit_seconds,update_wall_seconds=update_wall,
                update_cuda_seconds=update_cuda if device=='cuda' else None,
                whole_model_seconds=time.perf_counter()-start,gradient_norm_before_clip_max=gradient_norm_max,
                peak_allocated_bytes=torch.cuda.max_memory_allocated() if device=='cuda' else None,
                training_losses=training_losses,checkpoints=checkpoints,time_to_validation_quality=thresholds,
                final_half_step_verification=verification,completed_updates=steps,status='complete')


def main(payload,meta,device='cuda',smoke=False):
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision('highest')
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    if device=='cuda' and not torch.cuda.is_available():
        raise RuntimeError('Requested CUDA unavailable; no CPU fallback')
    start=time.perf_counter()
    fixture_raw=zlib.decompress(base64.b64decode(payload))
    assert hashlib.sha256(fixture_raw).hexdigest()==meta['fixture_sha256']
    loaded=np.load(io.BytesIO(fixture_raw),allow_pickle=False)
    fixture={k:loaded[k] for k in loaded.files}
    for key,value in fixture.items():
        assert digest(value)==meta['arrays'][key]['sha256']
    raw_train=torch.as_tensor(fixture['train_raw'],device=device,dtype=torch.float32).reshape(-1,8,2)
    raw_test=torch.as_tensor(fixture['test_raw'],device=device,dtype=torch.float32).reshape(-1,8,2)
    mean=torch.as_tensor(fixture['mean'],device=device,dtype=torch.float32)
    std=torch.as_tensor(fixture['std'],device=device,dtype=torch.float32)
    normalized=(raw_train-mean)/std;normalized_test=(raw_test-mean)/std
    labels=torch.as_tensor(fixture['train_label'],device=device,dtype=torch.long)
    labels_test=torch.as_tensor(fixture['test_label'],device=device,dtype=torch.long)
    fit_index=torch.as_tensor(fixture['fit_index'],device=device,dtype=torch.long)
    val_index=torch.as_tensor(fixture['val_index'],device=device,dtype=torch.long)
    data=(normalized[fit_index],labels[fit_index],normalized[val_index],labels[val_index],normalized_test,labels_test)
    if smoke: data=tuple(v[:8] for v in data)
    a=torch.arange(1024,device=device,dtype=torch.float32).reshape(32,32)
    actual=float((a@a.T)[0,0].item())
    assert actual==10416
    coeff=torch.as_tensor(fixture['coeff32'])
    sync(device)
    setup_seconds=time.perf_counter()-start
    checked=preflight(fixture,device)
    output=dict(schema='hcsn-smooth-phase-gpu-v1',source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                fixture_sha256=meta['fixture_sha256'],archive_sha256=meta['archive_sha256'],build=meta,
                device=device,accelerator=torch.cuda.get_device_name(0) if device=='cuda' else platform.processor(),
                device_matrix_product=actual,dtype='float32',python=platform.python_version(),torch=str(torch.__version__),numpy=np.__version__,
                import_seconds=IMPORT_SECONDS,setup_seconds=setup_seconds,preflight=checked,
                normalization=dict(mean=fixture['mean'].tolist(),std=fixture['std'].tolist(),source='6744 fitting rows only'),
                counts=dict(fit=len(data[0]),validation=len(data[2]),official_test=len(data[4])),
                protocol=dict(steps=128,batch=192,seeds=SEEDS,arms=ARMS,time_to_quality_validation_thresholds=[.8,.85],
                              official_test_checkpoints=[64,128],bp_training=True,integer_count_used_for_training=False),rows=[],failures=[])
    predictions={}
    for si,seed in enumerate(SEEDS[:1] if smoke else SEEDS):
        generator=np.random.default_rng(seed+200000)
        batch_array=generator.integers(len(data[0]),size=(2 if smoke else UPDATES,8 if smoke else BATCH))
        batches=torch.as_tensor(batch_array,device=device,dtype=torch.long)
        shift=(2*si)%len(ARMS);order=ARMS[shift:]+ARMS[:shift]
        for arm in order:
            try:
                row=fit(arm,seed,coeff,data,batches,device,predictions,smoke)
                row['batch_indices_sha256']=digest(batch_array)
                row['order_index']=order.index(arm)
                output['rows'].append(row)
                final=row['checkpoints'][-1]
                print(json.dumps(dict(seed=seed,arm=arm,validation=final['validation']['accuracy'],
                                      test=final['official_test']['accuracy'],update_seconds=row['update_wall_seconds'],
                                      whole_seconds=row['whole_model_seconds'])),flush=True)
            except Exception as error:
                output['failures'].append(dict(seed=seed,arm=arm,error_type=type(error).__name__,message=str(error)))
                print(json.dumps(output['failures'][-1]),flush=True)
            output['elapsed_seconds']=time.perf_counter()-STARTED
            Path('result.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
            np.savez_compressed('predictions.npz',**predictions)
    output['prediction_archive_sha256']=hashlib.sha256(Path('predictions.npz').read_bytes()).hexdigest()
    output['elapsed_seconds']=time.perf_counter()-STARTED
    output['all_arms_completed']=len(output['rows'])==len(ARMS)*(1 if smoke else len(SEEDS)) and not output['failures']
    Path('result.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
    return output


def entry(payload,meta):
    parser=argparse.ArgumentParser()
    parser.add_argument('--device',choices=('cuda','cpu'),default='cuda')
    parser.add_argument('--smoke',action='store_true')
    args=parser.parse_args()
    main(payload,meta,args.device,args.smoke)
