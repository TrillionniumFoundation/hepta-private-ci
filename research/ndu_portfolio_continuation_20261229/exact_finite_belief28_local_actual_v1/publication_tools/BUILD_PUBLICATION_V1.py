"""Create an exact reviewed publication snapshot; no candidate imports."""
from pathlib import Path
import hashlib
import json
import re

W = Path('/workspace/scratch/ca8ebade3ce1')
B = W / 'runtime_compute'
P = Path(__file__).resolve().parent
PREFIX = 'research/ndu_portfolio_continuation_20261229/exact_finite_belief28_local_actual_v1'
TARGET = P / 'snapshot' / PREFIX
BASE_HEAD = '150d86734f323326bdee2cc64099614ad49a31c8'
ROWS = []
GROUPS = []
SEEN = set()
DENY = re.compile(r'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"launch_nonce"\s*:', re.I)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob_sha1': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def emit(relative, raw):
    dst = TARGET / relative
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open('xb') as stream:
        stream.write(raw)
    assert dst.read_bytes() == raw
    return dst


def group(name, entries, mechanical=False):
    members = []
    total_lines = 0
    for source, target in entries:
        source = Path(source)
        assert source.is_file() and not source.is_symlink(), source
        raw = source.read_bytes()
        text = raw.decode('utf-8')
        assert not DENY.search(text), source
        assert target not in SEEN, target
        SEEN.add(target)
        lines = len(raw.splitlines())
        total_lines += lines
        dst = emit(target, raw)
        row = {'path': target, 'source_path': str(source), 'snapshot_path': str(dst),
               'group': name, 'lines': lines, **identity(raw)}
        ROWS.append(row)
        members.append(target)
    assert mechanical or total_lines < 500, (name, total_lines)
    GROUPS.append({'name': name, 'paths': members, 'lines': total_lines,
                   'generated_or_mechanical': mechanical,
                   'new_handwritten_lines': 0 if mechanical else total_lines})


def names(root, prefix, sequence):
    return [(root / name, prefix + '/' + name) for name in sequence]


def tree(root, prefix):
    return [(path, prefix + '/' + path.relative_to(root).as_posix())
            for path in sorted(root.rglob('*')) if path.is_file()]


def main():
    assert not TARGET.exists()
    A = B / 'execution/belief28_actual_local_v1'
    T = B / 'belief28_local_transport_source_v1'
    H = B / 'restored_belief28_v1/actions_transport_v2'
    root_review = W / 'root_reviews/belief28_actual_v1'
    raw = (root_review / 'ROOT_ACTUAL_READBACK_V1.json').read_bytes()
    assert identity(raw)['sha256'] == 'fe92a48934a09b60b96a9f7e0c1c5545cdf16fdd35ebf4da7529e91d35b54407'
    accepted = json.loads(raw)
    assert accepted['status'] == 'PASS_EXACT_FINITE_SYNTHETIC_BELIEF28'
    actual = {row['path']: row for row in accepted['originals']}
    observed = {p.relative_to(A).as_posix(): identity(p.read_bytes()) for p in A.rglob('*') if p.is_file()}
    assert set(actual) == set(observed) and len(actual) == 128
    for key in actual:
        assert all(actual[key][field] == observed[key][field] for field in ('bytes', 'sha256'))
    local_used = set()
    def local(name, files, mechanical=False):
        local_used.update(files)
        group(name, names(T, 'transport/local_v1', files), mechanical)
    local('local_admission_and_protocol', ['local_common.py', 'local_guard.py', 'PROTOCOL_V1_ZH.md',
          'PARENT_SOURCE_MAP_V1.json', 'LOCAL_DRIVER_REVISION_V1.patch',
          'LOCAL_EXECUTION_AUTHORIZATION_V1.json', 'LOCAL_EXECUTION_AUTHORIZATION_TEMPLATE_V1.json',
          'LOCAL_INVOCATION_TEMPLATE_V1.json'])
    local('local_outer_and_builder', ['local_outer.py', 'BUILD_LOCAL_BINDINGS_V1.py'])
    local('local_driver', ['local_driver.py'])
    local('local_guard_parent', ['actions_guard.py'])
    local('local_metadata_and_io', ['actions_io.py', 'actions_child.py', 'actions_metadata.py'])
    local('local_driver_parent', ['actions_driver.py'])
    local('local_supervisor', ['completion_supervisor.py'])
    local('local_generated_bindings', [p.name for p in sorted(T.iterdir()) if p.is_file() and p.name not in local_used], True)
    history_used = set()
    def hist(name, files, mechanical=False):
        history_used.update(files)
        group(name, names(H, 'transport/actions_v2', files), mechanical)
    hist('actions_v2_guard_workflow', ['actions_guard.py', 'WORKFLOW_TEMPLATE_V2.yml.txt', 'ADMISSION_TEMPLATE_V2.json'])
    hist('actions_v2_driver_metadata', ['actions_driver.py', 'actions_metadata.py'])
    hist('actions_v2_io_child', ['actions_io.py', 'actions_child.py'])
    hist('actions_v2_supervisor_protocol', ['completion_supervisor.py', 'PROTOCOL_V2_ZH.md'])
    hist('actions_v2_revision_route', ['REVISION_V2.json', 'ROUTE_DRAFT_V2.json'])
    hist('actions_v1_guard_workflow', ['history/transport_v1/actions_guard.py',
         'history/transport_v1/WORKFLOW_TEMPLATE_V1.yml.txt', 'history/transport_v1/ADMISSION_TEMPLATE_V1.json',
         'history/transport_v1/PROTOCOL_V1_ZH.md'])
    hist('actions_v1_driver_io', ['history/transport_v1/actions_driver.py',
         'history/transport_v1/actions_child.py', 'history/transport_v1/actions_io.py'])
    hist('actions_v1_supervisor_bindings', ['history/transport_v1/completion_supervisor.py',
         'history/transport_v1/ROUTE_DRAFT_V1.json', 'history/transport_v1/SOURCE_CANDIDATE_V1.json',
         'history/transport_v1/RUN_TEMPLATE_V1.json'])
    hist('actions_v1_blocked_review', ['history/reviews/INDEPENDENT_TRANSPORT_SOURCE_REVIEW_V1.json',
         'history/transport_v1/TRANSPORT_SOURCE_FREEZE_V1.json'])
    hist('actions_generated_maps_and_diffs', [p.relative_to(H).as_posix() for p in sorted(H.rglob('*'))
         if p.is_file() and p.relative_to(H).as_posix() not in history_used], True)
    V2 = B / 'restored_belief28_v1/reviews'
    group('actions_v2_independent_review', names(V2, 'reviews/actions_v2',
          ['INDEPENDENT_TRANSPORT_DELTA_REVIEW_V2.json', 'REVIEW_MANIFEST_V2.json']))
    group('actions_v2_mechanical_review', names(V2, 'reviews/actions_v2', ['MECHANICAL_DELTA_REVIEW_V2.json']), True)
    NR = W / 'natural_persistent/belief28_local_transport_review_v1'
    group('local_independent_review', names(NR, 'reviews/local_transport',
          ['INDEPENDENT_SOURCE_REVIEW_V1.json', 'REVIEW_MANIFEST_V1.json']))
    group('local_mechanical_review', names(NR, 'reviews/local_transport',
          ['MECHANICAL_SOURCE_REVIEW_V1.json', 'AFTER_SOURCE_IDENTITY_V1.json']), True)
    group('runtime_actual_reader_and_summary', names(B / 'belief28_local_readback_v1', 'reviews/runtime',
          ['READBACK_ORIGINALS_V1.py', 'ACTUAL_SUMMARY_V1.json']))
    group('runtime_actual_mechanical_readback', names(B / 'belief28_local_readback_v1', 'reviews/runtime',
          ['ACTUAL_ORIGINAL_READBACK_V1.json']), True)
    group('root_independent_actual_reader', names(root_review, 'reviews/root', ['readback.py']))
    group('root_independent_actual_result', names(root_review, 'reviews/root', ['ROOT_ACTUAL_READBACK_V1.json']), True)
    group('actual_positive_case_originals', [(A / name, 'actual/' + name) for name in sorted(actual)
          if name.startswith('results/science/cases/P')], True)
    group('actual_refusal_case_originals', [(A / name, 'actual/' + name) for name in sorted(actual)
          if name.startswith('results/science/cases/R')], True)
    group('actual_manifests_and_lifecycle', [(A / name, 'actual/' + name) for name in sorted(actual)
          if '/cases/' not in name], True)
    group('host_originals_and_exact_invocation', tree(B / 'belief28_local_launch_record_v1', 'host'), True)
    restoration = B / 'restored_belief28_v1'
    group('original_source_restoration', names(restoration, 'source_lineage',
          ['SOURCE_RESTORATION_EXPECTED_V1.json', 'SOURCE_RESTORATION_RECEIPT_V1.json']) +
          [(restoration / 'publication/SOURCE_PUBLICATION_RECEIPT_V2.json',
            'source_lineage/SOURCE_PUBLICATION_RECEIPT_V2.json')], True)
    source_receipt = json.loads((restoration / 'publication/SOURCE_PUBLICATION_RECEIPT_V2.json').read_bytes())
    run = json.loads((T / 'LOCAL_RUN_V1.json').read_bytes())
    S = Path(run['science']['source_root'])
    refs = []
    for row in run['metadata_stage']['files']:
        raw = (S / row['relative_path']).read_bytes()
        info = identity(raw)
        assert info['bytes'] == row['bytes'] and info['sha256'] == row['sha256']
        refs.append({'relative_path': row['relative_path'], **info})
    reference = {'schema': 'hepta.belief28.scientific-source-publication-reference.v1',
                 'repository': 'TrillionniumFoundation/hepta-private-ci',
                 'commit': 'f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc',
                 'prefix': 'research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_qualification_v2',
                 'files': refs, 'file_count': len(refs),
                 'source_bytes': sum(row['bytes'] for row in refs),
                 'complete_old_core_package_recovered': False,
                 'actual_four_metadata': 'actual/results/metadata'}
    ref_raw = (json.dumps(reference, sort_keys=True, indent=2) + '\n').encode()
    with (P / 'SCIENCE_SOURCE_REFERENCE_V1.json').open('xb') as file:
        file.write(ref_raw)
    group('publication_readme_and_builder', [(P / 'README_ZH.md', 'README_ZH.md'),
          (Path(__file__), 'publication_tools/BUILD_PUBLICATION_V1.py')])
    group('scientific_source_exact_reference', [(P / 'SCIENCE_SOURCE_REFERENCE_V1.json',
          'SCIENCE_SOURCE_REFERENCE_V1.json')], True)
    manifest = {'schema': 'hepta.belief28.actual-publication-manifest.v1',
                'status': 'ROOT_ACCEPTED_EXACT_SNAPSHOT_PENDING_FAST_FORWARD',
                'base_commit': BASE_HEAD, 'repository_prefix': PREFIX,
                'source_originals_unchanged': True, 'new_scientific_executions': 0,
                'source_reference_count': 43, 'files_excluding_self': ROWS,
                'files_including_self': len(ROWS) + 1,
                'snapshot_bytes_excluding_self': sum(row['bytes'] for row in ROWS),
                'groups_before_manifest': GROUPS,
                'scope': 'EXACT_FINITE_SYNTHETIC_JOINT_MODEL_ONLY',
                'no_actions_activation': True, 'no_old_unknown_operations': True}
    raw = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    p = emit('PUBLICATION_MANIFEST_V1.json', raw)
    ROWS.append({'path': 'PUBLICATION_MANIFEST_V1.json', 'source_path': str(p),
                 'snapshot_path': str(p), 'group': 'publication_manifest',
                 'lines': len(raw.splitlines()), **identity(raw)})
    GROUPS.append({'name': 'publication_manifest', 'paths': ['PUBLICATION_MANIFEST_V1.json'],
                   'lines': len(raw.splitlines()), 'generated_or_mechanical': True, 'new_handwritten_lines': 0})
    bundle = {'schema': 'hepta.belief28.publication-upload-index.v1', 'base_commit': BASE_HEAD,
              'prefix': PREFIX, 'rows': ROWS, 'groups': GROUPS,
              'files': len(ROWS), 'bytes': sum(row['bytes'] for row in ROWS),
              'max_handwritten_lines': max(group['new_handwritten_lines'] for group in GROUPS)}
    raw = (json.dumps(bundle, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (P / 'UPLOAD_INDEX_V1.json').open('xb') as file:
        file.write(raw)
    for row in ROWS:
        assert identity(Path(row['snapshot_path']).read_bytes()) == {k: row[k] for k in identity(b'')}
    print(json.dumps({'files': len(ROWS), 'bytes': bundle['bytes'], 'groups': len(GROUPS),
                      'max_handwritten_lines': bundle['max_handwritten_lines'],
                      'upload_index': identity(raw), 'manifest': identity(p.read_bytes())}, sort_keys=True))


if __name__ == '__main__':
    main()
