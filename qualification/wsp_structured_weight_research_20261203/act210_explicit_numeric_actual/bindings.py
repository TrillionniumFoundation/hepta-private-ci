"""Exact original binding/scaling/metric functions; no Torch entry point retained."""
from fractions import Fraction
import math
import struct
from format_words import (FORMATS, bytes_of_words, independent_scaled_word, native_value, pin, read_json, require, scale_word, sha, units, word_list)

def packed_fraction(value):
    value = Fraction(value)
    return {'numerator_hex': hex(value.numerator), 'denominator_hex': hex(value.denominator),
            'display': float(value)}


def dyadic(coefficient, exponent):
    if coefficient == 0:
        return {'coefficient_hex': '0', 'exponent': 0, 'display': 0.0}
    shift = (abs(coefficient) & -abs(coefficient)).bit_length() - 1
    coefficient >>= shift
    exponent += shift
    return {'coefficient_hex': format(coefficient, 'x'), 'exponent': exponent,
            'display': math.ldexp(float(coefficient), exponent)}


def exact_scale_bytes(raw, k, bits=32, row_width=None):
    """Return exact RNE-stored downscaled words and a complete rounding audit."""
    fraction_bits, exponent_bits, minimum_exponent, _ = FORMATS[bits]
    words = word_list(raw, bits)
    result = []
    changed = rounded = to_zero = normal_to_subnormal = nonzero_subnormal = 0
    max_error_numerator = maximum_row_error_numerator = row_error_numerator = 0
    delta_squared_units = 0
    for index, word in enumerate(words):
        before = units(word, bits)
        after_word = scale_word(word, k, bits)
        require(after_word == independent_scaled_word(word, k, bits), 'integer/independent format downscale agreement')
        after = units(after_word, bits)
        result.append(after_word)
        error_numerator = abs((after << k) - before)
        max_error_numerator = max(max_error_numerator, error_numerator)
        row_error_numerator += error_numerator
        delta_squared_units += (after - before) ** 2
        changed += after_word != word
        rounded += error_numerator != 0
        to_zero += before != 0 and after == 0
        old_exponent = (word >> fraction_bits) & ((1 << exponent_bits) - 1)
        new_exponent = (after_word >> fraction_bits) & ((1 << exponent_bits) - 1)
        nonzero_subnormal += new_exponent == 0 and after != 0
        normal_to_subnormal += old_exponent != 0 and new_exponent == 0 and after != 0
        if row_width and (index + 1) % row_width == 0:
            maximum_row_error_numerator = max(maximum_row_error_numerator, row_error_numerator)
            row_error_numerator = 0
    require(not row_width or len(words) % row_width == 0, 'complete diagnostic matrix rows')
    return bytes_of_words(result, bits), {'format': 'F' + str(bits), 'k': k, 'coordinates': len(words),
        'changed_storage_words': changed, 'inexactly_rounded_coordinates': rounded,
        'nonzero_to_zero_underflow': to_zero, 'normal_to_nonzero_subnormal': normal_to_subnormal,
        'stored_nonzero_subnormal_coordinates': nonzero_subnormal,
        'independent_host_conversion_checks': len(words),
        'maximum_absolute_quantization_error': dyadic(max_error_numerator, minimum_exponent - k),
        'maximum_row_l1_quantization_error': dyadic(maximum_row_error_numerator, minimum_exponent - k) if row_width else None,
        'stored_change_squared_norm': dyadic(delta_squared_units, 2 * minimum_exponent),
        'rounding_unit_semantics': 'errors are relative to exact alpha times the original stored value; not errors relative to a deployed weight edit'}


def pooled_bytes(raw):
    require(len(raw) == 42 * 772 * 4, '42 fixed ACT inputs')
    return b''.join(raw[i * 772 * 4:(i * 772 + 768) * 4] for i in range(42))


def combine_input(pooled, confidence_source):
    require(len(pooled) == 42 * 768 * 4 and len(confidence_source) == 42 * 772 * 4, 'paired representation dimensions')
    return b''.join(pooled[i * 768 * 4:(i + 1) * 768 * 4]
                    + confidence_source[(i * 772 + 768) * 4:(i + 1) * 772 * 4] for i in range(42))


def pack_json_f32_rows(rows, width):
    require(len(rows) == 42 and all(len(row) == width for row in rows), 'old metric dimensions')
    out = []
    for row in rows:
        for value in row:
            require(type(value) in (int, float) and math.isfinite(value), 'old finite numeric value')
            word = struct.pack('<f', value)
            require(struct.unpack('<f', word)[0] == value, 'old JSON preserves exact stored F32 value')
            out.append(word)
    return b''.join(out)


def bind_targets(raws, binding):
    """Use the original current-RAW cost receipt, not a changed PRICE task."""
    report = read_json(raws['OLD_RESULT.private.json'])
    require(report['status'] == 'COMPLETE_HISTORICAL_CPU_DIAGNOSTIC', 'complete old study')
    require(report['loading']['base_id'] == '24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7', 'original base identity')
    require(report['pretrained_base_unchanged'] is True and report['new_prospective_examples'] == 0, 'old scope')
    arms = [arm for arm in report['arms'] if arm['name'] == 'R0_KEEP']
    require(len(arms) == 1, 'one old RAW KEEP arm')
    arm = arms[0]
    require(arm['renderer'] == 'LEGACY_RAW_CAUSAL_QUOTES_V1', 'original RAW renderer')
    adapter_pin = {key: arm['adapter'][key] for key in ('bytes', 'sha256')}
    require(adapter_pin == {'bytes': len(raws['current_adapter.safetensors']),
                            'sha256': sha(raws['current_adapter.safetensors'])}, 'target current incumbent identity')
    groups = [arm['train'], arm['purged_historical']]
    require([group['rows'] for group in groups] == [32, 10], 'old target split')
    for group in groups:
        require(group['action_input_profile'] == 'LEGACY_RAW_CAUSAL_QUOTES_V1'
                and group['action_semantics'] == ['ACT', 'ESCALATE']
                and group['financial_profit_measured'] is False, 'old proxy metric semantics')
    old_logits = groups[0]['action_logits'] + groups[1]['action_logits']
    old_price = groups[0]['price_logits'] + groups[1]['price_logits']
    require(pack_json_f32_rows(old_logits, 2) == raws['RAW_OLD_ACT2.f32le'], 'target actions equal original complete RAW cache')
    require(pack_json_f32_rows(old_price, 7) == raws['RAW_OLD_PRICE7.f32le'], 'target PRICE equals original complete RAW cache')
    choices = groups[0]['action_choice'] + groups[1]['action_choice']
    costs = groups[0]['action_cost_by_row'] + groups[1]['action_cost_by_row']
    require(choices == [0] * 42 and len(costs) == 42 and all(cost in (0.0, 3.0) for cost in costs),
            'old all-ACT costs identify current-RAW answer correctness')
    correct = [cost == 0 for cost in costs]
    require(sum(correct[:32]) == groups[0]['correct'] and sum(correct[32:]) == groups[1]['correct'], 'old correctness consistency')
    require(report['split']['training_ids'] + report['split']['purged_historical_ids'] == binding['ordered_row_ids'], 'target row order')
    old_argmax = groups[0]['argmax'] + groups[1]['argmax']
    for index, row in enumerate(old_price):
        require(max(range(7), key=lambda j: row[j]) == old_argmax[index], 'old current-RAW answer identity')
    return correct, {'authority': 'ORIGINAL_CURRENT_RAW_R0_KEEP_COST_AND_PRICE_RECEIPT',
        'old_report_sha256': sha(raws['OLD_RESULT.private.json']),
        'old_metric_source_sha256': sha(raws['old_study.py']),
        'old_raw_price_words_sha256': sha(raws['RAW_OLD_PRICE7.f32le']),
        'correctness_bits_sha256': sha(bytes(correct)),
        'training_correct': sum(correct[:32]), 'old_historical_correct': sum(correct[32:]),
        'semantics': 'ACT costs 0 if the frozen current RAW answer is correct else 3; ESCALATE costs 1/2.',
        'not_frozen_scorer_parent_target': True, 'not_recomputed_COMPACT_answer_target': True,
        'financial_profit_or_NDU': False, 'all_42_rows_previously_consumed': True}


def inspect_head_slice(raws):
    raw = raws['actual_act_head.safetensors']
    header_length = int.from_bytes(raw[:8], 'little')
    payload = raw[8 + header_length:]
    metadata = read_json(raws['MODEL_HEAD_SLICE_METADATA.private.json'])
    require(len(payload) == 396816 and len(metadata) == 7, 'complete ACT source slice')
    cursor = 17512
    versions = set()
    for index in range(7):
        entry = metadata['head_chunk_' + str(index)]
        require(entry['offset'] == cursor and entry['size'] == 643835514, 'source slice offsets')
        part = payload[entry['offset'] - 17512:entry['next_offset'] - 17512]
        require(len(part) == entry['next_offset'] - entry['offset'] and sha(part) == entry['chunk_sha256'], 'source chunk payload SHA')
        cursor = entry['next_offset']
        versions.add(entry['version'])
    require(cursor == 414328 and len(versions) == 1, 'whole same-version source slice')
    return {'source_interval': [17512, 414328], 'source_model_size': 643835514,
            'source_version': next(iter(versions)), 'seven_slice_hashes_match': True,
            'full_checkpoint_rehash_or_backbone_load_here': False}


def check_binding(raws, plan):
    preparation = read_json(raws['PREPARATION_RECEIPT.json'])
    require(preparation['status'] == 'COMPLETE_EXACT_ORIGINAL_WORD_COPIES'
            and preparation['complete_original_feature_files_checked'] == 84
            and preparation['selected_tensor_words_changed'] == 0
            and preparation['source_row_order_changed'] is False
            and preparation['new_model_forwards'] == preparation['new_scale_computations'] == preparation['labels_derived'] == 0,
            'exact non-scientific input preparation')
    require(preparation['source'] == plan['source_pins']['prepare_inputs.py']
            and preparation['format_source'] == plan['source_pins']['format_words.py'], 'preparation implementation identity')
    for name, identity in preparation['input_files'].items():
        require(plan['input_pins'][name] == identity, 'complete prepared input pin')
    binding = read_json(raws['CACHE_BINDINGS_PRIVATE.json'])
    require(binding['schema'] == 'hepta.laya.act.representation-byte-binding.v1', 'binding schema')
    ids = binding['ordered_row_ids']
    require(len(ids) == len(set(ids)) == 42 and len(binding['records']) == 84, 'binding complete old rows')
    manifest = read_json(raws['OLD_ARTIFACT_MEMBERS.json'])
    journal = [read_json(line) for line in raws['JOURNAL.jsonl'].splitlines() if line]
    split = read_json(raws['SPLIT.private.json'])
    require(ids == split['training_ids'] + split['purged_historical_ids'], 'fixed split order')
    require(len(split['training_ids']) == 32 and len(split['purged_historical_ids']) == 10
            and split['prospective_ids'] == [], 'no fresh data')
    for profile, prefix, offset in [('LEGACY_RAW_CAUSAL_QUOTES_V1', 'RAW', 0),
                                    ('COMPACT_CAUSAL_FINANCIAL_FEATURES10_V1', 'COMPACT', 58)]:
        entries = [x for x in journal if x.get('event') == 'CACHE_PARITY_CHECKED'
                   and x['profile'] == profile and x['grad_enabled'] is False]
        require(len(entries) == 42, 'all original parity records')
        records = [x for x in binding['records'] if x['prefix'] == prefix]
        require(len(records) == 42, 'all paired byte records')
        for index, (record, entry) in enumerate(zip(records, entries)):
            name = 'FEATURE_%03d.safetensors' % (offset + index + 1)
            require(record['index'] == index and record['row_id'] == ids[index]
                    and record['profile'] == profile and record['original_name'] == name
                    and entry['row_ids'] == [ids[index]] and record['grad_enabled'] is False,
                    'row/profile/original source identity')
            require(record['original_file'] == manifest[name]
                    == {key: entry['raw_tensor_artifact'][key] for key in ('bytes', 'sha256')}
                    and entry['raw_tensor_artifact']['name'] == name
                    and record['old_parity'] == entry['parity'] == 'EXACT_F32_WORDS', 'original full cache commitment')
            for key, suffix, width in [('act_input', 'INPUT772.f32le', 772),
                                      ('original_act', 'OLD_ACT2.f32le', 2),
                                      ('original_price', 'OLD_PRICE7.f32le', 7)]:
                whole = raws[prefix + '_' + suffix]
                require(len(whole) == 42 * width * 4, 'derived matrix dimensions')
                selected = whole[index * width * 4:(index + 1) * width * 4]
                tensor_record = record['tensors'][key]
                require(tensor_record['dtype'] == 'F32' and tensor_record['shape'] == [1, width]
                        and tensor_record['selected_raw_bytes'] == len(selected)
                        and tensor_record['selected_sha256'] == sha(selected), 'selected original words')
                for word in word_list(selected):
                    units(word)
            x = raws[prefix + '_INPUT772.f32le'][index * 772 * 4:(index + 1) * 772 * 4]
            require(x[-4:] == bytes.fromhex('e1e0e03c'), 'original seven-marker summary')
            require(all(0 <= v <= 1 for v in struct.unpack('<3f', x[768 * 4:771 * 4])), 'original confidence summaries')
    require(raws['RAW_INPUT772.f32le'] == raws['QUALIFIED_INPUT772.f32le'], 'exact qualified RAW input matrix')
    require(raws['RAW_OLD_ACT2.f32le'] == raws['QUALIFIED_ORIGINAL_SAVED_ACT2.f32le'], 'exact qualified original RAW readouts')
    capture = read_json(raws['QUALIFIED_CAPTURE_RESULT.private.json'])
    require(capture['status'] == 'CAPTURED' and capture['rows'] == 42
            and capture['ordered_original_row_ids'] == ids, 'qualified capture identity')
    root_identity = read_json(raws['ROOT_CAPTURE_INPUT_OUTPUT_IDENTITY.json'])
    require(root_identity['status'] == 'PASS_COMPLETE_CLOUD_CAPTURE_MEMBER_AND_INPUT_IDENTITY'
            and root_identity['original_provider_kernel_id'] == 149151638
            and root_identity['original_provider_version'] == 1 and root_identity['private'] is True
            and root_identity['owner_capture_status'] == 'PASS_CAPTURE_ONLY', 'original qualified provider execution identity')
    for suffix in ('INPUT772.f32le', 'ORIGINAL_SAVED_ACT2.f32le', 'Z256.f32le', 'H256.f32le',
                   'BASE_ACT2.f32le', 'CURRENT_ACT2.f32le', 'INNER1.f32le', 'OUTER2.f32le'):
        data = raws['QUALIFIED_' + suffix]
        require(capture['outputs'][suffix] == {'bytes': len(data), 'sha256': sha(data)}, 'all qualified reference words')
    for name in ('actual_act_head.safetensors', 'current_adapter.safetensors', 'old_study.py',
                 'old_cached_features.py', 'original_model.py', 'resident_model.py', 'upstream_laya_common.py'):
        require(capture['input_identities'][name] == {'bytes': len(raws[name]), 'sha256': sha(raws[name])}, 'qualified semantic input')
    require(plan['complete_original_features_revalidated_on_cloud'] is False, 'honest cloud derivation boundary')
    return binding, capture


def decision_summary(actions, correct, indices):
    indices = list(indices)
    accepted = [i for i in indices if actions[i] == 0]
    good = sum(correct[i] for i in accepted)
    wrong = len(accepted) - good
    escalated = len(indices) - len(accepted)
    cost_units = 6 * wrong + escalated
    return {'rows': len(indices), 'ACT_count': len(accepted), 'ESCALATE_count': escalated,
            'correct_accepts': good, 'wrong_accepts': wrong,
            'coverage': packed_fraction(Fraction(len(accepted), len(indices))),
            'accepted_answer_accuracy': packed_fraction(Fraction(good, len(accepted))) if accepted else None,
            'wrong_acceptance_rate_over_all_rows': packed_fraction(Fraction(wrong, len(indices))),
            'total_cost': packed_fraction(Fraction(cost_units, 2)),
            'mean_proxy_cost': packed_fraction(Fraction(cost_units, 2 * len(indices))),
            'zero_forward_always_ESCALATE_total_cost': packed_fraction(Fraction(len(indices), 2)),
            'strictly_beats_always_ESCALATE_cost': cost_units < len(indices),
            'ties_always_ESCALATE_cost': cost_units == len(indices),
            'all_ESCALATE_is_not_discriminative_improvement': escalated == len(indices)}


def summarize(actions, correct):
    return {name: decision_summary(actions, correct, indices)
            for name, indices in [('TRAIN', range(32)), ('OLD_HISTORICAL', range(32, 42)), ('ALL_SEEN', range(42))]}


def legacy_comparison(observed, original):
    require(len(observed) == len(original) == 42 * 2 * 4, 'legacy comparison whole outputs')
    observed_words, original_words = word_list(observed), word_list(original)
    differences = [abs(units(a) - units(b)) for a, b in zip(observed_words, original_words)]
    limit_units = 1 << 139  # 2**(-10) / 2**(-149)
    equal_actions = []
    for index in range(42):
        a = [units(word) for word in observed_words[2 * index:2 * index + 2]]
        b = [units(word) for word in original_words[2 * index:2 * index + 2]]
        equal_actions.append((0 if a[0] >= a[1] else 1) == (0 if b[0] >= b[1] else 1))
    return {'rows': 42, 'words': 84, 'bit_identical_words': sum(a == b for a, b in zip(observed_words, original_words)),
            'maximum_absolute_difference': dyadic(max(differences), -149),
            'absolute_limit_exact': dyadic(1, -10), 'relative_tolerance': 0,
            'within_fixed_absolute_limit': all(x <= limit_units for x in differences),
            'argmax_equal_rows': sum(equal_actions),
            'PASS': all(x <= limit_units for x in differences) and all(equal_actions),
            'formal_backend_equivalence_claimed': False}


