"""A fixed full-parameter baseline using the injected original cached/objective.

No checkpoint loader, provider authority, DEV selection, or production write.
"""
import hashlib
import math
import random
import time
import numpy as np


def bump(work,key,n=1):
    work[key]=work.get(key,0)+n


def words(tensor,torch,work):
    if not isinstance(tensor,torch.Tensor) or tensor.dtype!=torch.float32:
        raise ValueError("complete original F32 state required")
    source=tensor.detach().cpu().contiguous().numpy()
    value=np.array(source,dtype="<f4",order="C",copy=True)
    if value.tobytes()!=source.tobytes():raise ValueError("F32 copy words differ")
    bump(work,"tensor_words_copied",value.size)
    value.flags.writeable=False
    return value


def same_state(net,saved,torch,work):
    state=net.state_dict()
    return set(state)==set(saved) and all(words(state[k],torch,work).tobytes()==v.tobytes() for k,v in saved.items())


def run_trial(net,namespace,train_sets,seed,*,work,prefix,emit_snapshot,budget):
    import torch
    if work or prefix or type(seed)is not int or seed not in (0,1,2):
        raise ValueError("new fixed seed0/1/2 trial required")
    if not isinstance(namespace,dict):raise ValueError("original AST namespace dict")
    functions={key:namespace.get(key) for key in ("cached","objective","chunks")}
    if any(not callable(f) for f in functions.values()) or any(
            functions[key].__globals__ is not namespace for key in ("cached","objective")):
        raise ValueError("original cached/objective global namespace")
    def index_words(x):
        if isinstance(x,np.ndarray) and x.dtype==np.dtype("<i8") and x.ndim==1:return np.ascontiguousarray(x)
        if isinstance(x,torch.Tensor) and x.dtype==torch.int64 and x.ndim==1:return x.detach().cpu().contiguous().numpy()
        raise ValueError("original NumPy/Torch int64 index vector")
    if len(train_sets)!=3 or any(index_words(x).shape!=(2048,) for x in train_sets):
        raise ValueError("three fixed original TRAIN2048 index sets")
    index_pins=[hashlib.sha256(index_words(x).tobytes()).hexdigest() for x in train_sets]
    params=dict(net.named_parameters());buffers=dict(net.named_buffers())
    if len(params)!=17 or len(buffers)!=13 or set(net.state_dict())!=set(params)|set(buffers):
        raise ValueError("original17 Parameters/13 buffers/30 state contract")
    if any(not p.requires_grad or p.grad is not None for p in params.values()):
        raise ValueError("all17 trainable; original gradients must be None")
    heads=list(net.head)
    if len(heads)!=3 or any(tuple(h.weight.shape)!=(16,64) or h.weight._backward_hooks for h in heads):
        raise ValueError("original three unhooked64-to16 heads")
    if net._forward_pre_hooks or net._forward_hooks or torch.is_autocast_enabled("cpu") or torch.is_autocast_enabled("cuda"):
        raise ValueError("unhooked original forward and no autocast")
    started_cpu,started_wall=time.process_time(),time.monotonic()
    work.update(complete=False,seed=seed,optimizer_updates_attempted=0,optimizer_updates_completed=0,
        cached_calls_attempted=0,cached_calls_completed=0,head_backward_entry_calls=0,
        paired_rows_attempted=0,paired_rows_completed=0,snapshots_attempted=0,snapshots_completed=0,
        no_grad_forward_calls_attempted=0,no_grad_forward_calls_completed=0,
        grad_forward_calls_attempted=0,grad_forward_calls_completed=0,
        no_grad_forward_rows_attempted=0,no_grad_forward_rows_completed=0,
        grad_forward_rows_attempted=0,grad_forward_rows_completed=0)
    original={k:words(v,torch,work) for k,v in net.state_dict().items()}
    if any(not np.isfinite(x).all() for x in original.values()):raise ValueError("finite original state")
    protected={k:original[k] for k in buffers}
    modes=[(m,bool(m.training)) for m in net.modules()]
    rng=(random.getstate(),np.random.get_state(),torch.get_rng_state(),
         torch.cuda.get_rng_state_all() if torch.cuda.is_initialized() else None)
    handles=[];installed=False;cached_active=False;optimizer_active=False;callback_active=False
    def check_buffers():
        now=dict(net.named_buffers())
        if set(now)!=set(protected) or any(words(now[k],torch,work).tobytes()!=v.tobytes() for k,v in protected.items()):
            raise ValueError("protected buffer words changed")
        bump(work,"protected_buffer_checks_completed")
    def checked_chunks(x,size):
        for value in functions["chunks"](x,size):
            budget();bump(work,"original_chunks_yielded")
            yield value
    def forward_before(_module,args):
        if callback_active:return
        if len(args)!=2 or type(args[0])is not int or args[0]not in (0,1,2) or not 1<=len(args[1])<=8:
            raise ValueError("original cached microbatch8 forward")
        if isinstance(args[1],np.ndarray)!=isinstance(train_sets[args[0]],np.ndarray):
            raise ValueError("original index container changed")
        index_words(args[1])
        phase="grad" if torch.is_grad_enabled() else "no_grad"
        bump(work,phase+"_forward_calls_attempted");bump(work,phase+"_forward_rows_attempted",len(args[1]));budget()
    def forward_after(_module,args,out):
        if callback_active:return
        phase="grad" if torch.is_grad_enabled() else "no_grad"
        bump(work,phase+"_forward_calls_completed");bump(work,phase+"_forward_rows_completed",len(args[1]))
        if not isinstance(out,torch.Tensor) or out.dtype!=torch.float32 or out.shape!=(len(args[1]),16):
            raise ValueError("original F32 readout result")
        budget()
    def backward_entry(gradient):
        bump(work,"head_backward_entry_calls");bump(work,"head_backward_gradient_words",gradient.numel())
        budget()
        return gradient
    def snapshot(step):
        nonlocal callback_active
        budget();check_buffers()
        state={k:words(v,torch,work) for k,v in net.state_dict().items()}
        if len(state)!=30 or any(not np.isfinite(x).all() for x in state.values()):
            raise ValueError("complete finite30 state snapshot")
        if step==0 and any(state[k].tobytes()!=v.tobytes() for k,v in original.items()):
            raise ValueError("snapshot0 must equal every original word")
        bump(work,"snapshots_attempted")
        prefix.append(dict(kind="SNAPSHOT",step=step,state=state,work=dict(work)))
        snapshot_modes=[(m,bool(m.training)) for m in net.modules()]
        try:
            net.eval();callback_active=True
            with torch.no_grad():emit_snapshot(step,state,dict(work))
            if any(m.training for m,_old in snapshot_modes):raise ValueError("snapshot callback changed eval mode")
        finally:
            callback_active=False
            for module,mode in snapshot_modes:module.training=mode
        if not same_state(net,state,torch,work):raise ValueError("snapshot callback mutated model")
        if namespace.get("cached")is not functions["cached"] or namespace.get("objective")is not functions["objective"] or namespace.get("chunks")is not checked_chunks:
            raise ValueError("snapshot callback changed original source namespace")
        check_buffers();bump(work,"snapshots_completed");budget()
    try:
        namespace["chunks"]=checked_chunks;installed=True
        handles.append(net.register_forward_pre_hook(forward_before))
        handles.append(net.register_forward_hook(forward_after))
        handles.extend(h.weight.register_hook(backward_entry) for h in heads)
        generator=torch.Generator(device="cpu").manual_seed(seed)
        with torch.enable_grad():
            net.train(True)
            optimizer=torch.optim.AdamW(list(params.values()),lr=.002,betas=(.9,.999),
                eps=1e-8,weight_decay=.01,foreach=False)
            snapshot(0)
            order=None;offset=2048
            for step in range(1,129):
                budget()
                if order is None or offset==2048:
                    order=torch.randperm(2048,generator=generator,device="cpu");offset=0
                    bump(work,"epochs_started");bump(work,"permutation_words",2048)
                positions=order[offset:min(offset+24,2048)];offset+=len(positions)
                batch=[x[positions.numpy()] if isinstance(x,np.ndarray) else x.index_select(0,positions.to(x.device)) for x in train_sets]
                prefix.append(dict(kind="STEP_STARTED",step=step,rows=len(positions),
                    position_sha256=hashlib.sha256(positions.numpy().tobytes()).hexdigest()))
                optimizer.zero_grad(set_to_none=True)
                cached_active=True;bump(work,"cached_calls_attempted");bump(work,"paired_rows_attempted",len(positions))
                loss=functions["cached"](net,batch,mb=8)
                cached_active=False;bump(work,"cached_calls_completed");bump(work,"paired_rows_completed",len(positions))
                if type(loss)is not float or not math.isfinite(loss):raise ValueError("finite original cached loss")
                check_buffers();budget()
                if any(p.grad is None or p.grad.is_sparse or not bool(torch.isfinite(p.grad).all()) for p in params.values()):
                    raise ValueError("finite dense gradients for all17 Parameters")
                bump(work,"gradient_tensors_checked",17)
                norm=torch.nn.utils.clip_grad_norm_(list(params.values()),1.,error_if_nonfinite=True,foreach=False)
                bump(work,"gradient_clip_calls_completed")
                optimizer_active=True;bump(work,"optimizer_updates_attempted")
                optimizer.step()
                optimizer_active=False;bump(work,"optimizer_updates_completed")
                if any(not bool(torch.isfinite(p).all()) for p in params.values()):raise ValueError("finite updated parameters")
                check_buffers()
                prefix.append(dict(kind="STEP_COMPLETED",step=step,rows=len(positions),loss=loss,
                                   preclip_norm=float(norm),work=dict(work)))
                budget()
                if step in (32,128):snapshot(step)
    except BaseException as exc:
        work["failure_type"]=type(exc).__name__;work["failure_message"]=str(exc)[:512]
        prefix.append(dict(kind="FAILED_PREFIX",work=dict(work)))
        raise
    finally:
        errors=[]
        work["unresolved_original_cached_calls"]=int(cached_active)
        work["unresolved_optimizer_updates"]=int(optimizer_active)
        work["completed_objective_and_leaf_gradient_calls_lower"]=work["cached_calls_completed"]
        work["opaque_objective_and_leaf_gradient_calls_upper"]=int(cached_active)
        for handle in handles:
            try:handle.remove()
            except BaseException as exc:errors.append(type(exc).__name__)
        work["original_namespace_unchanged"]=all(namespace.get(k)is v for k,v in functions.items() if k!="chunks") and (
            namespace.get("chunks")is (checked_chunks if installed else functions["chunks"]))
        namespace.update(functions)
        with torch.no_grad():
            state=net.state_dict()
            for k,value in original.items():
                try:state[k].copy_(torch.from_numpy(np.array(value,copy=True)).to(state[k].device))
                except BaseException as exc:errors.append(type(exc).__name__)
            for p in params.values():p.grad=None
        for module,mode in modes:module.training=mode
        try:
            random.setstate(rng[0]);np.random.set_state(rng[1]);torch.set_rng_state(rng[2])
            if rng[3]is not None:torch.cuda.set_rng_state_all(rng[3])
            elif torch.cuda.is_initialized():errors.append("UnexpectedCUDAInitialization")
        except BaseException as exc:errors.append(type(exc).__name__)
        work["whole_model_words_restored"]=same_state(net,original,torch,work)
        work["training_modes_restored"]=all(bool(m.training)==old for m,old in modes)
        work["gradient_slots_restored"]=all(p.grad is None for p in params.values())
        work["temporary_hooks_removed"]=not net._forward_pre_hooks and not net._forward_hooks and all(not h.weight._backward_hooks for h in heads)
        work["namespace_restored"]=all(namespace.get(k)is v for k,v in functions.items())
        current_np=np.random.get_state()
        work["rng_restored"]=random.getstate()==rng[0] and current_np[0]==rng[1][0] and np.array_equal(
            current_np[1],rng[1][1]) and current_np[2:]==rng[1][2:] and torch.equal(torch.get_rng_state(),rng[2])
        if rng[3]is not None:
            actual=torch.cuda.get_rng_state_all()
            work["rng_restored"]=work["rng_restored"] and len(actual)==len(rng[3]) and all(torch.equal(a,b) for a,b in zip(actual,rng[3]))
        work["original_index_words_unchanged"]=[hashlib.sha256(index_words(x).tobytes()).hexdigest() for x in train_sets]==index_pins
        work["snapshot_callback_forward_counts_owned_by_outer"]=True
        work["cleanup_errors"]=errors
        work["body_cpu_seconds"]=time.process_time()-started_cpu;work["body_wall_seconds"]=time.monotonic()-started_wall
        if errors or not all(work[k] for k in ("whole_model_words_restored","training_modes_restored","gradient_slots_restored","temporary_hooks_removed","namespace_restored","original_namespace_unchanged","rng_restored","original_index_words_unchanged")):
            raise RuntimeError("fullBP restoration/source contract failed")
    if work["optimizer_updates_completed"]!=128 or work["paired_rows_completed"]!=3056 or work["snapshots_completed"]!=3:
        raise ValueError("fixed128-update/3056-row/3-snapshot contract")
    budget();work["complete"]=True
    return dict(schema="hepta-scalenet-full-bp-trial-v1",seed=seed,work=dict(work),
                original_source_and_checkpoint_authenticated_here=False,
                callback_ack_is_durability_proof=False,original_training_trajectory_reproduced=False,
                snapshot_steps=[0,32,128],production_adoption=False)
