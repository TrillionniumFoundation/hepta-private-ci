#!/usr/bin/env python3
"""Copy fixed evidence and source; do not form features or execute any solver."""
from pathlib import Path
import hashlib
import json
import time
import zipfile

ROOT = Path('/tmp/hepta-feature-augmentation-theory-d01ae8c518bc-v1')
EXACT = Path('/tmp/hepta-upper32-exact-collocation-d01ae8c518bc-v2')
OBS = Path('/workspace/scratch/d01ae8c518bc/upper32-population-observation-round0-v1')
NATIVE = Path('/workspace/scratch/d01ae8c518bc/fixed-anchor-9c-design-review-v1/source/codex-rs/hepta-neuron/src')
ARCHIVE = Path('/workspace/scratch/da8d4b2df479/audit/reflected_comparison_v1/RESULTS.zip')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    start, cpu = time.perf_counter(), time.process_time()
    entries = []

    def save(name, raw, origin, expected=None):
        actual = sha(raw)
        if expected is not None:
            assert actual == expected, name
        p = ROOT / 'inputs' / name
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as h:
            h.write(raw)
        entries.append({'path': 'inputs/' + name, 'bytes': len(raw), 'sha256': actual, 'origin': origin})

    for name in ['PROTOCOL_20261221_ZH.md', 'FREEZE.json', 'INPUT_BINDINGS.json',
                 'execution-v1/REPORT.json', 'execution-v1/CELL_RESULTS.json',
                 'execution-v1/OUTPUT_MANIFEST.json', 'inputs/COLLOCATION_ROWS.f64le',
                 'inputs/EVIDENCE_ROWS.json', 'inputs/direct.rs', 'inputs/coordinates.rs']:
        p = EXACT / name
        save('exact-collocation/' + name, p.read_bytes(), {'kind': 'local_fixed_file', 'path': str(p)})
    p = OBS / 'inputs/original/provenance/source/tools/hcsn/reflected_network_20261221/network.rs'
    save('research/network.rs', p.read_bytes(), {'kind': 'original_source_mirror', 'path': str(p)},
         '249e799bd92716d00b1717f381a1773a24f57e8a137894bb54f991a8acbf4d93')
    for name in ['INITIAL.f64le', 'round_00/SAMPLES.json']:
        p = OBS / 'inputs/original/direct_search' / name
        save('research/' + Path(name).name, p.read_bytes(), {'kind': 'original_saved_input', 'path': str(p)})
    archive_sha = sha(ARCHIVE.read_bytes())
    assert archive_sha == '68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f'
    with zipfile.ZipFile(ARCHIVE) as z:
        for member, name, expected in [
            ('provenance/source/tools/hcsn/reflected_comparison_20261221/direct_solver.rs',
             'research/direct_solver.rs', 'bdcbe4891749ec46183725a437b7c48d37557e2f823413ed436c36a39cf3a40e'),
            ('direct_search/round_00/direct/REGRESSION.json',
             'research/REGRESSION.json', 'f921fb8ba59ffb8e1eccbad725a218a1d3b9809207b0decac2befa5e0dab95a6')]:
            save(name, z.read(member), {'kind': 'original_archive_member', 'archive': str(ARCHIVE),
                                      'archive_sha256': archive_sha, 'member': member}, expected)
    for name in ['head_ridge.rs', 'cell_ridge_update.rs']:
        p = NATIVE / name
        save('production/' + name, p.read_bytes(), {'kind': 'fixed_readonly_source_mirror', 'path': str(p)})
    for name, origin, expected in [
        ('shared_ridge_descendant_target_v2.rs',
         '/private/tmp/hepta-readout-g4-authorization-d01ae8c518bc-v1/source/codex-rs/hepta-agentd/src/shared_ridge_descendant_target.rs',
         'fc264ac1f329d22a79da301db47baa91966160ad23d00a691e0dfd2f7d39551e'),
        ('shared_ridge_readout_g4_target_v3.rs',
         '/private/tmp/hepta-g4-publication-cold-d01ae8c518bc-v1/source/codex-rs/hepta-agentd/src/shared_ridge_readout_g4_target.rs',
         'f16571a72ac5511dcde6bed365969baaa4dd64e37f0bcf64593c73e32a8cd6f0')]:
        p = ROOT / 'inputs/production' / name
        raw = p.read_bytes()
        assert sha(raw) == expected
        entries.append({'path': str(p.relative_to(ROOT)), 'bytes': len(raw), 'sha256': expected,
                        'origin': {'kind': 'H_main_full_file_read', 'path': origin}})
    manifest = {'schema': 'hepta.feature-augmentation.source-bindings.v1',
                'scope': 'Source/evidence preparation only; no feature generation, regression, model or validation execution.',
                'file_count': len(entries), 'files': sorted(entries, key=lambda e: e['path']),
                'source_tree_claim': 'The g4 target file was supplied from the owner-reported frozen 78df3b58 tree; this preparation verifies the file bytes, not a fresh whole-tree inventory.'}
    with (ROOT / 'SOURCE_BINDINGS.json').open('x') as h:
        json.dump(manifest, h, ensure_ascii=False, indent=2)
        h.write('\n')
    for e in entries:
        raw = (ROOT / e['path']).read_bytes()
        assert len(raw) == e['bytes'] and sha(raw) == e['sha256']
    receipt = {'prepared_files': len(entries), 'source_binding_sha256': sha((ROOT / 'SOURCE_BINDINGS.json').read_bytes()),
               'scientific_execution_started': False, 'feature_construction_calls': 0,
               'regression_solves': 0, 'native_forward_calls': 0,
               'wall_seconds': time.perf_counter() - start, 'cpu_seconds': time.process_time() - cpu}
    with (ROOT / 'PREPARATION_RECEIPT.json').open('x') as h:
        json.dump(receipt, h, indent=2)
        h.write('\n')
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
