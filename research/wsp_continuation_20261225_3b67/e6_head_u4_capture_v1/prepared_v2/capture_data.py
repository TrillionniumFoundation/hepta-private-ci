"""One original E6 head-only capture over the complete frozen old positive support."""
import gzip
import io
import json
from pathlib import Path
import cache_reader
import capture_head
import support_reader


def run(np, guard, raw, protocol, artifacts, counts, inputs):
    index = json.loads(raw['reference/ORIGINAL_INPUT_INDEX.private.json'])
    suffix_manifest = json.loads(raw['reference/ANTICHAIN_MANIFEST.private.json'])['files']
    prior = json.loads(raw['reference/TERMINAL_HIDDEN_RESULT.json'])
    source_result = json.loads(raw['reference/ANTICHAIN_RESULT.json'])
    guard.require(prior['passed'] is True and prior['counts']['physical_rows_selected'] == 1386
        and prior['counts']['worlds_completed'] == 128 and prior['source_after_complete'] is True
        and prior['all_allowlisted_inputs_after_complete'] is True
        and prior['diagnostic']['positive_rows'] == 1386
        and source_result['passed'] is True, 'ORIGINAL_COMPLETE_FIXED_SUPPORT_EVIDENCE')
    guard.require(index['world_ids'] == [f'{i:04d}' for i in range(128)]
        and index['direct_train_root'] == protocol['original_train_root'], 'EXACT_FIXED_TRAIN_ROOT')
    root, choices_root = Path(protocol['original_train_root']), Path(protocol['antichain_result_root'])
    checkpoint = protocol['checkpoint']
    def read_input(path, identity, kind):
        counts[kind + '_read_attempts_before'] += 1
        value = guard.checked_file(path, identity, 16 << 20)
        guard.require(str(path) not in inputs, 'ONE_BEFORE_READ_PER_INPUT')
        inputs[str(path)] = {'identity': identity, 'kind': kind}
        counts[kind + '_verified_reads_before'] += 1
        counts['input_bytes_before'] += len(value)
        return value
    compressed = read_input(Path(checkpoint['path']), checkpoint['identity'], 'checkpoint')
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode='rb') as stream:
        decoded = stream.read((8 << 20) + 1)
    guard.require(len(decoded) <= 8 << 20, 'CHECKPOINT_DECODED_CAP')
    artifact = json.loads(decoded)
    capsule_spec = json.loads(raw['CAPSULE_AST.json'])
    policy_class, matmul, add, extraction = capture_head.original_capsule(
        np, raw['reference/joint_deploy.py'], capsule_spec, counts)
    artifacts.put_json('HEAD_SOURCE_EXTRACTION.json', extraction)
    counts['original_network_constructor_attempts'] += 1
    actor = policy_class(artifact)
    counts['original_network_constructor_returns'] += 1
    network_before = capture_head.check_network(np, actor.network)
    artifacts.put_json('PARENT_HEAD_IDENTITIES.private.json', {
        'compressed_checkpoint': checkpoint['identity'], 'decoded_checkpoint': guard.pin(decoded),
        'artifact_schema': artifact['schema'], 'artifact_family': artifact['family'], 'n_grid': actor.n_grid,
        'network': network_before, 'matrix_order': 'complete original 4x48 ndarray matmul then separate add',
        'full_Actor_methods_loaded': False})
    u_buffer, parent_buffer = bytearray(), bytearray()
    row_number = 0
    for number in range(128):
        world = f'{number:04d}'
        choice_name = 'local_choices/' + world + '.jsonl.gz'
        choice_raw = read_input(choices_root / choice_name, suffix_manifest[choice_name], 'choices')
        support = support_reader.positive_support(choice_raw, world, counts)
        npz_name = 'phases/train/worlds/' + world + '.npz'
        npz_pin = index['train_members'][npz_name]
        npz_raw = read_input(root / ('worlds/' + world + '.npz'), npz_pin, 'train_npz')
        rows = cache_reader.selected_rows(npz_raw, sorted(support), counts)
        captured = []
        for physical, support_row in sorted(support.items()):
            guard.require(row_number < 1386, 'EXACT_POSITIVE_CAPTURE_CAP')
            saved = rows[physical]
            result = capture_head.capture_one(np, actor.network, saved['hidden49'], saved['parent4'],
                matmul, add, counts, artifacts.progress,
                {'world': world, 'physical_id': physical, 'row_number': row_number})
            offset = len(u_buffer)
            guard.require(offset == len(parent_buffer) == row_number * 32, 'COMPLETE_ROW_BYTE_ORDER')
            u_buffer.extend(result['u4']); parent_buffer.extend(result['out4'])
            captured.append({**support_row, 'row_number': row_number, 'u4_offset': offset,
                'parent4_offset': offset, 'u4': guard.pin(result['u4']), 'parent4': guard.pin(result['out4']),
                'hidden49_source_words': guard.pin(saved['hidden49']), 'source_npz': npz_pin,
                'source_choices': suffix_manifest[choice_name], 'layout': result['layout'],
                'all_four_parent_words_verified': True, 'decision': None})
            row_number += 1
        artifacts.gzip_lines('rows/' + world + '.jsonl.gz', iter(captured))
        counts['worlds_completed'] += 1
        artifacts.progress({'phase': 'WORLD_COMPLETE', 'world': world, 'rows_completed': row_number,
                            'counts': counts})
    expected_ticks = [128, 124, 122, 130, 184, 298, 400]
    guard.require(row_number == counts['capture_rows_verified'] == 1386
        and counts['positive_augmented_support_rows'] == counts['positive_physical_support_rows'] == 1386
        and [counts['positive_rows_tick_' + str(t)] for t in range(7)] == expected_ticks,
        'ALL_ORIGINAL_1386_SUPPORT_ROWS')
    guard.require(capture_head.check_network(np, actor.network) == network_before,
                  'ALL_PARENT_NETWORK_WORDS_UNCHANGED')
    u_pin = artifacts.put('U4.f64le', bytes(u_buffer))
    parent_pin = artifacts.put('PARENT4.f64le', bytes(parent_buffer))
    guard.require(u_pin['bytes'] == parent_pin['bytes'] == 44352, 'FULL_FOUR_WORD_CAPTURE_EXTENTS')
    manifest = {'schema': 'hepta.e6.original-four-output-prebias-cache.v1', 'rows': 1386,
        'columns': 4, 'format': 'C-order little-endian binary64', 'U4': u_pin, 'parent4': parent_pin,
        'row_files': {n: p for n, p in artifacts.files.items() if n.startswith('rows/')},
        'checkpoint': checkpoint['identity'], 'head_network': network_before,
        'source_capsule': extraction, 'all_positive_support_by_tick': expected_ticks,
        'prior_scalar_record': guard.pin(raw['reference/TERMINAL_HIDDEN_RESULT.json']),
        'prior_scalar_manifest': guard.pin(raw['reference/TERMINAL_HIDDEN_MANIFEST.private.json']),
        'old_scalar_records_not_recomputed': True,
        'historical_unsaved_U4_identity_claim': False,
        'underlying_BLAS_entrypoint_trace_verified': False,
        'all_new_bias_or_BLAS_equivalence_claim': False, 'full_Actor_verified_this_run': False,
        'new_hidden_evaluations': 0, 'parameter_write_authority': False,
        'cache_eligible_only_with_final_source_input_environment_after_and_trusted_success': True,
        'decision': None, 'production_eligible': False}
    artifacts.put_json('CACHE_MANIFEST.private.json', manifest)
    return {'rows': row_number, 'positive_rows_by_tick': expected_ticks, 'U4': u_pin, 'parent4': parent_pin,
        'all_four_parent_words_verified': True, 'historical_unsaved_U4_identity_claim': False,
        'cache_math_scope': 'one finite captured support under the recorded current environment',
        'candidate_or_full_Actor_qualification': False, 'decision': None}
