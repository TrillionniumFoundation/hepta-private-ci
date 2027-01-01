"""Fixed rejected-interface and charged-kernel failures; no hidden retries."""
import time
import torch
from context_stream import ContextHead, ContextStream, PROFILE
from context_common import new_stream, flat
from context_io import all_parameters, restore, snapshot, snapshot_equal, tensor_digest

class InjectedKernelFailure(RuntimeError):
    pass

NAMES=('advance_before_encode','decode_before_encode','reset_before_encode','input_float32',
       'input_shape','input_nonfinite','invalid_length_type','head_float32','model_float32',
       'inference_mode','second_encode','changed_context_version','changed_state_version',
       'changed_length_version','changed_parameter_version','projection_post_failure',
       'block_post_failure','trace_exhaustion','bad_generation','bad_head_seed','parameter_nonfinite',
       'speech_length_zero','speech_length_4097','speech_length_shape')

def state_identity(model,head):
    return dict(tensors={n:dict(sha256=tensor_digest(p),dtype=str(p.dtype),active=p.requires_grad,
                    gradient=None if p.grad is None else tensor_digest(p.grad)) for n,p in all_parameters(model,head)},
                rng=tensor_digest(torch.get_rng_state()),training=[model.training,head.training])

def expected_delta(kind,k,keys):
    result={name:0 for name in keys};steps,dim,out,unused,unused2=PROFILE[kind]
    if 11<=k<=15 or k in (17,18):
        for name in ('input_projection_entries','input_projection_completed','head_entries','head_completed'):result[name]=1
        result['completed_dense_macs']=4*steps*(dim*32+32*32)
    if k==16:
        result['input_projection_entries']=result['input_projection_completed']=1
        result['completed_dense_macs']=4*steps*dim*32
    if k==17:
        result['block_entries']=result['block_completed']=1
        result['completed_block_events']=4;result['completed_dense_macs']+=4*4*32*32
    return result

def run_rejections(kind,model,head,source,lengths,evidence):
    count=21 if kind=='image' else 24
    report=dict(kind=kind,expected_count=count,records=[],passed=False)
    evidence.live['rejections']=report
    for k,name in enumerate(NAMES[:count],1):
        evidence.emit(kind+'.reject.'+name+'.enter')
        saved=snapshot(model,head);before=evidence.meter.totals();initial=state_identity(model,head)
        row=dict(index=k,name=name,passed=False,before=initial,meter_before=before,interface_attempts=0,
                 target_entered=False,exception=None,poison_retry=None)
        report['records'].append(row)
        stream=None;handles=[];fault_calls=[0];primary=None;started=time.monotonic()
        def invoke(label,call):
            evidence.check();row['interface_attempts']+=1;row['last_interface']=label
            return call()
        def fault(label):
            def hook(module,args,out):
                fault_calls[0]+=1
                raise InjectedKernelFailure(label)
            return hook
        expected_type=ValueError;expected_text=None
        try:
            with torch.no_grad():
                if k==19:
                    action=lambda:ContextStream(model,head,kind,'invalid')
                    expected_text='caller-frozen generation identity required'
                elif k==20:
                    action=lambda:ContextHead(kind,-1)
                    expected_text='explicit supported modality and initialization seed'
                else:
                    stream,metadata=new_stream(kind,model,head,evidence)
                    if 11<=k<=15 or k in (17,18):invoke('prepare_encode',lambda:stream.encode_once(source,lengths))
                    if k==1:
                        action=stream.advance_one;expected_text='encoded stream with an unconsumed declared event required'
                    elif k==2:action=stream.decode;expected_text='encode before explicit decode'
                    elif k==3:action=stream.reset_fast_preserving_context;expected_text='no context to preserve'
                    elif k==4:action=lambda:stream.encode_once(source.float(),lengths)
                    elif k==5:action=lambda:stream.encode_once(source[...,:-1],lengths)
                    elif k==6:
                        bad=source.clone();bad.reshape(-1)[0]=float('nan')
                        action=lambda:stream.encode_once(bad,lengths)
                    elif k==7:
                        bad_lengths=torch.ones(4,dtype=torch.int64) if kind=='image' else lengths.float()
                        action=lambda:stream.encode_once(source,bad_lengths)
                    elif k==8:head.float();action=lambda:stream.encode_once(source,lengths)
                    elif k==9:model.float();action=lambda:stream.encode_once(source,lengths)
                    elif k==10:
                        def action():
                            with torch.inference_mode():return stream.encode_once(source,lengths)
                        expected_text='use no_grad for inference; versioned tensors are required'
                    elif k==11:
                        action=lambda:stream.encode_once(source,lengths)
                        expected_text='one encoding per stream; use a new charged episode'
                    elif k==12:
                        stream.context.add_(0);action=stream.advance_one;expected_text='context was changed in place'
                    elif k==13:
                        stream.states[0][0].add_(0);action=stream.advance_one;expected_text='fast state was changed outside the stream'
                    elif k==14:
                        stream.valid_steps.add_(0);action=stream.advance_one;expected_text='valid event metadata was changed outside the stream'
                    elif k==15:
                        next(model.parameters()).add_(0);action=stream.advance_one;expected_text='parameters changed within one context episode'
                    elif k==16:
                        handles.append(model.stem.input_projection.register_forward_hook(fault('projection fault after completed hook')))
                        action=lambda:stream.encode_once(source,lengths)
                        expected_type=InjectedKernelFailure;expected_text='projection fault after completed hook'
                    elif k==17:
                        handles.append(model.stem.blocks[0].register_forward_hook(fault('block fault after completed hook')))
                        row['state_ids_before_fault']=[id(x) for x in flat(stream.states)]
                        row['state_digests_before_fault']=[tensor_digest(x) for x in flat(stream.states)]
                        row['meter_before_fault']=evidence.meter.totals()
                        action=stream.advance_one
                        expected_type=InjectedKernelFailure;expected_text='block fault after completed hook'
                    elif k==18:
                        for unused in range(255):invoke('prepare_reset',stream.reset_fast_preserving_context)
                        action=stream.reset_fast_preserving_context
                        expected_type=RuntimeError;expected_text='bounded attempt trace exhausted'
                    elif k==21:
                        next(model.parameters()).reshape(-1)[0]=float('nan');action=lambda:stream.encode_once(source,lengths)
                    elif k in (22,23):
                        bad_lengths=lengths.clone();bad_lengths[0]=0 if k==22 else 4097
                        action=lambda:stream.encode_once(source,bad_lengths)
                    elif k==24:action=lambda:stream.encode_once(source,lengths[:,None])
                    if expected_text is None:
                        if k in (4,6):expected_text='bounded finite CPU float64 input batch'
                        elif k in (8,9,21):expected_text='all original/head parameters must be finite CPU float64 before compute'
                        else:expected_text='original image input contract' if kind=='image' else 'original speech input/length contract'
                row['target_entered']=True
                try:invoke(name,action)
                except Exception as error:
                    row['exception']=dict(type=type(error).__name__,error=str(error)[:1024])
                    row['expected_rejection']=type(error) is expected_type and str(error)==expected_text
                else:row['expected_rejection']=False

                if stream is not None:
                    row['attempt_trace_length']=len(stream.events)
                    row['poisoned_after_rejection']=stream.poisoned
                    retry_before=evidence.meter.totals();trace_before=len(stream.events)
                    if row['expected_rejection'] and stream.poisoned:
                        try:invoke('poison_retry',stream.decode)
                        except RuntimeError as error:
                            row['poison_retry']=dict(error=str(error),expected=str(error)=='poisoned stream cannot retry')
                        except Exception as error:
                            row['poison_retry']=dict(error=str(error),expected=False,type=type(error).__name__)
                        else:row['poison_retry']=dict(expected=False,error='accepted')
                    else:row['poison_retry']=dict(expected=False,error='not attempted after failed primary guard')
                    row['retry_no_work']=(evidence.meter.totals()==retry_before and len(stream.events)==trace_before)
                    row['rejected_state_identity']=dict(slot=stream.slot,encoded=stream.encoded,
                        context_present=stream.context is not None,states_present=stream.states is not None)
                    if k in (16,17):
                        last=stream.events[-1]
                        row['fault']=dict(calls=fault_calls[0],kernel_started=last['kernel_started'],
                            full_declared_cost_unknown=last['declared_dense_macs_for_completed_call'] is None,
                            unknown_unobserved_kernel_work=last.get('failed_model_kernel_work_unknown'),
                            slot_uncommitted=stream.slot==0,
                            state_uncommitted=(not stream.encoded and stream.context is None and stream.states is None) if k==16 else
                            ([id(v) for v in flat(stream.states)]==row['state_ids_before_fault'] and
                             [tensor_digest(v) for v in flat(stream.states)]==row['state_digests_before_fault']))
                    if k==18:row['trace_cap_exact']=len(stream.events)==256 and all(x['status']=='SUCCEEDED' for x in stream.events)
        except BaseException as error:
            primary=error;row['unexpected_error']=dict(type=type(error).__name__,error=str(error)[:1024]);raise
        finally:
            for handle in handles:handle.remove()
            try:
                restore(model,head,saved)
                row['restored']=snapshot_equal(model,head,saved)
                row['after']=state_identity(model,head)
            except BaseException as error:
                row['restore_error']=dict(type=type(error).__name__,error=str(error)[:512])
                evidence.retention_errors.append(dict(type=type(error).__name__,error=str(error)[:512],phase='rejection restore'))
                if primary is None:raise
            finally:
                row['meter_after']=evidence.meter.totals()
                row['meter_delta']={n:row['meter_after'][n]-before[n] for n in before}
                row['expected_meter_delta']=expected_delta(kind,k,before)
                row['host_seconds']=time.monotonic()-started
                if stream is not None:evidence.keep_episode(kind+'.reject.'+name,stream)
        fault_ok=(k not in (16,17) or row['fault']['calls']==1 and all(v for n,v in row['fault'].items() if n!='calls'))
        poison_ok=(stream is None or row['poisoned_after_rejection'] and row['poison_retry']['expected'] and row['retry_no_work'])
        row['passed']=(row['expected_rejection'] and row['restored'] and row['before']==row['after']
            and row['meter_delta']==row['expected_meter_delta'] and fault_ok and poison_ok
            and (k!=18 or row['trace_cap_exact']))
        evidence.emit(kind+'.reject.'+name+'.done',row)
        if not row['passed']:raise AssertionError('fixed rejection/fault/poison guard: '+name)
    report['passed']=len(report['records'])==count and all(r['passed'] for r in report['records'])
    return report
