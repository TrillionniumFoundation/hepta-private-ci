"""Seal this read-only source/evidence review; no repository code is imported."""
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CANONICAL = ROOT / 'canonical'
ANCESTOR = ROOT.parent / 'hepta-private-ci/experiments/multimodal_output_portfolio/repository_audit_20261227_9325'


def load(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if str(path).endswith('.gz') else raw)


def pin(path, relative=False):
    path = Path(path)
    raw = path.read_bytes()
    return {'path': str(path.relative_to(ROOT) if relative else path.resolve()),
            'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value):
    path = ROOT / name
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as handle:
        handle.write(raw)
    assert path.read_bytes() == raw
    return pin(path, True)


def main():
    plans = ['FETCH_PLAN.json', 'FETCH_DEPENDENCIES_PLAN.json',
             'FETCH_PRODUCTION_BOUNDARY_PLAN.json', 'FETCH_PHASE_COMPLETION_PLAN.json']
    selected = [entry for name in plans for entry in load(ROOT / name)['selected']]
    assert [entry['id'] for entry in selected] == list(range(1, 68))
    inventory = load(ROOT / 'INVENTORY_VERIFICATION.json')
    after = {entry['path']: entry for entry in load(ANCESTOR / 'MAIN_0B508_INVENTORY.json.gz')['files']}
    changes = {entry['path']: entry for entry in inventory['changes']}
    entries = []
    for entry in selected:
        path = CANONICAL / entry['path']
        raw = path.read_bytes()
        git_blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        assert git_blob == entry['blob_sha'] == after[entry['path']]['sha']
        if 'bytes' in entry:
            assert len(raw) == entry['bytes']
        if path.suffix in ('.py', '.rs', '.md'):
            method = 'complete text and semantic source review; no candidate execution'
        elif path.name.endswith('.base64'):
            method = 'complete encoded bytes and decoded identity; no binary loading'
        elif path.name.endswith('.core.json'):
            method = 'complete JSON parse and full generator review; no VM/native execution'
        elif path.suffix == '.json':
            method = 'complete JSON parse; original fields/records reviewed and saved arithmetic only'
        elif path.suffix == '.tsv':
            method = 'complete manifest rows and all declared members verified'
        else:
            raise AssertionError(path)
        entries.append({**entry, **pin(path, True), 'repository_path': entry['path'],
                        'git_blob_sha': git_blob, 'changed_in_pair': entry['path'] in changes,
                        'read_method': method,
                        'original_tool': f'fetch/F{entry["id"]:03d}.tool.json',
                        'recovery_tool': 'fetch/F045.blob.tool.json' if entry['id'] == 45 else None})
    assert len(entries) == 67 and sum(e['bytes'] for e in entries) == 1495061
    assert sum(e['changed_in_pair'] for e in entries) == 58
    covered = {e['repository_path'] for e in entries}
    unread = [changes[path] for path in sorted(set(changes) - covered)]
    assert len(unread) == 118
    ancestor_names = ['01_SCOPE_ZH.md', '03_RESULTS_ZH.md', '04_ARCHITECTURE_ZH.md',
                      'README_ZH.md', 'update_inventory_0b508.py', 'MAIN_0B508_SUMMARY.json',
                      'MAIN_0B508_API_PACKET.json', 'MAIN_C185_INVENTORY.json.gz',
                      'MAIN_0B508_INVENTORY.json.gz']
    read_list = save('READ_LIST.json', {
        'schema': 'runtime-hia.fixed-main-complete-read-list.v1',
        'fixed_main': inventory['head'], 'base': inventory['base'],
        'body_count': 67, 'body_bytes': 1495061, 'changed_body_count': 58,
        'unchanged_dependency_count': 9, 'entries': entries,
        'prior_delivery_context_read': [pin(ANCESTOR / n) for n in ancestor_names],
        'prior_context_scope': 'Full named prose/source; full inventory parsing and Git-tree reconstruction. No execution of the supplied inventory updater.',
        'all_main_bodies_read': False, 'latest_live_HEAD_claim': False})
    unread_pin = save('UNREAD_CHANGED_PATHS.json', {
        'schema': 'runtime-hia.fixed-main-unread-bodies.v1',
        'fixed_main': inventory['head'], 'base': inventory['base'], 'count': 118,
        'scope': 'Path/mode/blob identities known from the full inventory. Bodies not fetched or semantically audited here.',
        'entries': unread})
    saved = load(ROOT / 'SAVED_EVIDENCE_REVIEW.json')
    phase = load(ROOT / 'PHASE_MANIFEST_COMPLETE_READBACK.json')
    assert saved['passed'] is True and saved['check_count'] == 2024 and not saved['failed_checks']
    assert phase['passed'] is True and phase['members'] == 18
    assert len(saved['inventory']['entries']) == 66
    assert len(saved['inventory']['python_syntax']) == 16
    assert sum(x['steps'] for x in saved['phase']['trajectory_summaries_recomputed_only_from_saved_words']) == 1792
    integration = load(ROOT / 'INTEGRATION_MAP.json')
    assert len(integration['ports']) == 7 and integration['fixed_main'] == inventory['head']
    result = {
        'schema': 'runtime-hia.fixed-main-final-review.v1',
        'status': 'COMPLETED_WITH_EXPLICIT_DECLARED_SCOPE_AND_OPEN_INTEGRATION_GAPS',
        'source_pair': {k: inventory[k] for k in ['base', 'head', 'base_tree', 'head_tree', 'change_counts', 'delta_path_count', 'codex_rs_changes']},
        'body_coverage': {'complete_bodies': 67, 'bytes': 1495061, 'changed_bodies': 58,
                          'unchanged_dependencies': 9, 'changed_bodies_unread': 118,
                          'python_AST_only': 16, 'Rust_complete_bodies_no_compile': 6},
        'read_list': read_list, 'unread_list': unread_pin,
        'saved_evidence_audit': {
            'report': pin(ROOT / 'SAVED_EVIDENCE_REVIEW.json', True),
            'checks': pin(ROOT / 'SAVED_EVIDENCE_CHECKS.json', True),
            'count': 2024, 'passed': True, 'body_scope_at_that_execution': 66,
            'saved_native_trajectory_records': 1792,
            'additional_phase_completion': pin(ROOT / 'PHASE_MANIFEST_COMPLETE_READBACK.json', True),
            'all_original_phase_manifest_members': 18,
            'audit_checks_are_not_new_scientific_experiments': True},
        'completed_capability_findings': [
            'Three full dense HCSN event model layouts and limited recorded forward checks; inference-only consumer.',
            'Local same-profile full-state snapshot/resume evidence with exact identity rejection; not production owner fencing.',
            'One real three-state signed-Q24 HIA phase kernel, exact Core/table/ELF and saved workload/trajectory identities.',
            'Six actual production Rust interfaces and exact dimensional/artifact/owner constraints, source-only review.'],
        'integration_gaps': [
            'No admitted public768/S400-to-event32 semantic adapter or same-information/cost evidence.',
            'No event-model full NDU reverse/training tape port; no hard-codec derivative claim.',
            'No production state owner commit/reconcile integration demonstrated by research snapshots.',
            'No floating NDU/full event graph native implementation established by this Q24 phase kernel.',
            'Shared4096 does not bypass downstream512/256 dimensional contracts.',
            'PFT shard V1 total16x64MiB cannot encode the 0.5B/1B F32 checkpoints without a newly admitted layout.'],
        'history_preserved': [
            'F045 initial UNKNOWN tool result plus exact known-blob recovery.',
            'First local readback script SyntaxError plus one-parenthesis-only V2 correction.',
            'Original HIA authoring rejections, v1 qualifier errata, original actual-v1 versus recording-v2 distinction.'],
        'not_independently_retrieved': [
            'Large event parameter chunks and three raw forward NPZ files.',
            'Session state/output NPZ files and two test source dependencies named by the stored session evidence.',
            '118 changed bodies, other branch/repository cited actual results, live runtime configuration.'],
        'candidate_imports': 0, 'new_model_or_native_calls': 0, 'H_calls': 0,
        'Git_writes': 0, 'Rust_or_CI_runs': 0, 'frozen_cpu28_n7_modified': False,
        'main_CI_pass_claim': False, 'production_integration_completed_claim': False,
        'reports': [pin(ROOT / 'REVIEW_ZH.md', True), pin(ROOT / 'INTEGRATION_MAP.json', True)]}
    final_pin = save('FINAL_REVIEW.json', result)
    files = [f for f in ROOT.rglob('*') if f.is_file() and '__pycache__' not in f.parts]
    index_pin = save('DELIVERY_INDEX.json', {'schema': 'runtime-hia.review-delivery.v1',
                    'files': [pin(f, True) for f in sorted(files)],
                    'excluded_self_and_later_handoff': True,
                    'all_files_complete': True, 'source_or_original_mutations': False})
    handoff = save('HANDOFF.json', {
        'schema': 'runtime-hia.fixed-main-handoff.v1',
        'status': result['status'], 'root': str(ROOT), 'fixed_main': inventory['head'],
        'base': inventory['base'], 'final_review': final_pin, 'delivery_index': index_pin,
        'report': pin(ROOT / 'REVIEW_ZH.md', True), 'integration_map': pin(ROOT / 'INTEGRATION_MAP.json', True),
        'coverage': result['body_coverage'], 'saved_checks': 2024,
        'complete_phase_manifest_members': 18, 'new_scientific_calls': 0,
        'scope_note': '67 exact bodies, 58/176 changed bodies; 118 changed bodies explicitly unread. Six real Rust interfaces fully read, not compiled. Fixed main only; no CI or complete NDU/HIA integration claim.',
        'publication_ready': True, 'frozen_cpu28_n7_changed': False})
    print(json.dumps({'handoff': handoff, 'final_review': final_pin, 'delivery_index': index_pin,
                      'files_in_index': len(files)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
