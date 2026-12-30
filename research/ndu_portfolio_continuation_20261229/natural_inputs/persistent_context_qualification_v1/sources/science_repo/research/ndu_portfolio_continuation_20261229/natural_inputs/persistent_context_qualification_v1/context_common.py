"""Actual one-encode episodes and an independent same-C whole-sequence comparison."""
import json
import time
import torch
from context_stream import ContextStream, PROFILE
from context_io import generation, same_tensor, tensor_digest
from qualified_implicit_ndu import Profile, ndu_backup

NDU_PROFILE=Profile(1.,.02,.005,.1,4.,.02)
GROUPS=('input_encoder','context_head','recurrent_body','output_decoder')

def group(name):
    if name.startswith('stem.input_projection.'):return GROUPS[0]
    if name.startswith('context_head.'):return GROUPS[1]
    return GROUPS[3] if name.startswith('decoder.') else GROUPS[2]

def flat(states):return [v for pair in states for v in pair]

def new_stream(kind,model,head,evidence):
    start=time.monotonic()
    digest,metadata=generation(model,head,kind,evidence.source_freeze_sha256)
    stream=ContextStream(model,head,kind,digest)
    evidence.host_phases['generation_and_source_check_seconds']=evidence.host_phases.get('generation_and_source_check_seconds',0.)+time.monotonic()-start
    return stream,metadata

def advance_all(stream):
    history=[]
    for unused in range(stream.steps):
        previous=stream.states;slot=stream.slot;result=stream.advance_one()
        inactive=slot>=stream.valid_steps
        if bool(inactive.any()) and any(not same_tensor(a[inactive],b[inactive]) for a,b in zip(flat(previous),flat(stream.states))):
            raise AssertionError('invalid events changed any fast state')
        if result['slot']!=slot+1:raise AssertionError('one event consumed')
        history.append(stream.states)
    return history

def episode(kind,model,head,source,target,lengths,evidence,label,gradient):
    evidence.emit(kind+'.'+label+'.enter')
    stream,metadata=new_stream(kind,model,head,evidence)
    x=source.detach().clone().requires_grad_(gradient)
    out=None;history=[]
    try:
        c=stream.encode_once(x,lengths)
        history=advance_all(stream);out=stream.decode()
        if any(v is x for v in stream.__dict__.values()):raise AssertionError('external input retained in inference interface')
        yhat=out['reconstruction']
        if kind=='image':
            losses=(yhat-target).square().reshape(4,-1).mean(1);y=-.25-losses
        else:
            mask=torch.arange(4096)[None,:]<lengths[:,None]
            losses=((yhat-target).square()*mask).sum(1)/lengths;y=-.25-.5*losses
        low=-1.25 if kind=='image' else -2.25
        if y.shape!=(4,) or not bool(torch.isfinite(y).all()) or not bool(((y>=low)&(y<=-.25)).all()):
            raise ValueError('declared content continuation support')
        artifact=evidence.save_tensors(kind+'.'+label+'.pt',dict(input=x,context=c,
            reconstruction=yhat,latent=out['latent'],states=flat(stream.states),
            history=[flat(s) for s in history],continuation=y,loss=losses,
            generation=stream.generation,generation_metadata_json=json.dumps(metadata,sort_keys=True,allow_nan=False)))
        u=ndu_backup(y,torch.zeros(4,dtype=torch.float64),torch.tensor(0.,dtype=torch.float64),NDU_PROFILE,evidence.trace)
        evidence.emit(kind+'.'+label+'.done',dict(utility=float(u.detach()),artifact=artifact,generation=stream.generation))
        return dict(stream=stream,source=x,context=c,output=out,y=y,u=u,artifact=artifact)
    finally:
        evidence.keep_episode(kind+'.'+label,stream,dict(
            logical_named_tensor_bytes=dict(context=0 if stream.context is None else stream.context.numel()*stream.context.element_size(),
                fast_states=0 if stream.states is None else sum(v.numel()*v.element_size() for v in flat(stream.states)),
                valid_metadata=0 if stream.valid_steps is None else stream.valid_steps.numel()*stream.valid_steps.element_size(),
                state_history=sum(v.numel()*v.element_size() for states in history for v in flat(states))),
            gradient_graph_attached=gradient,autograd_graph_allocation_bytes=None,
            logical_sizes_are_not_unique_storage_or_total_process_memory=True))

def close_numeric(a,b):
    return a.shape==b.shape and a.dtype==b.dtype and bool(torch.isfinite(a).all()) and bool(torch.isfinite(b).all()) and bool(torch.allclose(a,b,atol=2e-12,rtol=2e-10))

def functional(kind,model,head,source,lengths,evidence):
    evidence.emit(kind+'.functional.enter')
    stream,metadata=new_stream(kind,model,head,evidence);before=evidence.meter.totals()
    record=dict(kind=kind,passed=False,reference_is_separate_charged_path=True)
    evidence.live['functional']=record
    with torch.no_grad():
        try:
            c=stream.encode_once(source,lengths);c_id=id(c);valid_id=id(stream.valid_steps)
            partial0=stream.decode()
            stream.advance_one();states1=stream.states;partial1=stream.decode()
            history=[states1]
            while stream.slot<stream.steps:
                previous=stream.states;slot=stream.slot;stream.advance_one()
                inactive=slot>=stream.valid_steps
                if bool(inactive.any()) and any(not same_tensor(a[inactive],b[inactive]) for a,b in zip(flat(previous),flat(stream.states))):
                    raise AssertionError('functional invalid suffix changed fast state')
                history.append(stream.states)
            terminal=stream.decode();first_states=stream.states
            start=time.monotonic()
            repeated=c[:,None,:].expand(-1,stream.steps,-1)
            initial=tuple((torch.full_like(c,.5),torch.full_like(c,.5)) for _ in range(2))
            hidden,final,cache=model.stem._forward_blocks(repeated,initial,True,None,'sequential')
            rows=torch.arange(c.shape[0]);last=stream.valid_steps-1
            reference1=[cache[layer][key][:,0] for layer in range(2) for key in ('b','ready')]
            referenceT=[cache[layer][key][rows,last] for layer in range(2) for key in ('b','ready')]
            latent=torch.cat(referenceT,-1);reference_output=model.decode(latent)
            evidence.host_phases['same_C_whole_reference_seconds']=evidence.host_phases.get('same_C_whole_reference_seconds',0.)+time.monotonic()-start
            record['step_vs_whole']=dict(
                slot1=all(close_numeric(a,b) for a,b in zip(flat(states1),reference1)),
                slotT=all(close_numeric(a,b) for a,b in zip(flat(first_states),referenceT)),
                decoder=close_numeric(terminal['reconstruction'],reference_output),
                absolute_tolerance=2e-12,relative_tolerance=2e-10)
            count_before_reset=evidence.meter.totals()
            stream.reset_fast_preserving_context()
            reset_history=advance_all(stream);reset_output=stream.decode()
            record['reset']=dict(same_context_object=id(stream.context)==c_id,
                same_valid_metadata=id(stream.valid_steps)==valid_id,
                same_context_value=same_tensor(c,stream.context),
                same_states=all(same_tensor(a,b) for a,b in zip(flat(first_states),flat(stream.states))),
                same_output=same_tensor(terminal['reconstruction'],reset_output['reconstruction']),
                no_reencoding=evidence.meter.totals()['input_projection_completed']==count_before_reset['input_projection_completed'])
            before_reject=evidence.meter.totals();events=len(stream.events);exceptions=[]
            for label,call in [('extra_terminal_advance',stream.advance_one),('poisoned_decode_retry',stream.decode)]:
                try:call()
                except Exception as error:exceptions.append(dict(label=label,type=type(error).__name__,error=str(error)))
                else:raise AssertionError('terminal/poison guard accepted')
            record['terminal_guard']=dict(exceptions=exceptions,learned_meter_unchanged=evidence.meter.totals()==before_reject,
                one_failed_attempt_only=len(stream.events)==events+1,poisoned=stream.poisoned)
            record['named_storage']=dict(context_bytes=c.numel()*c.element_size(),
                fast_state_bytes=sum(v.numel()*v.element_size() for v in flat(stream.states)),
                valid_metadata_bytes=stream.valid_steps.numel()*stream.valid_steps.element_size(),
                whole_reference_cache_bytes=sum(cache[i][k].numel()*cache[i][k].element_size() for i in range(2) for k in ('b','ready')),
                these_are_logical_tensor_sizes_not_total_residency=True)
            record['artifact']=evidence.save_tensors(kind+'.functional.pt',dict(context=c,valid_steps=stream.valid_steps,
                partial0=partial0,partial1=partial1,terminal=terminal,reset=reset_output,
                first_history=[flat(s) for s in history],reset_history=[flat(s) for s in reset_history],
                reference_slot1=reference1,reference_slotT=referenceT,reference_output=reference_output,
                cache=[dict(b=cache[i]['b'],ready=cache[i]['ready']) for i in range(2)],
                generation_metadata_json=json.dumps(metadata,sort_keys=True,allow_nan=False)))
            good=(all(record['step_vs_whole'][k] for k in ('slot1','slotT','decoder'))
                  and all(record['reset'].values()) and record['terminal_guard']['learned_meter_unchanged']
                  and record['terminal_guard']['one_failed_attempt_only'] and stream.poisoned
                  and len(exceptions)==2 and exceptions[0]['type']=='ValueError'
                  and exceptions[1]['type']=='RuntimeError' and exceptions[1]['error']=='poisoned stream cannot retry'
                  and stream.events[-1]['kernel_started'] is False)
            record['passed']=good
            if not good:raise AssertionError('functional same-context/reset/terminal qualification')
        finally:
            evidence.keep_episode(kind+'.functional',stream,record)
            record['meter_before']=before;record['meter_after']=evidence.meter.totals()
    evidence.emit(kind+'.functional.done',dict(passed=record['passed'],artifact=record['artifact']))
    return record
