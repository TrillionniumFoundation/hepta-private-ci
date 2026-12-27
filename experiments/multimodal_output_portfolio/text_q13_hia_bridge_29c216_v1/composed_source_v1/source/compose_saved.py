"""Extract saved Q13 intermediates and construct six-call workloads; no VM or math replay."""
from pathlib import Path
import base64
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'vendor'))
from audit_io import Archive, parse, pin, stable, read_normal
from compose_io import Store, encoded, error_record

MOD = 1 << 64
EXPORT = 'q13_compose'
OLD_EXPORT = 'text_q13'
PER_BATCH = 188


def exact_u64(x):
    if type(x) is not int or not 0 <= x < MOD:
        raise ValueError('canonical JSON integer u64 required; bool is not an integer word')
    return x


def signed_word(x):
    exact_u64(x)
    return x if x < 1 << 63 else x - MOD


def to_word(x):
    if type(x) is not int or not -(1 << 63) <= x < 1 << 63:
        raise ValueError('bounded original signed integer')
    return x % MOD


def pins_without_paths(v):
    if type(v) is dict:
        return {k: pins_without_paths(x) for k, x in v.items() if k != 'path'}
    if type(v) is list:
        return [pins_without_paths(x) for x in v]
    return v


def old_stem(row, slot, ascii_value):
    serial = 1 + row * 381 + slot * 95 + ascii_value - 33
    return 'science/CALL_%04d_class_r%d_s%d_c%d' % (serial, row, slot, ascii_value)


def admit(root, binding, store, cache, progress):
    store.stage = 'fixed_original_admission'
    lock = parse(stable(root / 'contracts/INPUT_LOCK.json', 2 << 20))
    fixed = binding['fixed_input']
    store.check('fixed_input_nonpath_fields', pins_without_paths(fixed) == pins_without_paths(lock['fixed']))
    for k in ['job_id', 'idempotency_key', 'source_root', 'output_root']:
        store.check('historical_normal_field:' + k, fixed[k] == lock['fixed'][k])
    normal, streams = read_normal(fixed, store)
    store.check('original_normal_success', normal['status']['state'] == 'succeeded' and normal['status']['exit_code'] == 0)
    receipt_raw = stable(fixed['receipt']['path'], 2 << 20, fixed['receipt'])
    store.save('ORIGINAL_RECEIPT.json', receipt_raw, raw=True)
    receipt = parse(receipt_raw)
    readback_raw = stable(fixed['prior_readback']['path'], 2 << 20, fixed['prior_readback'])
    process_raw = stable(fixed['prior_readback_process']['path'], 2 << 20, fixed['prior_readback_process'])
    store.save('PRIOR_READBACK.original.json', readback_raw, raw=True)
    store.save('PRIOR_READBACK_PROCESS.original.json', process_raw, raw=True)
    readback, process = parse(readback_raw), parse(process_raw)
    archive_raw = stable(fixed['archive']['path'], 80 << 20, fixed['archive'])
    archive_copy = store.save('ORIGINAL_Q13.original.zip', archive_raw, raw=True)
    del archive_raw
    z = Archive(store.root / archive_copy['path'], fixed['archive'], store)
    cache['archive'] = z
    store.check('archive_exact_namespace_size', len(z.members) == fixed['old_archive_members'] and z.total == fixed['old_archive_raw_bytes'])
    mf_name = 'frozen_package/SOURCE_MANIFEST.json'
    store.check('old_manifest_exact', z.members[mf_name] == fixed['old_source_manifest'])
    mf = z.json(mf_name)
    expected_source = {'frozen_package/' + x['path']: {k: x[k] for k in ['bytes', 'sha256']} for x in mf['members']}
    store.check('source_97_unique', len(mf['members']) == len(expected_source) == 97)
    store.check('source_namespace', {n for n in z.members if n.startswith('frozen_package/')} == set(expected_source) | {mf_name})
    for n, p in expected_source.items():
        store.check('old_source_original:' + n, z.members[n] == p)
    expected_members = {x['path']: {k: x[k] for k in ['bytes', 'sha256']} for x in receipt['preservation']['members']}
    store.check('receipt_member_uniqueness', len(receipt['preservation']['members']) == len(expected_members))
    store.check('receipt_all_original_members', expected_members == z.members)
    outer = z.json('OUTER_FILE_MANIFEST.json')
    outer_members = {x['path']: {k: x[k] for k in ['bytes', 'sha256']} for x in outer['members']}
    store.check('outer_manifest_unique', len(outer_members) == len(outer['members']))
    store.check('outer_manifest_complete', outer_members == {k: v for k, v in z.members.items() if k != 'OUTER_FILE_MANIFEST.json'})
    result = z.json('science/RESULT.json')
    store.check('original_result_pin', z.members['science/RESULT.json'] == fixed['old_result'])
    oldcore = z.json('frozen_package/core/text_q13.core.json')
    store.check('old_core_pin', z.members['frozen_package/core/text_q13.core.json']['sha256'] == fixed['old_core_sha256'])
    entry = [f for f in oldcore['functions'] if f['name'] == OLD_EXPORT]
    if len(entry) != 1 or len(entry[0]['blocks']) != 1:
        raise ValueError('unique old entry source')
    total_ops = [i for i, op in enumerate(entry[0]['blocks'][0]['ops']) if op['out'] == [{'name': 'total', 'type': 'u64'}]]
    if len(total_ops) != 1:
        raise ValueError('unique saved total opcode locator')
    cache['total_opcode_index'] = total_ops[0]
    cache['old_result'] = result
    cache['fixed'] = fixed
    progress['all_original_members_verified'] = len(z.members)
    checks = {
        'receipt_success': receipt['passed'] is True and receipt['error'] is None and receipt['science_result'] is True,
        'receipt_source_pin': receipt['source_manifest'] == fixed['old_source_manifest'],
        'receipt_archive_pin': receipt['preservation']['archive'] == {'path': fixed['output_root'] + '.original.zip', **{k: fixed['archive'][k] for k in ['bytes', 'sha256']}},
        'receipt_all_checked': receipt['preservation']['all_member_sha_eof_crc_checked'] is True,
        'prior_readback_passed': readback['passed'] is True and readback['error'] is None and readback['check_count'] == 30433,
        'prior_readback_no_replay': readback['Core_or_new_reference_evaluations'] == readback['quantizer_calls'] == readback['H_Git_model_codec_target_calls'] == 0,
        'prior_process_success': process['exit_code'] == 0 and process['error'] is None and process['original_science_not_replayed'] is True,
        'old_qualification_complete': result['passed'] is True and result['status'] == 'PASSED' and result['classes_completed'] == 752 and result['groups_completed'] == 8,
        'old_roundings_unchanged': result['rounding_returns'] == 26320 and result['local_core_opcode_returns'] == 130848,
        'old_did_not_execute_hia': result['HIA_proofs'] == result['native_calls'] == 0,
        'old_top_calls': result['counts']['requests'] == result['counts']['returns'] == 763 and result['counts']['failed_calls'] == 0,
        'source_total_locator': total_ops == [17],
    }
    return {'archive': archive_copy, 'archive_member_count': len(z.members), 'raw_bytes': z.total,
            'prior_readback': fixed['prior_readback'], 'historical_result': z.descriptor('science/RESULT.json'),
            'old_total_opcode_index': total_ops[0], 'normal_job_id': fixed['job_id'],
            'new_quantization_or_Core_or_model_evaluations': 0, 'checks': checks}


def case(args, expected):
    if len(args) != 6 or any(type(x) is not int or not 0 <= x < MOD for x in args[:5]) or type(args[5]) is not bool:
        raise TypeError('new entry is five u64 words plus an actual JSON boolean')
    exact_u64(expected)
    return {'function': EXPORT, 'arguments': args, 'expected': {'status': 'returned', 'values': [expected]}}


def map_class(cache, row, slot, ascii_value, progress):
    z = cache['archive']
    stem = old_stem(row, slot, ascii_value)
    req, saved, checked = [z.json(stem + suffix) for suffix in ['.REQUEST.json', '.RETURN.json', '.CHECKS.json']]
    rp = z.descriptor(stem + '.RETURN.json', stem.split('/')[-1] + '.RETURN.json')
    source_pins = {label: z.descriptor(stem + suffix) for label, suffix in [('request', '.REQUEST.json'), ('return', '.RETURN.json'), ('checks', '.CHECKS.json')]}
    progress['original_members'] = source_pins
    old_args = saved['arguments_u64']
    if type(old_args) is not list or len(old_args) != 6:
        raise ValueError('old six-word ABI')
    old_args = [exact_u64(x) for x in old_args]
    ref, trace = saved['integer_reference'], saved['core_reference']
    calls = trace['calls']
    if type(calls) is not list or len(calls) != 5:
        raise ValueError('five original local-reference calls')
    # Decode only an already-qualified representation. No rounding, dot product or VM.
    features = [((old_args[j // 4] >> (16 * (j % 4))) & 65535) - 32768 for j in range(16)]
    masks = [(old_args[4] >> (4 * j)) & 15 for j in range(4)]
    alpha = old_args[5] & 65535
    raw_base = (old_args[5] >> 16) & 1048575
    base = raw_base if raw_base < 524288 else raw_base - 1048576
    group_returns = [exact_u64(calls[j + 1]['return']) for j in range(4)]
    total_matches = [x for x in trace['opcode_returns'] if type(x) is list and len(x) == 3 and x[:2] == [OLD_EXPORT, cache['total_opcode_index']]]
    if len(total_matches) != 1:
        raise ValueError('unique original total return')
    total, final = exact_u64(total_matches[0][2]), exact_u64(trace['returned_u64'])
    ci = (row * 4 + slot) * 94 + ascii_value - 33
    six = [case([to_word(x) for x in features[4*j:4*j+4]] + [masks[j], False], group_returns[j]) for j in range(4)]
    six.append(case(group_returns + [0, False], total))
    six.append(case([total, alpha, to_word(base), 0, 0, True], final))
    mapping = []
    for step, c in enumerate(six):
        global_i = 6 * ci + step
        expected_from = ({'kind': 'saved_local_helper_return', 'calls_index': step + 1} if step < 4 else
                         {'kind': 'saved_entry_opcode_return', 'function': OLD_EXPORT, 'opcode_index': cache['total_opcode_index']} if step == 4 else
                         {'kind': 'saved_entry_return'})
        edges = ([{'argument_index': j, 'from_global_case': 6*ci+j} for j in range(4)] if step == 4 else
                 [{'argument_index': 0, 'from_global_case': 6*ci+4}] if step == 5 else [])
        mapping.append({'global_case': global_i, 'batch': global_i // PER_BATCH, 'case_in_batch': global_i % PER_BATCH,
                        'class_index': ci, 'row': row, 'slot': slot, 'ascii': ascii_value, 'step': step,
                        'expected_from': expected_from, 'incoming_edges': edges,
                        'arguments_decimal_strings': [str(x) for x in c['arguments'][:5]], 'mode_boolean': c['arguments'][5],
                        'expected_u64_decimal_string': str(c['expected']['values'][0]),
                        'original_class_return': source_pins['return']})
    signs = saved['signs']
    checks = {
        'original_case_identity': saved['row'] == req['row'] == row and saved['slot'] == req['slot'] == slot and saved['ascii'] == req['ascii'] == ascii_value,
        'original_return_then_checks': checked['return'] == rp and checked['all_passed'] is True and checked['checks'] == saved['checks'],
        'original_checks_true': type(saved['checks']) is dict and bool(saved['checks']) and all(type(x) is bool and x for x in saved['checks'].values()),
        'original_entry_call': calls[0] == {'function': OLD_EXPORT, 'arguments': old_args, 'return': final},
        'original_helper_calls': all(calls[j+1] == {'function': 'sum4', 'arguments': [old_args[j], old_args[4] >> (4*j)], 'return': group_returns[j]} for j in range(4)),
        'original_trace_counts': trace['opcode_count_including_call_sites'] == len(trace['opcode_returns']) == 174 and trace['call_count_including_entry'] == 5,
        'feature_decoding_matches_saved': features == saved['feature_q13'] == ref['feature_integers'],
        'zero_weights_preserved': type(signs) is list and len(signs) == 16 and all(type(s) is int and s in [-1, 0, 1] for s in signs) and all(features[j] == 0 for j in range(16) if signs[j] == 0),
        'signmask_matches_saved': old_args[4] < 65536 and ref['sign_vector'] == [-1 if (old_args[4] >> j) & 1 else 1 for j in range(16)] and all(((old_args[4] >> j) & 1) == (signs[j] == -1) for j in range(16)),
        'alpha_decoding_matches_saved': alpha == ref['alpha_integer'] == saved['rounding']['alpha']['integer'] and 0 <= alpha <= 32768,
        'base_decoding_matches_saved': base == ref['base_signed'] == saved['base_q13'] and raw_base == ref['base_raw20'] and abs(base) <= 294912 and old_args[5] < 1 << 36,
        'total_copied_matches_saved': signed_word(total) == ref['signed_feature_sum'],
        'final_copied_matches_saved': final == ref['returned_u64'] and signed_word(final) == ref['exact_q26_integer'] == ref['returned_signed_i64'] == trace['returned_signed_i64'],
        'six_linked_cases': len(six) == 6 and all(six[4]['arguments'][j] == six[j]['expected']['values'][0] for j in range(4)) and six[5]['arguments'][0] == six[4]['expected']['values'][0],
        'same_saved_final': six[5]['expected']['values'][0] == ref['returned_u64'],
        'no_recomputed_expected': all(m['expected_from']['kind'].startswith('saved_') for m in mapping),
    }
    progress['six_cases_constructed'] = len(six)
    return {'class_index': ci, 'row': row, 'slot': slot, 'ascii': ascii_value, 'original_members': source_pins,
            'original_arguments_u64': old_args, 'decoded_feature_q13': features, 'decoded_alpha_q13': alpha,
            'decoded_base_q13': base, 'saved_group_returns_u64': group_returns, 'saved_total_return_u64': total,
            'saved_final_return_u64': final, 'saved_final_signed_i64': ref['returned_signed_i64'],
            'cases': six, 'mapping': mapping, 'new_quantizer_Core_dot_product_calls': 0, 'checks': checks}


def serialize_batch(batch, cases, mapping, progress):
    workload = {'schema': 'hepta.hia.agent.workload.v1', 'warmup_iterations': 0, 'repetitions': 1, 'cases': cases}
    raw = encoded(workload)
    b64 = base64.b64encode(raw)
    restored = parse(raw)
    progress['workload_bytes'] = pin(raw)
    exact_types = all(len(c['arguments']) == 6 and all(type(x) is int and 0 <= x < MOD for x in c['arguments'][:5])
                      and type(c['arguments'][5]) is bool and len(c['expected']['values']) == 1
                      and type(c['expected']['values'][0]) is int and 0 <= c['expected']['values'][0] < MOD for c in restored['cases'])
    return {'batch': batch, 'workload': workload, 'workload_bytes': pin(raw), 'workload_base64': b64.decode('ascii'),
            'mapping': mapping, 'checks': {
                'exact_188_case_slice': len(cases) == len(mapping) == 188 and [m['global_case'] for m in mapping] == list(range(batch*188, (batch+1)*188)),
                'case_schema_limit': len(cases) <= 512,
                'integer_and_bool_types': exact_types,
                'json_roundtrip': restored == workload,
                'base64_roundtrip': base64.b64decode(b64, validate=True) == raw,
                'case_ascii_bound': all(len(encoded(c)) <= 256 for c in cases),
                'raw_ascii_bound': len(raw) <= 48444 <= 65536,
                'base64_ascii_bound': len(b64) <= 64592 <= 65536,
                'all_expected_are_copied': all(m['expected_from']['kind'].startswith('saved_') for m in mapping),
            }}


def run(root, binding, out, deadline):
    store = Store(out, deadline)
    cache, all_cases, all_map, class_returns, workloads = {}, [], [], [], []
    primary = None
    cleanup_errors = []
    passed = False
    try:
        store.save('REQUEST.json', {'schema': 'ndu.q13-composed.extraction-request.v1', 'binding': binding,
                   'classes': 752, 'planned_composed_hia_cases': 4512, 'fixed_batches': 24, 'cases_per_batch': 188,
                   'metadata_only': True, 'no_new_quantization_Core_model_codec_target_or_HIA': True})
        store.invoke('admit_original', {'input_lock': pin(stable(root/'contracts/INPUT_LOCK.json', 2 << 20))},
                     lambda p: admit(root, binding, store, cache, p))
        store.stage = 'copy_original_intermediates'
        for row in range(2):
            for slot in range(4):
                for ascii_value in range(33, 127):
                    value, rp = store.invoke('map_r%d_s%d_c%d' % (row, slot, ascii_value),
                        {'row': row, 'slot': slot, 'ascii': ascii_value, 'original_stem': old_stem(row, slot, ascii_value)},
                        lambda p, row=row, slot=slot, ascii_value=ascii_value: map_class(cache, row, slot, ascii_value, p))
                    all_cases.extend(value['cases'])
                    all_map.extend(value['mapping'])
                    class_returns.append({'class_index': value['class_index'], 'return': rp})
        store.stage = 'fixed_batch_serialization'
        for batch in range(24):
            start, stop = batch * 188, (batch + 1) * 188
            value, ret = store.invoke('batch_%02d' % batch, {'global_slice': [start, stop], 'batch': batch},
                lambda p, batch=batch, start=start, stop=stop: serialize_batch(batch, all_cases[start:stop], all_map[start:stop], p))
            wp = store.save('WORKLOAD_%02d.v1.json' % batch, value['workload'])
            bp = store.save('WORKLOAD_%02d.v1.base64.txt' % batch, value['workload_base64'].encode('ascii'), raw=True)
            mp = store.save('WORKLOAD_%02d.MAP.json' % batch, value['mapping'])
            workloads.append({'batch': batch, 'global_slice': [start, stop], 'cases': 188, 'workload': wp, 'base64': bp, 'mapping': mp, 'complete_return': ret})
        store.save('COMPOSITION_MAP.json', {'schema': 'ndu.q13-composed.closed-map.v1', 'classes': class_returns,
                    'cases': all_map, 'workloads': workloads, 'edges_per_class': 5,
                    'native_actuals_not_yet_present': True,
                    'acceptance_obligation': 'All 4512 actual returned words must equal copied expectations; each MAP edge must link its actual producer value to the consumer argument. Expected-only data is not native execution.'})
        store.check('complete_class_count', len(class_returns) == 752)
        store.check('complete_case_count', len(all_cases) == len(all_map) == 4512)
        store.check('complete_workload_count', len(workloads) == 24)
        store.check('complete_return_count', store.requests == store.returns == 777 and store.failed_calls == 0)
        passed = True
    except BaseException as exc:
        primary = error_record(exc)
        store.save('FAILED_PREFIX.json', {'error': primary, 'last_call': store.last, 'classes_completed': len(class_returns),
                   'cases_constructed': len(all_cases), 'batches_completed': len(workloads)}, critical=True)
    finally:
        if 'archive' in cache:
            try:
                cache['archive'].close()
            except BaseException as exc:
                cleanup_errors.append(error_record(exc))
                store.save('ARCHIVE_CLOSE_FAILURE.json', cleanup_errors[-1], critical=True)
        if cleanup_errors:
            passed = False
        result = {'schema': 'ndu.q13-composed.extraction-result.v1', 'passed': passed and primary is None,
                  'error': primary, 'cleanup_errors': cleanup_errors, 'counts': store.counts(),
                  'classes_completed': len(class_returns), 'planned_hia_cases': len(all_cases), 'workloads': workloads,
                  'old_hia_unsupported_preserved': True, 'new_hia_admission': False, 'new_hia_proof': False,
                  'actual_hia_calls': 0, 'new_quantizations': 0, 'new_dot_or_Core_evaluations': 0,
                  'new_model_codec_target_calls': 0, 'automatic_retry': False,
                  'scope': 'Saved-integer representation and six-call mapping; actual HIA results remain a separate future stage.'}
        store.save('RESULT.json', result, critical=True)
        store.close()
        store.save('FILE_MANIFEST.json', {'schema': 'ndu.q13-composed.extraction-members.v1', 'members': list(store.members)}, critical=True)
    return result
