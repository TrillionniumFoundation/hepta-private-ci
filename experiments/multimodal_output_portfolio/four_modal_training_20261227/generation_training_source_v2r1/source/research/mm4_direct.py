"""Independent Direct candidate: two actual roots, 16 static subsets each.

No physics/actor/kernel/native is run. The identical generator residual modules
and original hard codecs are used, with the same upper resource allowance.
All32 bundles/128 payloads close before reuse of the released training targets.
"""
from fractions import Fraction as F
import hashlib
import numpy as np
import modal_execution as execution
import modal_actuators as actuator
import modal_finite_table as table
import modal_finite_objective as objective
import natural400_media as media
import natural400_objective_adaptive_actor_native as original
from natural400_common import owned
from modal_recording import cost, codec_hooks

KEYS = tuple(('static', m) for m in range(16))


def expected_work(text_slot_counts):
    if (type(text_slot_counts) is not tuple or len(text_slot_counts) != 2
            or any(type(k) is not int or not 0 <= k <= 4 for k in text_slot_counts)):
        raise ValueError('Two actual input-derived text slot counts')
    k = sum(text_slot_counts)
    return cost(input=2, initial=2, readout=2, head4=2, actuator=8,
        scalar_multiply=566656 + 1598*k, scalar_add=596480 + 1598*k, tanh=29824,
        serialize=128, decode=256, visible_check=256, compose=32)


def generate_row(base, owner, embedding, packet, *, recorder):
    root = execution.prepare_root(base, owner, embedding, packet, recorder=recorder)
    common = execution.common_static(base, owner, packet, root, recorder=recorder)
    statics = execution.static_subsets(base, owner, packet, common, recorder=recorder)
    frames = {('static', m): statics[m] for m in range(16)}
    emitted = {key: execution.emit(base, owner, packet, frames[key], recorder=recorder) for key in KEYS}
    payloads = tuple({'key': key, 'mode': m, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        for key in KEYS for m, raw in enumerate(emitted[key]['emitted']['payloads']))
    metadata = {'profile': 'ndu.modal4.direct.hard-generation.v1',
        'packet_identity': packet.identity, 'base_identity': base.identity,
        'actuator_identity': owner.identity, 'source_manifest_sha256': owner.source_manifest_sha256,
        'frame_identities': tuple((key, frames[key].identity) for key in KEYS),
        'complete_return_receipts': tuple(emitted[key]['complete_return_receipt'] for key in KEYS),
        'payloads': payloads, 'bundles': 16, 'payload_count': 64, 'target_reads': 0,
        'new_actor_kernel_physics_critic_native_calls': 0}
    receipt = recorder.snapshot('mm4.direct.complete_row_generation_seal', metadata)
    return {'packet': packet, 'root': root, 'common_static': common, 'frames': frames,
            'emitted': emitted, 'metadata': metadata, 'identity': table._digest(metadata), 'seal_receipt': receipt}


def rows_metadata(rows):
    if type(rows) is not tuple or len(rows) != 2:
        raise ValueError('Exactly two fixed Direct rows')
    result = []
    for row in rows:
        m = row['metadata']
        if (table._digest(m) != row['identity'] or m['bundles'] != 16 or m['payload_count'] != 64
                or m['target_reads'] != 0 or set(row['frames']) != set(KEYS)
                or set(row['emitted']) != set(KEYS) or row['seal_receipt'].get('durable') is not True):
            raise ValueError('Full actual Direct generation and durable row closure')
        payloads = []
        for key in KEYS:
            item = row['emitted'][key]
            if (item['frame_identity'] != row['frames'][key].identity
                    or item['output_identity'] != row['frames'][key].output.identity
                    or item['emitted']['observation_identity'] != m['packet_identity']
                    or type(item['emitted']['payloads']) is not tuple or len(item['emitted']['payloads']) != 4
                    or item['complete_return_receipt'].get('durable') is not True):
                raise ValueError('All four actual codec payloads must retain their source and receipt')
            for mode, raw in enumerate(item['emitted']['payloads']):
                if type(raw) is not bytes:
                    raise TypeError('Original hard payload bytes')
                payloads.append({'key': key, 'mode': mode, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        if (tuple(payloads) != m['payloads']
                or tuple((key, row['frames'][key].identity) for key in KEYS) != m['frame_identities']
                or tuple(row['emitted'][key]['complete_return_receipt'] for key in KEYS) != m['complete_return_receipts']):
            raise ValueError('Exact Direct payload/frame/receipt identities changed')
        result.append({'row_identity': row['identity'], 'metadata': m, 'seal_receipt': row['seal_receipt']})
    if rows[0]['metadata']['packet_identity'] == rows[1]['metadata']['packet_identity']:
        raise ValueError('Two distinct development observations')
    for key in ('base_identity', 'actuator_identity', 'source_manifest_sha256'):
        if rows[0]['metadata'][key] != rows[1]['metadata'][key]:
            raise ValueError('One shared Direct generator')
    return tuple(result)


def close_generation(rows, cohort_identity, recorder):
    value = {'schema': 'ndu.modal4.direct.cohort-generation-seal.v1',
        'rows': rows_metadata(rows), 'cohort_identity': cohort_identity,
        'bundles': 32, 'payloads': 128, 'target_reader_called': False,
        'training_or_evaluation_cohort_must_be_bound_externally': True}
    identity = table._digest(value)
    receipt = recorder.snapshot('mm4.direct.complete_cohort_generation_seal', value)
    return {'value': value, 'identity': identity, 'receipt': receipt}


def verify_closed(rows, closed):
    if (type(closed) is not dict or table._digest(closed['value']) != closed['identity']
            or closed['receipt'].get('durable') is not True
            or closed['value']['schema'] != 'ndu.modal4.direct.cohort-generation-seal.v1'
            or closed['value']['bundles'] != 32 or closed['value']['payloads'] != 128
            or closed['value']['rows'] != rows_metadata(rows)):
        raise ValueError('Direct actual output differs from its full durable seal')
    return closed


def run(base, owner, public, fees, target_cache, *, recorder):
    if any(recorder.reserved.values()) or recorder.rows:
        raise ValueError('Direct owns a fresh actual-work ledger')
    counts = tuple(len(actuator.selected_positions(p, 0, 0)) for p in public['packets'])
    work = expected_work(counts)
    if any(recorder.limits[k] < work[k] for k in work):
        raise ValueError('Reserve the complete offline Direct table')
    if any(tuple(len(actuator.selected_positions(p, m, 0)) for m in (1, 2, 3)) != (768, 8000, 6144)
           for p in public['packets']):
        raise ValueError('The fixed complete numeric missing regions')
    status = {'generation_closed': False, 'cached_targets_returned': False, 'passed': False}
    try:
        recorder.snapshot('mm4.direct.predeclared', {'base': base.identity, 'actuator': owner.identity,
            'cohort': public['cohort_identity'], 'expected_work': work,
            'text_slot_counts': counts, 'new_native_calls': 0, 'new_encoder_calls': 0})
        rows = tuple(generate_row(base, owner, e, p, recorder=recorder)
                     for e, p in zip(public['embeddings'], public['packets']))
        closed = close_generation(rows, public['cohort_identity'], recorder)
        status['generation_closed'] = True
        # The cache object is never serialized as an argument; all scientific
        # binding fields/closure are explicit, and the result is retained first.
        request = {'cohort_identity': public['cohort_identity'],
            'observation_identities': tuple(p.identity for p in public['packets']),
            'generation_identity': closed['identity'], 'generation_receipt': closed['receipt'],
            'source_manifest_sha256': owner.source_manifest_sha256,
            'kind': 'direct', 'binding_identity': target_cache.binding_identity}
        def release(req):
            verify_closed(rows, closed)
            return target_cache.reuse(req)
        target_return = recorder.call('mm4.direct.target_cache_release', cost(), release, request)
        if (target_return['observation_identities'] != request['observation_identities']
                or target_return['target_law_identity'] != target_cache.target_law_identity):
            raise ValueError('Direct must use exactly the already released development law')
        status['cached_targets_returned'] = True
        scores = []
        for row, targets in zip(rows, target_return['targets']):
            values = {}
            with codec_hooks(recorder):
                for key in KEYS:
                    values[key] = recorder.call('mm4.direct.actual_hard_reward', cost(), media.exact_reward,
                        row['packet'], row['emitted'][key]['emitted'], targets)
            scores.append({'row_identity': row['identity'], 'scores': values,
                           'target_law_identity': target_return['target_law_identity']})
        static = []
        for mask in range(16):
            exact_values = tuple(scores[i]['scores']['static', mask]['joint'] - fees[i]['static_total'][mask]
                                 for i in range(2))
            if any(type(x) is not F for x in exact_values):
                raise TypeError('Exact hard quality and explicitly declared full static costs')
            value, tilt = recorder.call('mm4.direct.context_static_' + str(mask), cost(),
                original._context, owned(np.asarray([float(x) for x in exact_values], dtype='<f8')))
            static.append({'mask': mask, 'value': value, 'context_posterior': tilt,
                           'actual_net_fractions': exact_values})
        answer = {'kind': 'direct', 'rows': rows, 'generation_close': closed,
            'target_cache_return': target_return, 'scores': tuple(scores),
            'static_comparators': tuple(static), 'fee_identities': tuple(objective.fee_identity(f) for f in fees),
            'fee_contracts': fees, 'resource_ledger': recorder.record(),
            'new_hard_bundles': 32, 'new_hard_payloads': 128,
            'new_native_calls': 0, 'new_physical_ticks': 0, 'new_global_VJP_FD_LP_encoder': 0,
            'strong_independently_trained_same_capacity_root_generator': True,
            'unused_control_parameter_words_not_a_Direct_function_class': True,
            'automatic_adoption': False, 'ordinary_F64_objective_not_a_strict_real_certificate': True}
        recorder.snapshot('mm4.direct.complete_endpoint_return_before_checks', answer)
        if (recorder.failed or recorder.reserved != work or recorder.returned_work != work
                or len(recorder.rows) != 749 or not all(x['return_retained'] for x in recorder.rows)):
            raise ValueError('The complete 749-call Direct return matrix must match')
        status['passed'] = True
        recorder.snapshot('mm4.direct.semantic_success', status)
        return answer
    except BaseException as error:
        recorder.snapshot('mm4.direct.failed_prefix', {'status': status, 'ledger': recorder.record(),
                                                     'error': (type(error).__name__, str(error))})
        raise
