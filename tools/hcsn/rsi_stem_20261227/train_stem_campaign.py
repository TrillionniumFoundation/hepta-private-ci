"""Observed-event HCSN weight editing. Tiny overrides are qualification only."""
from __future__ import annotations
import argparse
from collections import Counter
from dataclasses import asdict
import fcntl,hashlib,json,math,os,platform,sys,time,traceback
from pathlib import Path
import numpy as np
import torch
from config import HCSNConfig,CORE_PRESETS
from model import HCSNStem
from weight_edit_train import WeightSpaceTrainer,EditConfig
from guarded_edit import ReplayAcceptanceGuard,ReplayBatch,RetentionRule,HeadContract
from campaign_data import CampaignData,DeterministicSampler,HEAD_DIMS,HEAD_WEIGHTS,file_sha256,json_digest
VERSION='hepta.hcsn.stem.weight-edit-campaign.v1'

def atomic_json(path,value):
    path=Path(path);temp=path.with_name(path.name+'.tmp.'+str(os.getpid()))
    with open(temp,'w') as out:
        json.dump(value,out,ensure_ascii=False,indent=2,allow_nan=False);out.write('\n');out.flush();os.fsync(out.fileno())
    os.replace(temp,path)

def atomic_checkpoint(path,value):
    path=Path(path);temp=path.with_name(path.name+'.tmp.'+str(os.getpid()))
    with open(temp,'wb') as out:
        torch.save(value,out);out.flush();os.fsync(out.fileno())
    os.replace(temp,path)

def source_hashes():
    root=Path(__file__).resolve().parent
    return {name:file_sha256(root/name) for name in ('config.py','model.py','weight_edit_train.py',
             'guarded_edit.py','campaign_data.py','train_stem_campaign.py')}

def tensor_sha256(value):
    value=value.detach().cpu().contiguous()
    digest=hashlib.sha256(json.dumps({'shape':list(value.shape),'dtype':str(value.dtype)},sort_keys=True).encode())
    digest.update(value.reshape(-1).view(torch.uint8).numpy().tobytes())
    return digest.hexdigest()

def state_hashes(state):
    rows={name:dict(shape=list(value.shape),dtype=str(value.dtype),elements=value.numel(),sha256=tensor_sha256(value)) for name,value in state.items()}
    return dict(model_tensor_sha256=json_digest(rows),tensors=rows)

def exact_net_changes(model,initial,initial_hashes):
    groups={name:dict(elements=0,changed_elements=0,tensors=0,changed_tensors=0) for name in ('body','input','heads','bias')}
    tensors={};changed_total=0;total=0
    for name,value in model.state_dict().items():
        current=value.detach().cpu().contiguous();before=initial[name]
        if current.shape!=before.shape or current.dtype!=before.dtype: raise ValueError('initial/final schema mismatch')
        changed=int(torch.count_nonzero(current!=before).item());count=current.numel()
        if not torch.isfinite(current.float()).all(): raise ValueError('nonfinite final weights')
        group='body' if name.startswith('blocks.') else 'input' if name.startswith('input_projection.') else 'heads'
        delta=current.float()-before.float()
        tensors[name]=dict(elements=count,changed_elements=changed,changed_fraction=changed/count,
            initial_sha256=initial_hashes['tensors'][name]['sha256'],final_sha256=tensor_sha256(current),
            l2_change=float(torch.linalg.vector_norm(delta)),max_abs_change=float(delta.abs().max()),group=group)
        for key in (group,'bias') if name.endswith('.bias') else (group,):
            row=groups[key];row['elements']+=count;row['changed_elements']+=changed;row['tensors']+=1;row['changed_tensors']+=int(changed>0)
        total+=count;changed_total+=changed
    return dict(parameters=total,changed_elements=changed_total,changed_fraction=changed_total/total,
        changed_tensors=sum(v['changed_elements']>0 for v in tensors.values()),tensor_count=len(tensors),groups=groups,tensors=tensors,
        semantics='Exact final-vs-initial parameter differences, not scheduled columns or repeated writes.')

class MetricSums:
    def __init__(self):
        self.rows={name:dict(count=0,rows=0,sq=0.,absolute=0.,signed=0.,raw_sq=0.,raw_absolute=0.,raw_signed=0.,range_violations=0) for name in HEAD_DIMS}
    def add(self,data,name,ids,prediction):
        mask=data.masks[name][ids];target=data.targets[name][ids].astype(np.float64)
        prediction=np.asarray(prediction,dtype=np.float64)
        if prediction.shape!=target.shape: raise ValueError('evaluation shape mismatch')
        selected=prediction[mask]
        if not np.isfinite(selected).all(): raise ValueError('nonfinite active prediction')
        error=(prediction-target)[mask];raw_error=error*data.scales[name]
        row=self.rows[name];row['count']+=error.size;row['rows']+=int(mask.sum())
        row['sq']+=float(np.square(error).sum());row['absolute']+=float(np.abs(error).sum());row['signed']+=float(error.sum())
        row['raw_sq']+=float(np.square(raw_error).sum());row['raw_absolute']+=float(np.abs(raw_error).sum());row['raw_signed']+=float(raw_error.sum())
        row['range_violations']+=int(np.count_nonzero(np.abs(selected)>8))
    def result(self):
        heads={}
        for name,row in self.rows.items():
            count=row['count']
            heads[name]=dict(count=count,rows=row['rows'],mse=row['sq']/count if count else None,
                mae=row['absolute']/count if count else None,bias=row['signed']/count if count else None,
                raw_mse=row['raw_sq']/count if count else None,raw_mae=row['raw_absolute']/count if count else None,
                raw_bias=row['raw_signed']/count if count else None,raw_units='USD' if name=='value' else 'basis_points',
                output_q24_range_violations=row['range_violations'],supported_by_observed_targets=bool(count))
        active=[name for name,row in heads.items() if row['count']]
        return dict(heads=heads,weighted_training_style_objective=sum(HEAD_WEIGHTS[name]*.5*heads[name]['mse'] for name in active)/sum(HEAD_WEIGHTS[name] for name in active))

@torch.no_grad()
def evaluate_model(model,data,split,batch_size):
    model.eval();device=next(model.parameters()).device;dtype=next(model.parameters()).dtype
    totals=MetricSums();ids=data.splits[split];started=time.perf_counter()
    for start in range(0,len(ids),batch_size):
        chunk=ids[start:start+batch_size];inputs,_=data.batch(chunk,device=device,dtype=dtype)
        output=model(inputs)
        for name,pred in output['heads'].items(): totals.add(data,name,chunk,pred.float().cpu().numpy())
    result=totals.result();result.update(partition=split,episodes=len(ids),seconds=time.perf_counter()-started,training_updates=0)
    return result

def baselines(data,split):
    ids=data.splits[split];train=data.splits['train'];mean_sums=MetricSums();persistence=MetricSums()
    for name,targets in data.targets.items():
        selected=targets[train][data.masks[name][train]]
        mean=selected.mean(0,dtype=np.float64) if selected.size else np.zeros(HEAD_DIMS[name])
        mean_sums.add(data,name,ids,np.broadcast_to(mean,targets[ids].shape))
    persistence.add(data,'drive',ids,data.targets['drive'][ids])
    persistence.add(data,'prediction',ids,data.targets['drive'][ids])
    terminal=data.targets['value'][train][data.value_mask[train]]
    constant=float(terminal.mean()) if terminal.size else 0.
    persistence.add(data,'value',ids,np.full(data.targets['value'][ids].shape,constant))
    return dict(train_mean=mean_sums.result(),current_observation_persistence=persistence.result())

def compare_baselines(metrics,base):
    return {name:{label:(None if row['mse'] is None or baseline['heads'][name]['mse'] is None
        else row['mse']<baseline['heads'][name]['mse']) for label,baseline in base.items()}
        for name,row in metrics['heads'].items()}

def build_guard(model,data,args,reference_id):
    count=min(args.guard_episodes,len(data.splits['train']))
    ids=np.random.default_rng(args.seed+777).permutation(data.splits['train'])[:count].tolist()
    terminal=[int(i) for i in data.splits['train'] if data.value_mask[i].any()]
    if terminal and not data.value_mask[ids].any(): ids[-1]=terminal[0]
    inputs,targets=data.batch(ids)
    contracts={name:HeadContract(role={'drive':'Representation','prediction':'Predictor','value':'Value'}[name],kind='mse',
        units='training-standardized USD' if name=='value' else 'training-standardized basis points',objective_id='observed-events-v1',
        target_schema_id=name+':'+str(HEAD_DIMS[name]),normalization_id=data.normalization_digest) for name in targets}
    batch=ReplayBatch(inputs,targets,contracts,source_id=data.sha256+':train:'+json_digest(ids))
    rules={name:RetentionRule(max_loss_increase=args.guard_loss_tolerance) for name in targets}
    return ReplayAcceptanceGuard(model,[batch],rules,reference_id=reference_id,scan_mode='parallel'),ids

def arguments(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scale',choices=tuple(CORE_PRESETS),required=True)
    p.add_argument('--dataset',required=True);p.add_argument('--output',required=True)
    p.add_argument('--steps',type=int,default=16,help='total attempted steps including resumed history')
    p.add_argument('--batch-size',type=int,default=2);p.add_argument('--eval-batch-size',type=int,default=4)
    p.add_argument('--column-block',type=int,default=256);p.add_argument('--blocks-per-step',type=int,default=2)
    p.add_argument('--fit-tokens',type=int,default=128);p.add_argument('--arm',choices=('all','head','body'),default='all')
    p.add_argument('--dtype',choices=('float32','bfloat16','float16'),default='bfloat16')
    p.add_argument('--device',default='cuda');p.add_argument('--seed',type=int,default=49878)
    p.add_argument('--resume');p.add_argument('--eval-every',type=int,default=16)
    p.add_argument('--test',action='store_true',help='evaluate retrospective test only after this invocation stops training')
    p.add_argument('--save-best',action='store_true');p.add_argument('--cpu-threads',type=int,default=4)
    p.add_argument('--guard',action='store_true');p.add_argument('--guard-episodes',type=int,default=4)
    p.add_argument('--guard-loss-tolerance',type=float,default=1e-5)
    p.add_argument('--terminal-fraction',type=float)
    p.add_argument('--tiny-width',type=int);p.add_argument('--tiny-layers',type=int)
    args=p.parse_args(argv)
    if args.steps<0 or args.seed<0 or min(args.batch_size,args.eval_batch_size,args.column_block,args.blocks_per_step,args.fit_tokens,args.eval_every,args.cpu_threads,args.guard_episodes)<1:
        p.error('invalid nonpositive campaign argument')
    if (args.tiny_width is None)!=(args.tiny_layers is None): p.error('both tiny overrides must be supplied together')
    if args.tiny_width is not None and min(args.tiny_width,args.tiny_layers)<1: p.error('tiny geometry must be positive')
    if not math.isfinite(args.guard_loss_tolerance) or args.guard_loss_tolerance<0: p.error('invalid guard tolerance')
    return args

def run(args):
    os.umask(0o077);output=Path(args.output).resolve();output.mkdir(parents=True,exist_ok=True)
    lock=open(output/'campaign.lock','a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if not args.resume and ((output/'last.pt').exists() or (output/'edits.jsonl').exists()):
        raise ValueError('output already contains campaign data; use explicit resume or a new directory')
    torch.set_num_threads(args.cpu_threads);torch.manual_seed(args.seed)
    device=torch.device(args.device)
    if device.type=='cuda' and not torch.cuda.is_available(): raise RuntimeError('requested GPU is not available')
    dtype=getattr(torch,args.dtype);started=time.perf_counter();data=CampaignData(args.dataset)
    layers,width=CORE_PRESETS[args.scale]  # Presets are (layers,width), never reversed.
    target_scale=args.tiny_width is None
    if not target_scale: width,layers=args.tiny_width,args.tiny_layers
    config=HCSNConfig(width=width,layers=layers,input_dim=8,heads={name:dict(dim=dim,kind='mse') for name,dim in HEAD_DIMS.items()},scan_mode='parallel')
    print(json.dumps(dict(event='initializing',scale=args.scale,target_scale=target_scale,layers=layers,width=width,device=str(device),dtype=args.dtype)),flush=True)
    # Initialize on CPU in the final dtype. Keep an exact immutable CPU copy.
    model=HCSNStem(config,device='cpu',dtype=dtype)
    actual=sum(value.numel() for value in model.parameters())
    nominal={'0.1B':100_000_000,'0.5B':500_000_000,'1B':1_000_000_000}[args.scale]
    if target_scale and not .95*nominal<=actual<=1.05*nominal: raise AssertionError('actual materialized parameter count outside target scale')
    initial={name:value.detach().cpu().clone() for name,value in model.state_dict().items()}
    initial_hashes=state_hashes(initial);hashes=source_hashes()
    edit=EditConfig(column_block=args.column_block,fit_tokens=args.fit_tokens,blocks_per_step=args.blocks_per_step,
        scan_mode='parallel',update_heads=args.arm!='body',update_body=args.arm!='head',update_input=args.arm=='all',sync_timing=True)
    contract=dict(version=VERSION,scale=args.scale,target_scale=target_scale,config=asdict(config),dtype=args.dtype,
        seed=args.seed,arm=args.arm,edit_config=asdict(edit),batch_size=args.batch_size,terminal_fraction=args.terminal_fraction,
        guard=args.guard,guard_episodes=args.guard_episodes,guard_loss_tolerance=args.guard_loss_tolerance,
        dataset_sha256=data.sha256,normalization_digest=data.normalization_digest,source_hashes=hashes,
        initial_model_tensor_sha256=initial_hashes['model_tensor_sha256'])
    model.to(device);trainer=WeightSpaceTrainer(model,edit)
    guard=None;guard_ids=[];presentations=Counter();evaluation_history=[];test_history=[];training_seconds=0.
    sampler=DeterministicSampler(data,args.seed,args.batch_size,args.terminal_fraction)
    if args.resume:
        saved=torch.load(Path(args.resume),map_location='cpu',weights_only=True)
        if saved['contract']!=contract: raise ValueError('resume contract differs: model/data/normalization/source/seed/edit/sampler must match')
        if saved['initial_hashes']!=initial_hashes: raise ValueError('reconstructed seed initialization hash mismatch')
        model.load_state_dict(saved['model'],strict=True);trainer.load_state_dict(saved['trainer'])
        if args.guard:
            if saved['guard'] is None: raise ValueError('resume requires the original fixed replay reference')
            guard=ReplayAcceptanceGuard.from_state_dict(saved['guard']);guard_ids=saved['guard_indices']
        presentations=Counter({int(k):int(v) for k,v in saved['presentations'].items()})
        evaluation_history=saved['evaluation_history'];test_history=saved.get('test_history',[])
        training_seconds=float(saved['training_seconds']);no_change=saved['no_change_development']
        dev_baselines=saved['development_baselines'];best_score=float(saved['best_development_score'])
        best_step=int(saved['best_development_step']);del saved
    else:
        if args.guard: guard,guard_ids=build_guard(model,data,args,initial_hashes['model_tensor_sha256'])
        no_change=evaluate_model(model,data,'development',args.eval_batch_size)
        dev_baselines=baselines(data,'development');dev_baselines['no_change_initial_model']=no_change
        evaluation_history=[dict(step=0,metrics=no_change)]
        best_score=no_change['weighted_training_style_objective'];best_step=0
    if trainer.steps>args.steps: raise ValueError('--steps cannot precede the resumed step count')
    if device.type=='cuda': torch.cuda.reset_peak_memory_stats(device)
    device_info=dict(device=str(device),name=torch.cuda.get_device_name(device) if device.type=='cuda' else platform.processor(),
        torch_version=str(torch.__version__),hip_version=str(torch.version.hip),cuda_version=str(torch.version.cuda),
        python=sys.version,host=platform.node(),cpu_threads=torch.get_num_threads())
    print(json.dumps(dict(event='ready',actual_parameters=actual,step=trainer.steps,target_scale=target_scale,
        initial_hash=initial_hashes['model_tensor_sha256'],dataset_sha256=data.sha256,development=no_change['heads'])),flush=True)

    def snapshot(net_changes=None):
        return dict(version=VERSION,contract=contract,config=asdict(config),model={name:value.detach().cpu() for name,value in model.state_dict().items()},
            trainer=trainer.state_dict(),guard=None if guard is None else guard.state_dict(),guard_indices=guard_ids,
            initial_hashes=initial_hashes,normalization=data.normalization,dataset=data.description(),
            presentations={str(k):v for k,v in presentations.items()},evaluation_history=evaluation_history,
            test_history=test_history,training_seconds=training_seconds,no_change_development=no_change,
            development_baselines=dev_baselines,best_development_score=best_score,best_development_step=best_step,
            net_changes=net_changes,device=device_info)

    invocation=str(time.time_ns());start_step=trainer.steps
    atomic_checkpoint(output/'last.pt',snapshot())
    if args.save_best and best_step==trainer.steps: atomic_checkpoint(output/'best.pt',snapshot())
    with open(output/'edits.jsonl','a',buffering=1) as log:
        log.write(json.dumps(dict(event='invocation',invocation=invocation,resume_checkpoint=args.resume,
            resumed_step=start_step,initial_tensor_hash=initial_hashes['model_tensor_sha256']))+'\n')
        while trainer.steps<args.steps:
            ids=sampler.indices(trainer.steps);inputs,targets=data.batch(ids,device=device,dtype=dtype)
            step_started=time.perf_counter()
            result=trainer.step(inputs,targets,acceptance_guard=guard)
            training_seconds+=time.perf_counter()-step_started;presentations.update(ids)
            log.write(json.dumps(dict(event='edit',invocation=invocation,episode_indices=ids,**result),allow_nan=False)+'\n')
            if trainer.steps%4==0 or trainer.steps==args.steps:
                print(json.dumps(dict(event='progress',step=trainer.steps,accepted=trainer.accepted_steps,
                    rejected=trainer.steps-trainer.accepted_steps,objective_before=result['objective_before'],
                    objective_after=result['objective_after'],seconds=result['timing_seconds']['total'])),flush=True)
            if trainer.steps%args.eval_every==0 or trainer.steps==args.steps:
                metrics=evaluate_model(model,data,'development',args.eval_batch_size)
                evaluation_history.append(dict(step=trainer.steps,metrics=metrics))
                score=metrics['weighted_training_style_objective'];improved=score<best_score
                if improved: best_score,best_step=score,trainer.steps
                atomic_checkpoint(output/'last.pt',snapshot())
                if args.save_best and improved: atomic_checkpoint(output/'best.pt',snapshot())
                print(json.dumps(dict(event='development',step=trainer.steps,heads=metrics['heads'],
                    beats_baselines=compare_baselines(metrics,dev_baselines),best_step=best_step)),flush=True)
        log.flush();os.fsync(log.fileno())
    if evaluation_history[-1]['step']!=trainer.steps:
        evaluation_history.append(dict(step=trainer.steps,metrics=evaluate_model(model,data,'development',args.eval_batch_size)))
    if args.test:
        metrics=evaluate_model(model,data,'test',args.eval_batch_size);test_baselines=baselines(data,'test')
        current={name:value.detach().cpu().clone() for name,value in model.state_dict().items()}
        try:
            model.load_state_dict(initial,strict=True)
            test_baselines['no_change_initial_model']=evaluate_model(model,data,'test',args.eval_batch_size)
        finally:
            model.load_state_dict(current,strict=True);del current
        test_history.append(dict(step=trainer.steps,metrics=metrics,baselines=test_baselines,
            beats_baselines=compare_baselines(metrics,test_baselines),evaluated_after_training_stop=True,
            exposure='retrospective previously used research data, not fresh blind holdout'))
    net_changes=exact_net_changes(model,initial,initial_hashes)
    atomic_checkpoint(output/'last.pt',snapshot(net_changes))
    checkpoint=dict(path=str(output/'last.pt'),bytes=(output/'last.pt').stat().st_size,sha256=file_sha256(output/'last.pt'))
    final_dev=evaluation_history[-1]['metrics'];terminal_unique=sum(bool(data.value_mask[i].any()) for i in presentations)
    peak=dict(allocated_bytes=int(torch.cuda.max_memory_allocated(device)),reserved_bytes=int(torch.cuda.max_memory_reserved(device))) if device.type=='cuda' else None
    report=dict(version=VERSION,status='completed',target_scale=target_scale,scale=args.scale,
        qualification_only_tiny_override=not target_scale,actual_parameters=actual,config=asdict(config),device=device_info,
        source_hashes=hashes,dataset=data.description(),initial_hashes=initial_hashes,checkpoint=checkpoint,
        training=dict(arm=args.arm,attempted_steps=trainer.steps,accepted_steps=trainer.accepted_steps,
            rejected_steps=trainer.steps-trainer.accepted_steps,invocation_start_step=start_step,
            unique_episodes=len(presentations),unique_terminal_episodes=terminal_unique,
            unique_training_records=len(presentations),record_semantics='request windows; terminal subset are completed behavior episodes; repeated histories are not independent',
            episode_presentations=sum(presentations.values()),event_presentations=sum(presentations.values())*24,
            terminal_fraction=args.terminal_fraction,seconds_total=training_seconds,
            source_kind_presentations={kind:sum(v for i,v in presentations.items() if data.source_kinds[i]==kind) for kind in set(data.source_kinds)},
            no_global_backprop=True,explicit_local_readout_derivatives=True,fit_targets='observed reconstruction, next observation, selected-behavior terminal value'),
        guard=None if guard is None else guard.manifest(),trainer_coverage=trainer.state_dict(),net_parameter_changes=net_changes,
        development=dict(initial=no_change,final=final_dev,baselines=dev_baselines,beats_baselines=compare_baselines(final_dev,dev_baselines),
            best_step=best_step,best_score=best_score,history=evaluation_history),test_history=test_history,
        peak_device_memory=peak,invocation_wall_seconds=time.perf_counter()-started,
        claims=dict(general_foundation_quality_established=False,all_eleven_roles_trained=False,
            live_trade_or_publication=False,domain_representation_only=True,
            value_scope='IB PAPER observed selected-behavior terminal USD; no action policy or counterfactual labels',
            abi_status='four-coordinate domain readouts; Q24 range violations reported; production owner admission not installed'))
    atomic_json(output/'report.json',report)
    print(json.dumps(dict(event='complete',step=trainer.steps,actual_parameters=actual,target_scale=target_scale,
        accepted=trainer.accepted_steps,net_changed_elements=net_changes['changed_elements'],
        checkpoint=checkpoint,report=str(output/'report.json'))),flush=True)
    lock.close()
    return report

def main():
    args=arguments()
    try: run(args)
    except Exception as exc:
        failure=dict(version=VERSION,status='failed',error=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        path=Path(args.output)
        if path.exists(): atomic_json(path/('failure.'+str(os.getpid())+'.json'),failure)
        print(json.dumps(failure),file=sys.stderr,flush=True)
        raise

if __name__=='__main__': main()
