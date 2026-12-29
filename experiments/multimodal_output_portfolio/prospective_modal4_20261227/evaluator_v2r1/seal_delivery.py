"""Seal references to the completed revision and peer; no candidate execution."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PEER = ROOT.parent / 'repo_audit_n7_evaluator_peer_v2r1'
OLD_PEER = ROOT.parent / 'repo_audit_n7_evaluator_peer_v2'


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def load(path):
    return json.loads(path.read_bytes())


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    path = ROOT / name
    with path.open('xb') as stream:
        stream.write(raw)
    if path.read_bytes() != raw:
        raise OSError('Full delivery readback')
    return pin(path)


def main():
    source_hand = load(ROOT / 'SOURCE_HANDOFF.json')
    peer = load(PEER / 'HANDOFF.json')
    peer_review = load(PEER / 'INDEPENDENT_REVIEW.json')
    if peer['status'] != 'PASS_SOURCE_DELTA_NO_NEW_DEFINITE_BLOCKER' or not peer['pure8_originals_verified']:
        raise ValueError('Complete independent delta review required')
    if peer['source_manifest_sha256'] != source_hand['source_manifest']['sha256']:
        raise ValueError('Review must bind exact new source')
    if peer_review['new_scientific_STARTs'] != 0 or peer_review['candidate_imports_or_calls'] != 0:
        raise ValueError('Peer scope changed')
    for name, expected in peer['files'].items():
        actual = pin(PEER / name)
        if actual != expected:
            raise ValueError('Exact peer original: ' + name)
    for directory, manifest_name in (('frozen_source', 'SOURCE_MANIFEST.json'),
                                      ('execution', 'EXECUTOR_MANIFEST.json')):
        manifest = load(ROOT / directory / manifest_name)
        for name, expected in manifest['files'].items():
            actual = pin(ROOT / directory / name)
            if any(actual[k] != expected[k] for k in ('bytes', 'sha256')):
                raise ValueError('Frozen source changed: ' + name)
    process = load(ROOT / 'source_preparation_v1/PROCESS.json')
    pure_process = load(ROOT / 'pure_abi/PROCESS.json')
    pure = load(ROOT / 'pure_abi/first_regression_v1/RESULT.json')
    if process['exit_code'] != 0 or pure_process['exit_code'] != 0 or not pure['passed'] or pure['completed_cases'] != 8:
        raise ValueError('Actual preparation and pure ABI originals required')
    files = {}
    for path in sorted(ROOT.rglob('*')):
        if not path.is_file() or '__pycache__' in path.parts:
            continue
        name = path.relative_to(ROOT).as_posix()
        if name in ('PUBLICATION_FILES.json', 'HANDOFF.json'):
            continue
        if path.is_symlink():
            raise ValueError('Canonical revision originals are local regular files')
        files[name] = {k: v for k, v in pin(path).items() if k != 'path'}
    publication = save('PUBLICATION_FILES.json', {
        'schema': 'ndu.modal4.n7.publication-files.v2r1', 'files': files,
        'old_v2_preserved_elsewhere': True, 'science_or_full_N7_execution_claim': False})
    hand = {
        'schema': 'ndu.modal4.n7.revision-final-handoff.v2r1',
        'status': 'SOURCE_ONLY_DELTA_REVIEWED_FEE_ABI_PURE8_PASS', 'root': str(ROOT),
        'source_manifest': pin(ROOT / 'frozen_source/SOURCE_MANIFEST.json'),
        'executor_manifest': pin(ROOT / 'execution/EXECUTOR_MANIFEST.json'),
        'publication_files': publication, 'publication_member_count': len(files),
        'publication_member_bytes': sum(x['bytes'] for x in files.values()),
        'changed_source_members': ['PLAN.json', 'source/n7_contract.py', 'source/n7_score.py'],
        'other_source_members_byte_identical': 174, 'unchanged_executor_members': 3,
        'source_members': 177, 'executor_members': 3, 'AST_compile_only': 128,
        'source_preparation_actual': pin(ROOT / 'source_preparation_v1/PROCESS.json'),
        'source_preparation_exit_code': process['exit_code'],
        'exact_diff': pin(ROOT / 'SOURCE_DIFFS.patch'), 'revision': pin(ROOT / 'REVISION.json'),
        'scope_document': pin(ROOT / 'REVISION_ZH.md'),
        'pure8_actual_result': pin(ROOT / 'pure_abi/first_regression_v1/RESULT.json'),
        'pure8_process': pin(ROOT / 'pure_abi/PROCESS.json'), 'pure8_executions': 1,
        'pure8_scope': 'Actual saved fee public representation plus synthetic visible-count carrier; no full packet/array/N7 qualification.',
        'peer_review': pin(PEER / 'HANDOFF.json'), 'peer_checks': peer['checks'],
        'old_peer_HOLD': pin(OLD_PEER / 'HANDOFF.json'),
        'old_V2_status': 'HOLD',
        'old_V2_source_manifest_sha256': '735052e06ae5cb3217c2960542ff9998d340a84c74dfe051ff1143ff9d2c6b6d',
        'original_V2_and_stage471_V1_precheck_progress_handoff_preserved': True,
        'earlier_SOURCE_HANDOFF_pending_status_superseded_by_this_document': True,
        'actual_declared_matrix': source_hand['actual_declared_matrix'],
        'actual_frozen_four_arms': source_hand['actual_frozen_four_arms'],
        'actual_model_freeze_identity': source_hand['actual_model_freeze_identity'],
        'unchanged_dependencies': source_hand['unchanged_dependencies'],
        'fee_policy_matrix_resource_or_target_order_changes': False,
        'new_N7_scientific_STARTs': 0, 'full_N7_success_claim': False,
        'new_window_encoder_model_native_codec_or_target_calls': 0,
        'pending_actual_gates': source_hand['pending_actual_gates'],
        'new_backend_implied': False, 'root_owns_all_publication_and_scientific_STARTs': True,
    }
    actual = save('HANDOFF.json', hand)
    print(json.dumps({'handoff': actual, 'publication': publication,
        'publication_members': len(files), 'scientific_STARTs': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
