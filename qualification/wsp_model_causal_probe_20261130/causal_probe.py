"""Fixed local causal probes of the original unfused full-cell series.

No checkpoint/data loader, quote, bank construction, candidate or optimizer.
The caller authenticates source, original state, indices, eval/no-grad and owner.
"""
import hashlib
import time
import numpy as np


def bump(work,key,n=1):
    work[key]=work.get(key,0)+n


def copied(tensor,torch,work):
    if not isinstance(tensor,torch.Tensor) or tensor.dtype!=torch.float32:
        raise ValueError("original F32 tensor required")
    source=tensor.detach().cpu().contiguous().numpy()
    value=np.array(source,dtype="<f4",order="C",copy=True)
    if value.tobytes()!=source.tobytes():
        raise ValueError("complete F32 copy differs")
    bump(work,"tensor_words_copied",value.size)
    value.flags.writeable=False
    return value


def pin(value):
    raw=value.tobytes()
    return dict(shape=list(value.shape),dtype=value.dtype.str,bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())


def causal_probe(model,sets,*,work,prefix,emit,budget):
    import torch
    if work or prefix:raise ValueError("fresh fixed causal phase")
    if model.training or torch.is_grad_enabled():raise ValueError("outer eval/no-grad required")
    def valid_indices(x):
        return (isinstance(x,np.ndarray) and x.dtype==np.dtype("<i8") and x.shape==(32,)) or (
            isinstance(x,torch.Tensor) and x.dtype==torch.int64 and x.shape==(32,))
    if len(sets)!=3 or any(not valid_indices(x) for x in sets):
        raise ValueError("three fixed original NumPy/Torch int64 index sets of32 rows")
    cells=list(model.cells)
    if len(cells)!=2 or any(c.kind!="full" or c.use_fused is not False or c.inp._forward_hooks or c.inp._forward_pre_hooks for c in cells):
        raise ValueError("two original full/unfused cells")
    work.update(feature_calls_attempted=0,feature_calls_completed=0,
                feature_rows_attempted=0,feature_rows_completed=0,
                baseline_series_attempted=0,baseline_series_completed=0,
                intervention_series_attempted=0,intervention_series_completed=0,
                series_row_tick_units_attempted=0,series_row_tick_units_completed=0,
                series_neuron_tick_units_attempted=0,series_neuron_tick_units_completed=0,
                tensor_words_copied=0,emit_attempted=0,emit_completed=0,
                input_projection_edits=0,reset_edits=0,gradient_calls=0,
                original_head_calls=0,new_candidates=0,complete=False)
    started_cpu,started_wall=time.process_time(),time.monotonic()
    originals={k:copied(v,torch,work) for k,v in model.state_dict().items()}
    saved=[("series" in vars(c),vars(c).get("series"),c.series,c.reset.detach().clone()) for c in cells]
    modes=[(m,bool(m.training)) for m in model.modules()]
    captured={};active_view=None;handles=[];reports=[]
    def publish(kind,record):
        event=dict(kind=kind,**record)
        prefix.append(event);bump(work,"emit_attempted")
        emit(event,dict(work));bump(work,"emit_completed");budget()
    def contract(cell,args):
        width=cell.w
        if type(width)is not int or not 1<=width<=512 or len(args)!=5:
            raise ValueError("bounded original cell width/arity")
        if [tuple(x.shape) for x in args]!=[(32,8,width),(32,width,12),(32,width),(32,width),(32,width)]:
            raise ValueError("original32 by8 full-cell state shapes")
        reset=copied(cell.reset,torch,work)
        expected=np.zeros(12,dtype="<f4");expected[4]=1
        if reset.shape!=(12,) or reset.tobytes()!=expected.tobytes():
            raise ValueError("original exact reset onehot at4")
        arrays=[copied(x,torch,work) for x in args]
        if any(not np.isfinite(x).all() for x in arrays):
            raise ValueError("finite original series inputs")
        if arrays[1].tobytes()!=np.broadcast_to(expected,(32,width,12)).tobytes():
            raise ValueError("fixed original initial live distribution")
        if any(np.any(x.view("<u4")) for x in arrays[2:]):
            raise ValueError("original positive-zero rf/last/fire")
        return width,arrays
    def series_call(kind,call,args,width):
        budget();bump(work,kind+"_series_attempted")
        bump(work,"series_row_tick_units_attempted",32*8)
        bump(work,"series_neuron_tick_units_attempted",32*8*width)
        out=call(*args)
        bump(work,kind+"_series_completed")
        bump(work,"series_row_tick_units_completed",32*8)
        bump(work,"series_neuron_tick_units_completed",32*8*width)
        if not isinstance(out,tuple) or len(out)!=5:
            raise ValueError("original five-part series result")
        return out
    def outputs(out,width):
        arrays=[copied(x,torch,work) for x in out]
        if [tuple(x.shape) for x in arrays]!=[(32,8,width),(32,width,12),(32,width),(32,width),(32,width)]:
            raise ValueError("original series output shapes")
        return arrays
    try:
        for i,cell in enumerate(cells):
            def capture(*args,_i=i):
                if active_view is None or (active_view,_i) in captured:
                    raise ValueError("one original full series per cell/view")
                cell=cells[_i];width,source_inputs=contract(cell,args)
                frozen=tuple(x.detach().clone() for x in args)
                inputs=[copied(x,torch,work) for x in frozen]
                if any(a.tobytes()!=b.tobytes() for a,b in zip(inputs,source_inputs)):
                    raise ValueError("original complete input clone words differ")
                out=series_call("baseline",saved[_i][2],args,width)
                arrays=outputs(out,width)
                captured[active_view,_i]=dict(args=frozen,inputs=inputs,outputs=arrays,width=width)
                publish("BASELINE_SERIES",dict(view=active_view,cell=_i,width=width,inputs=inputs,outputs=arrays))
                if any(not np.isfinite(x).all() for x in arrays):raise ValueError("nonfinite original series result")
                return out
            cell.series=capture
        for view,indices in enumerate(sets):
            active_view=view;budget();bump(work,"feature_calls_attempted");bump(work,"feature_rows_attempted",32)
            feature=model.feat(view,indices)
            bump(work,"feature_calls_completed");bump(work,"feature_rows_completed",32)
            value=copied(feature,torch,work)
            publish("BASELINE_FEATURE",dict(view=view,value=value,pin=pin(value)))
            if value.shape!=(32,64) or not np.isfinite(value).all():raise ValueError("original feature result")
            if any((view,i)not in captured for i in range(2)):raise ValueError("both original cells required")
            for i,cell in enumerate(cells):
                old=captured[view,i];width=old["width"]
                for name,tick,preserve in (("PHYSICAL_LAST",7,8),("PHYSICAL_FIRST",0,1),("RESET_RELEASE",None,2)):
                    budget();hook_calls=[]
                    if any(copied(x,torch,work).tobytes()!=v.tobytes() for x,v in zip(old["args"],old["inputs"])):
                        raise ValueError("frozen original series inputs mutated")
                    try:
                        if tick is not None:
                            def intervene(_module,_args,out):
                                if hook_calls or tuple(out.shape)!=(32,8,2*width):
                                    raise ValueError("one original projection return")
                                hook_calls.append(1)
                                changed=out.clone();changed[:,tick,width:]=changed[:,tick,width:]+.5
                                bump(work,"input_projection_edits")
                                return changed
                            handle=cell.inp.register_forward_hook(intervene);handles.append(handle)
                        else:
                            reset=saved[i][3].clone();reset[4]=63/64;reset[5]=1/64
                            cell.reset.copy_(reset);bump(work,"reset_edits")
                        out=series_call("intervention",saved[i][2],old["args"],width)
                        arrays=outputs(out,width)
                        publish("INTERVENTION_RETURN",dict(view=view,cell=i,intervention=name,outputs=arrays))
                        if tick is not None and hook_calls!=[1]:raise ValueError("one physical edit required")
                        if any(not np.isfinite(x).all() for x in arrays):raise ValueError("nonfinite intervention result")
                        changes=[int(np.count_nonzero(a.view("<u4")!=b.view("<u4"))) for a,b in zip(old["outputs"],arrays)]
                        by_tick=[int(np.count_nonzero(old["outputs"][0][:,t].view("<u4")!=arrays[0][:,t].view("<u4"))) for t in range(8)]
                        result=dict(view=view,cell=i,intervention=name,mark_changed_words_by_tick=by_tick,
                            final_state_changed_words=dict(zip(("live","rf","last","fire"),changes[1:])),
                            required_prefix_ticks=preserve,required_prefix_unchanged=not any(by_tick[:preserve]),
                            later_mark_change_observed=bool(any(by_tick[preserve:])),
                            intervention_nonempty=bool(sum(changes[1:])),
                            status="NONEMPTY_FINAL_STATE_INTERVENTION" if sum(changes[1:]) else "INCONCLUSIVE_NO_FINAL_STATE_WORD_CHANGE")
                        reports.append(result);publish("COMPARISON",result)
                        if not result["required_prefix_unchanged"]:raise ValueError("original causal timing contract failed")
                    finally:
                        if tick is not None:
                            if handles:
                                handles[-1].remove();handles.pop()
                        else:cell.reset.copy_(saved[i][3])
    finally:
        cleanup_errors=[]
        for handle in handles:
            try:handle.remove()
            except BaseException as e:cleanup_errors.append(type(e).__name__)
        for cell,(had,raw,_call,reset) in zip(cells,saved):
            try:
                cell.reset.copy_(reset)
                if had:cell.series=raw
                elif "series" in vars(cell):delattr(cell,"series")
            except BaseException as e:cleanup_errors.append(type(e).__name__)
        current=model.state_dict()
        same=set(current)==set(originals)
        if same:same=all(copied(current[k],torch,work).tobytes()==v.tobytes() for k,v in originals.items())
        work["whole_model_words_unchanged_before_emergency_restore"]=same
        if not same:
            for k,value in originals.items():
                if k in current:
                    current[k].copy_(torch.from_numpy(np.array(value,copy=True)).to(current[k].device))
            work["unexpected_model_mutation"]=True
        final=model.state_dict()
        work["whole_model_words_restored"]=set(final)==set(originals) and all(
            copied(final[k],torch,work).tobytes()==v.tobytes() for k,v in originals.items())
        work["instance_series_restored"]=all(("series" in vars(c))==had and (not had or vars(c)["series"] is raw)
            for c,(had,raw,_call,_reset) in zip(cells,saved))
        work["projection_hooks_removed"]=all(not c.inp._forward_hooks and not c.inp._forward_pre_hooks for c in cells)
        work["training_modes_unchanged"]=all(bool(m.training)==old for m,old in modes)
        for module,mode in modes:module.training=mode
        work["training_modes_restored"]=all(bool(m.training)==old for m,old in modes)
        if not work["training_modes_unchanged"]:work["unexpected_model_mutation"]=True
        work["cleanup_errors"]=cleanup_errors
        work["body_cpu_seconds"]=time.process_time()-started_cpu;work["body_wall_seconds"]=time.monotonic()-started_wall
        if cleanup_errors or not all(work[k] for k in ("whole_model_words_restored","instance_series_restored","projection_hooks_removed","training_modes_restored")) or not same or not work["training_modes_unchanged"]:
            raise RuntimeError("causal phase did not preserve the full original model")
    if len(reports)!=18:raise ValueError("exactly three fixed interventions per original cell/view")
    budget();work["complete"]=True
    return dict(schema="hepta-scalenet-causal-probe-v1",reports=reports,work=dict(work),
                original_source_and_checkpoint_authenticated_here=False,
                sink_ack_is_durability_proof=False,model_quality_improvement_proven=False,
                new_quotes_or_bank_construction=0,optimizer_updates=0)
