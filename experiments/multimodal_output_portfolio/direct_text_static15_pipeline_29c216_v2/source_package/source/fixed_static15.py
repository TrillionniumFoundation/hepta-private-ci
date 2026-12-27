"""One real two-row static15 endpoint. No mask search or recursive/native C0."""
from fractions import Fraction
from pathlib import Path
import hashlib
import numpy as np
import modal_execution as execution
import modal_actuators as actuator
import modal_finite_table as table
import modal_finite_objective as objective
import natural400_media as media
import natural400_objective_adaptive_actor_native as original
import text_block as text
from natural400_common import owned
from modal_recording import cost, codec_hooks
from fixed_io import compact, identity, mkdir_new, read_exact, write_new, write_json

KEY = ('static', 15)
SEAL_SCHEMA = 'ndu.direct-text.fixed-static15.generation-seal.v1'
READBACK_SCHEMA = 'ndu.direct-text.fixed-static15.payload-readback.v1'


def expected_work():
    return cost(input=2, initial=2, readout=2, head4=2, actuator=8,
                scalar_multiply=579440, scalar_add=609264, tanh=29824,
                serialize=8, decode=16, visible_check=16, compose=2)


def _fixed_frame(base, owner, packet, common):
    root = common['root']
    # Exactly the mask15 body of original static_subsets: same four selected
    # real steps, same copy/owner/history and frame constructor. Only this mask
    # is instantiated; no new head/actuator or other subset is evaluated.
    selected = tuple(common['steps'][m].output.rows[m] for m in range(4))
    history = tuple((m, 0, root.composed_tape.identity) for m in range(4))
    output = actuator._new_output(base, owner, packet, selected, history).validate()
    return execution._frame(base, owner, packet, root.encoded, root.input_tape,
        root.initial_tape, root.state, root.composed_tape, output,
        'static_subset', action=15)


def generate(base, owner, public, *, recorder, store, output):
    if recorder.rows or recorder.reserved != cost():
        raise ValueError('One fresh fixed-static15 scientific ledger')
    if tuple(len(actuator.selected_positions(p, 0, 0)) for p in public['packets']) != (4, 4):
        raise ValueError('Same original four missing byte positions per row')
    if any(tuple(len(actuator.selected_positions(p, m, 0)) for m in (1, 2, 3)) != (768, 8000, 6144)
           for p in public['packets']):
        raise ValueError('Complete unchanged numeric missing regions')
    payload_root = mkdir_new(Path(output) / 'payloads')
    rows = []
    for row_index, (embedding, packet) in enumerate(zip(public['embeddings'], public['packets'])):
        root = execution.prepare_root(base, owner, embedding, packet, recorder=recorder)
        common = execution.common_static(base, owner, packet, root, recorder=recorder)
        frame = recorder.call('fixed.static15_frame', cost(), _fixed_frame, base, owner, packet, common)
        execution.validate(base, owner, packet, frame)
        if (frame.output.identity != common['frame'].output.identity
                or frame.output.history != tuple((m, 0, root.composed_tape.identity) for m in range(4))):
            raise ValueError('Original common-static output and exact history')
        emitted = execution.emit(base, owner, packet, frame, recorder=recorder)
        recorder.call('fixed.text_hard_check', cost(), text.verify_emitted,
                      packet, common['steps'][0].actuator_tape['text_tape'], emitted['emitted'])
        payloads = []
        for mode, raw in enumerate(emitted['emitted']['payloads']):
            name = 'row%d_mode%d.bin' % (row_index, mode)
            pin = write_new(payload_root / name, raw, 65536)
            payloads.append({'row': row_index, 'mode': mode, 'key': KEY,
                             'file': 'payloads/' + name, **pin})
        metadata = {'schema': 'ndu.direct-text.fixed-static15.row.v1', 'row': row_index,
            'packet_identity': packet.identity, 'base_identity': base.identity,
            'actuator_identity': owner.identity, 'source_manifest_sha256': owner.source_manifest_sha256,
            'frame_identity': frame.identity, 'output_identity': frame.output.identity,
            'payloads': tuple(payloads), 'bundles': 1, 'payload_count': 4,
            'target_source_reads': 0, 'mask': 15,
            'complete_hard_return_receipt': emitted['complete_return_receipt']}
        row_receipt = recorder.snapshot('fixed.complete_row_generation_seal', metadata)
        rows.append({'packet': packet, 'root': root, 'common_static': common,
                     'frames': {KEY: frame}, 'emitted': {KEY: emitted}, 'metadata': metadata,
                     'identity': table._digest(metadata), 'seal_receipt': row_receipt})
    rows = tuple(rows)
    if len(recorder.rows) != 58 or recorder.failed:
        raise ValueError('Exactly58 original/new-binding generation calls')
    complete_receipt = recorder.snapshot('fixed.complete_generation_graph', {'rows': rows})
    closed_value = {'schema': SEAL_SCHEMA, 'cohort_identity': public['cohort_identity'],
        'rows': tuple({'row_identity': r['identity'], 'metadata': r['metadata'],
                       'seal_receipt': r['seal_receipt']} for r in rows),
        'bundles': 2, 'payloads': 8, 'mask': 15, 'new_private_target_source_reads': 0,
        'complete_graph_receipt': complete_receipt, 'already_exposed_development': True}
    seal_receipt = recorder.snapshot('fixed.complete_cohort_generation_seal', closed_value)
    prefix = store.readback_prefix(seal_receipt['sequence'])
    graph_comparison = store.compare_entry(complete_receipt, {'rows': rows})
    store.compare_entry(seal_receipt, closed_value)
    payload_checks = []
    for row in rows:
        for mode, pin in enumerate(row['metadata']['payloads']):
            raw = read_exact(Path(output) / pin['file'], 65536, {k: pin[k] for k in ('bytes', 'sha256')})
            if raw != row['emitted'][KEY]['emitted']['payloads'][mode]:
                raise ValueError('Whole original codec payload bytes before target access')
            payload_checks.append(pin)
    proof = {'schema': READBACK_SCHEMA, 'passed': True, 'bundles': 2, 'payloads': 8,
             'generation_identity': table._digest(closed_value), 'mask': 15,
             'typed_prefix': prefix, 'full_graph_comparison': graph_comparison,
             'payload_checks': tuple(payload_checks), 'target_export_body_reads_before_this_seal': 0}
    proof_path = Path(output) / 'GENERATION_FULL_READBACK.json'
    proof_pin = write_json(proof_path, proof)
    closed = {'value': closed_value, 'identity': table._digest(closed_value), 'receipt': seal_receipt,
              'readback': {'path': str(proof_path.absolute()), **proof_pin}}
    return rows, closed


def verify_closed(rows, closed, store):
    if (type(rows) is not tuple or len(rows) != 2 or type(closed) is not dict
            or set(closed) != {'value', 'identity', 'receipt', 'readback'}
            or table._digest(closed['value']) != closed['identity']
            or closed['value']['schema'] != SEAL_SCHEMA
            or closed['value']['bundles'] != 2 or closed['value']['payloads'] != 8
            or closed['value']['mask'] != 15 or closed['receipt'].get('durable') is not True):
        raise ValueError('Only the independently closed new2-bundle8-payload profile')
    if tuple({'row_identity': r['identity'], 'metadata': r['metadata'],
              'seal_receipt': r['seal_receipt']} for r in rows) != closed['value']['rows']:
        raise ValueError('Current generated row seals differ')
    for i, row in enumerate(rows):
        if (table._digest(row['metadata']) != row['identity'] or row['metadata']['row'] != i
                or set(row['frames']) != {KEY} or set(row['emitted']) != {KEY}
                or row['metadata']['frame_identity'] != row['frames'][KEY].identity
                or row['metadata']['output_identity'] != row['frames'][KEY].output.identity
                or row['packet'].identity != row['metadata']['packet_identity']
                or row['seal_receipt'].get('durable') is not True):
            raise ValueError('Full fixed row/frame/owner/codec provenance')
        for mode, raw in enumerate(row['emitted'][KEY]['emitted']['payloads']):
            pin = row['metadata']['payloads'][mode]
            if identity(raw) != {k: pin[k] for k in ('bytes', 'sha256')}:
                raise ValueError('Original emitted bytes changed after seal')
    if rows[0]['packet'].identity == rows[1]['packet'].identity:
        raise ValueError('Two distinct original inputs')
    store.compare_entry(closed['value']['complete_graph_receipt'], {'rows': rows})
    store.compare_entry(closed['receipt'], closed['value'])
    if store.readback_frontier < closed['receipt']['sequence']:
        raise ValueError('Full typed graph prefix must precede target reuse')
    pin = closed['readback']
    import json
    proof = json.loads(read_exact(pin['path'], 16 << 20, {k: pin[k] for k in ('bytes', 'sha256')}))
    if (proof['schema'] != READBACK_SCHEMA or proof['passed'] is not True
            or proof['bundles'] != 2 or proof['payloads'] != 8
            or proof['generation_identity'] != closed['identity'] or proof['mask'] != 15
            or proof['typed_prefix']['through_sequence'] != closed['receipt']['sequence']):
        raise ValueError('Actual complete8-payload readback proof')
    expected_payloads = [p for row in rows for p in row['metadata']['payloads']]
    if compact(proof['payload_checks']) != compact(expected_payloads):
        raise ValueError('Readback payload list must match all eight original pins')
    for payload in expected_payloads:
        read_exact(Path(pin['path']).parent / payload['file'], 65536,
                   {k: payload[k] for k in ('bytes', 'sha256')})
    return {'schema': READBACK_SCHEMA, 'passed': True, 'generation_identity': closed['identity'],
            'bundles': 2, 'payloads': 8, 'mask': 15, 'record': pin,
            'old128payload_gate_not_invoked_or_relaxed': True}


def score(base, owner, public, rows, closed, fees, cache, *, recorder, store):
    request = {'cohort_identity': public['cohort_identity'],
        'observation_identities': tuple(p.identity for p in public['packets']),
        'generation_identity': closed['identity'], 'generation_receipt': closed['receipt'],
        'source_manifest_sha256': owner.source_manifest_sha256,
        'kind': 'fixed_static15', 'binding_identity': cache.binding_identity}
    def release(req):
        verify_closed(rows, closed, store)
        return cache.reuse(req)
    target = recorder.call('fixed.target_cache_release', cost(), release, request)
    if (target['observation_identities'] != request['observation_identities']
            or target['target_law_identity'] != cache.target_law_identity):
        raise ValueError('Same already-exposed law and exact two observations')
    scores = []
    for row, targets in zip(rows, target['targets']):
        with codec_hooks(recorder):
            result = recorder.call('fixed.original_hard_reward', cost(), media.exact_reward,
                                   row['packet'], row['emitted'][KEY]['emitted'], targets)
        scores.append(result)
    exact_net = tuple(scores[i]['joint'] - fees[i]['static_total'][15] for i in range(2))
    if any(type(v) is not Fraction for v in exact_net):
        raise ValueError('Original exact quality and exact fee position')
    values = owned(np.asarray([float(v) for v in exact_net], dtype='<f8'))
    value, tilt = recorder.call('fixed.original_hard_context_CE', cost(), original._context, values)
    answer = {'schema': 'ndu.direct-text.fixed-static15.hard-evaluation.v1',
        'scores': tuple(scores), 'exact_net_fractions': exact_net, 'context_inputs': values,
        'value': value, 'context_posterior': tilt, 'target_law_identity': target['target_law_identity'],
        'fee_identities': tuple(objective.fee_identity(f) for f in fees), 'fees': fees,
        'generation_close': closed, 'native_recursive_calls': 0,
        'ordinary_F64_context_not_strict_real_enclosure': True}
    recorder.snapshot('fixed.complete_hard_evaluation_return_before_checks', answer)
    if (len(recorder.rows) != 78 or recorder.failed or recorder.reserved != expected_work()
            or recorder.returned_work != expected_work()
            or not all(r['return_retained'] for r in recorder.rows)):
        raise ValueError('Exactly78 complete generation+reward+context calls')
    return answer
