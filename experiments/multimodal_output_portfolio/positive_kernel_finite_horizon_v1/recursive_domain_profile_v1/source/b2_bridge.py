"""Inert public B2 projection -> complete new-profile contracts.

This reads only supplied original bytes. No target, media, model or native is
opened. Four contracts mean two saved rows in baseline/shared, not new states.
"""
from dataclasses import fields
from fractions import Fraction as F
import hashlib
import json
import struct
import domain_profile as domain

B2_BYTES = 1311551
B2_SHA = '1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a'
VISIBLE = (16459, 16455)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, 'Duplicate original JSON key')
        out[key] = value
    return out


def original_fraction(value):
    need(type(value) is dict and set(value) == {'numerator', 'denominator'}, 'Original Fraction projection')
    n, d = value['numerator'], value['denominator']
    need(type(n) is str and type(d) is str and len(n) <= 1300 and len(d) <= 1300,
         'Bounded integer projection strings')
    ni, di = int(n), int(d)
    need(str(ni) == n and str(di) == d and di > 0, 'Canonical integer projections')
    result = F(ni, di)
    domain.rational(result)
    need(str(result.numerator) == n and str(result.denominator) == d, 'Reduced original Fraction')
    return result


def float_word(value):
    need(type(value) is float, 'Original JSON float projection required')
    word = struct.pack('>d', value).hex()
    domain.word_real(word)
    return word


def fee_schedule(value):
    names = {f.name for f in fields(domain.FeeSchedule)}
    need(type(value) is dict and set(value) == names, 'Complete eight-field original fee schedule')
    out = {}
    for name, length in (('static_total', 16), ('terminal', 4), ('current', 4)):
        need(type(value[name]) is list and len(value[name]) == length, 'Complete original fee list')
        out[name] = tuple(original_fraction(x) for x in value[name])
    for name in ('dynamic_root', 'critic'):
        out[name] = original_fraction(value[name])
    for name in ('resource_policy_sha256', 'old_fee_record_sha256', 'hardware_time_calibrated'):
        out[name] = value[name]
    return domain.FeeSchedule(**out)


def fee_identity(fees):
    plain = {}
    for field in fields(fees):
        value = getattr(fees, field.name)
        plain[field.name] = ([str(x) for x in value] if type(value) is tuple
                            else str(value) if type(value) is F else value)
    return hashlib.sha256(json.dumps(plain, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def finite_array_words(descriptor, length):
    need(type(descriptor) is dict and set(descriptor) == {'schema', 'dtype', 'shape', 'bytes',
         'sha256', 'data_hex', 'typed_original_retained_separately'}, 'Original array word descriptor')
    need(descriptor['schema'] == 'ndu.modal4.public-array-words.v1' and descriptor['dtype'] == '<f8'
         and descriptor['shape'] == [length] and descriptor['bytes'] == 8 * length
         and descriptor['typed_original_retained_separately'] is True, 'Exact finite array ABI')
    hx = descriptor['data_hex']
    need(type(hx) is str and len(hx) == 16 * length and all(c in '0123456789abcdef' for c in hx),
         'Complete original little-endian array hex')
    raw = bytes.fromhex(hx)
    need(hashlib.sha256(raw).hexdigest() == descriptor['sha256'], 'Original array SHA')
    words = tuple(raw[i:i + 8][::-1].hex() for i in range(0, len(raw), 8))
    for word in words:
        domain.word_real(word)
    return words


def build_b2_contracts(raw):
    need(type(raw) is bytes and len(raw) == B2_BYTES and hashlib.sha256(raw).hexdigest() == B2_SHA,
         'Exact published B2 RESULT bytes required')
    data = json.loads(raw.decode(), object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Nonfinite JSON token')))
    need(data['passed'] is True, 'Original actual result success')
    study = data['study']
    policy = study['fee_policy']
    need(policy['identity'] == domain.POLICY_SHA
         and hashlib.sha256(json.dumps(policy['value'], sort_keys=True, separators=(',', ':'),
                                        ensure_ascii=True, allow_nan=False).encode()).hexdigest() == domain.POLICY_SHA,
         'Complete original fee-policy identity')
    need(original_fraction(policy['emit']) == domain.EMIT
         and original_fraction(policy['refine']) == domain.REFINE
         and original_fraction(policy['extra']) == domain.EXTRA
         and policy['value']['old_fee_source_sha256'] == domain.OLD_FEE_SHA,
         'Original exact fee words unchanged')
    need(type(study['fee_records']) is list and len(study['fee_records']) == 2, 'Two original fee rows')
    contracts, provenance = [], []
    for arm in ('baseline', 'shared'):
        rows = study[arm]['local_objectives']
        need(type(rows) is list and len(rows) == 2, 'Two saved objective rows per arm')
        for index, row in enumerate(rows):
            fee_row = study['fee_records'][index]
            need(type(fee_row['visible_count']) is int and fee_row['visible_count'] == VISIBLE[index],
                 'Original row visible count')
            fees = fee_schedule(row['fees'])
            need(fees == fee_schedule(fee_row['fees']) and fee_identity(fees) == row['fee_identity']
                 and row['stop_mask'] == 15, 'Original complete fee and Stop identity')
            external = row['actual_external_net_fractions']
            need(type(external) is list and len(external) == 9, 'Stop and four minus/plus hard nets')
            external = tuple(original_fraction(x) for x in external)
            stop_gross = external[0] + fees.static_total[15] + fees.critic
            need(type(row['native_records']) is list and len(row['native_records']) == 4, 'Four native records')
            actions, terminals, bindings = [], [], []
            for modality, record in enumerate(row['native_records']):
                need(type(record['scalar_steps']) is list and len(record['scalar_steps']) == 1, 'One scalar step')
                scalar = record['scalar_steps'][0]
                native = unique(scalar['native_primal'])
                words = native['input_words']
                need(type(words) is list and len(words) == 6, 'Six original native input words')
                for word in words:
                    domain.word_real(word)
                coeffs = scalar['coefficients']
                need(type(coeffs) is list and len(coeffs) == 3, 'Three JSON coefficient projections')
                coeff_words = tuple(float_word(x) for x in coeffs)
                actions.append(domain.ActionWords(modality, tuple(words[:2]), tuple(words[2:4]), tuple(words[4:6]),
                                                   coeff_words, 'public-json-f64-projection'))
                gross = tuple(external[1 + 2 * modality + sign] + fees.terminal[modality]
                              + fees.current[modality] + fees.dynamic_root + fees.critic
                              for sign in range(2))
                terminals.append(tuple((x, x) for x in gross))
                bindings.append({'modality': modality, 'native_six_input_words': tuple(words),
                    'coefficient_projection_words': coeff_words,
                    'coefficient_provenance': 'public JSON F64 projections, not independently recovered typed capture',
                    'saved_external_net': external[1 + 2 * modality:3 + 2 * modality],
                    'canonical_terminal_gross': gross, 'no_new_scoring': True})
            node = domain.NodeContract(row['row_identity'], B2_SHA, VISIBLE[index], fees,
                (stop_gross, stop_gross), tuple(terminals), tuple(actions),
                finite_array_words(row['routing_log_words'], 5), 'saved-hard-exact-points')
            contracts.append(node)
            provenance.append({'arm': arm, 'row': index, 'contract': node,
                'fee_identity': row['fee_identity'], 'native_bindings': tuple(bindings),
                'context_reference': 'new normalized exact equal-two-context model; machine log word not reconstructed',
                'full_B2_generation_IEEE_graph_verified': False})
    return {'schema': 'ndu.b2.recursive-domain.saved-inputs.v1', 'original_bytes': B2_BYTES,
        'original_sha256': B2_SHA, 'contracts': tuple(contracts), 'provenance': tuple(provenance),
        'physical_rows': 2, 'arms': ('baseline', 'shared'), 'new_states_or_model_calls': 0,
        'future_node_gross_or_law_ranges_verified': False}
