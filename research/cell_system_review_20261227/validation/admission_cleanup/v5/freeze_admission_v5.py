"""Freeze a distinct candidate and check composition without compiling Rust."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import subprocess
import tarfile

ROOT = Path('/workspace/scratch/222d543d0b06')
CANDIDATE = ROOT / 'candidate-v5-admission-cleanup'
OUTPUT = ROOT / 'candidate-v5-admission-cleanup-validation'
BASE = '8427ba88565eae2e3f49c8627897ee9d9caa8e9f'
EXPECTED = {
    'codex-rs/hepta-agentd/src/intelligence_invocation_budget_tests.rs',
    'codex-rs/hepta-agentd/src/intelligence_product.rs',
    'codex-rs/hepta-agentd/src/intelligence_product_runner.rs',
    'codex-rs/hepta-agentd/src/lane_b_runtime.rs',
    'codex-rs/hepta-agentd/src/state_canonical_admission.rs',
    'codex-rs/hepta-agentd/src/lane_b_admission_cleanup.rs',
    'codex-rs/hepta-agentd/src/lane_b_admission_cleanup_tests.rs',
}


def run_git(args, index=None):
    env = os.environ.copy()
    if index is not None:
        env['GIT_INDEX_FILE'] = str(index)
    process = subprocess.run(['git', '-C', str(CANDIDATE), *args], env=env, capture_output=True, text=True)
    assert process.returncode == 0, (args, process.stdout, process.stderr)
    return {'argv': ['git', *args], 'exit_code': 0, 'stdout': process.stdout, 'stderr': process.stderr}


def meta(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


assert not OUTPUT.exists(), 'create-only validation directory'
assert run_git(['rev-parse', 'HEAD'])['stdout'].strip() == BASE
paths = run_git(['diff', '--name-only', BASE])['stdout'].splitlines()
assert set(paths) == EXPECTED
OUTPUT.mkdir()
patch = subprocess.check_output(['git', '-C', str(CANDIDATE), 'diff', '--binary', '--full-index', BASE])
patch_path = OUTPUT / 'admission-cleanup-v5-from-v4-lock.patch'
patch_path.write_bytes(patch)
peer = ROOT / 'ordinary-learning-admission-222d/plasticity-runtime-admission-from-3bb.patch'
assert meta(peer)['sha256'] == '876d4ccf19d7d18a42bb5dd7b457096c364c1d90ab91418e40e74216ad38eba2'

records = []
first = OUTPUT / 'v5-then-readiness.index'
second = OUTPUT / 'readiness-then-v5.index'
base_tree = run_git(['rev-parse', BASE + '^{tree}'])['stdout'].strip()
for index, order in [(first, [patch_path, peer]), (second, [peer, patch_path])]:
    records.append(run_git(['read-tree', BASE], index))
    for current_patch in order:
        records.append(run_git(['apply', '--cached', '--check', '--whitespace=error-all', str(current_patch)], index))
        records.append(run_git(['apply', '--cached', '--whitespace=error-all', str(current_patch)], index))
        if current_patch == patch_path and index == first:
            v5_tree = run_git(['write-tree'], index)['stdout'].strip()
    tree = run_git(['write-tree'], index)['stdout'].strip()
    if index == first:
        combined_tree = tree
    else:
        assert combined_tree == tree
    for current_patch in reversed(order):
        records.append(run_git(['apply', '--cached', '--reverse', '--check', str(current_patch)], index))
        records.append(run_git(['apply', '--cached', '--reverse', str(current_patch)], index))
    assert run_git(['write-tree'], index)['stdout'].strip() == base_tree
records.append(run_git(['diff', '--check']))
(OUTPUT / 'NUMSTAT.txt').write_text(run_git(['diff', '--numstat', BASE])['stdout'])
records.append(run_git(['add', '--', *paths]))
records.append(run_git(['diff', '--cached', '--check']))
assert run_git(['write-tree'])['stdout'].strip() == v5_tree
records.append(run_git(['commit', '-m', 'fix(agentd): close newly started runs after context admission failure']))
head = run_git(['rev-parse', 'HEAD'])['stdout'].strip()
assert run_git(['status', '--porcelain'])['stdout'] == ''
assert subprocess.check_output(['git', '-C', str(ROOT / 'provider-budget-v4-lock'), 'status', '--porcelain'], text=True) == ''
frozen = json.loads((ROOT / 'provider-budget-v4-validation/SOURCE_IDENTITY_V4_LOCK.json').read_text())
for relative, expected in frozen['files'].items():
    actual = meta(ROOT / 'provider-budget-v4-lock' / relative)
    assert actual['bytes'] == expected['bytes'] and actual['sha256'] == expected['sha256']

source_files = {relative: {key: value for key, value in meta(CANDIDATE / relative).items() if key != 'path'} for relative in paths}
archive = OUTPUT / 'admission-cleanup-v5-source.tar.gz'
with tarfile.open(archive, 'w:gz') as package:
    for relative in paths:
        package.add(CANDIDATE / relative, arcname=relative, recursive=False)
static = {
    'schema': 'hepta.cell.admission-cleanup.v5-static-checks.v1',
    'checked_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'operations': records, 'candidate_synthetic_commit': head,
    'candidate_source_tree': v5_tree, 'readiness_combined_source_tree': combined_tree,
    'v5_then_readiness_and_readiness_then_v5_equal': True,
    'both_orders_reverse_to_original_v4_lock_tree': True,
    'v4_lock_candidate_unchanged': True,
    'rust_compile_executed': False, 'rust_tests_executed': False,
    'rust_fmt_executed': False, 'clippy_executed': False,
    'network_calls': 0, 'h_calls': 0,
}
(OUTPUT / 'STATIC_CHECKS_V5.json').write_text(json.dumps(static, ensure_ascii=False, indent=2) + '\n')
identity = {
    'schema': 'hepta.cell.admission-cleanup.v5-candidate.v1',
    'source': str(CANDIDATE), 'complete_workspace': False,
    'synthetic_local_base': BASE, 'synthetic_local_commit': head,
    'required_chain': [
        '9f1ae4287ce04762858634d5551618aa94c6cfb4',
        '3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c',
        'e324ecbbbcdaa1f858e8b51f4fbd0e60a731394cef589da0d01b4f2afb71c7e0',
    ],
    'files': source_files, 'patch': meta(patch_path), 'source_archive': meta(archive),
    'readiness_patch': meta(peer), 'source_tree': v5_tree,
    'with_readiness_source_tree': combined_tree,
    'static_checks': meta(OUTPUT / 'STATIC_CHECKS_V5.json'),
    'required_new_tests': [
        'lane_b_runtime::admission_cleanup::tests::injected_budget_and_clock_errors_close_new_run_without_changing_the_error',
        'lane_b_runtime::admission_cleanup::tests::real_mixed_attachment_failure_closes_new_run_and_keeps_the_tombstone',
        'lane_b_runtime::admission_cleanup::tests::real_wall_clock_expiry_after_start_closes_new_run_before_returning_failure',
        'lane_b_runtime::admission_cleanup::tests::failed_idempotent_attempt_preserves_every_existing_run_phase_and_revision',
        'lane_b_runtime::admission_cleanup::tests::cleanup_conflict_preserves_original_error_and_the_changed_record',
        'lane_b_runtime::admission_cleanup::tests::cleanup_missing_run_preserves_original_error_and_does_not_create_a_record',
        'lane_b_runtime::admission_cleanup::tests::successful_new_and_idempotent_attachment_keep_original_receipts',
        'intelligence_product::invocation_budget::tests::real_budget_expiry_after_start_closes_an_independently_live_coordinator_run',
    ],
    'validation': {
        'source_review': 'author review complete; independent review pending',
        'git_diff_check_exit': 0, 'two_order_index_apply_and_reverse_checks_passed': True,
        'rust_compile_executed': False, 'rust_tests_executed': False,
        'rust_fmt_executed': False, 'clippy_executed': False, 'mutation_executed': False,
    },
}
(OUTPUT / 'SOURCE_IDENTITY_V5.json').write_text(json.dumps(identity, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({
    'patch': meta(patch_path), 'identity': meta(OUTPUT / 'SOURCE_IDENTITY_V5.json'),
    'source_archive': meta(archive), 'static_checks': meta(OUTPUT / 'STATIC_CHECKS_V5.json'),
    'synthetic_commit': head, 'source_tree': v5_tree,
    'combined_tree': combined_tree, 'rust_executed': False,
}, ensure_ascii=False, indent=2))
