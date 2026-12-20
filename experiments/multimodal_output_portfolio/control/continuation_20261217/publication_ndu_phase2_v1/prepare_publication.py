"""Prepare this explicit publication set using full-byte metadata checks only.

No scientific source is imported or executed. No network, H, Git object, tree,
commit or ref operation is performed. A computed blob ID is not remote proof.
The queue does not infer branch publication from any PUBLICATION_NORMAL file.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
REPOSITORY = 'TrillionniumFoundation/hepta-private-ci'
BASE = 'experiments/multimodal_output_portfolio/control/'
PREFIX = BASE + 'continuation_20261217/'
TORCH = 'continuous_policy_two_stage_torch_v1'
V2 = 'continuous_policy_ndu_phase2_exact_real_v2'
V3 = 'continuous_policy_exact_prefix_v3'
UPPER = 'continuous_policy_ndu_global_upper_v1'
CHECKER = 'continuous_policy_ndu_phase2_independent_v1'
MAIN = 'main_bbe2_remaining_source_audit_v1/main_9b849_delta'
BATCH = 'main_bbe2_remaining_source_audit_v1/batch_06_modal_training_chain_9b849'
DELIVERIES = {
    TORCH: (19, 1260942),
    'recursive_event_promise_real_tree_v1': (31, None),
    'continuous_policy_ndu_phase2_v1': (7, 60403),
    V2: (8, 68017),
    UPPER: (6, 48838),
    MAIN: (18, 4208533),
    BATCH: (25, 753789),
}
ACTUALS = {V2: (8, 325845), V3: (7, 109588),
           UPPER: (8, 691313), CHECKER: (4, 24432)}
# Earlier normal create_blob + complete fetch_blob UTF-8 equality, reported to
# ROOT by this author; these are immutable object proofs, not branch claims.
EARLIER_FULL_GIT_READBACKS = {
    CHECKER + '/check_results.py': (
        31583, '17fd3ac4a025f0eb3d705ae658041197e6fc88a512c5ca9fc906f01a262e3540',
        'd0e73d165048f1161e2302f75e892db5e55dadf7'),
    CHECKER + '/INPUT.json': (
        5680, '2df38f6131c56c1363344d5cd7253c71ddf6481a9e3e898acae626c9f158eac9',
        'f93b0c3bf098da21e52bd43ad94160f8030f01b9'),
    CHECKER + '/PROCESS.json': (
        1390, '13591987524eda40743d07ac8fef626693ae038c6c6920cd0e8075fc4cacbb23',
        '6108e65c374f4645ad29a4247da7c7fae420f49c'),
    CHECKER + '/CONTRACT_ZH.md': (
        5602, 'c4ec9c446fdf53a4382ecf654316139deff2f80f88a56d7f87f8e08eb960a185',
        '745a31eb2693b36c30187795e0beea5903f2f8e9'),
    'continuous_policy_ndu_phase2_review_v1/REVIEW_ZH.md': (
        10459, '7017d861162add67e4fccda520ac9bf7cf11e6619e5b9aa43d14d83b577a07a5',
        'ef2ec245eafc74c0c6772d537d3b9289ff64739b'),
}
rows = {}
snapshots = {}
source_records = []
actual_records = []


def require(value, reason):
    if not value:
        raise ValueError(reason)


def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(data)).encode()
                                    + b'\0' + data).hexdigest()}


def full_bytes(path):
    path = path.resolve(strict=True)
    require(path.is_relative_to(ROOT), 'outside explicit project root')
    data = path.read_bytes()
    if path in snapshots:
        require(snapshots[path] == data, 'source changed during preparation')
    snapshots[path] = data
    return data


def read_json(path):
    return json.loads(full_bytes(path).decode('utf-8'))


def verify(path, pin):
    actual = identity(full_bytes(path))
    for key in ('bytes', 'sha256', 'git_blob'):
        require(actual[key] == pin[key], str(path) + ': ' + key)
    return actual


def add(path, *, category, proof=None, destination=None, force_new=False):
    path = path.resolve(strict=True)
    data = full_bytes(path)
    ident = identity(data)
    dest = destination or PREFIX + path.relative_to(ROOT).as_posix()
    require(not PurePosixPath(dest).is_absolute() and '..' not in PurePosixPath(dest).parts,
            'unsafe repository path')
    require(dest.startswith(PREFIX) or dest == BASE + 'CURRENT_STATUS_20261214_ZH.md',
            'unapproved publication destination')
    try:
        data.decode('utf-8')
        binary = False
    except UnicodeDecodeError:
        binary = True
    row = {'path': dest, 'mode': '100644', 'type': 'blob',
           'sha': ident['git_blob'], 'bytes': ident['bytes'],
           'sha256': ident['sha256'], 'local': str(path), 'binary': binary,
           'category': category, 'reuse_existing_blob': bool(proof) and not force_new,
           'requires_blob_create': not proof or force_new,
           'blob_reuse_proof': proof if not force_new else None,
           'branch_publication_verified': False}
    if force_new:
        row['explicit_new_object_required'] = True
    require(dest not in rows, 'duplicate publication path: ' + dest)
    rows[dest] = row


def delivery_proof(package, delivery, row):
    if package == TORCH:
        require(delivery['full_normal_Git_readback_complete'] is True, 'Torch Git proof')
        kind = 'DEL.full_normal_Git_readback_complete'
    elif package == 'recursive_event_promise_real_tree_v1':
        require(delivery['immutable_blobs_created_and_fully_read_back'] is True
                and row['created_normally'] is True
                and row['full_utf8_readback_equal'] is True, 'T Git proof')
        kind = 'DEL.per_payload_created_normally_and_full_utf8_readback_equal'
    elif package == 'continuous_policy_ndu_phase2_v1':
        require(row['normal_full_utf8_readback'] is True, 'phase2 v1 Git proof')
        kind = 'DEL.per_payload_normal_full_utf8_readback'
    elif package in (V2, UPPER):
        require(row['normal_Git_full_readback_equal'] is True, 'phase2/upper Git proof')
        kind = 'DEL.per_payload_normal_Git_full_readback_equal'
    elif package == MAIN:
        matches = [r for r in delivery['normal_readbacks'] if r['name'] == row['name']]
        require(delivery['full_normal_Git_readback_complete'] is True and len(matches) == 1
                and matches[0]['sha'] == row['git_blob']
                and matches[0]['normal_full_utf8_readback'] is True, 'main Git proof')
        kind = 'DEL.normal_readbacks.exact_name_and_blob'
    else:
        require(package == BATCH and row['normal_complete_readback'] is True
                and row['exact_content_equal'] is True, 'batch06 Git proof')
        kind = 'DEL.per_payload_normal_complete_readback_and_exact_content_equal'
    return {'record': package + '/DELIVERY.json', 'kind': kind}


for package, (expected_count, expected_bytes) in DELIVERIES.items():
    directory = ROOT / package
    delivery = read_json(directory / 'DELIVERY.json')
    items = delivery.get('files', delivery.get('payload_files'))
    require(isinstance(items, list) and len(items) == expected_count, 'DEL payload count')
    total = 0
    seen = set()
    for item in items:
        name = item.get('name', item.get('path'))
        require(isinstance(name, str) and not Path(name).is_absolute(), 'DEL local name')
        file = (directory / name).resolve(strict=True)
        require(file.is_relative_to(directory) and file not in seen, 'DEL path set')
        seen.add(file)
        if 'name' in item and 'path' in item:
            require(Path(item['path']).resolve() == file, 'DEL absolute path pin')
        pin = verify(file, item)
        total += pin['bytes']
        add(file, category='delivered_payload', proof=delivery_proof(package, delivery, item))
    if expected_bytes is not None:
        require(total == expected_bytes, 'DEL exact payload byte total')
    source_records.append({'package': package, 'payloads': len(items), 'payload_bytes': total,
                           'delivery_identity': identity(full_bytes(directory / 'DELIVERY.json'))})
    add(directory / 'DELIVERY.json', category='delivery_record')

for relative, (size, sha256, blob) in EARLIER_FULL_GIT_READBACKS.items():
    file = ROOT / relative
    verify(file, {'bytes': size, 'sha256': sha256, 'git_blob': blob})
    add(file, category='independent_prepared_source_or_review',
        proof={'kind': 'author_prior_normal_create_and_complete_Git_UTF8_readback',
               'reported_to': 'ROOT', 'expected_blob': blob})

# v3 has no prior delivery; all specified source/input/contract/actual/ROOT
# records must be newly admitted objects. Original contents are not rewritten.
for name in ('repair_exact_prefix.py', 'INPUT.json', 'PROCESS.json',
             'WORK_BUDGET.json', 'THEORY_AND_CONTRACT_ZH.md'):
    add(ROOT / V3 / name, category='v3_prepared_source', force_new=True)

for package, (expected_count, expected_bytes) in ACTUALS.items():
    directory = ROOT / package
    normal = read_json(directory / 'ROOT_NORMAL.json')
    require(normal['state'] == 'NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED'
            and normal['terminal']['exit_code'] == 0, 'normal original terminal required')
    terminal = json.loads(normal['terminal']['output'])
    require(terminal['exit_code'] == 0 and terminal['files'] == expected_count
            and terminal['bytes'] == expected_bytes, 'terminal artifact totals')
    items = normal['artifacts']
    require(len(items) == expected_count, 'normal artifact count')
    by_name = {r['name']: r for r in items}
    actual_dir = directory / 'actual_one'
    require(len(by_name) == expected_count
            and set(by_name) == {p.name for p in actual_dir.iterdir() if p.is_file()},
            'actual directory exact file set')
    for name, item in by_name.items():
        file = actual_dir / name
        require(Path(item['path']).resolve() == file.resolve(), 'ROOT artifact path')
        verify(file, item)
        add(file, category='normal_scientific_artifact', force_new=(package == V3))
    require(sum(r['bytes'] for r in items) == expected_bytes, 'actual byte total')
    manifest = read_json(actual_dir / 'MANIFEST.json')
    require(manifest['manifest_excludes_itself'] is True
            and {r['name'] for r in manifest['files']} == set(by_name) - {'MANIFEST.json'}
            and len(manifest['files']) == expected_count - 1, 'original manifest set')
    for item in manifest['files']:
        verify(actual_dir / item['name'], item)
    result = read_json(actual_dir / 'RESULT.json')
    require(result['exit_code'] == 0 and result['adopted'] is False, 'saved result status')
    actual_records.append({'package': package, 'files': expected_count, 'bytes': expected_bytes,
                           'terminal_chunk': normal['terminal']['chunk_id'],
                           'status': result['status']})

# Explicitly admit the original FAILED Torch carrier, not an empty actual_one.
torch_dir = ROOT / TORCH
failure = read_json(torch_dir / 'ROOT_FAILURE_RECEPTION.json')
require(failure['state'] == 'ORIGINAL_CARRIER_FAILED_EXIT1_COMPLETE_CARRIER_RECEPTION'
        and failure['carrier_exit_code'] == 1 and failure['unit_stopped_observed'] is True
        and failure['unknown_lifecycle'] is False and failure['science_files'] == {}
        and failure['full_carrier_byte_readbacks'] is True
        and failure['no_scientific_success_claim'] is True, 'original Torch failure status')
require(failure['science_failure']['reason'] == 'self_alarm85_not_outer_watchdog'
        and failure['science_failure']['counters']['checks'] == 37590
        and failure['science_failure']['counters']['policy_entered'] == 0
        and failure['science_failure']['counters']['policy_returned'] == 0, 'failure counters')
carrier_items = failure['artifacts']
carrier_dir = torch_dir / 'actual_carrier'
require(len(carrier_items) == 16 and sum(r['bytes'] for r in carrier_items) == 38531
        and {r['name'] for r in carrier_items} == {p.name for p in carrier_dir.iterdir()},
        'complete original carrier file set')
for item in carrier_items:
    file = carrier_dir / item['name']
    require(Path(item['path']).resolve() == file.resolve(), 'carrier artifact path')
    verify(file, item)
    add(file, category='original_failed_Torch_carrier')
add(torch_dir / 'STAGING.actual.json', category='normal_pure_data_stage_report')

# Every observation is retained, including earlier unknown/running/deadline states.
for package in (TORCH, V2, V3, UPPER, CHECKER):
    originals = sorted((ROOT / package).glob('ROOT_*'))
    require(originals and all(p.is_file() for p in originals), 'ROOT observation files')
    for file in originals:
        add(file, category='ROOT_original_observation', force_new=(package == V3))

add(OUT / 'PROGRESS_ZH.md', category='new_publication_summary')
add(OUT / 'CURRENT_STATUS_20261214_ZH.md', category='new_current_status',
    destination=BASE + 'CURRENT_STATUS_20261214_ZH.md')
add(Path(__file__), category='metadata_preparation_source')

# All links in the two new summaries resolve to explicit entries in this batch.
for filename, destination in (
    ('PROGRESS_ZH.md', PREFIX + OUT.name + '/PROGRESS_ZH.md'),
    ('CURRENT_STATUS_20261214_ZH.md', BASE + 'CURRENT_STATUS_20261214_ZH.md'),
):
    content = full_bytes(OUT / filename).decode('utf-8')
    for href in re.findall(r'\]\(([^)]+)\)', content):
        require('://' not in href and not href.startswith('/'), 'unexpected external summary link')
        target = posixpath.normpath(posixpath.join(posixpath.dirname(destination), href))
        require(target in rows, 'summary link absent from queue: ' + target)

ordered = sorted(rows.values(), key=lambda row: row['path'])
by_blob = {}
for row in ordered:
    old = by_blob.get(row['sha'])
    if old is not None:
        require(full_bytes(Path(old['local'])) == full_bytes(Path(row['local'])),
                'same Git blob with different full contents')
    else:
        by_blob[row['sha']] = row
reusable = {r['sha'] for r in ordered if r['reuse_existing_blob']}
forced = {r['sha'] for r in ordered if r.get('explicit_new_object_required')}
new_blobs = set(by_blob) - reusable | forced
stats = {'paths': len(ordered), 'unique_blobs': len(by_blob),
         'total_path_bytes': sum(r['bytes'] for r in ordered),
         'reusable_unique_blobs': len(reusable - forced),
         'new_unique_blobs': len(new_blobs),
         'new_unique_bytes': sum(by_blob[sha]['bytes'] for sha in new_blobs),
         'v3_forced_new_paths': sum(r.get('explicit_new_object_required', False) for r in ordered),
         'categories': dict(sorted(Counter(r['category'] for r in ordered).items()))}
queue = {'schema': 'hepta.ndu-phase2.publication.queue.v1', 'repository': REPOSITORY,
         'publication_state': 'PREPARED_NO_BRANCH_UPDATE_ASSERTED',
         'sole_tree_commit_ref_writer': 'ROOT',
         'scope_rule': 'exact DEL payload sets plus explicit v3/checker/review/actual/ROOT records',
         'blob_reuse_rule': 'explicit complete Git byte-readback evidence only; not PUBLICATION_NORMAL existence',
         'computed_blob_identity_is_not_remote_existence_proof': True,
         'later_Jensen_or_upper_link_results_included': False,
         'original_failure_and_negative_ordering_preserved': True,
         'Torch_state': 'FAILED_EXIT1_ORIGINAL_UNIT_STOPPED_SCIENCE_ZERO_FILES',
         'full_main_files': 12636, 'full_main_directories': 1671, 'full_main_tree_objects': 1672,
         'semantic_coverage_paths': 302, 'whole_repository_semantics_complete': False,
         'delivery_sources': source_records, 'normal_actual_sets': actual_records,
         'stats': stats, 'entries': ordered,
         'control_files_excluded_to_avoid_self_reference': ['QUEUE.json', 'DELIVERY.json', 'BLOB_READBACKS.json']}
queue_bytes = (json.dumps(queue, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
(OUT / 'QUEUE.json').write_bytes(queue_bytes)
require(all(path.read_bytes() == content for path, content in snapshots.items()),
        'input file changed during metadata preparation')
delivery = {'schema': 'hepta.ndu-phase2.publication.preparation.delivery.v1',
            'state': 'CONCRETE_REVIEWABLE_QUEUE_NO_REF_WRITE',
            'directory': str(OUT), 'repository': REPOSITORY,
            'queue': dict(name='QUEUE.json', **identity(queue_bytes)),
            'new_summary_and_preparation_files': [dict(name=name, **identity(full_bytes(OUT / name)))
                for name in ('PROGRESS_ZH.md', 'CURRENT_STATUS_20261214_ZH.md', 'prepare_publication.py')],
            'stats': stats, 'all_queued_local_bytes_checked': True,
            'all_original_contents_unchanged_after_metadata_generation': True,
            'scientific_source_AST_import_compile_execution': False,
            'H_or_cloud_runtime_calls': False, 'tree_commit_ref_writes': False,
            'publication_success_claimed': False,
            'control_files': ['QUEUE.json', 'DELIVERY.json'],
            'author_prior_checker_review_Git_readbacks': EARLIER_FULL_GIT_READBACKS,
            'summary_status': {'Torch': 'FAILED exit1; carrier16/38531B; science0; 37590 checks; policy0',
                               'actual_T': 'prepared; not uploaded or executed',
                               'phase2_v1': 'prepared; waiting actual Torch outputs',
                               'v2': 'normal exit0; mean-trained primary NDU exceeds NDU-trained v2',
                               'independent_v2': 'normal exit0; 121064 checks',
                               'v3': 'normal exit0; exact64 prefix; all kappa/delta/gamma retained',
                               'upper': 'normal exit0; fixed exact-real class; nonzero gap',
                               'main_semantics': '302 paths; not full repository',
                               'batch06_metrics_proposal': 'not compiled, tested, merged or deployed',
                               'Jensen_strengthening': 'preparation only; excluded'}}
(OUT / 'DELIVERY.json').write_text(json.dumps(delivery, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'queue': delivery['queue'], 'stats': stats}, ensure_ascii=False, indent=2))
