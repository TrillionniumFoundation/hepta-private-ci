"""Read saved identities/rows only; no feature construction, solver or native call."""
from pathlib import Path
import ast
import hashlib
import json
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
RECOVERY = Path('/workspace/scratch/d01ae8c518bc/p15-saved-collocation-recovery-v2')
ORIGINAL = Path('/workspace/scratch/da8d4b2df479/audit/hcsn_original_training_inputs')
ARCHIVE = Path('/workspace/scratch/da8d4b2df479/audit/reflected_comparison_v1/RESULTS.zip')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def dump(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def copy_exact(source, destination):
    b = source.read_bytes()
    if destination.exists():
        assert destination.read_bytes() == b
    else:
        with destination.open('xb') as stream:
            stream.write(b)
    return {'origin': str(source), 'path': str(destination.relative_to(ROOT)),
            'bytes': len(b), 'sha256': sha(b)}


def main():
    started = time.perf_counter()
    cpu = time.process_time()
    output = ROOT / 'evidence'
    output.mkdir()
    inputs = []
    archive = ARCHIVE.read_bytes()
    assert sha(archive) == '68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f'
    with zipfile.ZipFile(ARCHIVE) as z:
        fit = z.read('inputs/fit_inputs.bin')
        manifest = json.loads(z.read('provenance/INPUT_MANIFEST.json'))
        expected = {r['path']: r for r in manifest['files']}
        source_paths = [
            'tools/hcsn/reflected_network_20261221/data.rs',
            'tools/hcsn/reflected_network_20261221/network.rs',
            'tools/hcsn/reflected_boundary_20261221/reflected_ops.rs',
            'tools/hcsn/reflected_comparison_20261221/direct.rs',
            'tools/hcsn/reflected_comparison_20261221/coordinates.rs',
            'tools/hcsn/reflected_comparison_20261221/direct_targets.rs',
            'tools/hcsn/reflected_comparison_20261221/batch.rs',
        ]
        for rel in source_paths:
            b = z.read('provenance/source/' + rel)
            assert len(b) == expected[rel]['bytes'] and sha(b) == expected[rel]['sha256']
            dest = ROOT / 'sources' / Path(rel).name
            if dest.exists():
                assert dest.read_bytes() == b
            else:
                with dest.open('xb') as stream:
                    stream.write(b)
            inputs.append({'archive_member': 'provenance/source/' + rel,
                           'path': str(dest.relative_to(ROOT)), 'bytes': len(b), 'sha256': sha(b)})
    encoding = json.loads((ORIGINAL / 'ENCODING_RECEIPT.json').read_text())
    assert fit == (ORIGINAL / 'fit_inputs.bin').read_bytes()
    assert sha(fit) == encoding['fit_inputs']['sha256'] == '02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b'
    for name in ('original_study_source.py', 'encode_original_training_inputs_20261221.py',
                 'ENCODING_RECEIPT.json', 'RESTORE_RECEIPT.json'):
        inputs.append(copy_exact(ORIGINAL / name, ROOT / 'sources' / name))
    study = (ORIGINAL / 'original_study_source.py').read_bytes()
    git_blob = hashlib.sha1(b'blob ' + str(len(study)).encode() + b'\0' + study).hexdigest()
    assert git_blob == encoding['normalization_source_git_blob'] == '3a1f600c34f4d514629b0dde6050b1e2bcf82396'
    assert sha(study) == encoding['normalization_source_sha256']
    normalizers = [n for n in ast.parse(study).body if isinstance(n, ast.FunctionDef) and n.name == 'normalize']
    assert len(normalizers) == 1
    normalizer = normalizers[0]
    dump(output / 'ENCODER_PROVENANCE.json', {
        'comparison_archive': {'path': str(ARCHIVE), 'bytes': len(archive), 'sha256': sha(archive)},
        'source_commit_recorded_by_original_package': manifest['source_commit'],
        'fit_inputs': {'archive_member': 'inputs/fit_inputs.bin', 'bytes': len(fit), 'sha256': sha(fit),
                       'equal_to_saved_encoder_output': True},
        'normalization_source_git_blob': git_blob,
        'normalize_lines': [normalizer.lineno, normalizer.end_lineno],
        'normalize_source': '\n'.join(study.decode().splitlines()[normalizer.lineno-1:normalizer.end_lineno]),
        'original_normalizer_executed_in_this_audit': False,
        'field_order_from_saved_encoding_receipt': encoding['feature_order'],
        'source_members_verified_against_original_manifest': source_paths,
    })
    theory = RECOVERY / 'original-theory-v1' / 'inputs'
    samples_path = theory / 'research' / 'SAMPLES.json'
    evidence_path = theory / 'exact-collocation' / 'inputs' / 'EVIDENCE_ROWS.json'
    rows_path = theory / 'exact-collocation' / 'inputs' / 'COLLOCATION_ROWS.f64le'
    samples = json.loads(samples_path.read_text())
    rows = rows_path.read_bytes()
    assert len(samples) == 32 and len(rows) == 32 * 80 * 4 * 9 * 8
    assert sha(rows) == '114e1a3d463bbc22ec95525809fc8b919e971f01bf1e4689994c8096de8fa928'
    assert sha(samples_path.read_bytes()) == 'a56898abee32070c067104363214a88eb41455ca562087bc6f2d49a8acd5f2d8'
    for p in (samples_path, evidence_path):
        inputs.append(copy_exact(p, output / p.name))
    inputs.append({'origin': str(rows_path), 'bytes': len(rows), 'sha256': sha(rows),
                   'scope': 'existing 32x80x4x9 collocation; not regenerated'})
    header = struct.unpack_from('>3I', fit, 8)
    assert fit[:8] == b'HCSNI01\0' and header == (5999, 8, 10)
    assert len(fit) == 20 + header[0] * 8 * 5 * 4 + header[0]
    positive = []
    selected_first_inputs = []
    for cell in range(4, 8):
        path = RECOVERY / 'source' / 'execution-v2' / f'cell_{cell}' / 'ALIAS_GROUPS.json'
        original = path.read_bytes()
        groups = json.loads(original)
        inputs.append({'origin': str(path), 'bytes': len(original), 'sha256': sha(original)})
        members = [r for g in groups['groups'] for r in g['member_rows']]
        assert sorted(members) == list(range(2560))
        assert groups['group_count'] == len(groups['groups'])
        nontrivial = [g for g in groups['groups'] if g['count'] > 1]
        positive_groups = [g for g in groups['groups'] if int(g['within_group_sse']['numerator']) > 0]
        assert len(nontrivial) == len(positive_groups) == 1
        g = positive_groups[0]
        assert g == nontrivial[0] and g['member_rows'] == list(range(0, 2560, 80))
        mapped = []
        for r in g['member_rows']:
            position, tick = divmod(r, 80)
            sample = samples[position]['sample']
            row_offset = ((position * 80 + tick) * 4 + cell - 4) * 9 * 8
            row = rows[row_offset:row_offset+72]
            assert row[:64].hex() == g['key_hex']
            label_offset = 20 + header[0] * 8 * 5 * 4 + sample
            assert fit[label_offset] == samples[position]['label']
            input_offset = 20 + ((sample * 8 + tick // 10) * 5) * 4
            input_bytes = fit[input_offset:input_offset+20]
            current = list(struct.unpack('<5f', input_bytes))
            entry = {'cell_row': r, 'sample_position': position, 'time_step': tick,
                     'fixture_sample_index_provenance_only': sample,
                     'sample_label_match_only': True,
                     'original_collocation_byte_offset': row_offset,
                     'drive_f64_hex': row[64:].hex(), 'drive_f64': struct.unpack('<d', row[64:])[0],
                     'fixture_input_byte_offset': input_offset,
                     'current_input_f32_hex': input_bytes.hex(),
                     'current_input_f64_cast': current,
                     'current_input_f64_hex': struct.pack('<5d', *current).hex()}
            mapped.append(entry)
            if cell == 4:
                selected_first_inputs.append({k:v for k,v in entry.items() if k not in ('drive_f64','drive_f64_hex','original_collocation_byte_offset')})
        positive.append({'cell_id': cell, 'original_group_count': groups['group_count'],
                         'positive_group_count': len(positive_groups), 'nontrivial_group_count': len(nontrivial),
                         'singleton_groups': len(groups['groups']) - len(nontrivial),
                         'original_positive_group': g,
                         'original_x_values': list(struct.unpack('<8d', bytes.fromhex(g['key_hex']))),
                         'mapped_members': mapped})
    by_input = {}
    for entry in selected_first_inputs:
        by_input.setdefault(entry['current_input_f32_hex'], []).append(entry['sample_position'])
    repeated = []
    for key, positions in by_input.items():
        if len(positions) > 1:
            repeated.append({'input_f32_hex': key, 'sample_positions': positions,
                'per_cell_target_bytes_equal': {
                    str(p['cell_id']): len({p['mapped_members'][i]['drive_f64_hex'] for i in positions}) == 1
                    for p in positive}})
    assert all(e['current_input_f64_cast'][2:] == [0.0, 0.0, -1.0] for e in selected_first_inputs)
    dump(output / 'POSITIVE_ALIAS_MEMBERS.json', positive)
    dump(output / 'CURRENT_INPUT_T0.json', {
        'fields': encoding['feature_order'], 'exact_equality_key': '20 stored f32 little-endian bytes',
        'records': selected_first_inputs, 'distinct_first_input_tuple_count': len(by_input),
        'repeated_first_input_tuples': repeated,
        'new_observation_sse_computed': False,
        'note': 'Physical dataset indices are provenance, excluded from every proposed controller feature.'})
    dump(output / 'READ_INPUT_MANIFEST.json', inputs)
    dump(output / 'READ_ONLY_RESULT.json', {
        'status': 'completed', 'cells': 4, 'saved_alias_groups_read': sum(p['original_group_count'] for p in positive),
        'existing_collocation_rows_checked': 128, 'existing_current_input_rows_decoded': 32,
        'positive_groups': 4, 'all_positive_members_are_all_32_sample_t0_rows': True,
        'distinct_t0_current_input_tuples': len(by_input), 'repeated_t0_current_input_tuples': len(repeated),
        'model_forwards': 0, 'native_law_calls': 0, 'solvers': 0, 'target_generation_calls': 0,
        'new_augmentation_matrices': 0, 'new_observation_sse_computations': 0,
        'wall_seconds': time.perf_counter() - started, 'cpu_seconds': time.process_time() - cpu})
    print((output / 'READ_ONLY_RESULT.json').read_text())
    print((output / 'CURRENT_INPUT_T0.json').read_text())


if __name__ == '__main__':
    main()
