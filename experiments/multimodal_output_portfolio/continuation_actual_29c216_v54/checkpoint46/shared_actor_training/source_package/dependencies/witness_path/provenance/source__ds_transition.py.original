"""Four actual signed drives into one current physical state and four heads.

The original two kernel templates are called four times in T,A,I,V order;
this does not introduce four independently trained kernel models.
"""
import numpy as np
import qvi_batch as q
import natural400_adaptive_actor_core as core
import modal_execution as execution
import am_contract as active
import gc_contract as G
from am_step import ActiveStep
from modal_recording import cost
from natural400_common import owned,seal
import ds_contract as C
import ds_current as current
import jw_exact as X
import jw_law_risk as risk




def signals(base,kernel,root,node,recorder,retain):
    depth=2-node['remaining_flows']
    C.need(depth in (0,1), 'Only an actual available flow evaluates its four laws')
    first_call=len(recorder.rows)
    features=node['parent']['composed'].head_tape.features
    actor=recorder.call('jw.current_actor',cost(actor=1),core.actor,base,
                       features[:,:8],features[:,8:],root.encoded,depth,False)
    sig=tuple(recorder.call('jw.event_law.%d'%m,cost(kernel=1),kernel.evaluate,
                           actor[0],execution.LAW_TEMPLATE[m]) for m in C.MODES)
    G.same(actor[0][:,:8],features[:,:8],'Actual current boundary features')
    G.same(actor[0][:,8:13],root.encoded,'Same current endpoint encoded input')
    clock=np.asarray([[depth/2,core.remaining(depth)/core.CAP]],dtype='<f8')
    G.same(actor[0][:,13:],clock,'Reference clock is not selected-path cash')
    for mode,s in zip(C.MODES,sig):
        C.need(s.owner is kernel and s.action==execution.LAW_TEMPLATE[mode],
               'Exact same issued kernel and original law action')
        s.owner.check()
    law=risk.joint_law(tuple(X.word(float(s.probability_plus[0])) for s in sig))
    value={'parent_identity':node['identity'],'gain_parent_identity':node['parent']['identity'],
           'actor':actor,'signals':sig,'law':law,'depth':depth,
           'original_call_ids':tuple(r['id'] for r in recorder.rows[first_call:]),
           'law_order_project_indices':C.MODES,
           'original_law_templates':tuple(execution.LAW_TEMPLATE[m] for m in C.MODES),
           'same_signals_reused_for_all_sixteen_atoms':True,
           'four_distinct_kernel_models_claimed':False}
    signal_arrays=tuple(item for name,s in zip(('T','A','I','V'),sig)
        for item in ((name+'_raw',s.raw),(name+'_p',s.probability_plus)))
    value['identity']=seal(C.PROFILE+':four-signals:'+node['identity'],
        (('actor_features',actor[0]),)+signal_arrays)
    return value,G.keep(retain,'jw.complete_current_signals',value)


def active_child(base,owner,packet,node,physical,budget,history,retain,keep_live,owned_handles):
    carrier=current.parent(base,owner,packet,physical['state'],physical['cache'],
        node['parent']['raws'],node['parent']['outputs'],physical['identity'],history,
        'joint-real16ticks-current-cache-with-current-persistent-raw-output')
    G.keep(retain,'jw.current_active_carrier',carrier)
    primitive=ActiveStep(base,packet,retain=retain)
    # Register before any forward or return preservation can fail.
    owned_handles.append(primitive)
    work=active.add(active.forward_work(C.MASK),
                    active.reverse_work(C.MASK) if keep_live else active.work())
    flow=G.call(retain,'jw.simultaneous_active_forward',primitive.forward,
        owner,carrier,C.MASK,C.GAINS,C.DURATION,work,
        remaining_cash=budget['active_remaining_cash'],paid_prefix=budget['paid_prefix'],
        keep_live=keep_live)
    C.need(flow['cash_after']==budget['cash'],'Same exact charged candidate cash')
    result=current.parent(base,owner,packet,physical['state'],physical['cache'],
        flow['output']['raws'],flow['output']['outputs'],flow['identity'],history,
        'joint-simultaneous-T-I-A-V-current-persistent-output')
    C.need(flow['mask']==15 and flow['active_modes']==(0,1,2,3),
           'Every original modal actuator is actually active under mask15')
    G.keep(retain,'jw.complete_active_child_parent',result)
    return result,{'primitive':primitive,'flow':flow,'physics':physical,'carrier':carrier,
                   'forward_receipt':primitive.last_forward_receipt,'consumed':False}


def reset(base,owner,packet,root,node,history,recorder,retain):
    first_call=len(recorder.rows)
    state=root.state.copy()
    cache=execution._compose_state(base,state,recorder)
    parent=current.parent(base,owner,packet,state,cache,node['parent']['raws'],
        node['parent']['outputs'],root.identity,history,'joint-reset-origin-physical-current-output-carry')
    current.same_state(state,root.state,'Same endpoint/W origin reset')
    for field in ('raws','outputs'):
        for mode in range(4):
            C.need(parent[field][mode] is node['parent'][field][mode], 'Reset does not reset persistent output')
    record={'schema':'ndu.joint.reset.v1','predecessor':node['identity'],
            'origin_root_identity':root.identity,'W_sha256':node['W_sha256'],
            'state':state,'cache':cache,'parent':parent,'raw_output_source':node['parent']['identity'],
            'history':history,'new_root_or_common_calls':0,'physical_ticks_consumed':0,
            'original_call_ids':tuple(r['id'] for r in recorder.rows[first_call:]),
            'original_model_clock_unchanged':True}
    return state,parent,G.keep(retain,'jw.complete_origin_reset',record)

from ds_mix import physics
