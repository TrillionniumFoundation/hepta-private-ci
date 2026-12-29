"""Finalize root-reviewed metadata from exact preserved originals; no science."""
from pathlib import Path
import hashlib
import json

BASE = Path('/workspace/library-files/hepta_private_ci_29c21622_work')
def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                       allow_nan=False) + '\n').encode('ascii')
def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
    assert path.read_bytes() == raw
    return pin(raw)
def unwrap(value):
    if value.get('structuredContent'):
        return value['structuredContent']
    return json.loads('\n'.join(x['text'] for x in value['content'] if x['type'] == 'text'))

envelope = json.loads((BASE/'root_shared_w_execution/RESOURCE_AND_B_RECEIPT_READ.original.json').read_bytes())
actual = unwrap(envelope)
assert actual['truncated'] is False and len(actual['files']) == 2
for row in actual['files']:
    raw = row['text'].encode('utf-8')
    assert row['eof'] and pin(raw) == {'bytes': row['size'], 'sha256': row['sha256']}
resource_row, b_row = actual['files']
observation = json.loads(resource_row['text'])
assert observation['eligible_for_one_project'] is True
assert observation['science_calls'] == 0
assert observation['disk_free_bytes'] >= 64*1024**3
assert observation['memory_available_bytes'] >= 18*1024**3
write(BASE/'root_shared_w_execution/RESOURCE_RESULT.original.json', resource_row['text'].encode())
write(BASE/'root_B_execution/RECEIPT.original.json', b_row['text'].encode())

drafts = BASE/'ndu_theory/ndu_shared_w_v6_project_drafts_v1/generated_once_v2'
flags = ('source_review_passed', 'full_prior_exposure_disclosed', 'same_key_attempts_reconciled',
    'both_old_F_normals_full_archives_and_caches_admitted',
    'same_point_normal_full_archive_and_selected_scalar_graph_admitted',
    'all_ten_R_normals_full_archives_and_same_point_seeds_admitted',
    'actual_prepared_environment_reuse_authorized', 'actual_normal_request_and_resources_admitted',
    'old_F_new_R_sources_and_exact_cache_transition_admitted')
deploy = []
for arm, observed in zip(('equal', 'jpriority', 'ndu_only'), observation['packages']):
    src = drafts/arm
    binding = json.loads((src/'PROJECT_BINDING.DRAFT.json').read_bytes())
    review = json.loads((src/'PROJECT_ROOT_REVIEW.DRAFT.json').read_bytes())
    normal = json.loads((src/'PROJECT_NORMAL_REQUEST.DRAFT.json').read_bytes())
    assert normal['cwd'] == observed['root']
    assert not observed['project_binding_exists'] and not observed['project_output_exists']
    assert binding['source_manifest_sha256'] == observed['source_manifest']['sha256']
    body = {key: value for key, value in binding.items() if key != 'root_review'}
    identity = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':'),
        ensure_ascii=True, allow_nan=False).encode('ascii')).hexdigest()
    assert identity == review['input_identity']
    assert len(review['actual_origin_records']) == 92
    assert review['global_first_run_assertion'] is None and review['new_targets_authorized'] is False
    for field in flags:
        assert review[field] is False
        review[field] = True
    review['actual_origin_records'].append({'path': resource_row['path'],
        'bytes': resource_row['size'], 'sha256': resource_row['sha256']})
    dest = BASE/'root_shared_w_execution'/arm
    raw = wire(review); rp = write(dest/'project.ROOT_REVIEW.json', raw)
    binding['root_review'].update(rp)
    bp = write(dest/'project.BINDING.json', wire(binding))
    slot = normal['args'].index('--binding-sha') + 1
    assert normal['args'][slot] is None
    normal['args'][slot] = bp['sha256']
    np = write(dest/'PROJECT.NORMAL_REQUEST.json', wire(normal))
    for name, descriptor in (('project.ROOT_REVIEW.json', rp), ('project.BINDING.json', bp),
                             ('PROJECT.NORMAL_REQUEST.json', np)):
        deploy.append({'host': 'desktop', 'local': str(dest/name),
            'path': normal['cwd']+'/'+name, **descriptor})
write(BASE/'root_shared_w_execution/DEPLOY_PLAN.json', wire(deploy))

peer = BASE/'runtime_hia/f64_base_inventory_actual_readback_v1'
raw_draft = (peer/'BASE_INVENTORY.draft.original.json').read_bytes()
assert pin(raw_draft) == {'bytes': 704094, 'sha256':
    'c24c33e8a8a16d80c711012b5bbbf796494eb43c28c358ed6e6f14ecf905c380'}
inventory = json.loads(raw_draft)
assert set(inventory) == {'schema', 'source_origin', 'review_originals', 'files'}
assert inventory['review_originals'] == [] and len(inventory['files']) == 4515
metadata = json.loads((peer/'METADATA_REVIEW.json').read_bytes())
assert metadata['anomalies'] == [] and metadata['materializer_preimage_compatible']
assert all(r['matches'] for r in metadata['frozen_before'])
assert sum(r['bytes'] for r in inventory['files']) == 133090928
froot = '/home/qian/HeptaRuntimeTasks/ndu-hia-f64-two-atom-29c21622-v1r2'
review = {'schema': 'ndu.root.f64-isolated-base-review.v1',
    'base_scan_job': '1a2bdb11151-49c7-aed3',
    'base_scan_original_root': '/home/qian/HeptaRuntimeTasks/ndu-hia-f64-base-inventory-29c21622-v1',
    'draft_original': pin(raw_draft), 'source_manifest_sha256':
        'aa84b88345f81dc534662b33a46cf29fe4e4609b00b69aafaf9d9a2457bfd4f3',
    'metadata_review': pin((peer/'METADATA_REVIEW.json').read_bytes()),
    'peer_complete_readback': {'git_blob': '57947fef6e9372fd0408898ab0792f9b2dc255f8',
        'bytes': 593896, 'sha256': 'eda25c2d4a69a78417c4589421c9eff142d6c4d1f2b47fbe6b66339e0173ec20'},
    'actual_root_review': {'source_inventory_and_frozen_preimages_admitted': True,
        'materializer_and_observer_source_reviewed': True, 'isolated_create_only_materialization_authorized': True,
        'base_file_count': 4515, 'base_bytes': 133090928, 'seven_preimages_match': True,
        'three_added_modules_absent': True, 'three_fixed_helpers_match': True},
    'source_origin_preserved': True, 'science_calls': 0, 'production_activation_authorized': False,
    'external_venv_linker_and_loader_qualified_by_this_inventory': False,
    'new_backend_numerically_qualified': False}
local = BASE/'root_f64_execution_v1r2'
rp = write(local/'BASE_ROOT_REVIEW.json', wire(review))
inventory['review_originals'] = [{'path': froot+'/BASE_ROOT_REVIEW.json', **rp}]
ip = write(local/'BASE_INVENTORY.reviewed.json', wire(inventory))
plan = [{'host': 'x230', 'local': str(local/name), 'path': froot+'/'+name, **descriptor}
    for name, descriptor in (('BASE_ROOT_REVIEW.json', rp), ('BASE_INVENTORY.reviewed.json', ip))]
write(local/'DEPLOY_PLAN.json', wire(plan))
print(json.dumps({'shared_metadata_files': len(deploy), 'shared_arms': 3,
                  'f64_inventory': ip, 'f64_review': rp, 'science_calls': 0}))
