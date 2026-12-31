"""Create an exact metadata publication snapshot; never read ZIP or run auditors."""
from pathlib import Path
import hashlib
import json
import re

W = Path('/workspace/scratch/ca8ebade3ce1')
P = W / 'runtime_compute/b04_metadata_publication_v1'
A = W / 'natural_persistent/b04_zenodo_metadata_audit_v1'
R = W / 'root_reviews/b04_metadata_v1'
PREFIX = 'research/ndu_portfolio_continuation_20261229/natural_inputs/b04_zenodo_metadata_v1'
SNAPSHOT = P / 'snapshot' / PREFIX
MANIFEST_PIN = (4541, '84151f6bbd198ed7389c27616fe24c929bf0d4df983957a1b12526b909c1435c')
ACQUISITION = Path('/workspace/shared/b04_zenodo_metadata_acquisition_v1/ACQUISITION_RECEIPT_V1.json')
FIXED = [
    (R / 'readback.py', 'reviews/root/readback.py', 7027,
     'a6fa4e90148e7d5dbb0ecb5186aff574a0977f0a80bc9100f1022a34248b6aff', 4, True),
    (R / 'ROOT_METADATA_REVIEW_V1.json', 'reviews/root/ROOT_METADATA_REVIEW_V1.json', 248279,
     '9b5905618e4d533c5a66add488640b1a6720a43f9af7d5a5b325c15fd1af65ce', 5, False),
    (ACQUISITION, 'acquisition/ACQUISITION_RECEIPT_V1.json', 1897,
     '865494a4e598e86b3acc654bdf416a6d615f2c4f2c277d6d5ef082bd4cdf865f', 6, True),
]
GROUPS = {
    1: 'Preserve original metadata auditor and pre-audit source binding',
    2: 'Preserve original report, inspection history and author manifest',
    3: 'Preserve original computed statistics, pair index and audit receipts',
    4: 'Preserve independent ROOT metadata readback source',
    5: 'Preserve independent ROOT original readback results',
    6: 'Document metadata scope, acquisition provenance and exact snapshot builder',
    7: 'Index exact publication files and logical budgets',
}
SECRET_PATTERNS = [
    re.compile(r'\b(?:ghp_|gho_|github_pat_)[A-Za-z0-9_]{20,}'),
    re.compile(r'"(?:launch_nonce|access_token|refresh_token|private_key)"\s*:\s*"[^"\s]+"'),
    re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
]


def identity(data):
    header = ('blob ' + str(len(data)) + '\0').encode()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'git_blob_sha1': hashlib.sha1(header + data).hexdigest()}


def checked(path, expected=None):
    if not path.is_file() or path.is_symlink():
        raise ValueError('regular original required: ' + str(path))
    data = path.read_bytes()
    pin = identity(data)
    if expected is not None and (pin['bytes'], pin['sha256']) != expected:
        raise ValueError('original identity mismatch: ' + str(path))
    content = data.decode('utf-8', errors='strict')
    if '\0' in content or any(pattern.search(content) for pattern in SECRET_PATTERNS):
        raise ValueError('publication content scan rejected: ' + str(path))
    return data


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data)
    if path.read_bytes() != data:
        raise ValueError('snapshot readback mismatch: ' + str(path))


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def main():
    if (P / 'snapshot').exists() or (P / 'UPLOAD_INDEX_V1.json').exists():
        raise FileExistsError('existing publication preparation; reconcile without overwrite')
    manifest_bytes = checked(A / 'MANIFEST_V1.json', MANIFEST_PIN)
    author = json.loads(manifest_bytes)
    if author['files_total'] != 10 or author['payload_bytes'] != 791940:
        raise ValueError('author payload contract')
    if author['independent_peer_passed'] is not False:
        raise ValueError('historical author state changed')
    originals = []
    source_total = 0
    for item in author['files']:
        relative = Path(item['relative_path'])
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('unsafe author path')
        path = A / relative
        if str(path) != item['path']:
            raise ValueError('author source path changed')
        data = checked(path, (item['bytes'], item['sha256']))
        source_total += len(data)
        if relative.as_posix() in ('audit_metadata.py', 'INPUT_SOURCE_FREEZE_V1.json'):
            group, manual = 1, True
        elif relative.as_posix() in ('REPORT_V1_ZH.md', 'INSPECTION_HISTORY_V1.json', 'FINAL_IDENTITY_V1.json'):
            group, manual = 2, True
        else:
            group, manual = 3, False
        originals.append((path, 'author/' + relative.as_posix(), data, group, manual))
    if source_total != author['payload_bytes']:
        raise ValueError('author source total')
    originals.append((A / 'MANIFEST_V1.json', 'author/MANIFEST_V1.json', manifest_bytes, 2, True))
    for path, relative, size, sha, group, manual in FIXED:
        originals.append((path, relative, checked(path, (size, sha)), group, manual))
    root_report = json.loads(next(row[2] for row in originals if row[1].endswith('ROOT_METADATA_REVIEW_V1.json')))
    if (root_report['status'], root_report['checks_count'], root_report['exact_pairs'], root_report['prompt_groups']) != (
            'PASS_SELECTED_METADATA_ONLY', 2607, 399, 401):
        raise ValueError('ROOT acceptance contract')
    for relative, target in [('README_ZH.md', 'README_ZH.md'),
                             ('BUILD_PUBLICATION_V1.py', 'publication/BUILD_PUBLICATION_V1.py')]:
        path = P / relative
        originals.append((path, target, checked(path), 6, True))
    targets = [row[1] for row in originals]
    if len(targets) != len(set(targets)) or len(targets) != 16:
        raise ValueError('publication set')
    rows = []
    for path, relative, data, group, manual in originals:
        rows.append({'source_path': str(path), 'relative_path': relative,
                     'repository_path': PREFIX + '/' + relative,
                     **identity(data), 'lines': len(data.splitlines()),
                     'logical_group': group, 'new_handwritten_lines': len(data.splitlines()) if manual else 0,
                     'kind': 'original_or_publication_prose' if manual else 'generated_original_evidence'})
    groups = []
    for number, title in GROUPS.items():
        members = [row for row in rows if row['logical_group'] == number]
        lines = sum(row['new_handwritten_lines'] for row in members)
        if lines >= 500:
            raise ValueError('logical group handwritten line bound: ' + str(number))
        groups.append({'number': number, 'title': title, 'new_handwritten_lines': lines,
                       'paths': [row['relative_path'] for row in members]})
    groups[-1]['paths'] = ['PUBLICATION_MANIFEST_V1.json']
    publication = {
        'schema': 'hepta.b04.metadata-publication-exact-snapshot.v1',
        'status': 'PREPARED_ROOT_ACCEPTED_METADATA_PUBLICATION_PENDING',
        'repository': 'TrillionniumFoundation/hepta-private-ci', 'prefix': PREFIX,
        'latest_known_main_not_a_fresh_precondition': 'eb90f2a6e95bb06f623a4fd03a5b483a6b3e848c',
        'fresh_remote_head_and_target_path_check_required_before_ref_update': True,
        'github_rate_limit_observed_before_preparation': True,
        'historical_author_state_preserved': True, 'root_status': root_report['status'],
        'files_excluding_this_manifest': rows, 'groups': groups,
        'original_author_payload_count': 10, 'original_author_payload_bytes': source_total,
        'zip_reference_only': author['archive'], 'zip_copied': False,
        'publication_execution': {'candidate_calls': 0, 'auditor_calls': 0, 'zip_reads': 0,
                                  'network_calls': 0, 'model_calls': 0, 'training_calls': 0},
        'scope': 'Exact selected literal metadata, no temporal/media/independence/calibration claims.',
    }
    for path, relative, data, _, _ in originals:
        write_new(SNAPSHOT / relative, data)
        if checked(path) != data:
            raise ValueError('source changed during snapshot: ' + str(path))
    manifest = encoded(publication)
    write_new(SNAPSHOT / 'PUBLICATION_MANIFEST_V1.json', manifest)
    rows.append({'source_path': str(SNAPSHOT / 'PUBLICATION_MANIFEST_V1.json'),
                 'relative_path': 'PUBLICATION_MANIFEST_V1.json',
                 'repository_path': PREFIX + '/PUBLICATION_MANIFEST_V1.json', **identity(manifest),
                 'lines': len(manifest.splitlines()), 'logical_group': 7,
                 'new_handwritten_lines': 0, 'kind': 'generated_publication_identity_index'})
    index = {'schema': 'hepta.b04.metadata-publication-upload-index.v1',
             'prefix': PREFIX, 'snapshot_root': str(SNAPSHOT), 'files': rows, 'groups': groups,
             'files_total': len(rows), 'total_bytes': sum(row['bytes'] for row in rows),
             'maximum_new_handwritten_lines': max(g['new_handwritten_lines'] for g in groups),
             'original_sources_before_after_exact': True, 'git_mutations': 0,
             'publication_manifest': identity(manifest)}
    index_bytes = encoded(index)
    write_new(P / 'UPLOAD_INDEX_V1.json', index_bytes)
    print(json.dumps({'status': index['schema'], 'files': index['files_total'],
                      'bytes': index['total_bytes'], 'groups': len(groups),
                      'maximum_handwritten_lines': index['maximum_new_handwritten_lines'],
                      'manifest': identity(manifest), 'upload_index': identity(index_bytes),
                      'science_network_zip_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
