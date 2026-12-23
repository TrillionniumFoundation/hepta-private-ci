"""Independent complete actual-law capabilities, fixed sites and first-pass selection."""
from fractions import Fraction as F
import json

from audit_bundle import need, sha
from audit_batches import verify_batch
from audit_codec import pair, rational
from audit_proposal_numeric import same

CONTEXTS = tuple(range(8, 16))
MARGIN = F(1, 1 << 32)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def actual_batch(bundle, prefix, checkpoint_sha, packets):
    checked = verify_batch(bundle.read, prefix, packets)
    need(checked['context_indices'] == list(CONTEXTS)
         and checked['recorded_calls']['phase_rows'] == 8,
         'Exactly eight training contexts and the phase initial adapter')
    trees, raws = [], []
    nodes, nontext, targets = [], [], []
    failure, depths = F(0), [F(0)]*3
    empty, zero = True, True
    for index in range(8):
        raw = bundle.read(prefix+'/tree_%02d.json' % index, 131072)
        record = bundle.json(prefix+'/tree_%02d.json' % index, 131072)
        payloads = record['payloads']
        complete = []
        nontext_words = []
        for payload in payloads:
            original = bundle.read(payload['original_file']['name'])
            if payload['mode'] == 'text':
                complete.append(payload['decoded_valid'] and len(original) > 0)
                empty = empty and not original
                zero = zero and rational(payload['quality']) == 0
            else:
                complete.append(payload['decoded_valid'])
                nontext_words.append(original)
        need(len(nontext_words) == 57, 'Every nontext head occurrence retained')
        for leaf in record['leaves']:
            weight = F(leaf['count'], 8192)
            depths[leaf['depth']] += weight
            failure += weight*int(not all(complete[i] for i in leaf['payload_ids']))
        node_words = canonical([[node['state_f32_hex'], node['policy_f32_hex'],
                                  node['integer_counts'], node['remaining_refines']]
                                 for node in record['policy_nodes']])
        nodes.append(node_words)
        nontext.append(tuple(nontext_words))
        targets.append(record['target_sha256'])
        trees.append(record)
        raws.append(raw)
    modal = [rational(value) for value in checked['exact_modal_quality']]
    metrics = {key: rational(value) for key, value in checked['exact_expectations'].items()}
    endpoints = checked['original_endpoints']
    interval = bundle.json(prefix+'/interval.json', 65536)
    value = dict(schema='natural-proposal-actual-evaluation-v1', prefix=prefix,
        checkpoint_sha256=checkpoint_sha, context_indices=list(CONTEXTS), target_sha256=targets,
        tree_sha256=[sha(raw) for raw in raws], interval_canonical_sha256=sha(canonical(interval)),
        interval_input_sha256=checked['interval_input_sha256'], atoms=584, total_mass=8192,
        failure_mass=pair(failure), exact_modal_quality=[pair(q) for q in modal],
        exact_joint_quality=pair(metrics['G']), exact_fee=pair(metrics['fee']),
        exact_reward=pair(metrics['reward']), depth_masses=[pair(q) for q in depths],
        explicit_stop_mass=pair(depths[0]+depths[1]),
        ce_interval={key:pair(q) for key, q in endpoints.items()},
        all_text_empty=empty, all_text_quality_zero=zero,
        invariant_words=dict(node_sha256=[sha(raw) for raw in nodes],
            nontext_sha256=[[sha(raw) for raw in row] for row in nontext]),
        scope=dict(actual_byte_hashes_and_rational_ledger_recomputed=True,
            target_quality_and_nontext_decode_authentication='separate complete artifact auditor',
            interval_enclosure_authentication='separate original-core and independent interval auditor',
            completion_is_semantic_success=False, phase_compute_in_original_fee=False))
    saved = bundle.json('evaluations/'+prefix.rsplit('/', 1)[-1]+'.json', 65536)
    same(saved, value, 'Every actual-evaluation field matches independent media/quality/CE reconstruction')
    checked['original_endpoints'] = {key:pair(q) for key, q in endpoints.items()}
    return dict(value=value, batch_audit=checked, node_words=tuple(nodes),
        nontext_words=tuple(nontext), trees=tuple(trees), tree_bytes=tuple(raws),
        failure=failure, modal=tuple(modal), endpoints=endpoints)


def verify_sites(bundle, baseline, initial, packets):
    need(baseline['value']['all_text_empty'] is True
         and baseline['value']['all_text_quality_zero'] is True,
         'Original all-empty zero-quality text admission')
    site_rows = []
    order = [(0, 0, 0), (0, -1, 4), (0, 1, 13)]
    order += [(node, sign, 5+9*(node-1)+(sign == 1))
              for node in range(1, 9) for sign in (-1, 1)]
    for context, record in zip(CONTEXTS, baseline['trees']):
        for node, sign, payload in order:
            need(record['payloads'][payload]['mode'] == 'text', 'Frozen text site maps a text head')
            site_rows.append(dict(context_index=context, node_index=node, sign=sign,
                payload_index=payload, state_f32_hex=record['policy_nodes'][node]['state_f32_hex'],
                original_head_sha256=record['payloads'][payload]['head_f32_sha256']))
    expected_sites = dict(schema='natural-proposal-frozen-text-sites-v1',
        checkpoint_sha256=initial['descriptor']['sha256'], context_order=list(CONTEXTS),
        tree_sha256=baseline['value']['tree_sha256'], sites_per_context=19, sites=site_rows,
        targets_present=False, context_is_training_label_address_not_actor_input=True,
        sign_is_head_innovation_not_actor_input=True)
    sites_raw = bundle.read('sites/frozen_sites.json', 60000)
    need(sites_raw == canonical(expected_sites), 'Exact complete target-free 152-site source words and order')
    rows, labels = [], []
    for context, packet in zip(CONTEXTS, packets):
        target = packet['targets'][0]
        need(target[0] is True, 'Independent bank text target decoding')
        raw = bytes(target[1])
        need(1 <= len(raw) <= 63, 'Training target contains one to 63 UTF8 bytes')
        raw.decode('utf-8', errors='strict')
        labels.append(raw)
        rows.append(dict(context_index=context, utf8_hex=raw.hex(), bytes=len(raw), sha256=sha(raw)))
    expected_labels = dict(schema='natural-proposal-training-text-labels-v1', targets_only=True,
                           generator_or_actor_input=False, labels=rows)
    need(bundle.read('sites/labels.json', 5536) == canonical(expected_labels),
         'Every separate training-label original word bound to independent bank targets')
    admission = dict(initial_text_all_empty=True, initial_text_all_zero_quality=True,
        feedback_matrix_shape=[32, 44], feedback_columns=[21, 37], exact_zero_feedback_words=512,
        target_free_site_collection_precedes_training_label_construction=True,
        actual_endpoint_state_policy_counts_and_nontext_bytes_equality_still_required=True)
    same(bundle.json('fixed_site_admission.json', 16384), admission, 'Exact fixed-site admission record')
    return dict(sites=expected_sites, labels=tuple(labels), audit=dict(sites=152, contexts=8,
        all_frozen_site_words_and_head_provenance_rebound=True, training_labels_rebound_to_bank=True,
        original_head_neural_tensor_not_independently_reexecuted=True))


def decision(anchor, candidate, stage):
    same(candidate['value']['target_sha256'], anchor['value']['target_sha256'],
         'One fixed cohort and exact target identity')
    if stage == 'supervised':
        need(candidate['node_words'] == anchor['node_words']
             and candidate['nontext_words'] == anchor['nontext_words'],
             'Every saved public state, policy/count and nontext byte unchanged at each head milestone')
    changes = tuple(new-old for new, old in zip(candidate['modal'], anchor['modal']))
    lower = candidate['endpoints']['lower']-anchor['endpoints']['upper']
    reasons = []
    if candidate['failure'] != 0:
        reasons.append('required_modality_completion_failed')
    if stage == 'supervised' and changes[0] <= 0:
        reasons.append('text_mean_not_strictly_improved')
    if stage == 'joint' and any(q < 0 for q in changes):
        reasons.append('modal_mean_regression')
    if lower <= MARGIN:
        reasons.append('strict_unquantized_ce_margin_not_met')
    return dict(stage=stage, accepted=not reasons, reasons=reasons,
        new_minus_anchor_quantized_ce_lower=pair(lower), required_unquantized_margin=pair(MARGIN),
        unquantized_ce_gain_lower=pair(lower-MARGIN), modal_mean_differences=[pair(q) for q in changes],
        failure_mass=pair(candidate['failure']))


def select(bundle, anchor, candidates, stage):
    steps = (8, 32) if stage == 'supervised' else (1, 2)
    need(stage in ('supervised', 'joint') and set(candidates) == set(steps),
         'Both fixed endpoints completed before first-pass selection')
    if stage == 'joint':
        need(anchor['failure'] == 0, 'Joint warmup anchor already satisfies hard completion')
    rows = [dict(step=step, checkpoint_sha256=candidates[step]['value']['checkpoint_sha256'],
                 gate=decision(anchor, candidates[step], stage)) for step in steps]
    first = next((row for row in rows if row['gate']['accepted']), None)
    selected = first['checkpoint_sha256'] if first else anchor['value']['checkpoint_sha256']
    value = dict(schema='natural-proposal-fixed-first-pass-selection-v1', stage=stage,
        anchor_checkpoint_sha256=anchor['value']['checkpoint_sha256'], candidates=rows,
        selected_step=first['step'] if first else None, selected_checkpoint_sha256=selected,
        retained_anchor=first is None,
        status='selected_first_passing' if first else
               'capability_not_restored' if stage == 'supervised' else 'warmup_retained',
        all_fixed_candidates_scored_before_selection=True, evaluation_data_used=False)
    same(bundle.json('selection/'+stage+'.json', 32768), value,
         'Exact zero-failure/modal/CE thresholds and fixed first-pass selection')
    return value
