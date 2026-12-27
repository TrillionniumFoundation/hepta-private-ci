"""New root-only four-action objective over COMPLETE actual hard returns.

No Tree is forged and old evaluate_actual/work rejections are unchanged.
The original CE arithmetic and fixed preference map are reused. Costs are
explicit stage-specific inputs, never inferred as a cheap single-path tariff
from the much larger offline enumeration. Fresh native adapter required.
"""
from fractions import Fraction as F
import hashlib,json,math
import numpy as np
import qvi_batch as q
import modal_native_adapter as native
import visible_modal_critic as critic
import natural400_objective_adaptive_actor_native as original
from native_c0_client import fword
from natural400_common import checked,owned
from modal_recording import cost
from modal_error_contract import whole_box


def fee_identity(fees):
    """All costs in each alternative must be bound before numerical execution.

    terminal: child-side costs (after the output actuator); current: current
    physical edge cost outside C0; dynamic_root: other root costs outside C0;
    static_total: each of16 complete static alternatives. A separate critic
    fee is common to the routed policy but not the free constant-Stop baseline.
    """
    fields={'static_total','terminal','current','dynamic_root','critic',
            'resource_policy_sha256','old_fee_record_sha256','hardware_time_calibrated'}
    if type(fees) is not dict or set(fees)!=fields:raise ValueError('Complete new stage fee contract')
    for key,n in (('static_total',16),('terminal',4),('current',4)):
        if type(fees[key]) is not tuple or len(fees[key])!=n:raise ValueError('Finite fee alternatives')
        if any(type(v) is not F or v<0 or v>1 for v in fees[key]):raise ValueError('Exact nonnegative fees')
    for key in ('dynamic_root','critic'):
        if type(fees[key]) is not F or not 0<=fees[key]<=1:raise ValueError('Exact root fees')
    for key in ('resource_policy_sha256','old_fee_record_sha256'):
        value=fees[key]
        if type(value) is not str or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):
            raise ValueError('Actual frozen resource/old fee record identity')
    if type(fees['hardware_time_calibrated']) is not bool:raise TypeError('Explicit calibration scope')
    plain={k:([str(x) for x in v] if type(v) is tuple else str(v) if type(v) is F else v)
           for k,v in fees.items()}
    return hashlib.sha256(json.dumps(plain,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def evaluate_row(row,score_row,adapter,*,fees,recorder):
    """All4 C0 are evaluated offline; zero policy mass does not waive that work.

    Stop is the fixed all-four common root output (mask15). The routed prefix
    actually computes all four residuals. Cheaper subsets are separately
    priced constant-static comparators, never falsely charged as this prefix.
    All16 static comparators are reported; no test-time payoff maximization
    masquerades as a visible controller. This is ordinary F64, not an interval
    proof of the entire generation graph.
    """
    native.admit(adapter,q,live=True)
    fid=fee_identity(fees)
    stop_mask=15
    critic_tape=row['critic_return'];policy_return=row['policy_return']
    critic.validate_return(critic_tape);critic.validate_policy(policy_return,critic_tape['identity'])
    critic_owner_identity=critic_tape['owner'].identity
    if (critic_owner_identity!=row['metadata']['critic_owner_identity']
            or critic_tape['frame_identity']!=row['common_static']['frame'].identity):
        raise ValueError('Actual target-free policy bound to the common prefix')
    if score_row['row_identity']!=row['identity']:raise ValueError('Fresh hard table identity')
    scores=score_row['scores'];root=row['root']
    static=[]
    for mask in range(16):
        g=scores['static',mask]['joint']
        if type(g) is not F or not 0<=g<=1:raise ValueError('Actual exact hard gross')
        static.append(float(g-fees['static_total'][mask]))
    values=[static[stop_mask]];steps=[];gates=[];external=[]
    logs=policy_return['log_policy'];checked(policy_return['policy'],(5,),'returned routing policy')
    if type(logs) is not np.ndarray or logs.shape!=(5,) or logs.dtype.str!='<f8':raise ValueError('Five log-policy words')
    external.append((float(logs[0]),scores['static',stop_mask]['joint']-fees['static_total'][stop_mask]-fees['critic']))
    live_steps=[]
    for modality in range(4):
        fm=row['frames']['paid',modality,-1];fp=row['frames']['paid',modality,1]
        signal=fm.routing['signal'];p=float(signal.probability_plus[0])
        if (fp.routing['signal'].probability_plus.tobytes()!=signal.probability_plus.tobytes()
                or fp.routing['signal'].owner.source_id!=signal.owner.source_id):
            raise ValueError('Same actual current-state conditional event law')
        gross=tuple(scores['paid',modality,s]['joint'] for s in (-1,1))
        if any(type(g) is not F or not 0<=g<=1 for g in gross):raise ValueError('Two actual hard leaves')
        children=tuple(float(g-fees['terminal'][modality]) for g in gross)
        binding={'tree_identity':row['identity'],'owner_identity':root.base_identity,
            'input_identity':root.input_tape.identity,'node_identity':root.identity,
            'kernel_source_id':signal.owner.source_id,'path':(),'action':modality+1,
            'probability_words':(fword(p),),'actuator_owner_identity':root.actuator_identity,
            'critic_owner_identity':critic_owner_identity,'resource_policy_identity':fid,
            'modal_output_root_identity':row['common_static']['frame'].output.identity}
        def run_step(state,children,p,binding,current_fee):
            step=adapter.forward(state,(children,),(p,),bounds=adapter.driver.ContinuationBox(-.35,1.),
                                 current_fees=(current_fee,),conditioning=binding)
            live_steps.append(step)
            # Same complete numerical projection as the original objective.
            # Live native session/factor stays private; scalar records retain
            # its actual binding, inputs, every primal field and fresh handle.
            return original._step_record(step)
        returned=recorder.call('modal.native_C0_record',cost(),run_step,
            root.state,children,p,binding,float(fees['current'][modality]))
        scalar=returned['scalar_steps'][0]
        value=float(returned['values'][0])-float(fees['dynamic_root'])
        values.append(value);steps.append(returned)
        w=tuple(F.from_float(x) for x in (1.0-p,p))
        try:
            gate=whole_box(w,tuple(F.from_float(x) for x in scalar['increments']),
                F.from_float(-.35),F(1),F.from_float(scalar['coefficients'][0]),
                F.from_float(scalar['coefficients'][1]),F.from_float(scalar['coefficients'][2]))
            gates.append({'passed':True,'certificate':gate})
        except ValueError as error:
            gates.append({'passed':False,'reason':str(error),'no_contraction_claim':True})
        for index,g in enumerate(gross):
            net=g-fees['terminal'][modality]-fees['current'][modality]-fees['dynamic_root']-fees['critic']
            external.append((float(logs[modality+1])+math.log(float(w[index])),net))
    qvalues=owned(np.asarray(values,dtype='<f8'))
    ndu,posterior=recorder.call('modal.root_action_CE',cost(),original._ce,logs[None,:],qvalues[None,:])
    extlogs=owned(np.asarray([x[0] for x in external],dtype='<f8'))
    extvalues=owned(np.asarray([float(x[1]) for x in external],dtype='<f8'))
    ext,extpost=recorder.call('modal.external_path_CE',cost(),original._ce,extlogs[None,:],extvalues[None,:])
    result={'row_identity':row['identity'],'fee_identity':fid,'fees':fees,'stop_mask':stop_mask,
        'static_values':tuple(static),'action_values':qvalues,'native_records':tuple(steps),
        'whole_box_checks':tuple(gates),'routing_log_words':logs,'action_posterior':posterior[0],
        'recursive_ndu':float(ndu[0])-float(fees['critic']),
        'machine_raw_log_external_ce':float(ext[0]),'external_path_posterior':extpost[0],
        'actual_external_net_fractions':tuple(x[1] for x in external),
        'new_native_linearisations':4,'native_VJPs':0,'all_hard_payloads_freshly_scored':True,
        'raw_F64_logs_are_not_a_normalized_real_law_certificate':True,
        'reference_real_event_law':'normalize the two retained positive F64 raw weights exactly',
        'hard_generator_gradient_claimed':False,'automatic_adoption':False}
    recorder.snapshot('modal.complete_actual_objective_row',result)
    # Keep live_steps local: a later reverse consumer must use a separate,
    # explicitly live session API, never deserialize these records as factors.
    return result


def aggregate(rows,*,recorder):
    """Uniform N2 context CE; independent NDU and full-path posteriors.

    Static maxima are labelled development-table diagnostics. They are not
    a target-reading deployment router. No coefficient, target or owner is
    changed here. The two scalar objectives remain different functions.
    """
    if type(rows) is not tuple or len(rows)!=2 or rows[0]['row_identity']==rows[1]['row_identity']:
        raise ValueError('Two complete distinct actual objective rows')
    for key in ('resource_policy_sha256','old_fee_record_sha256'):
        if rows[0]['fees'][key]!=rows[1]['fees'][key]:
            raise ValueError('One frozen price rule; actual per-row copy costs may differ')
    ndu_values=owned(np.asarray([x['recursive_ndu'] for x in rows],dtype='<f8'))
    ce_values=owned(np.asarray([x['machine_raw_log_external_ce'] for x in rows],dtype='<f8'))
    ndu,ndu_post=recorder.call('modal.context_recursive_NDU',cost(),original._context,ndu_values)
    external,external_post=recorder.call('modal.context_external_CE',cost(),original._context,ce_values)
    static=[]
    for mask in range(16):
        values=owned(np.asarray([x['static_values'][mask] for x in rows],dtype='<f8'))
        value,posterior=recorder.call('modal.context_constant_static_'+str(mask),cost(),original._context,values)
        static.append({'mask':mask,'value':value,'context_posterior':posterior})
    ndu_seeds=[];external_seeds=[]
    for i,row in enumerate(rows):
        ndu_seeds.append(owned(-ndu_post[i]*row['action_posterior']/4.0))
        descendants=np.asarray([row['external_path_posterior'][0]]+
            [row['external_path_posterior'][1+2*m:3+2*m].sum() for m in range(4)],dtype='<f8')
        external_seeds.append(owned(-external_post[i]*descendants/4.0))
    best=max(range(16),key=lambda m:(static[m]['value'],-m))
    result={'recursive_NDU':ndu,'external_CE':external,
        'context_NDU_posterior':ndu_post,'context_external_posterior':external_post,
        'static_comparators':tuple(static),'best_static_development_diagnostic':best,
        'NDU_minus_best_static':ndu-static[best]['value'],
        'CE_minus_best_static':external-static[best]['value'],
        'log_policy_seeds_NDU':tuple(ndu_seeds),'log_policy_seeds_external_CE':tuple(external_seeds),
        'seed_scope':'fixed generator, hard payoffs, state, event law, fees and finite support',
        'seeds_do_not_include_generator_or_event_law_derivatives':True,
        'generator_hard_quality_gradient_claimed':False,
        'new_native_calls':0,'no_test_target_router_or_automatic_adoption':True,
        'ordinary_F64_not_an_IEEE_or_real_interval_certificate':True}
    recorder.snapshot('modal.complete_global_objectives',result)
    return result
