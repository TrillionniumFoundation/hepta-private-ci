"""One finite depth-one NDU graph and independent full-path hard-risk objective.

No Tree spoofing, old factors, continuous terminal fixtures, or quality caches.
Only the new T blocks change; all original physics/psi/actor/kernel remain fixed.
"""
from fractions import Fraction as F
import math,struct
import numpy as np
import natural400_media as media
import natural400_adaptive_actor_core as core
from natural400_common import owned
from native_c0_client import fword
from native_weighted_adapter import admit
from actor72_support import digest,same_words
from tb2_contract import PROFILE,POINTS,UNIT_PRICE,T_UNITS,EXTRA_ROOT_FEE_WORD,GAIN_MARGIN
from tb2_ce import _ce,_context,_step_record

EXTRA=struct.unpack('>d',bytes.fromhex(EXTRA_ROOT_FEE_WORD))[0]
MODES=('base_static','zero_T_static','zero_T_dynamic','shared_T_static','shared_T_dynamic','strong_direct_T')

def fee(packet,*,dynamic,depth,T):
    if type(dynamic) is not bool or type(T) is not bool or depth not in (0,1) or (not dynamic and depth):
        raise ValueError('New explicitly truncated one-segment fee domain')
    media.validate_packet(packet)
    visible=sum(m.visible_count for m in packet.memories)
    units=(16+18*depth if dynamic else 15)+(T_UNITS if T else 0)
    return {'original_unit_price':UNIT_PRICE,'reference_path_units':units,
        'base_units':7 if dynamic else 6,'emit_units':9,'refine_units':18*depth,
        'T_units':T_UNITS if T else 0,'setup':F(1,1024),'copy':F(visible,1<<24),
        'without_extra_exact':units*UNIT_PRICE+F(1,1024)+F(visible,1<<24),
        'extra_root_word':EXTRA_ROOT_FEE_WORD,'extra_root_exact':F.from_float(EXTRA),
        'whole_path_exact':units*UNIT_PRICE+F(1,1024)+F(visible,1<<24)+F.from_float(EXTRA),
        'original_price_psi_unchanged':True,'additional_T_fee_is_declared_normative_not_measured':True}

def score_all(initial,final,public,targets,meter):
    if (initial['seal']['complete_typed_return_readback'] is not True
        or final['seal']['complete_typed_return_readback'] is not True):raise ValueError('Both actual generation seals')
    scores={};bindings=[]
    for i,packet in enumerate(public['packets']):
        rows=[('base_static',(),initial['plain_static'][i]['emitted'])]
        rows += [('zero_T',p,initial['rows'][i][p]['emitted']) for p in POINTS]
        rows += [('shared_T',p,final['shared'][i][p]['emitted']) for p in POINTS]
        rows += [('strong_direct_T',(),final['strong'][i]['emitted'])]
        for name,p,e in rows:
            q=meter.call('actual_joint_hard_score',media.exact_reward,packet,e,targets[i])
            values=q['per_modality'];joint=sum(values,F())/8+min(values)/2
            if (q['quality_is_exact_rational'] is not True or q['soft_gradient_claimed'] is not False
                or any(type(v) is not F or not 0<=v<=1 for v in values) or q['joint']!=joint):
                raise ValueError('Complete exact four-modality reward')
            last=meter.returned_calls[next(reversed(meter.returned_calls))]
            if last['operation']!='actual_joint_hard_score':raise ValueError('Exact outer score return locator')
            scores[name,i,p]={'quality':q,'emission_identity':digest(e),
                'observation_identity':packet.identity,'target_identity':digest(targets[i]),
                'actual_payloads':e['payloads'],'actual_score_capture':last['capture']}
            bindings.append((name,i,p,digest(e),digest(targets[i])))
    if len(scores)!=24:raise ValueError('Exactly24 new hard terminal scores')
    meter.snapshot('all_actual_hard_scores',scores)
    return {'rows':scores,'identity':digest(tuple(bindings)),'saved_old_GM_used':False}

def _box(s):
    q,p=F.from_float(s['complement']),F.from_float(s['probability_plus'])
    dx=F.from_float(s['increments'][1])-F.from_float(s['increments'][0])
    left=min(q,p)/(q+p)*dx*dx;right=2*F.from_float(s['coefficients'][2])*F(27,20)
    return {'raw_q':q,'raw_p':p,'delta_x':dx,'margin':left-right,
        'strict_whole_box_sufficient':q>0 and p>0 and dx!=0 and left>right,
        'box':(F(-7,20),F(1)),'not_a_global_machine_error_enclosure':True}

def _term(net):
    if type(net) is not F:raise TypeError('Actual exact hard net payoff')
    value=math.exp(-4*float(net))
    if not math.isfinite(value) or value<=0:raise FloatingPointError('Moment support')
    return value

def evaluate(mode,initial,final,public,scored,owner,adapter,meter):
    if mode not in MODES:raise ValueError('Fixed global mode menu')
    dynamic=mode.endswith('_dynamic');T=mode!='base_static'
    family='zero_T' if mode.startswith('zero_T') else 'shared_T' if mode.startswith('shared_T') else mode
    paths=POINTS if dynamic else ((),)
    objective_id=digest({'profile':PROFILE,'mode':mode,'physics':initial['physical_graph_identity'],
        'hard_scores':scored['identity'],'base_owner':owner.identity,
        'block_owner':None if not T else (initial['rows'][0][()]['block_owner_identity'] if family=='zero_T'
            else final['shared'][0][()]['block_owner_identity'] if family=='shared_T' else final['strong'][0]['block_owner_identity']),
        'fees':tuple(fee(p,dynamic=dynamic,depth=0,T=T) for p in public['packets'])})
    rows=[];all_steps=[]
    for i,packet in enumerate(public['packets']):
        original=initial['rows'][i];root=original[()]
        gross={p:scored['rows'][family,i,p]['quality']['joint'] for p in paths}
        terminal={p:float(gross[p])-9*core.PRICE-(T_UNITS*core.PRICE if T else 0.) for p in paths}
        if any(not -.35<=v<=1 for v in terminal.values()):raise ValueError('Actual terminal common C0 domain')
        actions=np.zeros((1,3),dtype='<f8');actions[0,0]=terminal[()]
        steps={};boxes={}
        if dynamic:
            admit(adapter,core.q,live=True)
            logs=original[((1,-1),)]['routing']['actor_return'][4]
            for action in (1,2):
                m,p=((action,-1),),((action,1),)
                state_m,state_p=original[m]['terminal_state'],original[p]['terminal_state']
                identical=all(a.tobytes()==b.tobytes() for a,b in zip(state_m.arrays(),state_p.arrays()))
                if identical and terminal[m]!=terminal[p]:raise ValueError('Same public state incompatible value')
                prob=float(original[m]['routing']['signal'].probability_plus[0])
                cond={'tree_identity':objective_id,'owner_identity':owner.identity,
                    'input_identity':root['input_tape'].identity,'node_identity':core.state_id(root['initial_state']),
                    'kernel_source_id':root['kernel_identity'],'path':(),'action':action,
                    'probability_words':(fword(prob),)}
                request={'state':root['initial_state'],'children':((terminal[m],terminal[p]),),
                    'probabilities':(prob,),'current_fees':(18*core.PRICE,),
                    'conditioning':cond,'native_binding':dict(adapter.native_binding),
                    'new_profile_not_an_old_Tree':True,'old_factor_reused':False}
                def run(req):
                    step=adapter.forward(req['state'],req['children'],req['probabilities'],
                        bounds=adapter.driver.ContinuationBox(-.35,1.),current_fees=req['current_fees'],conditioning=req['conditioning'])
                    return _step_record(step)
                step=meter.call('fresh_T_native_C0',run,request)
                steps[action]=step;all_steps.append(step);boxes[action]=_box(step['scalar_steps'][0])
                actions[0,action]=step['values'][0]
        else:logs=np.array([[0.,-np.inf,-np.inf]],dtype='<f8')
        value,action_post=meter.call('T_action_CE',_ce,logs,actions)
        f0=fee(packet,dynamic=dynamic,depth=0,T=T)
        # Same base/setup/copy arithmetic as the original objective, followed
        # by the fixed extra entry fee exactly once. T cost is terminal-local.
        common=float(f0['base_units']*UNIT_PRICE+f0['setup']+f0['copy'])
        fixed=common+EXTRA;ndu_context=float(value[0]-fixed)
        path_logs=[];moments=[];fees=[]
        for p in paths:
            if not dynamic:logmass=0.
            elif not p:logmass=float(logs[0,0])
            else:
                action,sign=p[0];prob=float(original[((action,-1),)]['routing']['signal'].probability_plus[0])
                logmass=float(logs[0,action])+math.log(prob if sign==1 else 1.-prob)
            tariff=fee(packet,dynamic=dynamic,depth=len(p),T=T)
            moment=meter.call('fresh_hard_moment_exp',_term,gross[p]-tariff['without_extra_exact'])
            path_logs.append(logmass);moments.append(moment);fees.append(tariff)
        lm=owned(np.asarray([path_logs],dtype='<f8'));mm=owned(np.asarray([moments],dtype='<f8'))
        logmoment=meter.call('T_moment_log',np.log,mm)
        ce,physical_post=meter.call('T_path_CE',_ce,lm,-logmoment/4.)
        mass=meter.call('T_path_exp',np.exp,lm)
        rows.append({'ordinal':i,'paths':paths,'gross_exact':gross,'terminal_values':terminal,
            'raw_action_log_policy':logs,'action_values':owned(actions),'action_posterior':action_post,
            'node_value':float(value[0]),'base_setup_copy':common,'extra_root':EXTRA,'root_fixed':fixed,
            'recursive_context':ndu_context,'path_fees':tuple(fees),'path_logmass':lm,
            'fresh_hard_moments':mm,'external_context':float(ce[0]-EXTRA),
            'physical_path_posterior':physical_post,'path_exp_mass':mass,'mass_residual':float(mass.sum()-1),
            'fresh_native_steps':steps,'whole_box_diagnostics':boxes})
        if ndu_context!=float(value[0]-(common+EXTRA)) or float(ce[0]-EXTRA)!=rows[-1]['external_context']:
            raise ValueError('Root fee arithmetic exactly once')
    ndu,nu_tilt=meter.call('T_context_CE',_context,owned(np.asarray([r['recursive_context'] for r in rows],dtype='<f8')))
    ce,ce_tilt=meter.call('T_context_CE',_context,owned(np.asarray([r['external_context'] for r in rows],dtype='<f8')))
    result={'mode':mode,'objective_identity':objective_id,'rows':tuple(rows),'recursive_ndu':ndu,'external_ce':ce,
        'ndu_context_posterior':nu_tilt,'external_context_posterior':ce_tilt,
        'global_external_posterior':tuple(owned(ce_tilt[i]*r['physical_path_posterior'][0]) for i,r in enumerate(rows)),
        'new_native_scalar_forwards':len(all_steps),'new_native_VJP':0,
        'hard_generation_and_complete_reachable_scoring':True,'hard_codec_gradient':False,
        'recomputed_hard_moments_not_continuous_fixtures':True,'automatic_deployment':False,
        'all_previous_owner_parameters_and_psi_fixed':True,'cost_hardware_calibrated':False,
        'IEEE_or_strict_real_gain_certificate':False,'actor_was_not_trained_here':True}
    meter.snapshot('complete_T_objective_'+mode,result)
    return result

def select(objectives,realization):
    if tuple(objectives)!=MODES:raise ValueError('Fixed complete actual menu, no partial selection')
    base=objectives['base_static'];eligible=['base_static'];gate={}
    for mode in MODES[1:]:
        constructed=(True if mode.startswith('zero_T') else realization['shared_T' if mode.startswith('shared_T') else 'strong_direct_T']['construction_usable'])
        report=objectives[mode]
        ceok=F.from_float(report['external_ce'])>=F.from_float(base['external_ce'])
        nduok=F.from_float(report['recursive_ndu'])>F.from_float(base['recursive_ndu'])+GAIN_MARGIN
        gate[mode]={'all_reachable_construction_usable':constructed,'same_cohort_hard_CE_baseline':ceok,
            'net_NDU_improvement_exceeds_margin':nduok,'accepted_for_finite_menu':constructed and ceok and nduok}
        if constructed and ceok and nduok:eligible.append(mode)
    chosen=max(eligible,key=lambda mode:(F.from_float(objectives[mode]['recursive_ndu']),-MODES.index(mode)))
    return {'fixed_order':MODES,'eligible':tuple(eligible),'selected_global_mode':chosen,'gates':gate,
        'baseline_source':'fresh actual original owner on these two development inputs',
        'old_two_Stop_rows_or_old_baseline_reused':False,'same_T_static_control_in_menu':True,
        'independently_trained_same_capacity_Direct_in_menu':True,'automatic_adoption':False,
        'finite_observed_F64_menu_only':True,'unseen_quality_or_continuous_global_optimum':False}
