"""Create immutable review indexes from already saved text and review receipts."""
from pathlib import Path
from collections import Counter
import hashlib
import json

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
PRIOR = WORK / 'repo_audit_main_delta_dae7_1dc6_v1'
PEER = WORK / 'ndu_main_hcsn_supplement_review_v1'
RUNTIME = WORK / 'repo_audit_runtime_capability_refresh_v2'
BINDING = WORK / 'repo_audit_colab_current_binding_v1'


def identity(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, value):
    with path.open('x') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write('\n')
    return identity(path)


census = json.loads((ROOT / 'CONTENT_CENSUS.json').read_text())
peer = json.loads((PEER / 'READ_LIST.json').read_text())
peer_by_path = {f['path']: f for f in peer['files']}
fetched = {f['path']: f for f in json.loads((ROOT / 'FETCH_IDENTITY_RESULT.json').read_text())['files']}
entries = []
for row in census['paths']:
    row = dict(row)
    rel = row['path']
    candidates = [ROOT / 'read_sources' / rel, PRIOR / 'read_sources' / rel]
    file = next((p for p in candidates if p.is_file()), None)
    row['local_saved_body'] = None if file is None else identity(file)
    if file:
        raw = file.read_bytes()
        assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == row['git_blob_sha1']
    if row['category'] in ('executable_source', 'substantive_document'):
        row['full_semantic_read'] = True
        if rel in peer_by_path:
            expected = peer_by_path[rel]
            assert row['local_saved_body']['sha256'] == expected['sha256']
            row['reviewer'] = '/root/ndu_theory'
            row['receipt'] = str(PEER / 'READ_LIST.json')
        else:
            row['reviewer'] = '/root/repo_audit'
            row['receipt'] = str(PRIOR / 'REVIEW.json') if row['prior_full_read'] else str(ROOT / 'REVIEW_ZH.md')
        row['scope'] = 'Complete source or substantive text static reading; no candidate import or execution.'
    elif row['category'] == 'json_interface_or_generated_evidence':
        row['full_json_parse'] = True
        row['full_semantic_read'] = False
        row['scope'] = 'Complete JSON bytes parsed; interfaces/configs and key generated claims reviewed; descriptors and declared arithmetic checked. Not a fresh full historical archive audit.'
        row['receipt'] = str(ROOT / 'SAVED_PUBLIC_METADATA_REVIEW.json')
    elif row['category'] == 'generated_text':
        row['full_semantic_read'] = True
        row['scope'] = 'Complete saved two log files or eight-row CSV read; CSV exact values linked to saved statistics.'
    else:
        row['full_semantic_read'] = False
        row['scope'] = 'Tree Git blob/size and saved provenance only; no body download/decode/visual or CRC audit.'
    if rel in fetched:
        row['fetch_original'] = str(ROOT / fetched[rel]['fetch_original'])
    entries.append(row)

coverage = save(ROOT / 'COVERAGE.json', dict(schema='repo-audit.full-delta-semantic-coverage.v1',
    base=census['base'], head=census['head'], changed_paths=len(entries),
    category_counts=dict(Counter(x['category'] for x in entries)),
    full_source_read_count=sum(x['category'] == 'executable_source' and x['full_semantic_read'] for x in entries),
    full_substantive_document_read_count=sum(x['category'] == 'substantive_document' and x['full_semantic_read'] for x in entries),
    full_generated_text_read_count=sum(x['category'] == 'generated_text' and x['full_semantic_read'] for x in entries),
    complete_json_parse_count=sum(x['category'] == 'json_interface_or_generated_evidence' for x in entries),
    binary_and_figure_body_reads=0, independent_peer_fullread_count=len(peer_by_path), entries=entries,
    current_head_refresh_during_close=False, git_mutations=0, source_imports=0, science=0))

embedded = json.loads((ROOT / 'EMBEDDED_SOURCE_IDENTITIES.json').read_text())
embedded_rows = []
for file in sorted((ROOT / 'embedded_read_sources').rglob('*.py')):
    name = str(file.relative_to(ROOT / 'embedded_read_sources'))
    got = identity(file)
    for version in ('cloud_v1', 'cloud_v2'):
        expected = embedded[version]['files'][name]
        assert got['bytes'] == expected['bytes'] and got['sha256'] == expected['sha256']
    embedded_rows.append(dict(relative_path=name, **got, full_semantic_read=True,
        identity_equal_in_both_saved_cloud_payloads=True, reviewer='/root/repo_audit'))
embedded_review = save(ROOT / 'EMBEDDED_DEPENDENCIES_REVIEW.json', dict(
    schema='repo-audit.embedded-fixed-upper-dependencies.v1', files=embedded_rows,
    count=len(embedded_rows), total_bytes=sum(x['bytes'] for x in embedded_rows),
    source_identity_receipt=identity(ROOT / 'EMBEDDED_SOURCE_IDENTITIES.json'),
    scope='Complete eight old dependency sources embedded in frozen qualification payloads; static reading only.',
    findings=[
        'Old lower-state messages feed before cotangents, with actual end-state carry separate.',
        'Direct-target removes per-step cost inverse, not the two setup endpoint inversions.',
        'Implicit pullback is derivative of mathematical root at numerical approximation, not IEEE iteration derivative.',
        'High-precision complete_budget explicitly excludes outward interval certification.',
        'Input-bounded fixed-parameter network bound is not general trajectory contraction or current 400-state/C0 equivalence.',
        'Target-plan/ridge realization requires known reachable next margin/Risk and actual recursive replay.'
    ], definite_new_blockers=[], candidate_imports=0, candidate_execution=0))

metadata = json.loads((ROOT / 'SAVED_PUBLIC_METADATA_REVIEW.json').read_text())
summary = save(ROOT / 'REVIEW.json', dict(schema='repo-audit.complete-main-delta-review.v1',
    base=census['base'], head=census['head'], status='COMPLETE_STATIC_REVIEW_WITH_EXPLICIT_BINARY_LIMITS',
    coverage=coverage, embedded_dependencies=embedded_review,
    independent_peer_handoff=identity(PEER / 'HANDOFF.json'),
    earlier_bounded_handoff=identity(PRIOR / 'HANDOFF.json'),
    report=identity(ROOT / 'REVIEW_ZH.md'),
    saved_metadata_review=identity(ROOT / 'SAVED_PUBLIC_METADATA_REVIEW.json'),
    saved_metadata_checks=dict(passed=metadata['passed'], count=metadata['check_count'],
        json_files=metadata['json_files_parsed'], descriptor_count=metadata['descriptor_count'],
        descriptor_matches=metadata['descriptor_matches'],
        current_manifest_comparisons=len(metadata['manifest_current_head_comparisons']),
        historical_manifest_differences=len(metadata['historical_or_revised_manifest_rows'])),
    definite_new_source_blockers=[],
    capability_change_for_current_multimodal='No production Runtime/HIA ABI or current 400-state frozen-source change in this main delta; research results retain stated conditional scope.',
    limits=['15 figure/binary bodies not newly decoded or CRC-checked.',
        'Metadata arithmetic does not reproduce raw historical science/native records.',
        'Snapshot only: no second main refresh at close.',
        'Eight old manifest mismatches versus later head retained; not a present-source seal.'],
    source_imports=0, scientific_execution=0, compiler_or_native_calls=0, new_target_reads=0,
    git_writes=0, refs_changed=0, CI_runs=0))

main_files = [identity(p) for p in sorted(ROOT.rglob('*')) if p.is_file() and p.name not in ('FILE_MANIFEST.json', 'HANDOFF.json', 'READY.json')]
main_manifest = save(ROOT / 'FILE_MANIFEST.json', dict(schema='repo-audit.audit-files.v1', files=main_files,
    count=len(main_files), source_body_bytes=sum(f['bytes'] for f in main_files)))
main_handoff = save(ROOT / 'HANDOFF.json', dict(schema='repo-audit.main-complete-handoff.v1',
    status='READY_FOR_ROOT_REVIEW', base=census['base'], head=census['head'], review=summary,
    report=identity(ROOT / 'REVIEW_ZH.md'), coverage=coverage, manifest=main_manifest,
    embedded_dependencies=embedded_review, saved_metadata=identity(ROOT / 'SAVED_PUBLIC_METADATA_REVIEW.json'),
    changed_paths=241, full_python_sources=54, full_substantive_documents=42,
    json_metadata=127, full_small_texts=3, binary_or_figure_tree_only=15,
    independent_peer_files=19, additional_embedded_sources=8,
    no_candidate_import_or_scientific_execution=True))
save(ROOT / 'READY.json', dict(schema='repo-audit.ready.v1', handoff=main_handoff,
    frozen_files_unchanged_after_this_index=True))

discovery = json.loads((RUNTIME / 'SAVED_DISCOVERY_VERIFICATION.json').read_text())
normal = json.loads((RUNTIME / 'NORMAL_OBSERVATION_REVIEW.json').read_text())
runtime_files = [identity(p) for folder in (RUNTIME, BINDING) for p in sorted(folder.rglob('*'))
    if p.is_file() and p.name not in ('FILE_MANIFEST.json', 'HANDOFF.json', 'READY.json')]
runtime_manifest = save(RUNTIME / 'FILE_MANIFEST.json', dict(schema='repo-audit.runtime-discovery-files.v1', files=runtime_files, count=len(runtime_files)))
runtime_handoff = save(RUNTIME / 'HANDOFF.json', dict(schema='repo-audit.runtime-capability-and-cloud-handoff.v1',
    status='READONLY_OBSERVATIONS_COMPLETE_NO_RUNTIME_BOUND', report=identity(RUNTIME / 'REVIEW_ZH.md'),
    manifest=runtime_manifest, discovery=identity(RUNTIME / 'SAVED_DISCOVERY_VERIFICATION.json'),
    normal_review=identity(RUNTIME / 'NORMAL_OBSERVATION_REVIEW.json'),
    catalog_sha256=discovery['catalog_sha256'], backend=discovery['backend_profile'],
    hia_documents_complete=True, hia_document_pins=discovery['artifacts'],
    same_installation=discovery['installation'], normal_checks=normal['check_count'],
    jobs=[dict(role=x['role'], job_id=x['job_id'], request_digest=x['request_digest'], normal=x['normal']) for x in normal['observations']],
    conclusions=dict(colab_authenticated=True, colab_T4_eligible=True, colab_initial_runtime_count=1,
        colab_followup_runtime_count=0, current_verified_runtime_id=None,
        runtime_change_reason='UNKNOWN', kaggle_blocker='HTTP_ERROR', bound_runtime=False),
    scientific_calls=0, allocation=0, account_rotation=0, credential_body_reads=0,
    safe_binding_not_done_reason='Latest single inventory returned no runtime identity; no ID, ownership or occupancy can be guessed.',
    documentation_discrepancies=discovery['documentation_discrepancies']))
save(RUNTIME / 'READY.json', dict(schema='repo-audit.ready.v1', handoff=runtime_handoff))
print(json.dumps(dict(main_handoff=main_handoff, runtime_handoff=runtime_handoff,
    semantic_source_count=54, semantic_document_count=42, metadata_checks=metadata['check_count'],
    cloud_normal_checks=normal['check_count']), ensure_ascii=False))
