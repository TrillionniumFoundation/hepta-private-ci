"""Saved objective operand/return chain and exact fees; no exp/log/C0 calls."""
import struct
from fractions import Fraction as F
import numpy as np
from actor72_io import save
from actor72_support import digest
from tba_contract import *
from tba_words import same,human,words
from tba_content import state_id

def audit(frames,out,check,actual):
    final=frames['final'];sel=frames['selected'];objectives=final['actual_objectives'];initial=final['initial_generation'];scores=final['hard_scores']['rows'];native=0;moment=0;row_index=0;reports=[]
    extra=struct.unpack('>d',bytes.fromhex('3f589374bc6a7efa'))[0]
    check('fixed complete six mode menu',tuple(objectives)==MODES)
    for mode_index,mode in enumerate(MODES):
        v=objectives[mode];dynamic=mode.endswith('_dynamic');T=mode!='base_static';family='zero_T' if mode.startswith('zero_T') else 'shared_T' if mode.startswith('shared_T') else mode;paths=POINTS if dynamic else ((),)
        snapshot=[x for n,x in frames['snapshots'].items() if n.endswith('_complete_T_objective_'+mode)]
        check('complete saved mode '+mode,len(snapshot)==1 and same(snapshot[0],v) and v['mode']==mode and v['new_native_scalar_forwards']==(4 if dynamic else 0) and v['new_native_VJP']==0 and v['automatic_deployment'] is False and v['all_previous_owner_parameters_and_psi_fixed'] is True)
        for i,row in enumerate(v['rows']):
            roots=initial['rows'][i];packet=roots[()]['packet'];visible=sum(len(m['values'])-len(m['missing']) for m in packet['memories']);copy=F(visible,1<<24);setup=F(1,1024)
            check('complete same-row paths '+mode+str(i),row['ordinal']==i and row['paths']==paths and tuple(row['gross_exact'])==paths and len(row['path_fees'])==len(paths))
            fees=[]
            for j,path in enumerate(paths):
                gross=scores[family,i,path]['quality']['joint'];units=(16+18*len(path) if dynamic else 15)+int(T);fee=units*F(1,2000)+setup+copy;f=row['path_fees'][j]
                expected={'original_unit_price':F(1,2000),'reference_path_units':units,'base_units':7 if dynamic else 6,'emit_units':9,'refine_units':18*len(path),'T_units':int(T),'setup':setup,'copy':copy,'without_extra_exact':fee,'extra_root_word':'3f589374bc6a7efa','extra_root_exact':F.from_float(extra),'whole_path_exact':fee+F.from_float(extra),'original_price_psi_unchanged':True,'additional_T_fee_is_declared_normative_not_measured':True}
                check('complete exact path fee '+str((mode,i,path)),f==expected and row['gross_exact'][path]==gross)
                check('terminal cost before native '+str((mode,i,path)),same(row['terminal_values'][path],float(gross)-9*.0005-(.0005 if T else 0.)))
                e=sel['fresh_hard_moment_exp'][moment];check('actual fresh hard moment operands '+str(moment),e['request']['value']['args']==(gross-fee,) and same(e['value'],float(row['fresh_hard_moments'][0,j])));moment+=1
                fees.append({'path':path,'gross_exact':gross,'whole_fee_exact':f['whole_path_exact'],'net_exact':gross-f['whole_path_exact'],'saved_moment':float(row['fresh_hard_moments'][0,j])})
            check('root Emit action same saved terminal '+mode+str(i),same(float(row['action_values'][0,0]),row['terminal_values'][()]))
            if dynamic:
                check('original actor raw logs '+mode+str(i),same(row['raw_action_log_policy'],roots[((1,-1),)]['routing']['actor_return'][4]))
                for action in (1,2):
                    e=sel['fresh_T_native_C0'][native];request=e['request']['value']['args'][0];step=row['fresh_native_steps'][action];scalar=step['scalar_steps'][0];callback=frames['scalar_returns'][native]
                    pm=((action,-1),);pp=((action,1),);prob=float(roots[pm]['routing']['signal']['probability_plus'][0]);cond=request['conditioning']
                    check('fresh C0 exact input binding '+str(native),same(e['value'],step) and same(request['state'],roots[()]['initial_state']) and request['children']==((row['terminal_values'][pm],row['terminal_values'][pp]),) and request['probabilities']==(prob,) and request['current_fees']==(18*.0005,) and request['old_factor_reused'] is False and cond['tree_identity']==v['objective_identity'] and cond['owner_identity']==BASE and cond['input_identity']==roots[()]['input_tape']['identity'] and cond['node_identity']==state_id(roots[()]['initial_state']) and cond['kernel_source_id']==roots[()]['kernel_identity'] and cond['path']==() and cond['action']==action)
                    check('native scalar and net fee exactly once '+str(native),same(callback['step'],scalar) and same(float(step['values'][0]),float(row['action_values'][0,action])) and same(callback['net_value'],float(row['action_values'][0,action])) and callback['outside_fee']==18*.0005 and same(callback['net_value'],scalar['value']-callback['outside_fee']))
                    q,p=map(F.from_float,(scalar['complement'],scalar['probability_plus']));dx=F.from_float(scalar['increments'][1])-F.from_float(scalar['increments'][0]);margin=min(q,p)/(q+p)*dx*dx-2*F.from_float(scalar['coefficients'][2])*F(27,20);box=row['whole_box_diagnostics'][action]
                    check('saved exact whole-box diagnostic '+str(native),box=={'raw_q':q,'raw_p':p,'delta_x':dx,'margin':margin,'strict_whole_box_sufficient':q>0 and p>0 and dx!=0 and margin>0,'box':(F(-7,20),F(1)),'not_a_global_machine_error_enclosure':True})
                    native+=1
            else:check('static forced Emit logs '+mode+str(i),same(row['raw_action_log_policy'],np.array([[0.,-np.inf,-np.inf]],dtype='<f8')) and row['fresh_native_steps']=={})
            ce=sel['T_action_CE'][row_index];check('actual action CE raw operands and posterior '+str(row_index),same(ce['request']['value']['args'],(row['raw_action_log_policy'],row['action_values'])) and same(float(ce['value'][0][0]),row['node_value']) and same(ce['value'][1],row['action_posterior']))
            common=float((7 if dynamic else 6)*F(1,2000)+setup+copy)
            check('root fee once exact saved operations '+mode+str(i),same(row['base_setup_copy'],common) and same(row['extra_root'],extra) and same(row['root_fixed'],common+extra) and same(row['recursive_context'],row['node_value']-(common+extra)))
            log=sel['T_moment_log'][row_index];pc=sel['T_path_CE'][row_index];pe=sel['T_path_exp'][row_index]
            check('saved full path logarithm return '+str(row_index),same(log['request']['value']['args'],(row['fresh_hard_moments'],)))
            check('actual full path CE chain '+str(row_index),same(pc['request']['value']['args'],(row['path_logmass'],-log['value']/4.)) and same(pc['value'][1],row['physical_path_posterior']) and same(row['external_context'],float(pc['value'][0][0])-extra))
            check('actual full path exp return '+str(row_index),same(pe['request']['value']['args'],(row['path_logmass'],)) and same(pe['value'],row['path_exp_mass']))
            reports.append({'mode':mode,'row':i,'paths':fees,'recursive_context':row['recursive_context'],'external_context':row['external_context'],'root_fixed':row['root_fixed'],'native_calls':2 if dynamic else 0})
            row_index+=1
        for offset,(name,field,pfield) in enumerate((('recursive','recursive_ndu','ndu_context_posterior'),('external','external_ce','external_context_posterior'))):
            e=sel['T_context_CE'][2*mode_index+offset];values=np.array([r[name+'_context'] for r in v['rows']],dtype='<f8')
            check('actual two-context CE '+mode+name,same(e['request']['value']['args'],(values,)) and same(e['value'][0],v[field]) and same(e['value'][1],v[pfield]))
    check('all independent native and moment bindings',native==8 and moment==28 and row_index==12)
    menu=final['finite_menu'];base=objectives['base_static'];eligible=['base_static'];gates={}
    for mode in MODES[1:]:
        construction=True if mode.startswith('zero_T') else final['candidate_generation']['realization']['shared_T' if mode.startswith('shared_T') else 'strong_direct_T']['construction_usable']
        ce=F.from_float(objectives[mode]['external_ce'])>=F.from_float(base['external_ce']);ndu=F.from_float(objectives[mode]['recursive_ndu'])>F.from_float(base['recursive_ndu'])+F(1,1<<24);accepted=construction and ce and ndu
        gates[mode]={'all_reachable_construction_usable':construction,'same_cohort_hard_CE_baseline':ce,'net_NDU_improvement_exceeds_margin':ndu,'accepted_for_finite_menu':accepted}
        if accepted:eligible.append(mode)
    chosen=max(eligible,key=lambda m:(F.from_float(objectives[m]['recursive_ndu']),-MODES.index(m)))
    check('full finite menu no outcome conditioning',same(sel['finite_full_objective_menu'][0]['value'],menu) and menu['fixed_order']==MODES and menu['eligible']==tuple(eligible) and menu['gates']==gates and menu['selected_global_mode']==chosen and menu['automatic_adoption'] is False)
    save(out/'ALL6_MODES_EXACT_FEES_AND_SAVED_OBJECTIVES.json',reports)
    save(out/'ALL6_MODE_COMPLETE_OBJECTIVE_WORDS.json',words(objectives))
    summary={'schema':'ndu.T.independently-readback-outcome.v3r2','original_job':actual['original_job'],'original_normal_status':actual['original_normal_state'],'old_T2_failure_preserved':OLD_FAILED_SCIENCE,'original_scientific_failure_relabelled':False,'actual_scientific_returns_complete':True,'new_scientific_calls':0,'selected_global_mode':chosen,'automatic_adoption':False,'fixed_objectives':{m:{'NDU':objectives[m]['recursive_ndu'],'CE':objectives[m]['external_ce'],'NDU_hex':objectives[m]['recursive_ndu'].hex(),'CE_hex':objectives[m]['external_ce'].hex()} for m in MODES},'finite_menu':menu,'development_rows':[0,1],'not_unseen_or_global_optimum':True,'fees_normative_not_hardware_calibrated':True,'no_whole_IEEE_error_enclosure':True}
    save(out/'SIX_MODE_OUTCOME.json',summary);return summary
