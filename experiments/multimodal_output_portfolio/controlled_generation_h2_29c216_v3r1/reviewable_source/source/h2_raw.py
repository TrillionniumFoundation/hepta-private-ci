"""Full current precodec raw carry; alpha1/2, never atanh reconstruction."""
import numpy as np
import modal_actuators as act
from natural400_common import checked,owned,seal,stable_tanh_derivative
import h2_contract as C


def _identity(t):
    meta=(C.PROFILE,t['base_identity'],t['actuator_identity'],t['packet_identity'],t['path'],t['origin'],t['alpha'])
    arrays=tuple(('raw%d'%i,v) for i,v in enumerate(t['raws']))+tuple(('out%d'%i,v) for i,v in enumerate(t['outputs']))
    return seal('h2-current-raw:'+repr(meta),arrays)


def validate(t):
    if type(t) is not dict or t.get('profile')!=C.PROFILE:raise TypeError('New complete current-raw state')
    C.path(t['path'])
    for k in ('base_identity','actuator_identity','packet_identity','origin'):C.sha(t[k],k)
    if (t['alpha']!='1/2' or type(t['raws']) is not tuple or type(t['outputs']) is not tuple
            or len(t['raws'])!=4 or len(t['outputs'])!=4):raise ValueError('Four complete current raw/output arrays')
    for m,shape in enumerate(C.SHAPES):
        checked(t['raws'][m],shape,'H2 raw');checked(t['outputs'][m],shape,'H2 output')
        if np.any(np.abs(t['raws'][m])>256):raise ValueError('Bounded raw domain, no clipping')
        if m and np.any(np.abs(t['outputs'][m])>1):raise ValueError('Unit numeric output')
    if t['raws'][0].tobytes()!=t['outputs'][0].tobytes() or t['identity']!=_identity(t):
        raise ValueError('Raw/output identity or text equality')
    return t


def _make(base,owner,packet,path,raws,outputs,origin):
    t={'profile':C.PROFILE,'base_identity':base.identity,'actuator_identity':owner.identity,
       'packet_identity':packet.identity,'path':path,'raws':tuple(owned(v) for v in raws),
       'outputs':tuple(owned(v) for v in outputs),'origin':origin,'alpha':'1/2'}
    t['identity']=_identity(t)
    return t


def root_from_actual(base,owner,packet,common):
    import modal_execution as old
    root,steps=common['root'],common['steps'];old.validate(base,owner,packet,root)
    if root.kind!='root' or type(steps) is not tuple or len(steps)!=4:raise ValueError('Actual original root prefix')
    raws=[np.array(v[0],copy=True) for v in root.composed_tape.head_tape.raws]
    raws[0]=raws[0].reshape(64,257);previous=root
    for m,frame in enumerate(steps):
        old.validate(base,owner,packet,frame);t=frame.actuator_tape
        if (frame.composed_tape is not root.composed_tape or frame.action!=m+1
            or t['previous'].identity!=previous.output.identity):raise ValueError('Actual simultaneous-root chain')
        if m==0:
            for off in t['positions']:raws[0][off,33:127]=t['text_tape'].text_output[off,33:127]
        else:raws[m][list(t['positions'])]=t['new_raw']
        previous=frame
    if common['frame'] is not steps[-1]:raise ValueError('Original common final output')
    return _make(base,owner,packet,(),raws,common['frame'].output.rows,common['frame'].identity)


def candidate(base,owner,packet,source,mode,*,retain_partial):
    # This temporary old OutputState belongs only to candidate arithmetic.
    # It is never substituted for the actual H2 parent raw memory.
    previous=act.initial_output(base,owner,packet,source)
    retain_partial({'phase':'temporary_candidate_initial_output','returned':previous})
    return act.forward(base,owner,packet,source,previous,mode,0,retain_partial=retain_partial)


def _blend_id(t):
    meta=(C.PROFILE,t['parent_identity'],t['path'],t['source_composed_identity'],
          t['candidate_identity'],t['modality'],t['indices'],str(t['alpha']),t['output']['identity'])
    return seal('h2-blend:'+repr(meta),tuple((k,t[k]) for k in
                ('candidate_raw','parent_raw','delta','scaled','selected_raw','activated')))


def validate_blend(t):
    validate(t['output']);C.path(t['path'])
    if (t['profile']!=C.PROFILE or t['alpha']!=C.ALPHA or t['identity']!=_blend_id(t)
        or t['path']!=t['output']['path'] or t['path'][-1][0]!=t['modality']):
        raise ValueError('Complete current-parent blend tape')
    for k in ('candidate_raw','parent_raw','delta','scaled','selected_raw','activated'):
        checked(t[k],(len(t['indices']),),'retained blend '+k)
    return t


def blend(base,owner,packet,parent,source,tape,path,*,retain_partial):
    validate(parent);C.path(path);act.validate_return(base,packet,source,tape)
    m=tape['modality'];positions=tape['positions']
    if (path[:-1]!=parent['path'] or path[-1][0]!=m or parent['base_identity']!=base.identity
        or parent['actuator_identity']!=owner.identity or parent['packet_identity']!=packet.identity):
        raise ValueError('Actual parent raw/source and child path')
    raws=[np.array(x,copy=True) for x in parent['raws']]
    outputs=[np.array(x,copy=True) for x in parent['outputs']]
    indices=tuple((off,c) for off in positions for c in range(33,127)) if m==0 else positions
    proposed=(np.asarray([tape['text_tape'].text_output[j] for j in indices],dtype='<f8') if m==0 else tape['new_raw'])
    previous=np.asarray([parent['raws'][m][j] for j in indices],dtype='<f8')
    delta=np.zeros(len(indices),dtype='<f8');scaled=np.zeros_like(delta)
    updated=np.zeros_like(delta);activated=np.zeros_like(delta);completed=0
    try:
        for k,j in enumerate(indices):
            delta[k]=float(proposed[k])-float(previous[k]);scaled[k]=.5*float(delta[k])
            updated[k]=float(previous[k])+float(scaled[k])
            activated[k]=float(updated[k]) if m==0 else float(np.tanh(updated[k]))
            raws[m][j]=updated[k];outputs[m][j]=activated[k];completed=k+1
    except BaseException as error:
        retain_partial({'profile':C.PROFILE,'phase':'failed_blend_prefix','path':path,'completed':completed,
            'indices':indices,'candidate_raw':proposed,'parent_raw':previous,'delta':delta,'scaled':scaled,
            'raw':updated,'activated':activated,'outputs':tuple(outputs),
            'error':{'type':type(error).__name__,'message':str(error)},'uncomputed_zero_entries_are_placeholders':True})
        raise
    output=_make(base,owner,packet,path,raws,outputs,source.identity)
    result={'profile':C.PROFILE,'parent_identity':parent['identity'],'path':path,
        'source_composed_identity':source.identity,'candidate_identity':tape['identity'],'modality':m,
        'indices':indices,'candidate_raw':owned(proposed),'parent_raw':owned(previous),'delta':owned(delta),
        'scaled':owned(scaled),'selected_raw':owned(updated),'activated':owned(activated),'output':output,
        'alpha':C.ALPHA,'actual_current_candidate_called':True,'old_overwrite_output_used_as_carry':False}
    result['identity']=_blend_id(result)
    return result


def raw_from_output_bar(value,output_bar):
    validate(value)
    if type(output_bar) is not tuple or len(output_bar)!=4:raise TypeError('Four complete output seeds')
    result=[]
    for m,(bar,shape) in enumerate(zip(output_bar,C.SHAPES)):
        checked(bar,shape,'fresh output cotangent')
        result.append(owned(bar if m==0 else bar*stable_tanh_derivative(value['raws'][m])))
    return tuple(result)


def split_carry(t,raw_bar):
    validate_blend(t)
    if type(raw_bar) is not tuple or len(raw_bar)!=4:raise ValueError('Four raw carry seeds')
    previous=[np.array(v,copy=True) for v in raw_bar];m=t['modality'];selected=np.zeros(C.SHAPES[m],dtype='<f8')
    for bar,shape in zip(raw_bar,C.SHAPES):checked(bar,shape,'already-raw carry')
    for index in t['indices']:
        selected[index]=.5*raw_bar[m][index];previous[m][index]=.5*raw_bar[m][index]
    return {'parent_raw':tuple(owned(v) for v in previous),'candidate_raw':owned(selected),
            'post_tanh_derivative_reapplied':False,'alpha_trained':False}


def candidate_raw_pullback(base,packet,source,tape,raw_bar,*,retain):
    from h2_calls import call
    import text_block as text
    act.validate_return(base,packet,source,tape);m=tape['modality']
    checked(raw_bar,C.SHAPES[m],'selected raw candidate seed')
    selected=np.zeros_like(raw_bar)
    if m==0:
        for off in tape['positions']:selected[off,33:127]=raw_bar[off,33:127]
    else:selected[list(tape['positions'])]=raw_bar[list(tape['positions'])]
    if np.any(selected!=raw_bar):raise ValueError('Candidate seed outside adopted raw coordinates')
    feature=owned(raw_bar.reshape(1,-1)@base.head_owner.weights[m])
    tw=np.zeros_like(tape['owner'].text_owner.weight);tb=np.zeros_like(tape['owner'].text_owner.bias)
    nw=tuple(np.zeros_like(v) for v in tape['owner'].weights);nb=tuple(np.zeros_like(v) for v in tape['owner'].biases)
    stencil=None
    if m==0:
        local=call(retain,'h2.original_text_affine_reverse',text.pullback_affine,tape['text_tape'],raw_bar[None,...])
        tw,tb=local['weight'],local['bias'];feature=owned(feature+local['additional_features'])
    else:
        design_bar=np.zeros_like(tape['design'])
        for j,off in enumerate(tape['positions']):
            slot=tape['slots'][j];bar=tape['owner'].beta*raw_bar[off]
            nw[m-1][slot]+=bar*tape['design'][j];nb[m-1][slot]+=bar
            design_bar[j]=bar*tape['owner'].weights[m-1][slot]
        feature=owned(feature+design_bar[:,:16].sum(axis=0)[None,:])
        stencil={'hint':owned(design_bar[:,16]),'spread':owned(design_bar[:,17]),'visible_values_fixed':True}
    return {'text_weight':owned(tw),'text_bias':owned(tb),'numeric_weights':tuple(owned(v) for v in nw),
        'numeric_biases':tuple(owned(v) for v in nb),'features':feature,'head_raw_bar':owned(raw_bar),
        'visible_stencil':stencil,'fixed_head_parameter_bars_materialized':False,
        'hard_gradient':False,'tanh_factor_applied_in_this_raw_pullback':False}
