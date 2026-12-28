"""Complete finite H2 recursion: children -> fresh C0 -> action/context CE.

This new profile normalizes each retained log law by subtracting its zero-
value raw CE. Original two calls and both log-cotangent paths are retained.
It does not claim the original raw machine profile is unchanged, nor that
ordinary binary64 subtraction is a directed enclosure of the real operator.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import numpy as np
import qvi_batch as q
import natural400_objective_adaptive_actor_native as original
from native_c0_client import fword
from natural400_common import owned,checked
import h2_contract as C
import h2_engine as engine
import h2_native as native
import h2_critic as critic
from h2_calls import call,keep


def normalized_ce(logs, values, *, retain, label):
    checked(logs,values.shape,'Fixed finite retained log-law')
    checked(values,logs.shape,'Complete CE action values')
    if values.ndim!=2 or values.shape[0]!=1 or not 1<=values.shape[1]<=5:
        raise ValueError('One bounded CE row, one to five actions/contexts')
    raw,post=call(retain,label+'.raw',original._ce,logs,values)
    zero,prior=call(retain,label+'.zero',original._ce,logs,np.zeros_like(values))
    result={'schema':'ndu.h2.normalized-retained-log-ce.v1','log_words':owned(logs),
        'values':owned(values),'raw_return':(raw,post),'zero_return':(zero,prior),
        'value':float(raw[0]-zero[0]),'value_bar_unit':owned(post[0]),
        'log_bar_unit':owned((prior[0]-post[0])/C.ETA),'prior':owned(prior[0]),
        'reference':C.CE_REFERENCE,'whole_IEEE_error_bound':None}
    keep(retain,label+'.normalized_return',result)
    if (not math.isfinite(result['value']) or np.any(post<=0) or np.any(prior<=0)
            or not np.isfinite(result['log_bar_unit']).all()):
        raise ValueError('Normalized CE numerical/support admission')
    return result


def _terminal(result,node,definition):
    if (type(result) is not dict or result.get('output_identity')!=node['raw']['identity']
            or result.get('terminal_definition_identity')!=definition
            or result.get('hard_gradient') is not False or type(result.get('value')) is not F
            or not 0<=result['value']<=1 or result.get('kind') not in
            ('retained_hard_constant','declared_smooth_terminal','declared_hard_lower_terminal')):
        raise ValueError('Fixed unit terminal with actual current-output identity')
    bars=result.get('output_gradient')
    if result['kind']=='retained_hard_constant':
        if bars is not None: raise ValueError('No differentiable edge through cached hard values')
    else:
        if type(bars) is not tuple or len(bars)!=4: raise ValueError('Four continuous output seeds')
        for bar,shape in zip(bars,C.SHAPES): checked(bar,shape,'Fixed terminal derivative')
    return result


@dataclass
class Live:
    base:object
    owner:object
    control:object
    rows:tuple
    fees:tuple
    adapter:object
    terminals:tuple
    node_values:tuple
    steps:tuple
    ce_tapes:tuple
    context:dict
    definition:str
    summary:dict
    reversed:bool=False


def forward(base,owner,control,rows,fees,adapter,terminal_provider,*,definition_identity,retain):
    if (type(rows) is not tuple or len(rows)!=2 or type(fees) is not tuple or len(fees)!=2
            or rows[0]['identity']==rows[1]['identity'] or not callable(terminal_provider)):
        raise ValueError('The complete original two DEVELOPMENT contexts')
    C.sha(definition_identity,'terminal definition'); native.admit(adapter,q,live=True)
    for fee in fees: C.validate_fees(fee)
    for key in ('resource_policy_sha256','old_fee_record_sha256','emit','refine','modal_child','critic','first_entry'):
        if fees[0][key]!=fees[1][key]: raise ValueError('Same price rule and stage charges across the two rows')
    # Actual root-preparation copying cost may legitimately differ by row.
    all_terminals=[];all_values=[];all_steps=[];all_ce=[];row_summaries=[]
    for i,(row,fee) in enumerate(zip(rows,fees)):
        engine.validate_graph(base,owner,control,row)
        terminals={}
        for path in C.all_paths():
            result=call(retain,'row%d.%s.terminal'%(i,C.key(path)),terminal_provider,i,path,row['nodes'][path])
            terminals[path]=_terminal(result,row['nodes'][path],definition_identity)
        values={};steps={};ces={};summaries={}
        for path in reversed(C.all_paths()):
            node=row['nodes'][path]
            stop=float(terminals[path]['value']-fee['emit'])
            if len(path)==2:
                values[path]=stop
                summaries[path]={'forced_stop':True,'value':stop,'terminal':terminals[path]['value'],
                                 'critic_fee':F(),'emit_fee':fee['emit']}
                continue
            choice=row['decisions'][path];actions=[stop];step_records=[]
            for mode in C.MODES:
                children=tuple(values[path+((mode,sign),)]-float(fee['modal_child']) for sign in C.SIGNS)
                signal=choice['signals'][mode];probability=float(signal.probability_plus[0])
                entry=fee['first_entry'] if not path else F()
                outside=fee['refine']+entry
                binding={'tree_identity':row['identity'],'owner_identity':base.identity,
                    'input_identity':row['root']['original_root'].input_tape.identity,
                    'node_identity':node['identity'],'kernel_source_id':signal.owner.source_id,
                    'path':path,'action':mode+1,'probability_words':(fword(probability),),
                    'actuator_owner_identity':owner.identity,'critic_owner_identity':control.identity,
                    'resource_policy_identity':fee['identity'],'modal_output_root_identity':node['raw']['identity'],
                    'recursion_profile':C.PROFILE,'ce_reference':C.CE_REFERENCE}
                label='row%d.%s.C0%d'%(i,C.key(path),mode)
                keep(retain,label+'.request',{'binding':binding,'children':children,
                    'outside_fee':outside,'bounds':C.COMMON_BOX,'probability':probability})
                try:
                    step=adapter.forward(node['state'],(children,),(probability,),
                        bounds=adapter.driver.ContinuationBox(-9/16,1.),
                        current_fees=(float(outside),),conditioning=binding)
                except BaseException as error:
                    try:keep(retain,label+'.failure',{'type':type(error).__name__,'message':str(error)})
                    except BaseException as secondary:error.add_note('Retention also failed: '+repr(secondary))
                    raise
                record=original._step_record(step);keep(retain,label+'.return',record)
                steps[path,mode]=step;step_records.append(record);actions.append(float(step.values[0]))
            action=owned(np.asarray(actions,dtype='<f8'))
            ce=normalized_ce(choice['policy']['log_policy'][None,:],action[None,:],
                             retain=retain,label='row%d.%s.action_CE'%(i,C.key(path)))
            values[path]=ce['value']-float(fee['critic']);ces[path]=ce
            summaries[path]={'forced_stop':False,'stop':stop,'action_values':action,
                'native_records':tuple(step_records),'normalized_action_CE':ce,
                'critic_fee':fee['critic'],'value':values[path]}
            keep(retain,'row%d.%s.complete_recursive_node'%(i,C.key(path)),summaries[path])
            if not float(C.COMMON_BOX[0])<=values[path]<=1.:
                raise ValueError('Actual node value escaped the declared reference common box')
        net=values[()]-float(fee['root_preparation'])
        summary={'row_identity':row['identity'],'fee':fee,'nodes':summaries,
                 'root_before_preparation':values[()],'root_preparation':fee['root_preparation'],
                 'value':net,'linearisations':36,'new_target_reads':0}
        keep(retain,'row%d.complete_H2_scalar_return'%i,summary)
        row_summaries.append(summary);all_terminals.append(terminals);all_values.append(values)
        all_steps.append(steps);all_ce.append(ces)
    # Equal context law represented by explicitly retained zero logwords.
    # Subtracting zero CE normalizes these weights exactly in the real model.
    ctxlogs=owned(np.zeros((1,2),dtype='<f8'))
    ctxvalues=owned(np.asarray([[x['value'] for x in row_summaries]],dtype='<f8'))
    context=normalized_ce(ctxlogs,ctxvalues,retain=retain,label='H2.context_CE')
    summary={'schema':'ndu.h2.complete-scalar-forward.v1','profile':C.PROFILE,
        'rows':tuple(row_summaries),'context':context,'value':context['value'],
        'terminal_definition_identity':definition_identity,'new_native_LINEARIZE':72,
        'normalized_action_nodes':18,'normalized_context_nodes':1,'raw_CE_calls':38,
        'IEEE_gradient_or_global_training_claim':False,'preference_mode':C.PREFERENCE_MODE}
    keep(retain,'h2.complete_scalar_forward',summary)
    return Live(base,owner,control,rows,fees,adapter,tuple(all_terminals),tuple(all_values),
                tuple(all_steps),tuple(all_ce),context,definition_identity,summary)


def _flat_state(words):
    value=np.asarray(words,dtype='<f8')
    if value.shape!=(1,400): raise ValueError('Full native400 cotangent')
    return {'boundary':value[:,:8],'active':value[:,8:328].reshape(1,8,40),
            'age':value[:,328:392].reshape(1,8,8),'escape':value[:,392:]}


def scalar_pullback(live,row_index,seed,*,retain):
    """Top-down scalar seeds; vector graph is reversed separately postorder."""
    row=live.rows[row_index];seeds={p:0. for p in C.all_paths()};seeds[()]=seed
    terminal_seeds={};physical={};feature={};encoded=np.zeros((1,5),dtype='<f8')
    cw=np.zeros_like(live.control.weight);cb=np.zeros_like(live.control.bias)
    diagnostics=[]
    for path in C.all_paths():
        node=row['nodes'][path];bar=float(seeds[path]);n=path
        physical[n]={k:np.zeros_like(v) for k,v in zip(('boundary','active','age','escape'),node['state'].arrays())}
        feature[n]=np.zeros((1,16),dtype='<f8')
        if len(path)==2:terminal_seeds[n]=bar;continue
        choice=row['decisions'][path];ce=live.ce_tapes[row_index][path]
        actionbar=bar*ce['value_bar_unit'];logbar=owned(bar*ce['log_bar_unit'])
        terminal_seeds[n]=float(actionbar[0])
        cp=call(retain,'row%d.%s.critic_reverse'%(row_index,C.key(path)),critic.pullback,
                choice['critic'],choice['policy'],logbar)
        cw+=cp['weight'];cb+=cp['bias'];feature[n]+=cp['readout_features']
        for mode in C.MODES:
            step=live.steps[row_index][path,mode];b=float(actionbar[mode+1])
            label='row%d.%s.C0%d_reverse'%(row_index,C.key(path),mode)
            keep(retain,label+'.request',{'step':original._step_record(step),'seed':b})
            try:pb=live.adapter.pullback(step,(b,))
            except BaseException as error:
                try:keep(retain,label+'.failure',{'type':type(error).__name__,'message':str(error)})
                except BaseException as secondary:error.add_note('Retention also failed: '+repr(secondary))
                raise
            projection={'full_state':pb.full_state,'children':pb.children,'probability_plus':pb.probability_plus,
                'features':pb.features,'current_fee':pb.current_fee,'layout':pb.layout,'profile':pb.profile}
            keep(retain,label+'.return',projection)
            # Psi(state) chain already lives inside full_state. Coefficient
            # derivatives below are diagnostic and are NOT added again.
            full=_flat_state(pb.full_state)
            for key in physical[n]:physical[n][key]+=full[key]
            event=call(retain,label+'.event_input',choice['signals'][mode].owner.pullback,
                        choice['signals'][mode],owned(np.asarray(pb.probability_plus,dtype='<f8')))
            feature[n][:,:8]+=event[:,:8];encoded+=event[:,8:13]
            for j,sign in enumerate(C.SIGNS):seeds[path+((mode,sign),)]+=float(pb.children[0][j])
            diagnostics.append({'path':path,'mode':mode,'coefficient_bars_diagnostic_only':
                tuple(b*x for x in step.steps[0].coefficient_derivatives),
                'kernel_reference_clock_bars':owned(event[:,13:]),'post_fee_bar':-b,
                'child_modal_fee_bar':-sum(pb.children[0]),'critic_missing_bar':cp['missing'],
                'critic_budget_bar':cp['budget']})
    result={'terminal_seeds':terminal_seeds,'state':physical,'features':feature,'encoded':owned(encoded),
            'critic_weight':owned(cw),'critic_bias':owned(cb),'diagnostics':tuple(diagnostics)}
    keep(retain,'row%d.complete_scalar_reverse'%row_index,result)
    return result
