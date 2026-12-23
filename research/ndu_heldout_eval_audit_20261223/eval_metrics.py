"""Exact saved-law checks and new per-context completion/CE summaries."""
from fractions import Fraction as F
import json

import audit_batches as batches
import audit_interval as interval
from audit_codec import decode, MODES, rational, pair
from eval_common import *


def same(actual,expected,message):
    need(canonical(actual)==canonical(expected),message)


def context_metrics(tree,payloads):
    """Called only after complete independent verify_batch of these tree bytes."""
    need(len(payloads)==76 and len(tree['leaves'])==73,'Complete checked tree')
    totals={name:F(0) for name in METRICS}
    modal,completed,depths=[F(0)]*4,[F(0)]*4,[F(0)]*3
    atoms=[]
    for leaf in tree['leaves']:
        selected=[payloads[i] for i in leaf['payload_ids']]
        scores=[v['quality'] for v in selected]
        need(len(scores)==4 and all(0<=q<=1 for q in scores),'Four unit qualities')
        G=sum(scores,F(0))/8+min(scores)/2
        depth,count=leaf['depth'],leaf['count']
        need(type(depth) is int and 0<=depth<=2 and type(count) is int and count>0,
             'Exact positive mass and budget')
        fee=FEES[depth]; reward=G-fee
        need(rational(leaf['quality'])==G and rational(leaf['fee'])==fee
             and rational(leaf['reward'])==reward,'Previously checked exact leaf reward')
        good=[p['decoded'][0] and (bool(p['raw']) if m==0 else True)
              for m,p in enumerate(selected)]
        text=selected[0]
        values=dict(G=G,fee=fee,reward=reward,depth=F(depth),
            completion=F(int(all(good))),failure=F(int(not all(good))),
            text_invalid=F(int(not text['decoded'][0])),
            text_empty=F(int(text['decoded'][0] and not text['raw'])),
            text_bytes=F(len(text['raw'])))
        w=F(count,1024)
        for name in METRICS:totals[name]+=w*values[name]
        for mode in range(4):
            modal[mode]+=w*scores[mode];completed[mode]+=w*int(good[mode])
        depths[depth]+=w
        atoms.append(dict(count=count,reward_q32_raw=leaf['reward_q32_raw'],
                          continuation_f64_bits='0000000000000000'))
    need(sum(a['count'] for a in atoms)==1024 and sum(depths)==1
         and totals['completion']+totals['failure']==1,'Complete conditional probability mass')
    return dict(exact_expectations={k:pair(v) for k,v in totals.items()},
        exact_modal_quality=[pair(v) for v in modal],exact_modal_completion=[pair(v) for v in completed],
        exact_depth_mass=[pair(v) for v in depths]),atoms


def context_interval(atoms,input_raw,record):
    need(type(record) is dict and set(record)==batches.INTERVAL_FIELDS
         and record['schema']==batches.INTERVAL_SCHEMA,'Exact unchanged interval report fields')
    expected=json.dumps(dict(eta_f64_bits='3ff0000000000000',atoms=atoms),
                        sort_keys=True,separators=(',',':')).encode('ascii')
    need(input_raw==expected and record['input_sha256']==sha(input_raw),
         'Every per-context interval atom/order/exact original input byte')
    exact_int(record['atom_count'],73,'Context73 atoms')
    exact_int(record['total_count'],1024,'Context1024 mass')
    exact_int(record['grid_bits'],192,'Unchanged192-bit producer grid')
    need(batches.endpoint(record['eta_exact'])==1 and record['f64_point'] is None,'Eta1 no float point')
    support=[F(v['reward_q32_raw'],1<<32) for v in atoms]
    need(batches.endpoint(record['center'])==min(support)
         and batches.endpoint(record['maximum'])==max(support),'Exact support')
    need(set(record['ce_interval'])=={'lower','upper'} and
         set(record['partition_interval'])=={'lower','upper'},'Exact interval endpoints')
    lo,hi=(batches.endpoint(record['ce_interval'][k]) for k in ('lower','upper'))
    need(min(support)<=lo<=hi<=max(support)
         and batches.endpoint(record['ce_width'])==hi-lo<=F(1,1<<100),'Original CE width/support')
    pl,pu=(batches.endpoint(record['partition_interval'][k]) for k in ('lower','upper'))
    need(F(1,1024)<=pl<=pu<=1,'Centered original moment admissible range')
    need(record['interval_for_declared_exact_inputs'] is True
         and record['input_provenance_verified'] is False and record['population_error_bound'] is None
         and record['production_adopted'] is False and record['candidate_accepted'] is False,
         'Unchanged original interval authority scope')
    need(set(record['work'])=={'exp_terms','exp_squares','log_terms'}
         and all(type(v) is int and v>=0 for v in record['work'].values()),'Recorded work only')
    # Repeating all73 atoms eight times preserves every probability exactly.
    # This reuses the frozen584-atom rational enclosure without changing its source.
    checked=interval.verify_record(atoms*8,record)
    return dict(passed=True,original_atoms=73,original_mass=1024,
        exact_eightfold_law_lift=True,independent_enclosure=checked,
        original_moment_endpoints_recomputed=False)


def verify_label(bundle,label,packets):
    need(label in LABELS,'Fixed label')
    prefix='actual/'+label
    baseline=batches.verify_batch(bundle.read,prefix,packets)
    same(baseline['recorded_calls'],CALLS,'Exact phase call counts')
    records,payload_lists,rows,context_checks=[],[],[],[]
    decoded_cache={}
    for context,packet in enumerate(packets):
        need(packet['index']==context and packet['split']=='eval','Only ordered eval contexts')
        tree=read_json(bundle,prefix+'/tree_%02d.json'%context,131072)
        payloads=[]
        for saved in tree['payloads']:
            mode=MODES.index(saved['mode'])
            raw=retained(bundle,saved['original_file'])
            key=(mode,sha(raw))
            if key not in decoded_cache:decoded_cache[key]=decode(mode,raw)
            decoded=decoded_cache[key]
            payloads.append(dict(mode=mode,raw=raw,decoded=decoded,quality=rational(saved['quality']),
                                 identity=identity(raw)))
        metric,atoms=context_metrics(tree,payloads)
        path='evaluations/'+label+'/context_%02d'%context
        input_raw=bundle.read(path+'.interval_input.json',196608)
        original_interval=read_json(bundle,path+'.interval.json',65536)
        check=context_interval(atoms,input_raw,original_interval)
        expected=dict(metric,context_index=context,target_sha256=packet['target_sha256'],
            interval_input=bundle.files[path+'.interval_input.json'],
            interval_original=bundle.files[path+'.interval.json'],
            ce_interval=original_interval['ce_interval'])
        same(read_json(bundle,path+'.metrics.json',16384),expected,'All new context summary words')
        records.append(tree);payload_lists.append(payloads);rows.append(expected);context_checks.append(check)
    pooled=dict(
        exact_expectations={k:pair(sum((rational(r['exact_expectations'][k]) for r in rows),F(0))/8)
                            for k in METRICS},
        exact_modal_quality=[pair(sum((rational(r['exact_modal_quality'][m]) for r in rows),F(0))/8)
                             for m in range(4)],
        exact_modal_completion=[pair(sum((rational(r['exact_modal_completion'][m]) for r in rows),F(0))/8)
                                for m in range(4)],
        exact_depth_mass=[pair(sum((rational(r['exact_depth_mass'][m]) for r in rows),F(0))/8)
                          for m in range(3)],
        ce_interval=read_json(bundle,prefix+'/interval.json',65536)['ce_interval'])
    for key,value in baseline['exact_expectations'].items():
        need(pooled['exact_expectations'][key]==value,'New and old complete mixture metrics agree')
    need(pooled['exact_modal_quality']==baseline['exact_modal_quality'],'Exact pooled modal equality')
    expected=dict(schema='fixed-pair-eval-complete-summary-v1',label=label,
        context_indices=list(CONTEXTS),per_context=rows,pooled=pooled,
        pooled_CE_is_not_mean_context_CE=True,
        completion_requires_valid_all_modalities_and_nonempty_text=True)
    same(read_json(bundle,'evaluations/'+label+'.json',65536),expected,'Whole saved checkpoint summary')
    return dict(summary=expected,batch=baseline,context_checks=context_checks,
                records=records,payloads=payload_lists)


def changes(a,b):
    ca,cb=a['ce_interval'],b['ce_interval']
    lo=batches.endpoint(cb['lower'])-batches.endpoint(ca['upper'])
    hi=batches.endpoint(cb['upper'])-batches.endpoint(ca['lower'])
    return dict(
        exact_expectation_changes={k:pair(rational(b['exact_expectations'][k])-
            rational(a['exact_expectations'][k])) for k in METRICS},
        exact_modal_quality_changes=[pair(rational(y)-rational(x))
            for x,y in zip(a['exact_modal_quality'],b['exact_modal_quality'])],
        exact_modal_completion_changes=[pair(rational(y)-rational(x))
            for x,y in zip(a['exact_modal_completion'],b['exact_modal_completion'])],
        exact_depth_mass_changes=[pair(rational(y)-rational(x))
            for x,y in zip(a['exact_depth_mass'],b['exact_depth_mass'])],
        CE_difference=dict(quantized_interval=[pair(lo),pair(hi)],
            unquantized_interval=[pair(lo-F(1,1<<32)),pair(hi+F(1,1<<32))],
            quantization_expansion_each_side='1/4294967296',statistical_confidence_interval=False))


def verify_pair(bundle,checked,report):
    first,second=(checked[label] for label in LABELS)
    rows=[];controls=[]
    for context,(a,b) in enumerate(zip(first['records'],second['records'])):
        need(a['context_index']==b['context_index']==context
             and a['target_sha256']==b['target_sha256'],'Same paired contexts/targets')
        names=('state_f32_hex','policy_f32_hex','integer_counts',
               'normalized_represented_probabilities','remaining_refines')
        same_nodes={n:all(x[n]==y[n] for x,y in zip(a['policy_nodes'],b['policy_nodes'])) for n in names}
        raw_equal,head_equal,count=True,True,0
        for x,y in zip(a['payloads'],b['payloads']):
            need(x['mode']==y['mode'],'Paired occurrence mode order')
            if x['mode']=='text':continue
            count+=1
            raw_equal &= retained(bundle,x['original_file'])==retained(bundle,y['original_file'])
            head_equal &= x['head_f32_sha256']==y['head_f32_sha256']
        need(count==57 and all(same_nodes.values()) and raw_equal and head_equal
             and a['initial_public_sha256']==b['initial_public_sha256'],
             'All fixed head-only paired controls, preserve unexpected differences as failures')
        controls.append(dict(context_index=context,node_fields_equal=same_nodes,
            nontext_occurrences_compared=count,all_nontext_raw_bytes_equal=bool(raw_equal),
            nontext_recorded_head_digests_equal=bool(head_equal),raw_head_array_replay_claimed=False,
            initial_public_sha_equal=True,child_public_history_equal_count=sum(
                x['public_history_sha256']==y['public_history_sha256']
                for x,y in zip(a['policy_nodes'][1:],b['policy_nodes'][1:])),
            child_public_history_equality_required=False))
        rows.append(dict(context_index=context,**changes(
            first['summary']['per_context'][context],second['summary']['per_context'][context])))
    control=dict(schema='fixed-pair-head-only-eval-controls-v1',passed=True,per_context=controls,
                 all_raw_media_compared=True,ML_forward_independently_replayed=False)
    result=dict(schema='fixed-pair-initial-head8-eval-comparison-v1',
        direction='head8-minus-initial',per_context=rows,
        pooled=changes(first['summary']['pooled'],second['summary']['pooled']),controls=control,
        negative_zero_and_positive_results_all_retained=True,candidate_selected=False,
        optimizer_updates=0,population_improvement_claimed=False,reused_eval_cohort=True,
        pristine_unseen_test_claimed=False,content_pairing_requires_separate_frozen_eval_reader=True)
    same(read_json(bundle,'evaluations/paired.json',131072),result,'Complete saved paired comparison')
    same(report['exact_pooled_comparison'],result['pooled'],'Complete report paired pooled values')
    need(report['paired_head_only_controls_passed'] is True,'Reported successful fixed controls')
    return result
