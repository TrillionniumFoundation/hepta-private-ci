"""Postorder H2 vector adjoint for a fixed-support real expression.

Value/policy/law/psi/raw-memory cotangents merge before each physical/readout
reverse. Old23 stay fixed; their operators still transmit state/input bars.
Complete new11 derivatives do not constitute full foundation-model training.
"""
import math
import numpy as np
import qvi_batch as q
import natural400_input as inp
import initial_walsh_field as initial
import learned_mass_readout as readout
import natural400_adaptive_actor_core as core
from natural400_common import owned,stable_tanh_derivative
import h2_contract as C
import h2_raw as raw
import h2_engine as engine
import h2_native as native
import h2_objective as objective
from h2_calls import call,keep

STATE_NAMES=('boundary','active','age','escape')


def _zero(owner,control):
    return {'text_weight':np.zeros_like(owner.text_owner.weight),
        'text_bias':np.zeros_like(owner.text_owner.bias),
        'numeric_weights':[np.zeros_like(v) for v in owner.weights],
        'numeric_biases':[np.zeros_like(v) for v in owner.biases],
        'drive_raw':np.zeros_like(owner.drive_raw),'critic_weight':np.zeros_like(control.weight),
        'critic_bias':np.zeros_like(control.bias)}


def _add_parameters(total,local):
    for key in ('text_weight','text_bias'):total[key]+=local[key]
    for key in ('numeric_weights','numeric_biases'):
        for dest,value in zip(total[key],local[key]):dest+=value


def _add_state(target,value):
    if type(value) is q.State:value=dict(zip(STATE_NAMES,value.arrays()))
    for name in STATE_NAMES:target[name]+=value[name]


def _head_fixed_feature_bar(base,raw_bars):
    result=np.zeros((1,16),dtype='<f8')
    for mode,bar in enumerate(raw_bars):result+=bar.reshape(1,-1)@base.head_owner.weights[mode]
    return {'features':owned(result),'raw_head_seeds':tuple(owned(x) for x in raw_bars),
            'head_parameters_fixed':True,'dense_head_parameter_bars_materialized':False}


def _physics(base,owner,node,state_bar,retain):
    terminal=q.State(*(state_bar[name] for name in STATE_NAMES))
    body,inputs,parent=call(retain,'h2.original_q16_pullback',q.pullback,
        node['trace'],np.zeros((17,1,8),dtype='<f8'),terminal=terminal)
    held=inputs.sum(axis=0);drive=np.zeros_like(owner.drive_raw);mode=node['path'][-1][0]
    drive[mode]=held[0]*core.OFFSET*stable_tanh_derivative(node['routing']['driven']['raw'])
    return {'body_diagnostic':owned(body),'all_tick_inputs':owned(inputs),
            'encoded':owned(held),'parent_state':parent,'drive_raw':owned(drive),
            'initial_or_input_reversed_here':False}


def _row(live,i,seed,total,retain):
    base,owner,control=live.base,live.owner,live.control;row=live.rows[i]
    engine.validate_graph(base,owner,control,row)
    scalar=objective.scalar_pullback(live,i,seed,retain=retain)
    state=scalar['state'];feature=scalar['features'];encoded=np.array(scalar['encoded'],copy=True)
    total['critic_weight']+=scalar['critic_weight'];total['critic_bias']+=scalar['critic_bias']
    raw_carry={p:[np.zeros(shape,dtype='<f8') for shape in C.SHAPES] for p in C.all_paths()}
    diagnostics=[]
    def candidate_reverse(b,p,t,c,bar):
        return raw.candidate_raw_pullback(b,p,t,c,bar,retain=retain)
    def physical_reverse(b,o,n,bar):
        return _physics(b,o,n,bar,retain)
    for path in reversed(C.all_paths()):
        node=row['nodes'][path];terminal=live.terminals[i][path]
        output_bars=(tuple(np.zeros(shape,dtype='<f8') for shape in C.SHAPES)
            if terminal.get('output_gradient') is None else tuple(
                owned(float(scalar['terminal_seeds'][path])*v) for v in terminal['output_gradient']))
        fresh=call(retain,'row%d.%s.output_to_raw'%(i,C.key(path)),raw.raw_from_output_bar,node['raw'],output_bars)
        # Future raw carry is added AFTER the only post-tanh transformation.
        merged=tuple(owned(a+b) for a,b in zip(fresh,raw_carry[path]))
        keep(retain,'row%d.%s.merged_raw_seed'%(i,C.key(path)),
             {'fresh_output':output_bars,'fresh_raw':fresh,'future_raw':tuple(raw_carry[path]),'merged':merged})
        if path:
            split=call(retain,'row%d.%s.split_raw_carry'%(i,C.key(path)),raw.split_carry,node['blend'],merged)
            for dest,bar in zip(raw_carry[path[:-1]],split['parent_raw']):dest+=bar
            local=call(retain,'row%d.%s.candidate_raw_reverse'%(i,C.key(path)),candidate_reverse,
                        base,row['packet'],node['composed'],node['candidate'],split['candidate_raw'])
            _add_parameters(total,local);feature[path]+=local['features']
            rb=call(retain,'row%d.%s.readout_reverse'%(i,C.key(path)),readout.pullback,
                    node['composed'].readout_tape,owned(feature[path]))
            _add_state(state[path],rb['state'])
            physical=call(retain,'row%d.%s.physics_reverse'%(i,C.key(path)),physical_reverse,base,owner,node,state[path])
            total['drive_raw']+=physical['drive_raw'];encoded+=physical['encoded']
            _add_state(state[path[:-1]],physical['parent_state'])
            diagnostics.append({'path':path,'visible_stencil':local['visible_stencil'],
                'old_readout_parameter_bars':rb['weights'],'old_body_bar':physical['body_diagnostic']})
        else:
            common=row['root']['common'];untouched=[np.array(v,copy=True) for v in merged]
            for mode,frame in enumerate(common['steps']):
                selected=np.zeros(C.SHAPES[mode],dtype='<f8')
                if mode==0:
                    for off in frame.actuator_tape['positions']:
                        selected[off,33:127]=merged[mode][off,33:127]
                        untouched[mode][off,33:127]=0.
                else:
                    ids=list(frame.actuator_tape['positions'])
                    selected[ids]=merged[mode][ids];untouched[mode][ids]=0.
                local=call(retain,'row%d.root_candidate%d_reverse'%(i,mode),candidate_reverse,
                           base,row['packet'],node['composed'],frame.actuator_tape,owned(selected))
                _add_parameters(total,local);feature[path]+=local['features']
                diagnostics.append({'path':path,'mode':mode,'visible_stencil':local['visible_stencil']})
            hp=call(retain,'row%d.root_unselected_head_reverse'%i,_head_fixed_feature_bar,
                    base,tuple(owned(v) for v in untouched))
            feature[path]+=hp['features']
            rb=call(retain,'row%d.root_readout_reverse'%i,readout.pullback,node['composed'].readout_tape,
                    owned(feature[path]))
            _add_state(state[path],rb['state'])
            original=row['root']['original_root']
            ip=call(retain,'row%d.initial_reverse'%i,initial.pullback,original.initial_tape,
                    q.State(*(state[path][name] for name in STATE_NAMES)))
            ib=call(retain,'row%d.input_reverse'%i,inp.pullback,original.input_tape,owned(encoded+ip['encoded']))
            result={'row_identity':row['identity'],'embedding':owned(ib['embedding']+ip['embedding']),
                'missing_ambient':owned(ib['missing']+ip['missing']),
                'root_state_seed':state[path],'root_feature_seed':owned(feature[path]),
                'encoded_before_initial':owned(encoded),'fixed_initial_parameter_bars':ip,
                'fixed_input_parameter_bars':ib,'fixed_root_readout_parameter_bars':rb['weights'],
                'local_diagnostics':tuple(diagnostics),'scalar_diagnostics':scalar['diagnostics'],
                'counts':{'native_VJP':36,'paid_trace_reverse':72,'readout_reverse':73,
                          'candidate_raw_reverse':76,'initial_reverse':1,'input_reverse':1},
                'psi_chain_added_once':True,'future_raw_tanh_reapplied':False,
                'foundation_encoder_pullback_executed':False,'hard_gradient':False}
            keep(retain,'row%d.complete_H2_vector_reverse'%i,result)
            return result
    raise AssertionError('Finite H2 root was not reached')


def pullback(live,*,seed=1.0,retain):
    if type(live) is not objective.Live or live.reversed or type(seed) is not float or not math.isfinite(seed):
        raise ValueError('One explicit finite reverse of the fresh H2 objective')
    native.admit(live.adapter,q,live=True);live.reversed=True
    total=_zero(live.owner,live.control)
    rows=tuple(_row(live,i,float(seed*live.context['value_bar_unit'][i]),total,retain) for i in range(2))
    parameters={k:(tuple(owned(v) for v in value) if type(value) is list else owned(value))
                for k,value in total.items()}
    result={'schema':'ndu.h2.complete-new11-pullback.v1','profile':C.PROFILE,
        'parameters':parameters,'rows':rows,'seed':seed,
        'context_log_bars_diagnostic':owned(seed*live.context['log_bar_unit']),
        'terminal_definition_identity':live.definition,
        'old23_kernel_temperature_and_fee_parameters_fixed':True,
        'fixed_state_preference_map_still_varies_with_current_state':True,
        'hard_codec_or_IEEE_gradient_claimed':False,'optimizer_step_executed':False}
    keep(retain,'h2.complete_vector_reverse',result)
    return result
