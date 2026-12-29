"""Saved CE/C0/terminal routing and exact endpoint-word decision joins.

This never evaluates exp/log/tanh/cubic, a model, target or codec. The only
scalar calculations check already saved rounding/cash wrappers and exact
Fraction differences between already saved final endpoint words.
"""
from fractions import Fraction
import math
import struct
from reader_io import require, same
from iwr_common import COLUMNS
from saved_words import WordArray
from iwr_generation import KEYS


def word(x):
    require(type(x) is float and math.isfinite(x),'Finite saved F64')
    return struct.pack('<d',x)


def vector(values): return b''.join(word(float(x)) for x in values)


def array(a,shape,raw):
    require(type(a) is WordArray and a.dtype=='<f8' and a.shape==shape and a.raw==raw,
            'Exact complete saved array shape and words')


def cell(ret,label,values,logs,normalized):
    v=ret.one(label+'.cell.return'); n=len(values)
    require(v['normalized'] is normalized and v['eta']==4.0 and v['IEEE_graph_gradient'] is False,
            'Declared original raw/normalized CE cell')
    array(v['values'],(n,),vector(values)); array(v['log_words'],(n,),logs.raw)
    request=ret.one(label+'.raw.request'); zero_request=ret.one(label+'.zero.request')
    require(request['kwargs']==zero_request['kwargs']=={} and len(request['args'])==len(zero_request['args'])==2,
            'Complete actual two-argument original CE requests')
    array(request['args'][0],(1,n),logs.raw); array(request['args'][1],(1,n),v['values'].raw)
    array(zero_request['args'][0],(1,n),logs.raw); array(zero_request['args'][1],(1,n),b'\0'*(8*n))
    raw=ret.one(label+'.raw.return'); zero=ret.one(label+'.zero.return')
    require(len(raw)==len(zero)==2,'Both original CE value/posterior returns')
    array(raw[0],(1,),word(v['raw_value'])); array(zero[0],(1,),word(v['zero_value']))
    array(raw[1],(1,n),v['posterior'].raw); array(zero[1],(1,n),v['prior'].raw)
    array(v['posterior'],(n,),raw[1].raw); array(v['prior'],(n,),zero[1].raw)
    expected=v['raw_value']-v['zero_value'] if normalized else v['raw_value']
    require(word(v['value'])==word(expected),'Stored raw/normalized subtraction wrapper, not a new CE')
    order=[ret.series(label+s,1)[0] for s in ('.raw.request','.raw.return','.zero.request','.zero.return','.cell.return')]
    require(order==sorted(order) and len(set(order))==5,'Return-before-check and complete two-path CE order')
    return v


def verify(ret,binding,point,baseline,rows,nodes,hard,scalars,result,arm,provider_sha,live):
    terminals={}; source_joins=ret.series('gh.hard_provider.source_join',18)
    definitions=None
    for pos,(row,key) in enumerate((i,k) for i in range(2) for k in KEYS):
        label='gc.terminal.'+str(row)+'.'+repr(key)
        q=ret.one(label+'.request'); t=ret.one(label+'.return'); sj=ret.value(source_joins[pos])
        require(len(q['args'])==3 and q['kwargs']=={} and q['args'][0]==row and tuple(q['args'][1])==key
                and same(q['args'][2],nodes[(row,key)]),'Terminal request receives this actual generated full node')
        h=hard[(row,key)]; bound=ret.ack(sj['hard_receipt'],'gh.bound_hard_return')
        require(same(bound,h) and sj['row']==row and tuple(sj['key'])==key
                and sj['node_identity']==nodes[(row,key)]['identity'] and sj['output_identity']==h['output_identity'],
                'Hard provider consumed its sealed original reward ACK')
        require(t['node_identity']==nodes[(row,key)]['identity']
                and t['provider_source_sha256']==provider_sha
                and same(t['values'],(h['hard_return']['joint'],*h['hard_return']['per_modality']))
                and same(t['kinds'],('retained_hard_constant',)*5) and same(t['derivatives'],(None,)*5)
                and t['hard_gradient'] is False, 'True hard five-terminal values; no surrogate gradient')
        if definitions is None: definitions=t['definitions']
        require(same(t['definitions'],definitions),'Same five frozen terminal definitions in all18 nodes')
        require(ret.series(label+'.request',1)[0]<source_joins[pos]<ret.series(label+'.return',1)[0],
                'Provider source join precedes its returned terminal')
        terminals[(row,key)]=t
    policies=[ret.value(s) for s in ret.series('gc.visible_policy:return',2)]
    row_columns=[[] for _ in COLUMNS]
    for row in range(2):
        fs=baseline['fees'][row]; policy=policies[row]
        require(policy['identity']==rows[row]['policy_identity'],'Same actual state-dependent routing policy')
        logs=policy['log_policy']; array(logs,(5,),logs.raw)
        jvalues=[float(terminals[(row,('stop',))]['values'][0]-fs['static_total'][15])]
        events=[]
        for mode in range(4):
            native=scalars[(row,mode)]; q=native['request']; r=native['return']; cb=native['callback']
            children=tuple(terminals[(row,('paid',mode,s))]['values'][0] for s in (-1,1))
            require(same(q['child_terminal_values'],children)
                    and same(q['child_node_identities'],[nodes[(row,('paid',mode,s))]['identity'] for s in (-1,1)])
                    and same(q['terminal_fee'],fs['terminal'][mode]) and same(q['current_fee'],fs['current'][mode])
                    and same(q['children'],tuple(float(x-fs['terminal'][mode]) for x in children)),
                    'Single terminal fee before C0 in the saved request')
            require(word(cb['net_value'])==word(cb['step']['value']-cb['outside_fee']),
                    'Single original current-fee subtraction after native C0 return')
            jvalues.append(float(r['values'][0])-float(fs['dynamic_root']))
            p=cb['step']['probability_plus']; complement=cb['step']['complement']
            evlabel='gc.event_log_words.'+str(row)+'.'+str(mode)
            evq=ret.one(evlabel+'.request'); ev=ret.one(evlabel+'.return')
            require(len(evq['args'])==1 and evq['kwargs']=={},'Exact event-log request')
            array(evq['args'][0],(2,),vector((complement,p))); array(ev,(2,),ev.raw)
            events.append((ev,p))
        jc=cell(ret,'gc.J.action.'+str(row),jvalues,logs,False)
        jr=ret.value(ret.series('gc.J.row',2)[row])
        require(jr['column']=='J' and jr['row_identity']==rows[row]['identity']
                and same(jr['action'],jc) and same(jr['fees'],fs) and same(jr['events'],())
                and word(jr['value'])==word(jc['value']-float(fs['critic'])),
                'Whole common-prefix fee outside C0 and one critic fee after action CE')
        row_columns[0].append(jr)
        for ci,column in enumerate(COLUMNS[1:],1):
            hv=[float(terminals[(row,('stop',))]['values'][ci])]; es=[]
            for mode,(ev,p) in enumerate(events):
                vals=[float(terminals[(row,('paid',mode,s))]['values'][ci]) for s in (-1,1)]
                ce=cell(ret,'gc.'+column+'.event.'+str(row)+'.'+str(mode),vals,ev,True)
                hv.append(ce['value']); es.append({'cell':ce,'probability_plus':p})
            action=cell(ret,'gc.'+column+'.action.'+str(row),hv,logs,True)
            saved=ret.value(ret.series('gc.'+column+'.row',2)[row])
            require(saved['column']==column and saved['row_identity']==rows[row]['identity']
                    and same(saved['events'],es) and same(saved['action'],action)
                    and word(saved['value'])==word(action['value'])
                    and saved['kind']=='new_normalized_path_quality_CE_no_cash_inside_H',
                    'Four gross-quality CEs use the same actual graph/laws and no cash inside H')
            row_columns[ci].append(saved)
    context_logs=ret.one('gc.context_log_words.return'); array(context_logs,(2,),context_logs.raw)
    cq=ret.one('gc.context_log_words.request')
    require(same(cq['args'],()) and cq['kwargs']=={},'Original fixed context-log source request')
    columns=[]
    for ci,column in enumerate(COLUMNS):
        values=[r['value'] for r in row_columns[ci]]
        ce=cell(ret,'gc.'+column+'.context',values,context_logs,ci!=0)
        full=ret.one('gc.'+column+'.complete_scalar_forward')
        require(full['name']==column and same(full['rows'],row_columns[ci]) and same(full['context'],ce)
                and word(full['value'])==word(ce['value']) and full['eta_fixed']==4.0
                and full['state_dependent_fixed_psi'] is (ci==0) and full['hard_codec_derivative'] is False
                and full['terminal_kind']=='retained_hard_constant'
                and full['meaning']==('raw_recursive_NDU_with_original_fee_positions' if ci==0 else
                                      'normalized_path_modal_proposal_quality'),
                'Each final scalar is exactly its saved two-row context CE return')
        columns.append(full)
    index=ret.one('gc.complete_scalar_graph_index')
    actual=ret.ack(result['actual_objective_receipt'],'iw.complete_actual_objective',
                   'current_objective' if live else 'trial_objective')
    require(index['identity']==actual['graph_identity'] and same(index['row_identities'],[r['identity'] for r in rows])
        and same(index['definitions'],definitions) and index['provider_source_sha256']==provider_sha
        and index['LINEARIZE']==8 and index['VJP']==0 and index['active_child_tapes_used_by_C0']==16
        and index['same_generated_graph_for_J_and_H'] is True and index['live_reverse_reserved'] is live
        and same(index['context_logs'],context_logs) and same(index['values'],[c['value'] for c in columns]),
        'Complete same generated graph index and five scalar columns before any reverse')
    require(same(actual['actual_columns'],columns) and same(actual['values'],index['values'])
        and all(k in result and same(v,result[k]) for k,v in actual.items())
        and same(actual['value_words'],[word(v).hex() for v in actual['values']])
        and actual['state_dependent_fixed_psi_recomputed'] is True
        and actual['frozen_external_eta']==4.0 and actual['fixed_fee_positions_not_hardware_metering'] is True
        and actual['hard_codec_gradient_claimed'] is False and actual['fresh_native_session'] is True
        and actual['previous_accepted_all_five_words_matched'] is live,
        'Whole fresh actual objective and endpoint return use the same exact saved words')
    seal=ret.ack(actual['generation_receipt'],'gh.complete_generation_seal','before_closed')
    require(seal['identity']==result['generation_identity'] and same(actual['row_identities'],index['row_identities'])
        and same(actual['definitions'],definitions) and actual['target_law_identity']==point['objective']['target_law_identity'],
        'Same sealed outputs and previously exposed target definition')
    expected=tuple({k:e[k] for k in ('row','key','output_identity','payload_pins')} for e in seal['value']['entries'])
    require(same(actual['complete_output_bindings'],expected), 'All18 whole four-modal output/payload bindings')
    return {'terminal_returns':18,'native_pairs':8,'CE_cells':47,'raw_CE_returns':94,
        'same_graph_final_columns':list(COLUMNS),'raw_J_and_normalized_gross_H_distinguished':True,
        'saved_scalar_rounding_and_fee_wrappers_checked':True,
        'CE_log_exp_C0_model_or_target_recomputed':False}
