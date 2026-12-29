"""Package frozen source and already-saved evidence, with no execution of candidates."""
import hashlib
import json
from pathlib import Path
import zipfile

B = Path(__file__).resolve().parent
REMOTE = '/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v2'

def ref(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def canonical(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode()

def write(name, raw):
    p = B / name
    with p.open('xb') as f:
        f.write(raw)
    if p.read_bytes() != raw:
        raise OSError(name)
    return {'path': str(p), **ref(raw)}

source_names = []
for root in ['worker_v5', 'r2', 'host_profile_v2']:
    source_names += [p.relative_to(B).as_posix() for p in sorted((B / root).rglob('*')) if p.is_file()]
source_names += ['qualification/run_runtime_identity.py', 'qualification/PLAN.json']
source_names = sorted(set(source_names))
source_files = {n: (B / n).read_text() for n in source_names}
source_members = {n: ref((B / n).read_bytes()) for n in source_names}
source_packet = write('FROZEN_SOURCE_PACKET.json', canonical({
    'schema': 'ndu.numeric-dispatch.identity-repair.source.v2r2',
    'latest_worker_directory': 'worker_v5', 'latest_host_directory': 'r2/host_profile_v2r2',
    'predecessors_preserved': ['host_profile_v2', 'qualification/run_runtime_identity.py'],
    'scientific_execution_performed': False,
    'files': source_files, 'members': source_members}))

actual_review = json.loads((B / 'actual_v2r2/SAVED_ACTUAL_REVIEW.json').read_bytes())
review_names = ['r2/host_profile_v2r2/' + n for n in [
    'run_dispatch.py', 'prepare_dispatch.py', 'host_wire.py', 'PROTOCOL.md', 'SCIENTIFIC_CONTRACT.json',
    'HOST_PLAN.json', 'HOST_PROFILE.template.json', 'SOURCE_MANIFEST.json']]
review_names += ['worker_v5/python/worker_driver.py', 'worker_v5/rust/tests/worker_integration.rs',
                'worker_v5/SOURCE_MANIFEST.json', 'qualification/run_runtime_identity.py',
                'r2/finish_identity_admission.py', 'r2/PLAN.json', 'r2/PREPARATION_MANIFEST.json',
                'MINIMAL_REVISION.patch', 'V2R2_MINIMAL.patch', 'REVIEW_ZH.md']
review_packet = write('ROOT_REVIEW_PACKET.json', canonical({
    'schema': 'ndu.numeric-dispatch.identity-repair.review.v2r2',
    'full_source_packet': source_packet, 'actual_saved_review': actual_review,
    'files': {n: (B / n).read_text() for n in review_names},
    'members': {n: ref((B / n).read_bytes()) for n in review_names},
    'actual_sources_compiled_or_validated': True,
    'corrected_scientific_execution_performed': False}))

selected = set(source_names)
for dirname in ['artifacts', 'actual_v2r2', 'failure_v1', 'qualification_first_failed_originals',
                'metadata_v2r2', 'proposed', 'provenance']:
    selected.update(p.relative_to(B).as_posix() for p in (B / dirname).rglob('*') if p.is_file())
selected.update(['qualification/NORMAL_REQUEST.original.json', 'SOURCE_PREPARATION.zip',
    'SOURCE_PREPARATION_v2r2.zip', 'PREPARATION_MANIFEST.json', 'SOURCE_PACKAGE_IDENTITY.json',
    'R2_SOURCE_PACKAGE_IDENTITY.json', 'STATIC_REVISION_REVIEW.json', 'STATIC_V2R2.json',
    'MINIMAL_REVISION.patch', 'V2R2_MINIMAL.patch', 'REVIEW_ZH.md',
    'collect_actual_v2r2.py', 'review_actual_v2r2.py', 'freeze_ready_v2r2.py'])
rows = [{'name': n, **ref((B / n).read_bytes())} for n in sorted(selected)]
manifest = write('COMPACT_FILE_MANIFEST.json', canonical({'schema': 'ndu.numeric-dispatch.identity-repair.compact.v2r2',
    'members': rows, 'binary_compilation_and_full_job_archives_remain_remote': True,
    'full_remote_archives': actual_review['archives']}))
zpath = B / 'SOURCE_AND_ACTUAL_COMPACT.zip'
with zipfile.ZipFile(zpath, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for row in rows:
        z.write(B / row['name'], row['name'])
    z.write(B / 'COMPACT_FILE_MANIFEST.json', 'COMPACT_FILE_MANIFEST.json')
with zipfile.ZipFile(zpath) as z:
    if z.testzip() is not None or len(z.namelist()) != len(rows) + 1:
        raise ValueError('Compact CRC/member mismatch')
    for row in rows:
        if ref(z.read(row['name'])) != {k: row[k] for k in ('bytes', 'sha256')}:
            raise ValueError(row['name'])
compact = {'path': str(zpath), **ref(zpath.read_bytes()), 'members': len(rows) + 1,
           'local_full_SHA_CRC_EOF': True}
publication = write('PUBLICATION_INDEX.json', canonical({
    'schema': 'ndu.numeric-dispatch.identity-repair.publication-index.v2r2',
    'suggested_prefix': 'experiments/multimodal_output_portfolio/runtime_hia_main_integration_20261226/numeric_dispatch_runtime_identity_v2r2',
    'files': [{'relative_path': r['name'], 'absolute_path': str(B / r['name']),
               'bytes': r['bytes'], 'sha256': r['sha256']} for r in rows],
    'additional': [source_packet, review_packet, manifest, compact],
    'no_git_ref_changes_performed': True}))

oi = json.loads((B / 'actual_v2r2/ORIGINALS_INDEX.complete.json').read_bytes())
qualification = oi['files']['runtime_identity_qualification_v2r2/RESULT.json']
handoff = {
    'schema': 'ndu.numeric-dispatch.identity-repair.ready.v2r2',
    'ready_for_root_source_review_and_publication': True,
    'corrected_scientific_execution_started': False,
    'source_packet': source_packet, 'review_packet': review_packet,
    'complete_local_compact': compact, 'compact_manifest': manifest, 'publication_index': publication,
    'remote_root': REMOTE,
    'latest_source_directories': {
        'worker': {'local': str(B / 'worker_v5'), 'remote': REMOTE + '/source/worker_v5',
                   'manifest': actual_review['worker_manifest'], 'members_including_manifest': 226},
        'host': {'local': str(B / 'r2/host_profile_v2r2'), 'remote': REMOTE + '/source_v2r2/host_profile_v2r2',
                 'manifest': actual_review['host_manifest'], 'members_including_manifest': 10}},
    'scientific_source_manifest_unchanged': '6262ff524b5c577965022d7f040ec6099f4015262bab3a17720dd4020da3a375',
    'original_scientific_failure': {'normal_job_id': '1a2b5e7d892-d253-39ed2',
        'source_commit': '99d375bc909b2f416d0463ec96a757052e8dcf0a',
        'actual_failed_published_commit': '6e8e32736b879f4a5d1db4bb52f95a44b1deb0ed', 'status_preserved': 'FAILED'},
    'original_preparation_failure': {'normal_job_id': '1a2b5f2e2f9-d253-3a15d',
        'status_preserved': 'FAILED', 'completed_pure_cases': 4, 'completed_Rust_tests': 1,
        'failed_stage': 'N2 validate-only preexec hard-limit incompatibility',
        'complete_original_normal': oi['normal']['qualification_first_failed']},
    'actual_v2r2_success': {'normal_job_id': '1a2b5f87867-d253-3a27b',
        'result': qualification, 'complete_original_normal': oi['normal']['qualification_v2r2'],
        'new_compilations': 0, 'new_pure_cases': 0, 'new_Rust_tests': 0,
        'new_N2_artifact_only_validations': 1, 'new_model_native_codec_FD_VJP_target_calls': 0,
        'inherited_pure_cases': 4, 'inherited_Rust_tests': 1, 'old17_tests_replayed': 0},
    'actual_N2_artifact_summary': actual_review['actual_N2_input_summary'],
    'saved_originals_index': {'path': str(B / 'actual_v2r2/ORIGINALS_INDEX.complete.json'),
                             **ref((B / 'actual_v2r2/ORIGINALS_INDEX.complete.json').read_bytes())},
    'saved_review': {'path': str(B / 'actual_v2r2/SAVED_ACTUAL_REVIEW.json'),
                     **ref((B / 'actual_v2r2/SAVED_ACTUAL_REVIEW.json').read_bytes()),
                     'checks': actual_review['checks_count']},
    'remote_complete_archives': actual_review['archives'],
    'normal_execution_template': {'path': str(B / 'metadata_v2r2/NORMAL_SCIENTIFIC_REQUEST.template.json'),
                                **ref((B / 'metadata_v2r2/NORMAL_SCIENTIFIC_REQUEST.template.json').read_bytes())},
    'root_metadata_proposals': [{'path': str(B / 'proposed' / name), **ref((B / 'proposed' / name).read_bytes())}
                               for name in ['ROOT_PUBLICATION.proposed.json', 'ROOT_AUTHORIZATION.proposed.json']],
    'next_scientific_operation': {'idempotency_key': 'ndu-numeric-worker-N2-first-29c21622-20261226-v2',
        'operation_id': 'ndu-numeric-worker-N2-29c21622-v1', 'generation': 2,
        'automatic_retry': False, 'requires_root_publication_and_authorization': True,
        'output': REMOTE + '/first_numeric_dispatch_v2'},
    'budget_note': 'Validation-only child CPU 60/60 fits tested parent 260/260. Production execute supervisor 60/450 is unchanged and additional to Python425+native25=450 scientific CPU. Other scientific/normal/retention/disk limits unchanged.',
    'claim_limit': 'Actual environment/artifact interface qualification only; no corrected scientific NDU success or latest-main CI claim.',
    'independent_peer': 'Requested on final V2r2; receipt not yet received at freeze time.'
}
record = write('READY_HANDOFF.json', canonical(handoff))
print(json.dumps({'ready': record, 'source': source_packet, 'review': review_packet,
                  'compact': compact, 'publication': publication}))
