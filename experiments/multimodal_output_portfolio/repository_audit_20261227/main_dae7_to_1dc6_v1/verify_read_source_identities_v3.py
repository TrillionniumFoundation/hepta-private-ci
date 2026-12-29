"""Verify fetched repository bytes only; no candidate import or numerical run."""
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
checks = []
def need(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)

tree = json.loads((ROOT / 'TREE_DELTA_VERIFICATION.json').read_bytes())
need('complete_tree_delta_previously_verified', tree['passed'] and tree['complete_changed_path_inventory'])
inventory = {v['path']: v for v in tree['changed_paths']}
original = json.loads((ROOT / 'SOURCE_FETCHES.original.json').read_bytes())
extra = json.loads((ROOT / 'ADDITIONAL_RUNTIME_FETCHES.original.json').read_bytes())
results = list(original.values()) + extra
texts = {}
records = []
for wrapper in results:
    need('fetch_fulfilled_' + str(len(records)), wrapper['status'] == 'fulfilled')
    item = wrapper['value']
    path = item['path']
    result = item['result']
    need(path + ':no_error', result.get('isError') is not True)
    raw = result['structuredContent']['content'].encode('utf8')
    expected = inventory[path]['after']
    observed_blob = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()
    need(path + ':Git_blob_and_bytes', observed_blob == expected['sha'] and len(raw) == expected['size'])
    need(path + ':original_fetch_entry', expected == item['entry'])
    need(path + ':not_duplicate', path not in texts)
    texts[path] = raw
    records.append({'path': path, **pin(raw), 'git_blob_sha1': observed_blob,
                    'content_complete_for_this_Git_blob': True})
    dest = ROOT / 'read_sources' / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        need(path + ':existing_original_extract', dest.read_bytes() == raw)
    else:
        with dest.open('xb') as f:
            f.write(raw)

runtime = 'research/hcsn_audit_20261227/runtime/'
backend_outer = json.loads(texts[runtime + 'hia-backend-profile-observation.json'])
manifest_outer = json.loads(texts[runtime + 'hia-manifest-observation.json'])
language_outer = json.loads(texts[runtime + 'hia-language-observation.json'])
for name, value in [('backend', backend_outer), ('manifest', manifest_outer)]:
    need(name + ':saved_completed', value['status'] == 'completed')
    need(name + ':whole_inner_content_sha', pin(value['result']['content'].encode())['sha256']
         == value['result']['artifact']['sha256'])
    need(name + ':inner_page_complete', value['result']['next_cursor'] is None)
backend = json.loads(backend_outer['result']['content'])
manifest = json.loads(manifest_outer['result']['content'])
need('backend_manifest_installation_identity', backend['implementation'] == manifest['installation'])
need('backend_descriptor_identity', manifest['profile_manifests']['backend'] == backend_outer['result']['artifact'])
need('language_page_descriptor_identity', manifest['resources']['core_language'] == language_outer['result']['artifact'])
need('saved_language_is_partial_page', language_outer['result']['next_cursor'] is not None)

cloud = json.loads(texts[runtime + 'cloud_v2/colab/VERIFICATION.json'])
cloud_paths = {}
for name, item in cloud['files'].items():
    published_path = runtime + 'cloud_v2/' + (name if name == 'qualification_source.py' else 'colab/' + name)
    cloud_paths[name] = published_path
    entry = inventory[published_path]['after']
    need('cloud_published_descriptor:' + name, item['bytes'] == entry['size'] and item['git_blob_sha1'] == entry['sha'])

counts = Counter()
for path in inventory:
    if path.startswith('research/hcsn_audit_20261227/'):
        counts['research/hcsn_audit_20261227'] += 1
    elif path.startswith('research/wsp_continuation_20261226_29b5/'):
        counts['research/wsp_continuation_20261226_29b5'] += 1
    elif path.startswith('tools/hcsn/'):
        counts['tools/hcsn'] += 1
    else:
        counts['other'] += 1
need('all_changes_in_three_subtrees', dict(counts) == {
    'research/hcsn_audit_20261227': 41,
    'research/wsp_continuation_20261226_29b5': 165,
    'tools/hcsn': 35})
need('no_Rust_delta', not any(p.endswith('.rs') for p in inventory))

report = {'schema': 'repo-audit.main-read-source-identities.v1', 'passed': True,
    'base': tree['base'], 'head': tree['head'], 'checks': checks, 'sources': records,
    'semantic_full_read_count': len(records), 'python_source_full_read_count': sum(r['path'].endswith('.py') for r in records),
    'changed_path_counts': dict(counts),
    'unread_changed_paths': sorted(set(inventory) - set(texts)),
    'published_HIA_snapshot': {
        'backend': backend, 'manifest_installation': manifest['installation'],
        'unknown_external_costs': manifest['unknown_external_costs'],
        'language_artifact_is_only_saved_first_page': True,
        'live_current_installation_checked_in_this_review': False},
    'published_Colab_report': {
        'report_claims': cloud, 'five_file_descriptors_match_published_tree': True,
        'exact_published_paths': cloud_paths,
        'cloud_source_and_large_result_archive_not_downloaded_or_reexecuted': True,
        'not_current_readiness_or_authorization_to_change_accounts': True},
    'candidate_imports': 0, 'scientific_runs': 0, 'CI_runs': 0,
    'credential_reads_or_cloud_calls': 0, 'Git_ref_or_source_writes': 0,
    'scope': 'Complete original bytes for 19 selected Git blobs, exact identity against already verified complete tree delta; content review is limited to these selected files.'}
raw = (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
with (ROOT / 'SOURCE_READ_IDENTITIES.json').open('xb') as f:
    f.write(raw)
print(json.dumps({'path': str(ROOT / 'SOURCE_READ_IDENTITIES.json'), **pin(raw),
    'checks': len(checks), 'source_files': len(records), 'python_files': report['python_source_full_read_count'],
    'unread_paths': len(report['unread_changed_paths'])}))
