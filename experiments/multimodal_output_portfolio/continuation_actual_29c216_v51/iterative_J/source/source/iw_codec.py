"""New 18-bundle seal. Does not impersonate the old 192/128-payload gates."""
from fractions import Fraction
import hashlib
import natural400_media as media
import gc_contract as C
import gc_forward
from modal_recording import Recorder, cost, codec_hooks
import gh_contract as R

def payload_pin(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= 32768:
        raise ValueError('Complete original bounded hard payload')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def ledger(rec, *, final):
    v = rec.record()
    expected = cost(serialize=72, decode=144 if final else 72,
                    visible_check=144 if final else 72, compose=18)
    count = 396 if final else 234
    if (rec.failed or rec.reserved != expected or rec.returned_work != expected
            or len(rec.rows) != count):
        raise ValueError('Exact new endpoint codec work/call count')
    return v

def emit_and_seal(rows, *, endpoint, public, source_sha, capture, store):
    if endpoint not in R.ENDPOINTS or type(rows) is not tuple or len(rows) != 2:
        raise ValueError('One of the two fixed N2 endpoints')
    if tuple(r['packet'].identity for r in rows) != tuple(p.identity for p in public['packets']):
        raise ValueError('Original ordered exposed development observations')
    rec = Recorder(cost(serialize=72, decode=144, visible_check=144, compose=18),
                   capture.retain, max_calls=512)
    emitted = []; entries = []
    try:
        for i, row in enumerate(rows):
            gc_forward.validate_row(row)
            capture.set_phase(endpoint + '_emit_row' + str(i), row['packet'].identity)
            local = {}
            for key in C.KEYS:
                node = row['nodes'][key]
                if C.node_identity(node) != node['identity']:
                    raise ValueError('Actual generated child identity before emit')
                call_id = len(rec.rows) + 1
                with codec_hooks(rec):
                    value = rec.call('gh.actual_emit', cost(compose=1), media.compose,
                                     row['packet'], node['outputs'])
                original_call = dict(rec.rows[call_id - 1])
                pins = tuple(payload_pin(x) for x in value['payloads'])
                if (value['observation_identity'] != row['packet'].identity
                        or value['target_accesses'] != 0 or value['complete_heads_consumed'] != 4
                        or len(value['payloads']) != 4 or len(value['decoded']) != 4
                        or len(value['visible']) != 4):
                    raise ValueError('Original complete four-modal emitted return')
                output_id = C.value_identity('gc-hard.actual-output', node['outputs'])
                bound = {'endpoint': endpoint, 'row': i, 'key': key,
                    'row_identity': row['identity'], 'node_identity': node['identity'],
                    'observation_identity': row['packet'].identity,
                    'owner_identity': row['owner'].identity, 'output_identity': output_id,
                    'outputs': node['outputs'], 'emitted': value, 'payload_pins': pins,
                    'original_emit_call': original_call}
                receipt = C.keep(capture.snapshot, 'gh.complete_bundle', bound)
                local[key] = {'value': value, 'output_identity': output_id,
                              'node_identity': node['identity'], 'receipt': receipt}
                entries.append({k: bound[k] for k in ('endpoint', 'row', 'key', 'row_identity',
                    'node_identity', 'observation_identity', 'owner_identity', 'output_identity', 'payload_pins')}
                    | {'receipt': receipt, 'original_emit_call': original_call})
            emitted.append(local)
            gc_forward.validate_row(row)
        capture.set_phase(endpoint + '_closed')
        before = ledger(rec, final=False)
        C.keep(capture.snapshot, 'gh.pre_target_codec_ledger', before)
        # Complete original typed/byte validation before even the first legacy export body.
        readback = store.readback_all()
        from iw_readback_pages import publish
        readback_receipt = publish(readback, endpoint=endpoint, capture=capture, store=store)
        value = {'schema': 'ndu.gc-hard.72-payload-generation.v1', 'profile': R.PROFILE,
            'endpoint': endpoint, 'source_manifest_sha256': source_sha,
            'run_identity': store.run_identity, 'cohort_identity': public['cohort_identity'],
            'observation_identities': tuple(p.identity for p in public['packets']),
            'owner_identity': rows[0]['owner'].identity, 'critic_identity': rows[0]['control'].identity,
            'row_identities': tuple(r['identity'] for r in rows), 'entries': tuple(entries),
            'bundles': 18, 'payloads': 72, 'full_readback_receipt': readback_receipt,
            'full_typed_readback_passed': readback['passed'], 'new_target_reads_before_seal': 0,
            'old_192_or_128_gate_claimed': False}
        identity = C.value_identity('gc-hard.72-payload-generation', value)
        receipt = C.keep(capture.snapshot, 'gh.complete_generation_seal',
                         {'identity': identity, 'value': value})
        return {'identity': identity, 'value': value, 'receipt': receipt,
                'emitted': tuple(emitted), 'recorder': rec}
    except BaseException as exc:
        C.failure(capture.snapshot, 'gh.emit_failed_prefix', exc,
                  {'endpoint': endpoint, 'completed_bundles': tuple(entries), 'ledger': rec.record()})
        raise

def score(rows, sealed, released, *, capture):
    try:
        return _score_impl(rows, sealed, released, capture=capture)
    except BaseException as exc:
        C.failure(capture.snapshot, 'gh.hard_score_failed_prefix', exc,
            {'endpoint': sealed['value']['endpoint'], 'generation_identity': sealed['identity'],
             'target_release_receipt': released['receipt'], 'ledger': sealed['recorder'].record(),
             'automatic_retry': False})
        raise

def _score_impl(rows, sealed, released, *, capture):
    value = released['value']; targets = value['targets']; result = []
    if (released['generation_identity'] != sealed['identity'] or len(targets) != 2
            or tuple(value['observation_identities']) != sealed['value']['observation_identities']):
        raise ValueError('Actual same-generation target release and ordered N2')
    rec = sealed['recorder']; endpoint = sealed['value']['endpoint']
    for i, row in enumerate(rows):
        gc_forward.validate_row(row)
        capture.set_phase(endpoint + '_score_row' + str(i), row['packet'].identity)
        local = {}
        for key in C.KEYS:
            emitted = sealed['emitted'][i][key]; node = row['nodes'][key]
            if (node['identity'] != emitted['node_identity']
                    or C.value_identity('gc-hard.actual-output', node['outputs']) != emitted['output_identity']):
                raise ValueError('Sealed generated outputs unchanged at reward')
            call_id = len(rec.rows) + 1
            with codec_hooks(rec):
                hard = rec.call('gh.actual_hard_reward', cost(), media.exact_reward,
                                row['packet'], emitted['value'], targets[i])
            original_call = dict(rec.rows[call_id - 1])
            qs = hard['per_modality']
            if (type(qs) is not tuple or len(qs) != 4
                    or any(type(x) is not Fraction or not 0 <= x <= 1 for x in qs)
                    or type(hard['joint']) is not Fraction
                    or hard['joint'] != (sum(qs, Fraction()) / 4 + min(qs)) / 2
                    or hard['quality_is_exact_rational'] is not True
                    or hard['soft_gradient_claimed'] is not False
                    or hard['objective'] != 'mean(quality)/2+min(quality)/2'):
                raise ValueError('Original exact hard four rewards and joint mean/min')
            bound = {'endpoint': endpoint, 'row': i, 'key': key, 'node_identity': node['identity'],
                'output_identity': emitted['output_identity'], 'generation_identity': sealed['identity'],
                'generation_receipt': sealed['receipt'], 'bundle_receipt': emitted['receipt'],
                'target_release_receipt': released['receipt'], 'target_law_identity': value['target_law_identity'],
                'hard_return': hard, 'original_reward_call': original_call}
            receipt = C.keep(capture.snapshot, 'gh.bound_hard_return', bound)
            local[key] = {'hard': hard, 'node_identity': node['identity'],
                          'output_identity': emitted['output_identity'], 'receipt': receipt}
        result.append(local)
    capture.set_phase(endpoint + '_hard_complete')
    C.keep(capture.snapshot, 'gh.complete_codec_ledger', ledger(rec, final=True))
    return tuple(result)
