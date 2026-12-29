"""Train two actual-state video predictors under the fixed pilot protocol."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parents[1]))

import torch

from video_data import canonical,sha,tensors
from video_models import pinned_types,parameter_manifest,gradients,changes
from video_metrics import metrics
from residual_video_models import make_model,predictions,from_carriers,finite_gradient_receipt,KINDS
from residual_io import write_new
import io


def file_identity(path):
    return dict(file=path.name,bytes=path.stat().st_size,sha256=sha(path.read_bytes()))



def compact(value):
    if isinstance(value,torch.Tensor):return value.detach().clone().contiguous()
    if isinstance(value,dict):return {k:compact(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return type(value)(compact(v) for v in value)
    return value


def save_private(value,path):
    class BoundedBuffer(io.BytesIO):
        def write(self,raw):
            if self.tell()+len(raw)>8*1024*1024:raise ValueError('private torch payload cap')
            return super().write(raw)
    buffer=BoundedBuffer();torch.save(compact(value),buffer)
    return write_new(path,buffer.getvalue())


def train_arm(kind,types,data,manifest,args,out):
    started=time.perf_counter();torch.manual_seed(args.seed)
    model=make_model(kind,types);parameters=parameter_manifest(model)
    initial={name:value.detach().clone() for name,value in model.named_parameters()}
    optimizer=torch.optim.Adam([p for p in model.parameters() if p.requires_grad],lr=args.lr)
    generator=torch.Generator().manual_seed(args.seed+10000);stream=hashlib.sha256()
    train_x,train_y,_=data['train'];val_x,val_y,val_ids=data['validation']
    history=[];best_state=None;best=float('inf');best_step=None;first_gradient=None;copy_validation_mse=None
    args.progress.update(kind=kind,step=None,phase='initialized',updates_completed=0,losses=[])
    loop_started=time.perf_counter()
    for step in range(args.steps+1):
        args.progress.update(step=step,phase='validation_or_training')
        if step%args.eval_every==0 or step==args.steps:
            model.eval();pred,_,_=predictions(model,val_x)
            measurement=metrics(pred,val_y,val_ids,manifest['splits']['validation']['captures'])
            if step==0:
                copy=val_x[:,-1:].expand(-1,4,-1,-1,-1)
                if not torch.equal(pred,copy):raise ValueError('zero residual must equal copy-last exactly')
                copy_validation_mse=measurement['mse']
            history.append(dict(step=step,validation=measurement))
            args.progress['validation_history']=history
            if measurement['mse']<best:
                best,best_step=measurement['mse'],step
                best_state={name:value.detach().clone() for name,value in model.state_dict().items()}
        if step==args.steps:break
        model.train();indices=torch.randint(len(train_x),(args.batch,),generator=generator)
        stream.update(indices.numpy().tobytes());optimizer.zero_grad(set_to_none=True)
        output=model(train_x[indices]);loss=(output['prediction']-train_y[indices]).square().mean()
        if not torch.isfinite(loss):raise ValueError('nonfinite free-running video objective')
        args.progress.update(phase='backward',last_loss=float(loss.detach()))
        loss.backward()
        if step==0:
            first_gradient=gradients(model)
            if not finite_gradient_receipt(first_gradient):raise ValueError('nonfinite or absent active gradient')
            args.progress['first_update_gradient']=first_gradient
            # Zero upstream derivatives are expected for a zero final residual projection.
        current_gradient=first_gradient if step==0 else gradients(model)
        if not finite_gradient_receipt(current_gradient):raise ValueError('gradient finite/connected contract')
        torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1.)
        optimizer.step()
        args.progress['updates_completed']=step+1
        args.progress['losses'].append(float(loss.detach()))
        args.progress['last_update_gradient']=current_gradient
    training_seconds=time.perf_counter()-loop_started
    final_checkpoint=out/(kind+'.final.pt');save_private(model.state_dict(),final_checkpoint)
    model.load_state_dict(best_state);model.eval();parameter_changes=changes(model,initial)
    checkpoint=out/(kind+'.pt');save_private(model.state_dict(),checkpoint)
    configuration=dict(model.configuration,seed=args.seed,selected_step=best_step,steps_executed=args.steps,
        selected_by='minimum validation free-running RGB MSE; earlier step on ties',subset_sha256=args.subset_sha256,
        checkpoint=file_identity(checkpoint),training=dict(steps=args.steps,batch=args.batch,lr=args.lr,eval_every=args.eval_every),
        initial_state='actual parent latent plus explicit last-observed RGB anchor',
        validation_mse=best,copy_validation_mse=copy_validation_mse,
        proposed_mse_action_before_functional_gate='copy_last' if best_step==0 else kind,
        selection_scope='external MSE pilot only; no NDU/cost-aware deployment claim',
        quality_gate='strict validation improvement; test never selects; step0 remains eligible')
    config_path=out/(kind+'.config.json');write_new(config_path,canonical(configuration))
    with torch.no_grad():
        reference=out/(kind+'.reload_reference.pt')
        reference_output=model(train_x[:8])
        save_private(dict(input_sha256=sha(train_x[:8].contiguous().numpy().tobytes()),
            prediction=reference_output['prediction'],states=reference_output['states'],anchor=reference_output['anchor']),reference)
        test_started=time.perf_counter();test_x,test_y,test_ids=data['test']
        normal,states,anchors=predictions(model,test_x)
        zero=from_carriers(model,[torch.zeros_like(value) for value in states],anchors)
        swapped=from_carriers(model,[value.roll(1,0) for value in states],anchors.roll(1,0))
        tests={name:metrics(value,test_y,test_ids,manifest['splits']['test']['captures'])
            for name,value in (('normal',normal),('zero_latent_same_public_anchor',zero),('cyclic_swapped_complete_public_carrier',swapped))}
        effects=dict(zero_output_max_abs_change=float((normal-zero).abs().max()),
            swapped_output_max_abs_change=float((normal-swapped).abs().max()),
            swap_matches_donor_max_abs_error=float((swapped-normal.roll(1,0)).abs().max()),
            swap_rule='cyclic shift one over both latent and public anchor for all 34 test windows')
        diagnostics=out/(kind+'.test_outputs.pt')
        save_private(dict(context=test_x[:8],target=test_y[:8],normal=normal[:8],zero=zero[:8],swapped=swapped[:8]),diagnostics)
        test_seconds=time.perf_counter()-test_started
    return dict(kind=kind,seed=args.seed,parameters=parameters,selected_step=best_step,
        selected_by=configuration['selected_by'],validation_history=history,first_update_gradient=first_gradient,
        selected_parameter_changes=parameter_changes,training_batch_index_sha256=stream.hexdigest(),
        train_window_presentations=args.steps*args.batch,train_target_frames=args.steps*args.batch*4,
        train_rgb_target_values=args.steps*args.batch*4*3*32*32,checkpoint=file_identity(checkpoint),
        config=file_identity(config_path),final_checkpoint=file_identity(final_checkpoint),
        reload_reference=file_identity(reference),private_test_outputs=file_identity(diagnostics),
        copy_validation_mse=copy_validation_mse,validation_mse=best,
        proposed_mse_action_before_functional_gate='copy_last' if best_step==0 else kind,
        update_progress=args.progress.copy(),
        test=tests,intervention_effects=effects,train_and_validation_seconds=training_seconds,
        test_and_output_seconds=test_seconds,elapsed_seconds=time.perf_counter()-started)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--repo',type=Path,required=True)
    parser.add_argument('--subset',type=Path,required=True);parser.add_argument('--subset-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--steps',type=int,default=100)
    parser.add_argument('--eval-every',type=int,default=50);parser.add_argument('--seed',type=int,default=2973)
    parser.add_argument('--batch',type=int,default=8);parser.add_argument('--lr',type=float,default=.001)
    parser.add_argument('--threads',type=int,default=2);args=parser.parse_args()
    if args.subset_sha256!='411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb':
        raise ValueError('original fixed DAVIS subset required')
    if (args.steps,args.eval_every,args.seed,args.batch,args.lr,args.threads)!=(100,50,2973,8,.001,2):
        raise ValueError('new source/protocol freeze required to change the fixed video pilot')
    if args.output.exists():raise ValueError('new private run output required')
    torch.set_num_threads(args.threads);torch.set_num_interop_threads(1)
    started=time.perf_counter();types=pinned_types(args.repo)
    manifest,data=tensors(args.subset,args.subset_sha256);args.output.mkdir(parents=True)
    report=dict(schema='hepta.public-copy-residual-video-training.v1',completed=False,subset_sha256=args.subset_sha256,
        configuration={k:getattr(args,k) for k in ('steps','eval_every','seed','batch','lr','threads')},source=manifest,
        environment=dict(python=platform.python_version(),torch=torch.__version__,device='cpu',threads=args.threads),
        runs=[],first_error=None,cleanup_errors=[],current_arm=None,limitations=['Eight captures and overlapping windows; not independent window-level generalization evidence.',
            'Four consecutive future RGB frames only; no audio, physical FPS or segmentation task claim.',
            'Public copy-last is explicit; learned residual uses actual parent states; future targets are loss-only.',
            'Single-seed functional pilot; no shared multimodal backbone or NDU allocation policy.'])
    try:
        for kind in KINDS:
            args.progress={};report['current_arm']=args.progress
            report['runs'].append(train_arm(kind,types,data,manifest,args,args.output))
            write_new(args.output/(kind+'.partial.json'),canonical(report))
    except BaseException as error:
        report['first_error']=dict(type=type(error).__name__,message=str(error),io=getattr(error,'io_record',None))
        try:write_new(args.output/'AGGREGATE.failed.json',canonical(report))
        except BaseException as cleanup:
            report['cleanup_errors'].append(dict(type=type(cleanup).__name__,message=str(cleanup)))
        print(json.dumps(dict(completed=False,first_error=report['first_error'],cleanup_errors=report['cleanup_errors'])),flush=True)
        raise
    train_mean=data['train'][1].mean(dim=0,keepdim=True);baselines={}
    for split in ('validation','test'):
        context,target,ids=data[split]
        last=context[:,-1:].expand(-1,4,-1,-1,-1)
        average=train_mean.expand(len(context),-1,-1,-1,-1)
        baselines[split]={name:metrics(value,target,ids,manifest['splits'][split]['captures'])
            for name,value in (('last_observed_frame',last),('training_mean_future_frames',average))}
    report.update(completed=True,baselines=baselines,elapsed_seconds=time.perf_counter()-started)
    write_new(args.output/'AGGREGATE.json',canonical(report))
    print(json.dumps(dict(completed=True,runs=len(report['runs']),elapsed_seconds=report['elapsed_seconds'])))


if __name__=='__main__':
    main()
