"""Fixed saved B2 public-return admission; no old model, codec, or target IO.

The complete original JSON is retained by the runner BEFORE this function is
called.  Exact input_words are different from public JSON numbers re-encoded
as binary64; the latter distinction remains explicit in every row.
"""
from fractions import Fraction as F
import hashlib
import json
import math
import re
import struct

RESULT_BYTES = 1311551
RESULT_SHA = '1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a'
B2_SOURCE_SHA = '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
B2_EXEC_SHA = 'fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b'
B2_COMMIT = '5a30d1b9b61ca0d2880a59d57be1ffe96413d6df'
EPISODES = ('P18_08', 'P31_06')
ROW_IDS = ('998f04b34fcd3158caa90245c145ebea82b543aadb0fef1915dd3450107d5cd2',
           'a64eb69632cb340e5063ea01cd1977a436172d16fc297f035d3b9f624ac40548')
PACKETS = ('d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90',
           '3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406')
BASE = 'f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
KERNEL = '6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666'
ACTUATOR = '815be7fe13d21077ffd1658176b7971f900292243057bd15c4555a1a2bc8ca39'
CRITIC = 'c4f04109f86426398c5d97973a012570ff0ac81c17d8c0b90350f794825ce625'
SELECTED_KEYS = (('static', 15),) + tuple(('paid', m, s) for m in range(4) for s in (-1, 1))
ALL_KEYS = tuple(('static', m) for m in range(16)) + SELECTED_KEYS[1:]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def exact(value):
    require(type(value) is dict and set(value) == {'numerator', 'denominator'},
            'Original public rational descriptor')
    n, d = value['numerator'], value['denominator']
    require(type(n) is str and type(d) is str and len(n) <= 400 and len(d) <= 400
            and re.fullmatch(r'-?(0|[1-9][0-9]*)', n) is not None
            and re.fullmatch(r'[1-9][0-9]*', d) is not None, 'Bounded rational digits')
    f = F(int(n), int(d))
    require(str(f.numerator) == n and str(f.denominator) == d, 'Canonical exact Fraction')
    return f


def word_fraction(word):
    require(type(word) is str and re.fullmatch('[0-9a-f]{16}', word) is not None,
            'Original native binary64 word, most-significant byte first')
    bits = int(word, 16)
    sign, exp, frac = bits >> 63, (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    require(exp != 2047, 'Finite binary64 model word')
    mantissa, power = ((frac, -1074) if exp == 0 else ((1 << 52) + frac, exp - 1075))
    return (-1 if sign else 1) * F(mantissa) * (F(2) ** power)


def public_word(value):
    require(type(value) is float and math.isfinite(value), 'Saved public JSON binary64 number')
    return struct.pack('>d', value).hex()


def public_projection(value):
    """Lossless for the parsed public JSON values, not a typed-capture claim."""
    if type(value) is float:
        return {'public_json_reencoded_f64_word': public_word(value)}
    if type(value) in (list, tuple):
        return tuple(public_projection(x) for x in value)
    if type(value) is dict:
        return {k: public_projection(v) for k, v in value.items()}
    require(value is None or type(value) in (str, int, bool), 'Finite public JSON type closure')
    return value


def parse_unique(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            require(k not in out, 'Duplicate JSON key')
            out[k] = v
        return out
    def bad_constant(_):
        raise ValueError('Nonfinite JSON constant')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)


def fees_from_public(value):
    arrays = {'static_total': 16, 'terminal': 4, 'current': 4}
    require(set(value) == set(arrays) | {'dynamic_root', 'critic', 'resource_policy_sha256',
            'old_fee_record_sha256', 'hardware_time_calibrated'}, 'Original complete fee fields')
    out = dict(value)
    for key, n in arrays.items():
        require(type(value[key]) is list and len(value[key]) == n, 'Complete original fee array')
        out[key] = tuple(exact(x) for x in value[key])
    for key in ('dynamic_root', 'critic'):
        out[key] = exact(value[key])
    amounts = out['static_total'] + out['terminal'] + out['current'] + (out['dynamic_root'], out['critic'])
    require(all(0 <= x <= 1 for x in amounts), 'Nonnegative complete unchanged normative fees')
    require(out['hardware_time_calibrated'] is False, 'No hardware-price calibration claim')
    return out


def fee_identity(fees):
    plain = {k: ([str(x) for x in v] if type(v) is tuple else str(v) if type(v) is F else v)
             for k, v in fees.items()}
    return digest(plain)


def _quality(item):
    q = item['quality']
    require(q['objective'] == 'mean(quality)/2+min(quality)/2'
            and q['quality_is_exact_rational'] is True and q['soft_gradient_claimed'] is False,
            'Original exact hard score, no codec gradient')
    require(type(q['per_modality']) is list and len(q['per_modality']) == 4, 'TIAV hard qualities')
    modes, joint = tuple(exact(x) for x in q['per_modality']), exact(q['joint'])
    require(all(0 <= x <= 1 for x in modes) and joint == sum(modes, F())/8 + min(modes)/2,
            'Saved complete four-modal hard-joint identity')
    return {'per_modality': modes, 'joint': joint, 'objective': q['objective'],
            'quality_is_exact_rational': True, 'soft_gradient_claimed': False}


def admit(raw):
    require(type(raw) is bytes and len(raw) == RESULT_BYTES
            and hashlib.sha256(raw).hexdigest() == RESULT_SHA, 'Fixed complete old B2 RESULT original')
    obj = parse_unique(raw)
    require(obj['schema'] == 'ndu.modal4.actual-stage-result.v2' and obj['passed'] is True
            and obj['stage'] == 'B' and obj['source_manifest_sha256'] == B2_SOURCE_SHA
            and obj['executor_manifest_sha256'] == B2_EXEC_SHA and obj['published_commit'] == B2_COMMIT,
            'Exact saved producer source/result binding')
    study, selected = obj['study'], obj['study']['shared']
    require(tuple(study['selection']['episodes']) == EPISODES
            and tuple(study['selection']['ordinals']) == (2, 3), 'Only the same two exposed development rows')
    require(selected['kind'] == 'full' and selected['phase_id'] == 'shared'
            and selected['post_supervision_development_outputs'] is True
            and selected['baseline_pre_first_scientific_target_release'] is False,
            'Shared post-supervision development endpoint, never blind/N7')
    require(len(selected['rows']) == len(selected['local_objectives']) == 2, 'Fixed N2 closure')
    close = selected['generation_close']
    require(digest(close['value']) == close['identity'] and close['receipt']['durable'] is True,
            'Original generation-seal metadata identity')
    pr = close['receipt']['payload_readback']
    require(pr['verified'] is True and pr['bundles'] == 48 and pr['payloads'] == 192
            and pr['phase_id'] == 'shared', 'Saved original 192-payload readback reference')
    rows = []
    for i, (row, local, sealed) in enumerate(zip(selected['rows'], selected['local_objectives'], close['value']['rows'])):
        meta = sealed['metadata']
        require(row['row_identity'] == local['row_identity'] == sealed['row_identity'] == ROW_IDS[i]
                and digest(meta) == ROW_IDS[i] and row['packet_identity'] == meta['packet_identity'] == PACKETS[i],
                'Same exact stored row, packet and generation metadata')
        require(row['base_identity'] == meta['base_identity'] == BASE
                and row['actuator_identity'] == meta['actuator_identity'] == ACTUATOR
                and meta['kernel_identity'] == KERNEL and meta['critic_owner_identity'] == CRITIC,
                'Frozen old23, shared actuator, kernel and critic owner')
        require(meta['bundles'] == 24 and meta['payload_count'] == 96
                and meta['target_reads'] == 0 and sealed['seal_receipt']['durable'] is True,
                'Original pre-score generation metadata only; later training targets were exposed')
        outputs = {tuple(x['key']): x for x in row['outputs']}
        frames = {tuple(k): v for k, v in meta['frame_identities']}
        require(len(outputs) == len(row['outputs']) == 24 and set(outputs) == set(ALL_KEYS)
                and set(frames) == set(ALL_KEYS), 'Original complete endpoint set, no new search')
        chosen = []
        for key in SELECTED_KEYS:
            x = outputs[key]
            require(x['frame_identity'] == frames[key] and x['complete_return_receipt']['durable'] is True
                    and x['complete_return_receipt'] in meta['complete_return_receipts'],
                    'Actual saved frame and returned hard output')
            payloads = x['payloads']
            require(len(payloads) == 4 and tuple(p['mode'] for p in payloads) == (0, 1, 2, 3)
                    and all(tuple(p['key']) == key and p in meta['payloads'] for p in payloads),
                    'All four saved payload identities for this actual endpoint')
            chosen.append({'key': key, 'frame_identity': x['frame_identity'],
                'output_identity': x['output_identity'], 'quality': _quality(x),
                'complete_return_receipt': x['complete_return_receipt'], 'payloads': tuple(payloads)})
        fees = fees_from_public(local['fees'])
        require(fee_identity(fees) == local['fee_identity'] == study['fee_records'][i]['fee_identity']
                and local['fees'] == study['fee_records'][i]['fees'] and local['stop_mask'] == 15,
                'Unchanged exact original fee identity and routed Stop15')
        require(local['all_hard_payloads_freshly_scored'] is True
                and local['hard_generator_gradient_claimed'] is False
                and local['new_native_linearisations'] == 4 and local['native_VJPs'] == 0,
                'Saved actual hard-return/native scope; no new replay')
        require(len(local['actual_external_net_fractions']) == 9 and len(local['native_records']) == 4,
                'Complete original signed-branch net values and native records')
        native, states, coeffs = [], [], []
        for m, record in enumerate(local['native_records']):
            require(len(record['scalar_steps']) == 1 and len(record['full_state_words']) == 1
                    and len(record['full_state_words'][0]) == 400, 'Original root400/scalar record shape')
            step = record['scalar_steps'][0]
            pairs = step['native_primal']
            primal = dict(pairs)
            require(len(primal) == len(pairs), 'Unique native primal fields')
            words = tuple(primal['input_words'])
            require(len(words) == 6 and primal['authority'] == 'DENY_ALL', 'Original six native words')
            require(tuple(public_word(x) for x in step['weights']) == words[:2]
                    and (public_word(step['complement']), public_word(step['probability_plus'])) == words[:2],
                    'Public two-atom law and exact native input words agree')
            exact_words = tuple(word_fraction(w) for w in words)
            weights = exact_words[:2]
            require(all(F(1, 32) <= w <= 1 for w in weights), 'Positive fixed two-atom raw mass')
            cwords = tuple(public_word(x) for x in step['coefficients'])
            require(len(cwords) == 3, 'Original rho/kappa/A public values')
            coeffs.append(cwords)
            states.append(tuple(public_word(x) for x in record['full_state_words'][0]))
            native.append({'modality': m, 'source_json_pointer': '/study/shared/local_objectives/' + str(i)
                + '/native_records/' + str(m), 'original_native_input_words': words,
                'exact_native_input_words': exact_words, 'raw_weights': weights,
                'public_coefficient_words': cwords,
                'public_coefficients_exact_binary64': tuple(word_fraction(w) for w in cwords),
                'original_native_primal_public_projection': public_projection(pairs),
                'old_native_reexecuted': False})
        require(all(x == states[0] for x in states) and all(x == coeffs[0] for x in coeffs),
                'All four continuations share the same root state and frozen utility coefficients')
        rows.append({'index': i, 'episode_id': EPISODES[i], 'packet_identity': PACKETS[i],
            'row_identity': ROW_IDS[i], 'generation_metadata': meta, 'chosen_outputs': tuple(chosen),
            'root_public_reencoded_words': states[0], 'native_inputs': tuple(native),
            'fees': fees, 'fee_identity': local['fee_identity'],
            'fee_record': public_projection(study['fee_records'][i]),
            'original_external_net_fractions': tuple(exact(x) for x in local['actual_external_net_fractions']),
            'coefficient_provenance': 'saved public JSON numbers reencoded as binary64; not reread typed capture',
            'hard_values_provenance': 'exact Fraction descriptors in fixed whole public B2 RESULT',
            'whole_box_old_diagnostics_not_used_as_new_clock_admission': True})
    return {'schema': 'ndu.modal4.absorbing-jump.saved-input.v1',
        'original_result': {'bytes': RESULT_BYTES, 'sha256': RESULT_SHA},
        'old_source_manifest_sha256': B2_SOURCE_SHA, 'old_published_commit': B2_COMMIT,
        'selected_old_phase': 'shared', 'cohort_identity': selected['cohort_identity'],
        'rows': tuple(rows), 'saved_phase_reference': study['phase_references']['shared'],
        'original_generation_close': close,
        'new_original_frames_payloads_or_targets_read': 0,
        'old_full_journal_typed_and_payload_bytes_not_reread_by_this_adapter': True,
        'upstream_actual_admission_and_root_authorization_remain_external': True,
        'post_supervision_development_only': True}
