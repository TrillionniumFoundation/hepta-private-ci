"""Exact summaries of the two saved eval laws; no training or model selection."""
from fractions import Fraction as F
import hashlib
import json

CONTEXTS = tuple(range(8))
FEES = (F(10,64), F(15,64), F(19,64))
LABELS = ('initial','head8')
FIELDS = ('G','fee','reward','depth','completion','failure','text_invalid','text_empty','text_bytes')


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pair(q):
    q = F(q)
    return [str(q.numerator),str(q.denominator)]


def q(value):
    need(type(value) is list and len(value) == 2
         and all(type(x) is str for x in value), 'Exact stored rational pair')
    return F(int(value[0]),int(value[1]))


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def context_summary(tree):
    need(len(tree['payloads']) == 76 and len(tree['leaves']) == 73, 'Complete original tree')
    sums = {name:F(0) for name in FIELDS}
    modal, complete_modal, depths = [F(0)]*4, [F(0)]*4, [F(0)]*3
    atoms, total = [], 0
    for leaf in tree['leaves']:
        count, depth = leaf['count'],leaf['depth']
        need(type(count) is int and count > 0 and type(depth) is int and 0 <= depth <= 2,
             'Exact original count/depth')
        ids = leaf['payload_ids']
        need(len(ids) == 4, 'Four retained terminal modalities')
        payloads = [tree['payloads'][index] for index in ids]
        need([p['mode'] for p in payloads] == list(range(4)), 'Terminal modality order')
        qualities = [p['quality'] for p in payloads]
        need(all(isinstance(v,F) and 0 <= v <= 1 for v in qualities), 'Exact original qualities')
        G = sum(qualities,F(0))/8 + min(qualities)/2
        fee, reward = FEES[depth], G-FEES[depth]
        need(leaf['quality'] == G and leaf['fee'] == fee and leaf['reward'] == reward,
             'Original leaf quality/fee/reward')
        quantized = round(reward*(1 << 32))
        need(type(leaf['reward_q32_raw']) is int and leaf['reward_q32_raw'] == quantized,
             'Original nearest-even Q32')
        completed = [bool(p['decoded'][0]) and (bool(p['raw']) if m == 0 else True)
                     for m,p in enumerate(payloads)]
        weight = F(count,1024)
        values = dict(G=G,fee=fee,reward=reward,depth=F(depth),
            completion=F(int(all(completed))),failure=F(int(not all(completed))),
            text_invalid=F(int(not payloads[0]['decoded'][0])),
            text_empty=F(int(payloads[0]['decoded'][0] and not payloads[0]['raw'])),
            text_bytes=F(len(payloads[0]['raw'])))
        for name in FIELDS:
            sums[name] += weight*values[name]
        for m in range(4):
            modal[m] += weight*qualities[m]
            complete_modal[m] += weight*int(completed[m])
        depths[depth] += weight
        total += count
        atoms.append(dict(count=count,reward_q32_raw=quantized,
                          continuation_f64_bits='0000000000000000'))
    need(total == 1024 and sums['completion']+sums['failure'] == 1, 'Complete exact law mass')
    return dict(exact_expectations={k:pair(v) for k,v in sums.items()},
        exact_modal_quality=[pair(v) for v in modal],
        exact_modal_completion=[pair(v) for v in complete_modal],
        exact_depth_mass=[pair(v) for v in depths]), atoms


def capture_batch(label, trees, packets, original_metrics, original_interval, core, store):
    need(label in LABELS and len(trees) == len(packets) == 8
         and tuple(p['index'] for p in packets) == CONTEXTS
         and all(p['split'] == 'eval' for p in packets), 'Exact eval cohort/order')
    rows = []
    for context, tree, packet in zip(CONTEXTS,trees,packets):
        row, atoms = context_summary(tree)
        raw = canonical(dict(eta_f64_bits='3ff0000000000000',atoms=atoms))
        interval = core.enclose(raw)
        need(interval['input_sha256'] == hashlib.sha256(raw).hexdigest()
             and interval['atom_count'] == 73 and interval['total_count'] == 1024,
             'Per-context complete finite-law CE')
        prefix = 'evaluations/'+label+'/context_%02d' % context
        input_item = store.write(prefix+'.interval_input.json',raw,196608)
        interval_item = store.json(prefix+'.interval.json',interval,65536)
        row.update(context_index=context,target_sha256=packet['target_sha256'],
                   interval_input=input_item,interval_original=interval_item,
                   ce_interval=interval['ce_interval'])
        store.json(prefix+'.metrics.json',row,16384)
        rows.append(row)
    pooled = dict(exact_expectations={k:pair(sum(q(r['exact_expectations'][k]) for r in rows)/8)
                                      for k in FIELDS},
        exact_modal_quality=[pair(sum(q(r['exact_modal_quality'][m]) for r in rows)/8) for m in range(4)],
        exact_modal_completion=[pair(sum(q(r['exact_modal_completion'][m]) for r in rows)/8)
                                for m in range(4)],
        exact_depth_mass=[pair(sum(q(r['exact_depth_mass'][m]) for r in rows)/8) for m in range(3)])
    for name,value in original_metrics['exact_expectations'].items():
        need(pooled['exact_expectations'][name] == value, 'Original mixture metric disagreement: '+name)
    need(pooled['exact_modal_quality'] == original_metrics['exact_modal_quality']
         and original_interval['atom_count'] == 584 and original_interval['total_count'] == 8192,
         'Original complete eight-context mixture disagreement')
    pooled['ce_interval'] = original_interval['ce_interval']
    result = dict(schema='fixed-pair-eval-complete-summary-v1',label=label,
        context_indices=list(CONTEXTS),per_context=rows,pooled=pooled,
        pooled_CE_is_not_mean_context_CE=True,
        completion_requires_valid_all_modalities_and_nonempty_text=True)
    store.json('evaluations/'+label+'.json',result,65536)
    return result


def endpoint(value):
    need(type(value) is dict and set(value) == {'numerator','denominator'}, 'CE endpoint')
    return F(int(value['numerator']),int(value['denominator']))


def ce_difference(first, second):
    a, b = first['ce_interval'],second['ce_interval']
    lower, upper = endpoint(b['lower'])-endpoint(a['upper']),endpoint(b['upper'])-endpoint(a['lower'])
    return dict(quantized_interval=[pair(lower),pair(upper)],
        unquantized_interval=[pair(lower-F(1,1 << 32)),pair(upper+F(1,1 << 32))],
        quantization_expansion_each_side='1/4294967296',
        statistical_confidence_interval=False)


def metric_difference(first, second):
    return dict(exact_expectation_changes={k:pair(q(second['exact_expectations'][k])-
        q(first['exact_expectations'][k])) for k in FIELDS},
        exact_modal_quality_changes=[pair(q(b)-q(a)) for a,b in
            zip(first['exact_modal_quality'],second['exact_modal_quality'])],
        exact_modal_completion_changes=[pair(q(b)-q(a)) for a,b in
            zip(first['exact_modal_completion'],second['exact_modal_completion'])],
        exact_depth_mass_changes=[pair(q(b)-q(a)) for a,b in
            zip(first['exact_depth_mass'],second['exact_depth_mass'])],
        CE_difference=ce_difference(first,second))


def retained(store, item):
    need(type(item) is dict and set(item) == {'name','bytes','sha256'}
         and store.files.get(item['name']) == item, 'Completely retained original reference')
    path = store.root/item['name']
    need(path.is_file() and not path.is_symlink(), 'Original regular retained file')
    raw = path.read_bytes()
    need(len(raw) == item['bytes'] and hashlib.sha256(raw).hexdigest() == item['sha256'],
         'Retained original identity changed')
    return raw


def controls(store):
    results = []
    for context in CONTEXTS:
        trees = [json.loads(retained(store,store.files['actual/'+label+'/tree_%02d.json' % context]))
                 for label in LABELS]
        a,b = trees
        need(a['context_index'] == b['context_index'] == context
             and a['target_sha256'] == b['target_sha256'], 'Paired context/target identity')
        names = ('state_f32_hex','policy_f32_hex','integer_counts',
                 'normalized_represented_probabilities','remaining_refines')
        node_equal = {name:all(x[name] == y[name] for x,y in
                      zip(a['policy_nodes'],b['policy_nodes'])) for name in names}
        need(len(a['policy_nodes']) == len(b['policy_nodes']) == 9
             and len(a['payloads']) == len(b['payloads']) == 76, 'Complete paired controls')
        raw_equal, head_equal, compared = True,True,0
        for x,y in zip(a['payloads'],b['payloads']):
            need(x['mode'] == y['mode'], 'Paired payload modality order')
            if x['mode'] == 'text':
                continue
            compared += 1
            raw_equal &= retained(store,x['original_file']) == retained(store,y['original_file'])
            head_equal &= x['head_f32_sha256'] == y['head_f32_sha256']
        need(compared == 57, 'All paired nontext occurrences')
        results.append(dict(context_index=context,node_fields_equal=node_equal,
            nontext_occurrences_compared=compared,all_nontext_raw_bytes_equal=bool(raw_equal),
            nontext_recorded_head_digests_equal=bool(head_equal),
            raw_head_array_replay_claimed=False,
            initial_public_sha_equal=a['initial_public_sha256'] == b['initial_public_sha256'],
            child_public_history_equal_count=sum(x['public_history_sha256']==y['public_history_sha256']
                for x,y in zip(a['policy_nodes'][1:],b['policy_nodes'][1:])),
            child_public_history_equality_required=False))
    good = all(all(r['node_fields_equal'].values()) and r['all_nontext_raw_bytes_equal']
               and r['nontext_recorded_head_digests_equal'] and r['initial_public_sha_equal']
               for r in results)
    return dict(schema='fixed-pair-head-only-eval-controls-v1',passed=good,per_context=results,
                all_raw_media_compared=True,ML_forward_independently_replayed=False)


def compare(summaries, store):
    first,second = (summaries[label] for label in LABELS)
    need(first['context_indices'] == second['context_indices'] == list(CONTEXTS), 'Fixed cohort')
    rows = []
    for context,a,b in zip(CONTEXTS,first['per_context'],second['per_context']):
        need(a['context_index'] == b['context_index'] == context, 'Paired context order')
        rows.append(dict(context_index=context,**metric_difference(a,b)))
    result = dict(schema='fixed-pair-initial-head8-eval-comparison-v1',
        direction='head8-minus-initial',per_context=rows,
        pooled=metric_difference(first['pooled'],second['pooled']),controls=controls(store),
        negative_zero_and_positive_results_all_retained=True,
        candidate_selected=False,optimizer_updates=0,population_improvement_claimed=False,
        reused_eval_cohort=True,pristine_unseen_test_claimed=False,
        content_pairing_requires_separate_frozen_eval_reader=True)
    store.json('evaluations/paired.json',result,131072)
    return result
