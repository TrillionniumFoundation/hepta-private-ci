"""Fixed caller words -> immutable row route -> unchanged real four-modal codec."""
from fractions import Fraction
import numpy as np
from rm_io import need, same
import route_contract as C
from sampler.prepare import prepare_log_words, prepare_event_words
from sampler.law import draw


def context(view,node):
    return {'packet_identity':C.PACKET,'node_identity':node['identity'],
        'owner_identity':view['index']['owner_identity'],'source_manifest_sha256':C.POINT_SHA,
        'observation_identity':view['index']['root_identity']}


def add_math_counts(totals,value):
    counts=value['math_counts']
    need(type(counts) is dict and set(counts)==set(C.MATH_COUNTS)
         and type(totals) is dict and set(totals)==set(C.MATH_COUNTS),
         'Entire inherited twelve-field Math.counts schema, including unused zeros')
    for key,expected in C.MATH_COUNTS.items():
        amount=counts[key]
        need(type(amount) is int and 0<=amount<=expected,
             'Nonnegative integer counter; each unused primitive must remain exactly zero')
        need(type(totals[key]) is int and 0<=totals[key]<=expected-amount,
             'Whole returned counter accumulation within the original fixed matrix')
        totals[key]+=amount
    ops=value['math_ops']
    need(type(ops) is int and 0<=ops<=100000,'Original complete per-law operation bound')
    return ops


def plans(view):
    from modal_recording import KEYS, cost
    from modal_path_budget import add,controller,finish
    root=view['index']['path_budget']; fees=view['fees']; f=fees['original']['fees']
    need(root['failed'] is False and set(root['reserved'])==set(root['limits'])==set(KEYS),
         'Complete actual root resource vector')
    need(all(type(v) is int and v>=0 for r in (root['reserved'],root['limits']) for v in r.values()),
         'Exact nonnegative actual counters')
    expected=(f['static_total'][15]+f['critic'],)+tuple(
        f['dynamic_root']+f['current'][m]+f['terminal'][m]+f['critic'] for m in range(4))
    need(fees['Stop_total']==expected[0] and fees['continuation_total']==expected[1:]
         and all(type(v) is Fraction and 0<=v<=fees['selected_path_cap'] for v in expected),
         'Original common, current, terminal and critic cash counted exactly once')
    out={}
    for a in range(5):
        if a==0: used=add(root['reserved'],controller()); clocks=view['nodes'][('stop',)]['time']
        else:
            minus,plus=(view['nodes'][('paid',a-1,s)] for s in (-1,1))
            need(minus['path_budget']==plus['path_budget'],'Same original allowance for both signed outcomes')
            v=minus['path_budget'];need(v['failed'] is False and v['limits']==root['limits'],
                                       'Original child shares this root allowance')
            used=v['reserved'];clocks=minus['time']
            need(v['hard_finish_reserved']==finish(),'Original complete emit reservation')
        after=add(used,finish())
        need(all(after[k]<=root['limits'][k] for k in KEYS),'Pre-draw selected path plus whole emit fits')
        out[a]={'action':a,'original_limits':root['limits'],'before_emit':used,
            'emit_work':finish(),'after_emit':after,'normative_cash':expected[a],
            'original_three_clocks':clocks,'offline_row_fully_enumerated_and_not_refunded':True,
            'whole_candidate_terminal_P_charged_once':True,'sampler_work_additional_uncalibrated':True,
            'another_continuation_implemented':False}
    return out


def run(view,files,typed,journal):
    # This import boundary is AFTER open_point's saved-only source/admission gate.
    import natural400_media as media
    from natural400_common import owned
    from modal_recording import Recorder,cost,codec_hooks
    from modal_path_budget import finish
    typed.phase='saved_view'
    source_ack=typed.snapshot('route.complete_immutable_view',view)
    rec=Recorder(cost(decode=4),lambda e:typed.snapshot(e['label'],e['value']),max_calls=5)
    with codec_hooks(rec):
        packet=rec.call('route.input_packet_admit',cost(),media.admit_packet,view['raw_inputs'])
    need(packet.identity==C.PACKET and not rec.failed and len(rec.rows)==5
         and rec.reserved==rec.returned_work==rec.limits,'Actual unchanged packet ABI and 4 internal decodes')
    typed.snapshot('route.packet_ledger',rec.record())
    positions=packet.memories[0].missing[:4]
    need(type(positions) is tuple and len(positions)==4 and tuple(sorted(set(positions)))==positions
         and all(type(p) is int and 0<=p<len(packet.memories[0].values)<=63 for p in positions),
         'Slot0 of the original input-visible four-slot geometry')
    pos=positions[0]
    work_plans=plans(view)
    typed.snapshot('route.pre_draw_all_path_plans',work_plans)
    root=view['nodes'][('stop',)];p=view['policy']
    logs=tuple(p['log_policy'][i:i+1].tobytes().hex() for i in range(5))
    action=prepare_log_words('action',logs,context(view,root),allowed=p['allowed'],
                            retain=journal.retain,guard=files.budget.work_check)
    ev=view['events'][3]
    event=prepare_event_words(ev['q_f64_le'],ev['p_f64_le'],context(view,root),retain=journal.retain)
    prepared={}; totals={k:0 for k in C.MATH_COUNTS}
    total_ops=add_math_counts(totals,action['value'])
    for key in (('stop',),('paid',3,-1),('paid',3,1)):
        node=view['nodes'][key]
        words=tuple(node['outputs'][0][pos:pos+1,c:c+1].tobytes().hex() for c in range(33,127))
        prepared[key]=prepare_log_words('ascii94',words,context(view,node),
            retain=journal.retain,guard=files.budget.work_check)
        total_ops+=add_math_counts(totals,prepared[key]['value'])
    need(total_ops<=400000 and totals==C.MATH_COUNTS,
         'Fixed four-law complete strict arithmetic counts')
    answers=[]; codec_calls=5
    for name,aw,ew,tw,expected_key,expected_char in C.CASES:
        files.budget.work_check();typed.phase=name
        ad=draw(action['value']['law'],bytes.fromhex(aw),retain=journal.retain)
        event_draw=None
        if ad['value']['label']=='stop':key=('stop',)
        else:
            need(ad['value']['label']=='V' and ew is not None,'Fixed endpoint caller word selects V')
            event_draw=draw(event['value']['law'],bytes.fromhex(ew),retain=journal.retain)
            key=('paid',3,-1 if event_draw['value']['label']=='minus' else 1)
        need(key==expected_key,'Predeclared exact machine path from fixed words')
        td=draw(prepared[key]['value']['law'],bytes.fromhex(tw),retain=journal.retain)
        ch=td['value']['label'];need(type(ch) is int and 33<=ch<=126,'Complete ASCII machine support')
        if expected_char is not None:need(ch==expected_char,'First/last interval endpoint selection')
        node=view['nodes'][key]
        text=np.array(node['outputs'][0],dtype='<f8',order='C',copy=True)
        text[pos,33:127]=0.;text[pos,ch]=1.
        outputs=(owned(text),*node['outputs'][1:])
        force_ack=typed.snapshot('route.force_selected',{'node_identity':node['identity'],
            'position':pos,'complete_support':tuple(range(33,127)),'character':ch,
            'original_outputs':node['outputs'],'selected_outputs':outputs,
            'action_draw':ad,'event_draw':event_draw,'text_draw':td,
            'input_only_support':True,'whole_94_window_forced':True})
        cr=Recorder(finish(),lambda e:typed.snapshot(e['label'],e['value']),max_calls=13)
        with codec_hooks(cr):
            emitted=cr.call('route.selected_compose',cost(compose=1),media.compose,packet,outputs)
        emit_ack=typed.snapshot('route.complete_emit',{'original_source_ack':source_ack,
            'force_ack':force_ack,'original_node_key':key,'original_node_identity':node['identity'],
            'original_raw_state_budget_unmodified':True,'selected_outputs':outputs,
            'actual_emitted':emitted,'path_plan':work_plans[0 if key==('stop',) else 4]})
        typed.snapshot('route.codec_ledger',cr.record());codec_calls+=len(cr.rows)
        need(not cr.failed and len(cr.rows)==13 and cr.reserved==cr.returned_work==finish(),
             'Three exact original codec ledgers, no swallowed failed call')
        need(emitted['target_accesses']==0 and emitted['complete_heads_consumed']==4
             and emitted['observation_identity']==C.PACKET and len(emitted['payloads'])==4
             and emitted['decoded'][0][0] is True and emitted['decoded'][0][1][pos]==ch,
             'Actual canonical selected character and four complete outputs')
        payloads=[files.put('generated/'+name+'_mode'+str(m)+'.raw',raw)
                  for m,raw in enumerate(emitted['payloads'])]
        answers.append({'case':name,'key':list(key),'character':ch,'position':pos,
            'fixed_caller_words':{'action':aw,'event':ew,'text':tw},'emit_ack':emit_ack,
            'payloads':payloads,'action_law':action['value']['law']['identity'],
            'event_law':None if ew is None else event['value']['law']['identity'],
            'text_law':prepared[key]['value']['law']['identity'],
            'nominal_path_cash_fraction':[str(work_plans[0 if ew is None else 4]['normative_cash'].numerator),
                                         str(work_plans[0 if ew is None else 4]['normative_cash'].denominator)]})
    need(codec_calls==44 and len(journal.rows)==608 and len(typed.records)==100,
         'Full finite new call/return matrix')
    return {'schema':C.PROFILE+'.result','passed':True,'cases':answers,'counts':C.COUNTS,
        'actual_codec_recorder_calls':codec_calls,'actual_typed_captures':len(typed.records),
        'actual_sampler_records':len(journal.rows),'math_ops':total_ops,'math_counts':totals,
        'original_row_identity':view['index']['identity'],'original_source_ack':source_ack,
        'law_bounds':{'action':action['value']['law'],'V_event':event['value']['law'],
            'three_text_laws':[prepared[k]['value']['law'] for k in prepared]},
        'randomness_or_empirical_distribution_tested':False,
        'unselected_six_text_laws_prepared':False,'full_row_TV_value_certified':False,
        'new_generator_native_target_or_gradient_calls':0,'global_NDU_or_quality_improvement_claim':False,
        'lazy_deployed_state_transition_implemented':False,'original_offline_costs_refunded':False}
