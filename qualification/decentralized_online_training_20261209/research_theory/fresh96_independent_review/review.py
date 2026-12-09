#!/usr/bin/env python3
"""Read-only identity and descriptive arithmetic review; no model imports."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np

PINS = {
    'analyze_observed_fresh96.py': 'ca602358ee97f5057566ef53bd0ab6652145a7b527d0b08638a579352766d7e3',
    'OBSERVED_FRESH96_DIAGNOSTICS.json': '4b1ee6ea78ffdc181f7477ddaf322785ad399065a864cc3c866c182403cd83fe',
    'fresh96_derived/collected/DERIVED_MANIFEST.json': 'e9bd85e7260fda4bdf53747769be11a03730c44608c9b30eab35dd91eef73a58',
    'fresh96_derived/collected/FRESH96_DERIVED.npz': '96ab5cf70b93bd6967ffa08e9cdfdabc93e011e896934244dfc3431de08ffdb2',
    'fresh96_derived/collected/FRESH96_DERIVED_EVIDENCE.zip': 'e0bc42f3ec7fc07fd6ee22b73638d1555df6531aad13858623659b52431a198e',
    'fresh96_derived/collected/ORIGINAL_PARENT_CACHE_MANIFEST.json': 'c8f911c9628a457fe01780dcfd3b941ab0431d2a23d0f6edba507400dd42dce8',
    'semantic_once001_collected/SEMANTIC_EVIDENCE_MANIFEST.json': '3839560c4f900dee63c60acd485723aecaa6b55ebcb4dcfa26a9d4c40baecb17',
    'semantic_once001_collected/EVALUATION_RESULT.json': 'f811ba554403b03b89c0f4ff23cb2fac4f5d6aea227fc8cb4d1fb53f20e3c87a',
    'attempt003_collected/science/TRAINING_PORTABILITY_ARRAYS.npz': '024a378b385ff5a213e7e6600fb8914acbc7f0ebffb15c97265fdf345f2d104e',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def cbytes(a):
    return np.ascontiguousarray(a).tobytes()


def analyze(root):
    checked = {}

    def read(name, expected=None):
        raw = (root / name).read_bytes()
        digest = sha(raw)
        if expected is not None:
            need(digest == expected, 'source identity: ' + name)
        checked[name] = {'bytes': len(raw), 'sha256': digest}
        return raw

    raw = {name: read(name, expected) for name, expected in PINS.items()}
    prefix = 'fresh96_derived/collected/'
    manifest = json.loads(raw[prefix + 'DERIVED_MANIFEST.json'])
    cache = json.loads(raw[prefix + 'ORIGINAL_PARENT_CACHE_MANIFEST.json'])
    inventory = json.loads(raw['semantic_once001_collected/SEMANTIC_EVIDENCE_MANIFEST.json'])
    evaluation = json.loads(raw['semantic_once001_collected/EVALUATION_RESULT.json'])
    diagnostic = json.loads(raw['OBSERVED_FRESH96_DIAGNOSTICS.json'])
    files = {item['path']: item for item in inventory['files']}
    need(len(files) == len(inventory['files']), 'unique original inventory paths')
    with zipfile.ZipFile(io.BytesIO(raw[prefix + 'FRESH96_DERIVED_EVIDENCE.zip'])) as z:
        expected = ['DERIVED_MANIFEST.json', 'FRESH96_DERIVED.npz', 'ORIGINAL_PARENT_CACHE_MANIFEST.json']
        need(sorted(z.namelist()) == expected, 'exact derived ZIP members')
        for name in expected:
            need(z.read(name) == raw[prefix + name], 'ZIP exact local bytes: ' + name)
    with np.load(io.BytesIO(raw[prefix + 'FRESH96_DERIVED.npz']), allow_pickle=False) as z:
        arrays = {key: z[key].copy() for key in z.files}
    need(set(arrays) == set(manifest['arrays']), 'exact array keys')
    for key, value in arrays.items():
        pin = manifest['arrays'][key]
        need(value.dtype.str == pin['dtype'] and list(value.shape) == pin['shape']
             and sha(cbytes(value)) == pin['c_bytes_sha256'], 'array identity: ' + key)
    need(arrays['hidden'].dtype.str == '<f4' and arrays['hidden'].shape == (96, 512), 'FP32 hidden retained')
    need(arrays['group_shifts'].dtype.str == '<f8' and arrays['group_shifts'].shape == (96, 4, 10), 'FP64 all-arm shifts retained')
    for record in manifest['sources_checked_before_and_after']:
        need(record == files[record['path']], 'extractor source tied to complete original inventory')
    need(len(manifest['sources_checked_before_and_after']) == 114, '114 exact source declarations')
    rows = manifest['rows']
    need(len(rows) == 96 and len({row['context_key'] for row in rows}) == 96, '96 distinct cached contexts')
    native_arrays = {}
    parent_present = []
    native_matches = 0
    for i, row in enumerate(rows):
        need(row['derived_row'] == i and row['context_key'].encode('ascii') == arrays['context_keys'][i], 'ordered context key')
        parent = cache['records'][row['parent_record_index']]
        native = cache['batches'][row['native_batch_index']]
        need(parent['index'] == row['parent_record_index'] and parent['key'] == row['context_key']
             and parent['ids'] == row['ids'] and parent['path'] == row['parent_path']
             and parent['sha256'] == row['parent_sha256'] and parent['parent_argmax'] == row['parent_argmax']
             and parent['native_batch'] == row['native_batch_index']
             and parent['native_row'] == row['native_batch_row'], 'parent record mapping')
        need(native['keys'][row['native_batch_row']] == row['context_key']
             and native['path'] == row['native_batch_path']
             and native['sha256'] == row['native_batch_sha256']
             and native['native_event_indices'] == row['native_event_indices'], 'native batch mapping')
        need(evaluation['panels'][row['panel']]['parent_context_keys'][row['panel_row']] == row['context_key'], 'original report order')
        need(sha(cbytes(arrays['hidden'][i])) == row['hidden_f32_c_bytes_sha256']
             and sha(cbytes(arrays['group_shifts'][i])) == row['four_arm_shifts_f64_c_bytes_sha256']
             and int(arrays['parent_argmax'][i]) == row['parent_argmax'], 'exact derived row bytes')
        path = row['native_batch_path']
        if path not in native_arrays:
            original = read('semantic_once001_collected/science/' + path, files[path]['sha256'])
            with np.load(io.BytesIO(original), allow_pickle=False) as z:
                need(z.files == ['group_shifts'], 'original native array inventory')
                native_arrays[path] = z['group_shifts'].copy()
        value = native_arrays[path][row['native_batch_row']]
        need(value.dtype.str == '<f8' and cbytes(value) == cbytes(arrays['group_shifts'][i]), 'direct raw native C-byte join')
        native_matches += 1
        if (root / 'semantic_once001_collected/science' / row['parent_path']).is_file():
            parent_present.append(row['parent_path'])
    panel_matches = 0
    summaries = {}
    for panel in manifest['panels']:
        indices = [i for i, row in enumerate(rows) if row['panel'] == panel]
        need([rows[i]['panel_row'] for i in indices] == list(range(32)), 'complete ordered 32-row panel')
        summaries[panel] = {}
        for a, arm in enumerate(manifest['arms']):
            entry = evaluation['panels'][panel]['arms'][arm]
            basename = panel + '__' + arm + '.npz'
            need(entry['arrays']['path'] == basename, 'fixed panel basename')
            name = 'panels/' + basename
            need(entry['arrays']['sha256'] == files[name]['sha256'], 'panel report / inventory hash')
            original = read('semantic_once001_collected/science/' + name, files[name]['sha256'])
            with np.load(io.BytesIO(original), allow_pickle=False) as z:
                need(z['shifts'].dtype.str == '<f8' and cbytes(z['shifts']) == cbytes(arrays['group_shifts'][indices, a]), 'original panel shifts C bytes')
                need(cbytes(z['parent_argmax']) == cbytes(arrays['parent_argmax'][indices]), 'panel parent argmax C bytes')
            panel_matches += 1
            spans = np.max(arrays['group_shifts'][indices, a], axis=1) - np.min(arrays['group_shifts'][indices, a], axis=1)
            eta = np.minimum(1.0, np.sqrt(8 / 1000) / spans)
            reported = diagnostic['panels'][panel]['arms'][arm]
            need(float(np.median(spans)) == reported['shift_range_nats']['median'], 'independent range median')
            need(float(np.median(eta)) == reported['eta_for_distribution_free_KL_0_001_sufficient_bound']['median'], 'independent eta median')
            need(reported['reported_original_mean_KL_not_recomputed_from_full_logits_here'] == entry['mean_kl'], 'KL only labelled original report value')
            summaries[panel][arm] = {'range_median': float(np.median(spans)), 'range_max': float(np.max(spans)),
                                   'eta_median_sufficient_not_necessary': float(np.median(eta))}
    with np.load(io.BytesIO(raw['attempt003_collected/science/TRAINING_PORTABILITY_ARRAYS.npz']), allow_pickle=False) as z:
        old_shifts = z['new_shifts'].copy()
    guard_max = float(np.max(np.max(old_shifts[64:112], axis=2) - np.min(old_shifts[64:112], axis=2)))
    need(guard_max == max(diagnostic['original_176_shift_ranges']['original_and_neighbor_guards_48'][arm]['max'] for arm in manifest['arms']), 'old guard maximum from original arrays')
    for name, pin in diagnostic['source_files'].items():
        observed = read(name, pin['sha256'])
        need(len(observed) == pin['bytes'], 'root diagnostic source size')
    for name, pin in list(checked.items()):
        after = (root / name).read_bytes()
        need(len(after) == pin['bytes'] and sha(after) == pin['sha256'], 'review input unchanged')
    return {
        'schema': 'hepta.observed-fresh96.independent-custody-review.v1',
        'review_source_sha256': sha(Path(__file__).read_bytes()), 'inputs': checked,
        'derived_zip_exact_members': 3, 'exact_array_inventory_and_c_bytes_verified': True,
        'ordered_context_rows_verified': 96, 'original_native_rows_direct_C_bytes_verified': native_matches,
        'distinct_original_native_batches': len(native_arrays), 'original_panel_npz_direct_C_bytes_verified': panel_matches,
        'locally_present_original_parent_npz_at_review': len(parent_present),
        'original_parent_hidden_raw_join_performed': False,
        'derived_hidden_dtype_preserved_FP32': True, 'original_176_encoding_independently_rerun_here': False,
        'root_encoding_source_reviewed': True, 'root_source_and_inputs_pinned': True,
        'descriptive_span_and_sufficient_eta_recomputed': summaries, 'original_48_guard_max_shift_span': guard_max,
        'source_unchanged': True, 'new_parent_calls': 0, 'new_native_calls': 0, 'new_training_steps': 0,
        'new_independent_examples': 0, 'candidate_constructed_or_evaluated': False,
        'original_full_archive_custody_claimed': False,
        'interpretation': 'Post-observation diagnosis; finite-sample difference ratios are numerical lower witnesses, not global smoothness upper bounds or a unique causal attribution. Small sufficient eta is not a necessary eta.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.root.resolve())
    with args.out.open('x') as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write('\n')
    print(json.dumps({key: result[key] for key in ['schema', 'ordered_context_rows_verified', 'original_native_rows_direct_C_bytes_verified', 'original_panel_npz_direct_C_bytes_verified', 'locally_present_original_parent_npz_at_review', 'source_unchanged']}, indent=2))


if __name__ == '__main__':
    main()
