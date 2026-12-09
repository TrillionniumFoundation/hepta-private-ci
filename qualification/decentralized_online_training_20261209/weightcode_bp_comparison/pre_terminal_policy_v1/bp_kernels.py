"""Fixed official full-batch path and declared global-token accumulation path.

No imports of torch/numpy and no numerical work occur at module import.
The caller pins this source, the official source and the prospective protocol.
"""
import json
import time


def need(ok,why):
    if not ok:raise ValueError(why)


def official_generation(instance,method,evidence,fit_set,checkpoint,phase):
    """Unchanged official generator; record-only wrappers return original values."""
    from weightcode.baselines.fit import scanrefs as R,seqgrad as SG
    from weightcode.models import transformer as T
    original_adam,original_export,original_parity,original_top=SG.adam_checkpoints,T.export_seq_params,R.device_parity,R.top_fraction
    context={};trajectories=[];stages={}
    def timed_parity(*a,**kw):
        start=time.monotonic()
        try:return original_parity(*a,**kw)
        finally:stages.update(parity_seconds=time.monotonic()-start,parity_finished_monotonic=time.monotonic())
    def timed_top(*a,**kw):
        start=time.monotonic()
        if 'parity_finished_monotonic' in stages:
            stages['post_parity_through_saliency_gradient_seconds']=start-stages['parity_finished_monotonic']
        try:return original_top(*a,**kw)
        finally:stages['mask_sort_seconds']=time.monotonic()-start
    def recorded_export(model):
        result=original_export(model)
        need(context.get('active') is True,'Export observation only inside the fixed Adam trajectory')
        index=len(context['checkpoints']);wanted=context['wanted']
        need(index<len(wanted),'No extra official checkpoint export')
        elapsed=time.monotonic()-context['started'];before=time.monotonic()
        observation={'implementation':'official-fullbatch','lr':context['lr'],'steps':wanted[index],
            'trajectory_elapsed_before_artifact_seconds':elapsed,
            'previous_checkpoint_artifact_seconds':context['artifact_seconds'],
            'includes_model_rebuild_and_checkpoint_loss':True}
        checkpoint(context['lr'],wanted[index],result,None,observation)
        spent=time.monotonic()-before;context['artifact_seconds']+=spent
        context['checkpoints'].append(dict(observation,artifact_seconds=spent))
        return result
    def recorded_adam(*a,**kw):
        need(not context.get('active'),'No nested Adam trajectory')
        need(list(kw['checkpoints'])==[10,30,100,300] and kw['lr'] in (.001,.01)
             and kw['seed']==0 and kw.get('device','cpu')=='cpu','Original fixed trajectory contract')
        context.clear();context.update(active=True,lr=kw['lr'],wanted=tuple(kw['checkpoints']),
            checkpoints=[],artifact_seconds=0.0,started=time.monotonic())
        result=None
        try:
            result=original_adam(*a,**kw)
            need([r[0] for r in result]==list(context['wanted']) and len(context['checkpoints'])==4,
                 'Complete exact four-checkpoint trajectory')
            return result
        finally:
            trajectories.append({'lr':context['lr'],'complete':result is not None,
                'trajectory_wall_seconds':time.monotonic()-context['started'],
                'checkpoint_artifact_seconds':context['artifact_seconds'],'checkpoints':list(context['checkpoints'])})
            context['active']=False
    R.device_parity=timed_parity;R.top_fraction=timed_top;SG.adam_checkpoints=recorded_adam;T.export_seq_params=recorded_export
    start=time.monotonic()
    try:
        candidates,info=R.scan_generator(instance,method,0,fit_set,'cpu')(evidence)
        need([c.config for c in candidates]==R.configs(method),'Original complete fixed eight-candidate grid')
        return candidates,info,{'implementation':'official-fullbatch','generation_seconds':time.monotonic()-start,
            'stages':{k:v for k,v in stages.items() if not k.endswith('_monotonic')},'trajectories':trajectories,
            'numerical_helpers_changed':False,'record_only_wrappers_return_original_objects':True}
    finally:
        R.device_parity=original_parity;R.top_fraction=original_top
        SG.adam_checkpoints=original_adam;T.export_seq_params=original_export
        phase('official_generation_exit',{'seconds':time.monotonic()-start,'trajectories':trajectories})


def token_total(y,ignore_index=-1):
    return int((y!=ignore_index).sum().item())


def accumulated_backward(model,x,y,total,rows=256):
    """Accumulate the full-batch global-token-mean gradient; does not step Adam."""
    import torch.nn.functional as F
    need(total>0 and rows==256,'Frozen nonempty global denominator and microbatch size')
    for start in range(0,len(x),rows):
        logits=model(x[start:start+rows]);labels=y[start:start+rows]
        loss=F.cross_entropy(logits.reshape(-1,logits.shape[-1]),labels.reshape(-1),
                             ignore_index=-1,reduction='sum')/total
        loss.backward()


def accumulated_loss(model,x,y,total,rows=256):
    import torch
    import torch.nn.functional as F
    value=0.0
    with torch.no_grad():
        for start in range(0,len(x),rows):
            logits=model(x[start:start+rows]);labels=y[start:start+rows]
            value+=float(F.cross_entropy(logits.reshape(-1,logits.shape[-1]),labels.reshape(-1),
                                         ignore_index=-1,reduction='sum').item())
    return value/total


def accumulated_generation(instance,method,evidence,fit_set,checkpoint,phase,deadline):
    """Declared FP32-order variant; same complete objective, grids and Adam."""
    import numpy as np
    import torch
    from weightcode.baselines.fit import scanrefs as R,seqgrad as SG
    from weightcode.baselines.fit.runner import CandidatePatch
    from weightcode.models import transformer as T
    need(method in ('seq_grad_emb_head','rulegen_mixed_grad_full','rulegen_mixed_sparse19_sal'),
         'Only frozen three recipes are implemented')
    start=time.monotonic();params=instance.params
    x,y,fit_record=R.fit_rows(method,instance,evidence,fit_set)
    x_t=torch.from_numpy(np.ascontiguousarray(x,dtype=np.int64))
    y_t=torch.from_numpy(np.ascontiguousarray(y,dtype=np.int64))
    total=token_total(y_t)
    need(total==len(y)*48,'Exact original 48 OUT positions in every fit row')
    model=SG.rebuild(params)
    before=time.monotonic();parity=R.device_parity(model,params,instance.forward,x,'cpu')
    stages={'parity_seconds':time.monotonic()-before}
    phase('parity_complete',dict(parity,seconds=stages['parity_seconds']))
    trainable=R.trainable_for(method,params);masks=None
    if method.endswith('sparse19_sal'):
        before=time.monotonic()
        for tensor in model.parameters():tensor.requires_grad_(True)
        model.zero_grad(set_to_none=True)
        accumulated_backward(model,x_t,y_t,total)
        score={name:p.grad.detach().numpy().copy() for name,p in model.named_parameters()}
        masks=R.top_fraction(score,trainable)
        stages['saliency_and_mask_seconds']=time.monotonic()-before
        phase('saliency_mask_complete',{'seconds':stages['saliency_and_mask_seconds'],
            'selected_entries':sum(int(v.sum()) for v in masks.values())})
    before=time.monotonic();base_loss=accumulated_loss(model,x_t,y_t,total)
    stages['base_fit_loss_seconds']=time.monotonic()-before
    info={'model_config':model.config.as_dict(),**parity,'parity_rows':'the fit rows',
        'fit_rows':fit_record,'trainable':trainable,'device':'cpu','base_fit_loss':base_loss,
        'n_params':sum(int(v.size) for v in params.values()),
        'n_trainable_entries':sum(int(params[k].size if masks is None else masks[k].sum()) for k in trainable),
        'implementation':'global-token-mean-accum256-v1','microbatch_rows':256,'global_labeled_tokens':total,
        'one_optimizer_step_per_fullbatch':True,'fp32_order_differs_from_official_fullbatch':True}
    info['trainable_frac']=info['n_trainable_entries']/info['n_params']
    if masks is not None:info.update(mask_rule=method,mask_fraction_per_tensor=.19,mask_rows='the fit rows')
    del model
    snapshots=[];trajectories=[]
    for lr in (.001,.01):
        began=time.monotonic();artifact_seconds=0.0;recorded=[]
        torch.manual_seed(0);model=SG.rebuild(params)
        named=dict(model.named_parameters())
        for name,tensor in named.items():tensor.requires_grad_(name in trainable)
        gradient_masks={k:torch.from_numpy(v.astype(np.float32)) for k,v in (masks or {}).items()}
        optimizer=torch.optim.Adam([named[k] for k in trainable],lr=lr,betas=(.9,.999),eps=1e-8,
                                   weight_decay=0.0,foreach=False)
        for step in range(1,301):
            need(time.monotonic()<deadline,'Frozen method wall deadline')
            step_start=time.monotonic();optimizer.zero_grad(set_to_none=True)
            accumulated_backward(model,x_t,y_t,total)
            for key,mask in gradient_masks.items():
                need(named[key].grad is not None,'Expected gradient for fixed saliency mask')
                named[key].grad.mul_(mask)
            optimizer.step()
            phase('optimizer_step',{'lr':lr,'step':step,'seconds':time.monotonic()-step_start,
                                    'microbatch_rows':256,'optimizer_steps_this_fullbatch':1})
            if step in (10,30,100,300):
                loss=accumulated_loss(model,x_t,y_t,total);child=T.export_seq_params(model)
                observation={'implementation':info['implementation'],'lr':lr,'steps':step,
                    'trajectory_elapsed_before_artifact_seconds':time.monotonic()-began,
                    'previous_checkpoint_artifact_seconds':artifact_seconds,
                    'includes_model_rebuild_and_checkpoint_loss':True}
                before=time.monotonic();checkpoint(lr,step,child,loss,observation)
                spent=time.monotonic()-before;artifact_seconds+=spent
                recorded.append(dict(observation,artifact_seconds=spent))
                snapshots.append(({'lr':lr,'steps':step},child,{'fit_loss_at_checkpoint':loss}))
        trajectories.append({'lr':lr,'complete':True,'optimizer_steps':300,
            'trajectory_wall_seconds':time.monotonic()-began,'checkpoint_artifact_seconds':artifact_seconds,
            'checkpoints':recorded})
        del optimizer,model
    need([config for config,_,_ in snapshots]==R.configs(method),'Exact original grid order after accumulation')
    candidates=[]
    for config,child,notes in snapshots:
        # Keep the official order: complete/save the grid before validating
        # frozen entries. Nonfinite children remain raw evidence; there is no
        # accumulation-only early numerical gate or retry.
        R._check_frozen(params,child,trainable,masks)
        candidates.append(CandidatePatch(slot=len(candidates),child=child,config=config,
            hypothesis=f'{method}: declared global-token-mean-accum256-v1, Adam {json.dumps(config,sort_keys=True)}',
            predicted_effect='Fit known grammar/experience while replay and fixed check selection assess retention.',
            notes=notes))
    return candidates,info,{'implementation':info['implementation'],'generation_seconds':time.monotonic()-start,
        'stages':stages,'trajectories':trajectories,'optimizer_steps':600,
        'saliency_backward_fullbatches':int(masks is not None),'numerical_bit_identity_to_official_claimed':False}
