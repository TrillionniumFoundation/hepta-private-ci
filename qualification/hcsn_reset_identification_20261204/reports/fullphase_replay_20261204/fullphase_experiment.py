"""One fixed seed / eight fixed arms, preceded by actual-device preflight.

Official PenDigits test is read only at the predeclared final checkpoint and
same-weight numerical verification. No adaptive training or model selection.
"""
import base64
import hashlib
import io
import json
from pathlib import Path
import platform
import time
import traceback

import numpy as np
import torch
from torch.nn import functional as F

import operators as op
import preflight


def snapshot(model):
    result={}
    for name,value in model.named_parameters():
        array=value.detach().cpu().numpy().astype('<f4',copy=False)
        raw=array.tobytes()
        result[name]=dict(shape=list(array.shape),dtype='float32_le',sha256=hashlib.sha256(raw).hexdigest(),
                          data_base64=base64.b64encode(raw).decode())
    return result


def spectrum(features):
    center=features.astype(np.float64)-features.mean(0,dtype=np.float64)
    eigenvalues=np.linalg.eigvalsh(center.T@center).clip(0)[::-1]
    total=float(eigenvalues.sum())
    if total==0:return dict(effective_rank=0.,components_90=0,components_99=0,eigenvalues=eigenvalues.tolist())
    return dict(effective_rank=float(total**2/np.square(eigenvalues).sum()),
                components_90=int(np.searchsorted(np.cumsum(eigenvalues)/total,.9)+1),
                components_99=int(np.searchsorted(np.cumsum(eigenvalues)/total,.99)+1),eigenvalues=eigenvalues.tolist())


def quantiles(values):
    return dict(zip(('minimum','p10','median','p90','maximum'),map(float,np.quantile(values,[0,.1,.5,.9,1]))))


def evaluate(model,x,y,device,validation=False):
    preflight.sync(device);begin=time.perf_counter()
    logits=[];features=[];counts=[];drives=[];states=[];messages=[];tanh_states=[]
    with torch.no_grad():
        for block in x.split(512):
            encoded,aux=model.encode(block,diagnostic=True)
            logits.append(model.head(encoded))
            if validation:features.append(encoded.cpu().numpy())
            if 'counts' in aux:
                counts.append(aux['counts'].cpu().numpy())
                drives.append(aux['drives'].cpu().numpy())
                if validation:
                    states.append(aux['canonical_state'].cpu().numpy())
                    messages.append(aux['message'].cpu().numpy())
            elif validation:
                tanh_states.append(aux['tanh_state'].cpu().numpy())
        value=torch.cat(logits)
        if not torch.isfinite(value).all():raise ArithmeticError('Nonfinite logits')
        correct=int((value.argmax(1)==y).sum().item())
        loss=float(F.cross_entropy(value,y).item())
        array=value.cpu().numpy()
    diagnostics={}
    if counts:
        c=np.concatenate(counts);d=np.concatenate(drives)
        diagnostics=dict(total_crossings=float(c.sum()),neuron_sequences=c.size,
                         zero_crossing_fraction=float(np.mean(c==0)),max_crossings=float(c.max()),
                         drive=quantiles(d),drive_by_token=[quantiles(d[:,j]) for j in range(d.shape[1])])
        if validation:
            s=np.concatenate(states);m=np.concatenate(messages)
            diagnostics.update(canonical_sine_by_token=[quantiles(s[:,j,:,0]) for j in range(s.shape[1])],
                               canonical_cosine_by_token=[quantiles(s[:,j,:,1]) for j in range(s.shape[1])],
                               final_message=quantiles(m),
                               sigmoid_saturated_fraction=float(np.mean((d<-.186)|(d>1.186))))
    if tanh_states:
        s=np.concatenate(tanh_states)
        diagnostics.update(state_by_token=[quantiles(s[:,j]) for j in range(s.shape[1])],
                           absolute_state_above_099_fraction=float(np.mean(abs(s)>.99)))
    if validation:diagnostics['feature_spectrum']=spectrum(np.concatenate(features))
    preflight.sync(device)
    return dict(n=len(y),correct=correct,accuracy=correct/len(y),cross_entropy=loss,
                seconds=time.perf_counter()-begin,logits_sha256=preflight.digest(array),diagnostic=diagnostics),array


def fit(arm,seed,native,inverse,data,batches,device,predictions,smoke=False):
    preflight.sync(device);begin=time.perf_counter()
    model=op.make(arm,seed,native,inverse,device)
    optimizer=torch.optim.Adam(model.parameters(),lr=.003)
    preflight.sync(device);initialization_seconds=time.perf_counter()-begin
    if device=='cuda':torch.cuda.reset_peak_memory_stats()
    train_x,train_y,val_x,val_y,test_x,test_y=data
    updates=2 if smoke else op.UPDATES
    checkpoints=(0,updates) if smoke else op.CHECKPOINTS
    thresholds={str(t):dict(reached=False,right_censored=True) for t in (.8,.85)}
    saved=[];trace=[];update_wall=update_cuda=0.;final_arrays={}
    for iteration in range(updates+1):
        if iteration in checkpoints:
            validation,val_logits=evaluate(model,val_x,val_y,device,validation=True)
            cumulative=time.perf_counter()-begin
            item=dict(update=iteration,validation=validation,parameter_state=snapshot(model),
                      cumulative_method_seconds=cumulative,cumulative_update_wall_seconds=update_wall,
                      cumulative_update_cuda_event_seconds=update_cuda if device=='cuda' else None)
            predictions[f'{seed}_{arm}_{iteration}_validation_pred']=val_logits.argmax(1).astype(np.uint8)
            for threshold in (.8,.85):
                key=str(threshold)
                if not thresholds[key]['reached'] and validation['accuracy']>=threshold:
                    thresholds[key]=dict(reached=True,right_censored=False,update=iteration,
                                         cumulative_method_seconds=cumulative,cumulative_update_wall_seconds=update_wall)
            if iteration==updates:
                test,test_logits=evaluate(model,test_x,test_y,device)
                item['official_test']=test
                predictions[f'{seed}_{arm}_final_validation_logits']=val_logits
                predictions[f'{seed}_{arm}_final_test_logits']=test_logits
                final_arrays=dict(validation=val_logits,test=test_logits)
            saved.append(item)
        if iteration==updates:break
        index=batches[iteration]
        preflight.sync(device);step_begin=time.perf_counter()
        if device=='cuda':
            start_event,end_event=torch.cuda.Event(enable_timing=True),torch.cuda.Event(enable_timing=True)
            start_event.record()
        optimizer.zero_grad(set_to_none=True)
        loss=F.cross_entropy(model(train_x[index]),train_y[index])
        if not torch.isfinite(loss):raise ArithmeticError('Nonfinite training loss')
        loss.backward()
        gradient_norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        optimizer.step()
        if device=='cuda':end_event.record()
        preflight.sync(device);step_wall=time.perf_counter()-step_begin;update_wall+=step_wall
        cuda_seconds=start_event.elapsed_time(end_event)/1000 if device=='cuda' else None
        if cuda_seconds is not None:update_cuda+=cuda_seconds
        norm=float(gradient_norm.item())
        trace.append(dict(update=iteration+1,loss=float(loss.item()),gradient_norm_before_clip=norm,
                          clipped=norm>1.,wall_seconds=step_wall,cuda_event_seconds=cuda_seconds))
    fit_seconds=time.perf_counter()-begin
    for value in thresholds.values():
        if not value['reached']:value.update(update_budget=updates,cumulative_method_seconds=fit_seconds)
    verification=None
    if arm in ('plain_RK4','additive_native_RK4'):
        started=time.perf_counter();model.substeps=46;verification={}
        for split,xx,yy in [('validation',val_x,val_y),('test',test_x,test_y)]:
            score,refined=evaluate(model,xx,yy,device,validation=split=='validation')
            coarse=final_arrays[split];difference=abs(refined-coarse)
            predictions[f'{seed}_{arm}_final_half_step_{split}_logits']=refined
            old=saved[-1]['validation' if split=='validation' else 'official_test']
            disagree=refined.argmax(1)!=coarse.argmax(1)
            margin=np.sort(coarse,axis=1)[:,-1]-np.sort(coarse,axis=1)[:,-2]
            verification[split]=dict(refined=score,logits_max_absolute_difference=float(difference.max()),
                logits_rms_difference=float(np.sqrt(np.mean(difference**2))),logits_gate_pass=bool(difference.max()<2e-4),
                prediction_disagreements=int(disagree.sum()),disagreement_indices=np.flatnonzero(disagree).tolist(),
                disagreement_original_margins=margin[disagree].tolist(),
                cross_entropy_difference=score['cross_entropy']-old['cross_entropy'],accuracy_difference=score['accuracy']-old['accuracy'])
        verification.update(seconds=time.perf_counter()-started,same_final_weights=True,substeps=46)
        model.substeps=23
    preflight.sync(device)
    return dict(arm=arm,seed=seed,status='complete',parameter_count=sum(p.numel() for p in model.parameters()),
                completed_updates=updates,initialization_seconds=initialization_seconds,
                fit_including_evaluations_seconds=fit_seconds,update_wall_seconds=update_wall,
                update_cuda_event_seconds=update_cuda if device=='cuda' else None,
                whole_model_seconds=time.perf_counter()-begin,
                peak_allocated_bytes=torch.cuda.max_memory_allocated() if device=='cuda' else None,
                step_trace=trace,gradient_clipped_fraction=float(np.mean([r['clipped'] for r in trace])),
                checkpoints=saved,time_to_validation_quality=thresholds,final_half_step_verification=verification)


def load_fixture(raw,manifest):
    assert hashlib.sha256(raw).hexdigest()==manifest['sha256']
    loaded=np.load(io.BytesIO(raw),allow_pickle=False)
    arrays={key:loaded[key] for key in loaded.files}
    for key,value in arrays.items():assert preflight.digest(value)==manifest['arrays'][key]['sha256']
    return arrays


def save(output,predictions):
    np.savez_compressed('predictions.npz',**predictions)
    output['prediction_archive_sha256']=hashlib.sha256(Path('predictions.npz').read_bytes()).hexdigest()
    Path('result.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')


def run(training_bytes,math_bytes,meta,seed,source_sha256,device='cuda',started=None,bootstrap_seconds=None,smoke=False):
    if seed not in op.SEEDS:raise ValueError('Unregistered study seed')
    start=time.perf_counter() if started is None else started
    output=dict(schema='hcsn-fullphase-eight-arm-v1',seed=seed,device_requested=device,
                source_sha256=source_sha256,build=meta,bootstrap_seconds=bootstrap_seconds,
                protocol=dict(seeds=op.SEEDS,arms=op.ARMS,updates=128,batch=192,validation_thresholds=[.8,.85],
                              official_test_checkpoints=[128],bp_training=True,integer_counts_used_for_training=False),
                rows=[],failures=[],all_arms_completed=False,
                mode='synthetic_driver_smoke' if smoke else 'fixed_development_benchmark')
    predictions={}
    try:
        torch.set_num_threads(1)
        torch.set_float32_matmul_precision('highest')
        torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        if device=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA requested but unavailable; no CPU fallback')
        begin=time.perf_counter()
        fixture=load_fixture(training_bytes,meta['fixtures']['train_fixture.npz'])
        mathematics=load_fixture(math_bytes,meta['fixtures']['gpu_math_fixture.npz'])
        output['device']=device;output['accelerator']=torch.cuda.get_device_name(0) if device=='cuda' else platform.processor()
        output['torch']=str(torch.__version__);output['numpy']=np.__version__;output['python']=platform.python_version()
        output['dtype']='float32';output['normalization']=dict(mean=fixture['mean'].tolist(),std=fixture['std'].tolist(),source='synthetic fitting rows' if smoke else '6744 fitting rows only')
        raw=torch.as_tensor(fixture['train_raw'],device=device,dtype=torch.float32).reshape(-1,8,2)
        test=torch.as_tensor(fixture['test_raw'],device=device,dtype=torch.float32).reshape(-1,8,2)
        mean=torch.as_tensor(fixture['mean'],device=device,dtype=torch.float32)
        std=torch.as_tensor(fixture['std'],device=device,dtype=torch.float32)
        raw=(raw-mean)/std;test=(test-mean)/std
        labels=torch.as_tensor(fixture['train_label'],device=device,dtype=torch.long)
        test_labels=torch.as_tensor(fixture['test_label'],device=device,dtype=torch.long)
        fit_index=torch.as_tensor(fixture['fit_index'],device=device,dtype=torch.long)
        val_index=torch.as_tensor(fixture['val_index'],device=device,dtype=torch.long)
        data=(raw[fit_index],labels[fit_index],raw[val_index],labels[val_index],test,test_labels)
        if smoke:
            # Driver verification uses synthetic examples only, never real labels.
            generator=np.random.default_rng(65111)
            data=tuple(v for n in (32,16,16) for v in (torch.as_tensor(generator.normal(size=(n,8,2)).astype(np.float32),device=device),torch.arange(n,device=device)%10))
        output['counts']=dict(fit=len(data[0]),validation=len(data[2]),official_test=len(data[4]))
        preflight.sync(device);output['input_setup_seconds']=time.perf_counter()-begin
        output['preflight']=preflight.run_checks(mathematics,device,full=False,timing=not smoke)
        if not smoke and not output['preflight']['synthetic_budget']['fits_600_seconds']:
            output['status']='PREFLIGHT_ONLY_BUDGET_INSUFFICIENT'
            output['elapsed_seconds']=time.perf_counter()-start
            save(output,predictions)
            print(json.dumps(dict(status=output['status'],synthetic_budget=output['preflight']['synthetic_budget'])),flush=True)
            return output
    except Exception as error:
        output['status']='PREFLIGHT_FAILED'
        output['failures'].append(dict(stage='preflight',error_type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
        output['elapsed_seconds']=time.perf_counter()-start;save(output,predictions)
        raise
    generator=np.random.default_rng(seed+200000)
    batch_array=generator.integers(len(data[0]),size=(2 if smoke else op.UPDATES,8 if smoke else op.BATCH))
    batches=torch.as_tensor(batch_array,device=device,dtype=torch.long)
    native=torch.as_tensor(fixture['native_coeff32']);inverse=torch.as_tensor(fixture['inverse_coeff32'])
    shift=(3*op.SEEDS.index(seed))%len(op.ARMS);order=op.ARMS[shift:]+op.ARMS[:shift]
    output['arm_order']=order
    for arm in order:
        try:
            row=fit(arm,seed,native,inverse,data,batches,device,predictions,smoke)
            row['batch_indices_sha256']=preflight.digest(batch_array);row['order_index']=order.index(arm)
            output['rows'].append(row)
            final=row['checkpoints'][-1]
            print(json.dumps(dict(seed=seed,arm=arm,validation=final['validation']['accuracy'],
                                  test=final['official_test']['accuracy'],update_seconds=row['update_wall_seconds'],
                                  whole_seconds=row['whole_model_seconds'])),flush=True)
        except Exception as error:
            output['failures'].append(dict(seed=seed,arm=arm,error_type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
            print(json.dumps(dict(seed=seed,arm=arm,error=type(error).__name__,message=str(error))),flush=True)
        output['elapsed_seconds']=time.perf_counter()-start;save(output,predictions)
    output['all_arms_completed']=len(output['rows'])==len(op.ARMS) and not output['failures']
    output['status']='COMPLETE' if output['all_arms_completed'] else 'INCOMPLETE_SCIENTIFIC_RESULT'
    output['elapsed_seconds']=time.perf_counter()-start;save(output,predictions)
    return output
