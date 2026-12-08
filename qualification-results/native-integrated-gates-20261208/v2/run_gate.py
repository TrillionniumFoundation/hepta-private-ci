from pathlib import Path, PurePosixPath
import base64, hashlib, json, os, re, shutil, stat, subprocess, sys, time, zlib

base = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v2')
root = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v3')
prior = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-canonical-decision-gate-20261208-v1')
out = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v2')
package = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-recovery/integrated-preflight-ea3f67e-source.json.zlib').read_bytes()
assert hashlib.sha256(package).hexdigest() == '886eef5d698d38a37fecf45555ace242ede96a3045e89ea72b5252239bf82eba'
raw = zlib.decompress(package)
assert hashlib.sha256(raw).hexdigest() == '788d1894f308de99a7a13e91c5d2b1b67da1579d99dbe0d19dc78115c7d10eb2'
config = json.loads(raw)
assert config['source_commit'] == 'ea3f67e6097038d80715ee29b1d7c7343e0ad7af'
assert not os.path.lexists(root) and not os.path.lexists(out)
old_raw = (prior / 'SOURCE-AFTER.json').read_bytes()
assert hashlib.sha256(old_raw).hexdigest() == config['base_manifest_sha256']
old = json.loads(old_raw)
assert len(old) == 10812
for name, digest in old.items():
    assert not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts
    p = base / name
    assert p.is_file() and not p.is_symlink(), name
    assert hashlib.sha256(p.read_bytes()).hexdigest() == digest, name
external_python = {
    'experiments/stateful_tool_loop_v2/public_process.py',
    'experiments/stateful_tool_loop_v2/stage_planner.py',
    'experiments/stateful_tool_loop_v2/stage_planner_child.py',
    'experiments/stateful_tool_loop_v2/stage_planner_identity.py',
    'experiments/stateful_tool_loop_v2/test_stage_planner.py',
    'experiments/stateful_tool_loop_v2/test_stage_planner_child.py'}
assert {item['path'] for item in config['files'] if not item['path'].startswith('codex-rs/')} == external_python
# The inherited native crate profile has no experiments directory. External
# registered Python workers retain their own complete source identities; their
# six new consumer files are not silently claimed as this Rust gate's deployment.
assert not os.path.lexists(base / 'experiments')
prepared = []
for item in config['files']:
    name = item['path']
    if name in external_python:
        continue
    assert old.get(name) == item['previous_sha256'], name
    if item['previous_sha256'] is None:
        assert not os.path.lexists(base / name), name
    data = base64.b64decode(item['data_base64'], validate=True)
    assert len(data) == item['bytes'] and hashlib.sha256(data).hexdigest() == item['sha256']
    assert item['mode'] in (0o644, 0o755)
    prepared.append((name, data, item['mode']))
assert len(prepared) == 82
out.mkdir(mode=0o700)
(out / 'SYNC-COMPLETE.json').write_bytes(raw)
root.mkdir(mode=0o700)
copy_started = time.perf_counter_ns()
for name in sorted(old):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(base / name, target)
    target.chmod(stat.S_IMODE((base / name).stat().st_mode))
expected = dict(old)
for name, data, mode in prepared:
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    target.chmod(mode)
    expected[name] = hashlib.sha256(data).hexdigest()
copy_ns = time.perf_counter_ns() - copy_started
def snapshot():
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in sorted(expected)}
before = snapshot()
assert before == expected
assert all(hashlib.sha256((base / name).read_bytes()).hexdigest() == digest for name, digest in old.items())
(out / 'SOURCE-BEFORE.json').write_text(json.dumps(before, sort_keys=True, indent=2) + '\n')
env = os.environ.copy()
env.update(PATH='/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin',
           CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true', CARGO_TERM_COLOR='never', NO_COLOR='1',
           CARGO_TARGET_DIR='/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target')
argv = ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-agentd', '-p', 'codex-hepta-memory',
        '-p', 'codex-hepta-learning-ledger', '-p', 'codex-hepta-intelligence-eval',
        '--test-threads', '2', '--retries', '0', '--success-output', 'immediate']
cli = ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-agentd', '--bin', 'hepta-learning-research',
       '--test-threads', '1', '--retries', '0', '--success-output', 'immediate']
required = [
    'capture_hashes_retained_fd_after_declared_path_replacement',
    'retained_fd_recheck_rejects_in_place_change_without_rehashing',
    'complete_descriptive_originals_keep_bytes_and_reject_missing_or_rehashed_failed_grant',
    'rehashed_signature_link_and_duplicate_json_cannot_change_original_session',
    'ordinary_tool_root_publication_cold_reopens_complete_original_and_retains_ack',
    'complete_historical_prior_pin_matches_original_manifest_but_v1_cannot_claim_v2_lineage',
    'final_source_session_window_after_artifact_io_refuses_zero_scalar_calls',
    'final_replay_window_after_artifact_io_refuses_zero_scalar_calls',
    'actual_source_revocation_after_scalar_return_keeps_original_value',
    'fixed_program_plan_binds_complete_feature_basis_request_and_private_implementation']
intent = {'schema': 'hepta.integrated-native-preflight-gate.v2', 'source_commit': config['source_commit'],
          'source_tree': config['source_tree'], 'base_source': config['base_source'], 'source_files': len(expected),
          'source_sync_sha256': hashlib.sha256(raw).hexdigest(), 'isolated_source_copy_ns': copy_ns,
          'argv': argv, 'conditional_cli_argv': cli, 'required_core_tests': required,
          'production_ttl_or_budget_changed': False, 'automatic_retries': 0, 'adoption': 'NO_ADOPTION',
          'old_source_and_original_failure_evidence_untouched': True, 'independent_science_n': 0,
          'deployed_profile': 'complete inherited native crate profile plus all 82 changed Rust files',
          'external_python_changes_excluded_from_this_crate_gate': sorted(external_python),
          'prior_preflight_failure': {'job': '1a2565acf12-e37d-1cef8', 'compiled': False, 'tests': 0,
              'reason': 'inherited native source profile has no experiments directory; original retained'},
          'test_phase': 'new frozen source before fix/fmt; normal and Tool opt-in runs remain separate',
          'unit_fixture_compute': 'retained in complete original logs; not counted as real tasks'}
(out / 'INTENT.json').write_text(json.dumps(intent, sort_keys=True, indent=2) + '\n')
print(json.dumps({'phase': 'SOURCE_FROZEN_TEST_START', 'source': config['source_commit'], 'files': len(expected)}), flush=True)
def run(command, prefix):
    start = time.perf_counter_ns()
    with (out / (prefix + '.stdout')).open('xb') as stdout, (out / (prefix + '.stderr')).open('xb') as stderr:
        result = subprocess.run(command, cwd=root / 'codex-rs', env=env, stdout=stdout, stderr=stderr)
    elapsed = time.perf_counter_ns() - start
    log = (out / (prefix + '.stderr')).read_text(errors='replace') + (out / (prefix + '.stdout')).read_text(errors='replace')
    counts = re.findall(r'Summary[^\n]*?([0-9]+) tests run', log)
    return {'returncode': result.returncode, 'wall_ns': elapsed, 'executed_tests': int(counts[-1]) if counts else None,
            'summaries': re.findall(r'Summary[^\n]*', log),
            'required_tests': {name: any('PASS' in line and line.rstrip().endswith(name) for line in log.splitlines()) for name in required} if prefix == 'TEST' else {},
            'logs': {name: {'bytes': (out / name).stat().st_size, 'sha256': hashlib.sha256((out / name).read_bytes()).hexdigest()} for name in [prefix + '.stdout', prefix + '.stderr']}}
core = run(argv, 'TEST')
core_pass = core['returncode'] == 0 and (core['executed_tests'] or 0) >= 645 and all(core['required_tests'].values())
(out / 'CORE-RETURN.json').write_text(json.dumps(core, sort_keys=True, indent=2) + '\n')
cli_return = run(cli, 'CLI') if core_pass else None
after = snapshot()
(out / 'SOURCE-AFTER.json').write_text(json.dumps(after, sort_keys=True, indent=2) + '\n')
old_unchanged = all(hashlib.sha256((base / name).read_bytes()).hexdigest() == digest for name, digest in old.items())
passed = core_pass and cli_return is not None and cli_return['returncode'] == 0 and cli_return['executed_tests'] == 2 and before == after and old_unchanged
report = {'intent': intent, 'core': core, 'cli': cli_return, 'source_unchanged': before == after,
          'old_source_unchanged': old_unchanged, 'tests_after_fix_or_fmt': 0, 'postfix_complete': False,
          'result': 'TEST_PASS_POSTFIX_PENDING' if passed else 'FAILED_OR_MISSING_COVERAGE'}
(out / 'RESULT.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
print(json.dumps(report), flush=True)
sys.exit(0 if passed else 1)
