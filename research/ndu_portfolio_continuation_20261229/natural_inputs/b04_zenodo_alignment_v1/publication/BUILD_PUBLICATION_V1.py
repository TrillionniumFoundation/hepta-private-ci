"""Copy exact accepted metadata originals; no ZIP, auditor, network or scientific calls."""
from pathlib import Path
import hashlib
import json
import re

W = Path('/workspace/scratch/ca8ebade3ce1')
P = Path(__file__).resolve().parent
A = W / 'natural_persistent/b04_zenodo_alignment_audit_v1'
R = W / 'root_reviews/b04_alignment_v1'
PREFIX = 'research/ndu_portfolio_continuation_20261229/natural_inputs/b04_zenodo_alignment_v1'
TARGET = P / 'snapshot' / PREFIX
MANIFEST_SHA = '0d62f72ad73b59bbcaa8bbb940e6dd65bdeabc327c881f6ae3dd2750ec22f094'
ROOT_SHA = '32ecf83bca5be0d027f409652bd125e38e8c96507b5817108af06cc1c88f5eb4'
FIXED = [
    (R / 'readback.py', 'reviews/root/readback.py', 16432,
     'e1e66c10660e70466aa32c8e0040eb78abdee24f8ebc6f19725be07945d8b1a1', 5, True),
    (R / 'ROOT_ALIGNMENT_METADATA_REVIEW_V1.json', 'reviews/root/ROOT_ALIGNMENT_METADATA_REVIEW_V1.json',
     856558, ROOT_SHA, 6, False),
    (Path('/workspace/shared/b04_zenodo_alignment_acquisition_v1/ACQUISITION_RECEIPT_V1.json'),
     'acquisition/ACQUISITION_RECEIPT_V1.json', 2523,
     'fbbf18f64a01844cebbf5d57372a2d8e0d89ab1e1dcec74dc5129f01e0c7de2f', 7, True)]
TITLES = {1: 'Preserve alignment auditor and pre-audit protocol',
          2: 'Preserve filename ambiguity derivation and original readout',
          3: 'Preserve original source and acquisition identity records',
          4: 'Preserve computed alignment fields, matches and complete directory records',
          5: 'Preserve independent ROOT readback source',
          6: 'Preserve independent ROOT 8610-check result',
          7: 'Document scope and acquisition provenance with exact snapshot builder',
          8: 'Index exact publication identities and logical budgets'}
DENY = re.compile(r'\b(?:ghp_|gho_|github_pat_)[A-Za-z0-9_]{20,}|'
                  r'"(?:launch_nonce|access_token|refresh_token|private_key)"\s*:\s*"[^"\s]+"|'
                  r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')


def identity(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(),
            'git_blob_sha1': hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest()}


def read(path, expected=None):
    if not path.is_file() or path.is_symlink():
        raise ValueError('REGULAR_ORIGINAL_REQUIRED: ' + str(path))
    body = path.read_bytes()
    if expected is not None and (len(body), identity(body)['sha256']) != expected:
        raise ValueError('ORIGINAL_IDENTITY: ' + str(path))
    text = body.decode('utf-8')
    if '\0' in text or DENY.search(text):
        raise ValueError('PUBLICATION_SCAN: ' + str(path))
    return body


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def put(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as handle:
        handle.write(body)
    if path.read_bytes() != body:
        raise ValueError('SNAPSHOT_READBACK')


def main():
    if TARGET.exists() or (P / 'UPLOAD_INDEX_V1.json').exists():
        raise FileExistsError('Existing preparation; reconcile without replacement')
    original_manifest = read(A / 'MANIFEST_V1.json', (4684, MANIFEST_SHA))
    manifest = json.loads(original_manifest)
    if manifest['payload_files'] != 16 or manifest['payload_bytes'] != 4411233:
        raise ValueError('AUTHOR_PAYLOAD_SCOPE')
    if manifest['scope']['independent_peer_completed'] is not False:
        raise ValueError('HISTORICAL_AUTHOR_STATE')
    originals = []
    for row in manifest['files']:
        name = row['relative_path']
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('RELATIVE_PATH')
        body = read(A / name, (row['bytes'], row['sha256']))
        if name in ('audit_alignment.py', 'PROTOCOL_V1_ZH.md', 'SOURCE_INPUT_FREEZE_V1.json'):
            group, manual = 1, True
        elif name in ('derive_filename_ambiguities.py', 'REPORT_V1_ZH.md', 'INSPECTION_HISTORY_V1.json'):
            group, manual = 2, True
        elif name.startswith('results/'):
            group, manual = 4, False
        else:
            group, manual = 3, True
        originals.append((A / name, 'author/' + name, body, group, manual))
    if sum(len(row[2]) for row in originals) != 4411233:
        raise ValueError('AUTHOR_TOTAL_BYTES')
    originals.append((A / 'MANIFEST_V1.json', 'author/MANIFEST_V1.json', original_manifest, 3, True))
    for path, name, size, sha, group, manual in FIXED:
        originals.append((path, name, read(path, (size, sha)), group, manual))
    accepted = json.loads(read(R / 'ROOT_ALIGNMENT_METADATA_REVIEW_V1.json', (856558, ROOT_SHA)))
    if accepted['status'] != 'PASS_FIXED_METADATA_SCOPE' or accepted['checks_count'] != 8610 or accepted['all_checks_pass'] is not True:
        raise ValueError('ROOT_ACCEPTANCE')
    for name, target in [('README_ZH.md', 'README_ZH.md'), ('BUILD_PUBLICATION_V1.py', 'publication/BUILD_PUBLICATION_V1.py')]:
        originals.append((P / name, target, read(P / name), 7, True))
    if len(originals) != 22 or len({row[1] for row in originals}) != 22:
        raise ValueError('EXACT_PUBLICATION_SET')
    rows = [{'source_path': str(path), 'relative_path': name, 'repository_path': PREFIX + '/' + name,
             'logical_group': group, 'lines': len(body.splitlines()),
             'new_handwritten_lines': len(body.splitlines()) if manual else 0,
             'kind': 'original_source_or_prose' if manual else 'generated_original_evidence', **identity(body)}
            for path, name, body, group, manual in originals]
    groups = []
    for number, title in TITLES.items():
        members = [row for row in rows if row['logical_group'] == number]
        lines = sum(row['new_handwritten_lines'] for row in members)
        if lines >= 500:
            raise ValueError('HANDWRITTEN_GROUP_BOUND: ' + str(number))
        groups.append({'number': number, 'title': title, 'new_handwritten_lines': lines,
                       'paths': [row['relative_path'] for row in members]})
    groups[-1]['paths'] = ['PUBLICATION_MANIFEST_V1.json']
    publication = {'schema': 'hepta.b04.alignment-publication-exact-snapshot.v1',
        'status': 'ROOT_ACCEPTED_METADATA_PREPARED_PENDING_NORMAL_FF', 'prefix': PREFIX,
        'repository': 'TrillionniumFoundation/hepta-private-ci',
        'latest_known_main_not_fresh_precondition': 'eb90f2a6e95bb06f623a4fd03a5b483a6b3e848c',
        'fresh_remote_head_and_target_check_required': True, 'files_excluding_self': rows, 'groups': groups,
        'source_payload_files': 16, 'source_payload_bytes': 4411233,
        'zip_identity_references': manifest['input_references'], 'zip_copied': False,
        'original_historical_author_state_preserved': True, 'root_status': accepted['status'],
        'scope': 'Fixed literal alignment metadata, with missing names, ambiguous takes and unknown time mapping preserved.',
        'preparation_calls': {'network': 0, 'zip': 0, 'auditor': 0, 'candidate': 0, 'model': 0, 'git': 0}}
    for path, name, body, _, _ in originals:
        put(TARGET / name, body)
        if read(path) != body:
            raise ValueError('ORIGINAL_CHANGED_DURING_SNAPSHOT')
    raw_manifest = encoded(publication)
    put(TARGET / 'PUBLICATION_MANIFEST_V1.json', raw_manifest)
    rows.append({'source_path': str(TARGET / 'PUBLICATION_MANIFEST_V1.json'),
                 'relative_path': 'PUBLICATION_MANIFEST_V1.json', 'repository_path': PREFIX + '/PUBLICATION_MANIFEST_V1.json',
                 'logical_group': 8, 'lines': len(raw_manifest.splitlines()), 'new_handwritten_lines': 0,
                 'kind': 'generated_publication_identity_index', **identity(raw_manifest)})
    index = {'schema': 'hepta.b04.alignment-publication-upload-index.v1', 'prefix': PREFIX,
             'snapshot_root': str(TARGET), 'files': rows, 'groups': groups, 'files_total': len(rows),
             'total_bytes': sum(r['bytes'] for r in rows), 'publication_manifest': identity(raw_manifest),
             'maximum_new_handwritten_lines': max(g['new_handwritten_lines'] for g in groups),
             'original_sources_before_after_exact': True, 'git_mutations': 0}
    index_raw = encoded(index)
    put(P / 'UPLOAD_INDEX_V1.json', index_raw)
    print(json.dumps({'files': len(rows), 'bytes': index['total_bytes'], 'groups': len(groups),
                      'maximum_handwritten_lines': index['maximum_new_handwritten_lines'],
                      'manifest': identity(raw_manifest), 'upload_index': identity(index_raw),
                      'science_network_zip_calls': 0}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
