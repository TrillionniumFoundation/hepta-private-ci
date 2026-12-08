from pathlib import Path, PurePosixPath
import base64, hashlib, json, os, re, subprocess, sys, time, zlib

began = time.perf_counter_ns()
root = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v3')
base = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v2')
prior = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v4')
out = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v5')
packet = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-source-1f24adc3-20261208-v5.json.zlib')
assert not os.path.lexists(out)
packed = packet.read_bytes()
assert len(packed) == 7445 and hashlib.sha256(packed).hexdigest() == 'dee173c379e55cc59efce08ea4f91fdb12752638cd10ca049c68fbf3ce933678'
raw = zlib.decompress(packed)
assert len(raw) == 20526 and hashlib.sha256(raw).hexdigest() == '74d68dfd96f5483d73fd0c9779798f6fff68937c6e0a2af397b760dc11ffb488'
config = json.loads(raw)
assert config['source_commit'] == '1f24adc326edf6d372296a93518bea0592fce5d7'
assert config['base_source'] == '1f84a19d8abc1f614b05bfa6de9e07a39c5dd636'
prior_result = json.loads((prior / 'RESULT.json').read_bytes())
assert prior_result['intent']['source_commit'] == config['base_source']
assert prior_result['core']['returncode'] == 101 and prior_result['source_unchanged'] and prior_result['old_source_unchanged']
prior_raw = (prior / 'SOURCE-AFTER.json').read_bytes()
assert hashlib.sha256(prior_raw).hexdigest() == 'd7b2a1a975a17d96f11ba2aae6ae010bfa157dd74a1aea534fd00c4c5ac5fb3f'
expected = json.loads(prior_raw)
assert len(expected) == 10864
for name, digest in expected.items():
    assert not (root / name).is_symlink() and hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
old_raw = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-canonical-decision-gate-20261208-v1/SOURCE-AFTER.json').read_bytes()
assert hashlib.sha256(old_raw).hexdigest() == 'cf80270d593ca7ea3cd63991dadadacf59c0773d2c574f92ce31ec43a6599460'
old = json.loads(old_raw)
assert len(old) == 10812
for name, digest in old.items():
    assert hashlib.sha256((base / name).read_bytes()).hexdigest() == digest, name
assert len(config['files']) == 2
prepared, seen, additions = [], set(), 0
for item in config['files']:
    name = item['path']
    assert name.startswith('codex-rs/') and not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts
    assert name not in seen
    seen.add(name)
    if item['previous_sha256'] is None:
        assert name not in expected and not os.path.lexists(root / name)
        additions += 1
    else:
        assert expected[name] == item['previous_sha256']
    data = base64.b64decode(item['data_base64'], validate=True)
    assert len(data) == item['bytes'] and hashlib.sha256(data).hexdigest() == item['sha256']
    prepared.append((name, data, item['previous_sha256'] is None))
    expected[name] = item['sha256']
assert additions == 0 and len(expected) == 10864
out.mkdir(mode=0o700)
(out / 'SYNC-COMPLETE.json').write_bytes(raw)
(out / 'SOURCE-PRIOR.json').write_bytes(prior_raw)
for name, data, new in prepared:
    path = root / name
    assert path.parent.is_dir() and not path.is_symlink()
    with path.open('xb' if new else 'wb') as stream:
        stream.write(data)
def snapshot():
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in sorted(expected)}
before = snapshot()
assert before == expected
(out / 'SOURCE-BEFORE.json').write_text(json.dumps(before, sort_keys=True, indent=2) + '\n')
sync_ns = time.perf_counter_ns() - began
env = os.environ.copy()
env.update(PATH='/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin',
           CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true', CARGO_TERM_COLOR='never', NO_COLOR='1',
           CARGO_TARGET_DIR='/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target')
argv = ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-agentd', '-p', 'codex-hepta-memory',
        '-p', 'codex-hepta-learning-ledger', '-p', 'codex-hepta-intelligence-eval',
        '--test-threads', '2', '--retries', '0', '--success-output', 'immediate']
cli = ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-agentd', '--bin', 'hepta-learning-research',
       '--test-threads', '1', '--retries', '0', '--success-output', 'immediate']
required = prior_result['intent']['required_core_tests']
intent = {'schema': 'hepta.integrated-native-preflight-gate.v5', 'source_commit': config['source_commit'],
          'source_tree': config['source_tree'], 'base_source': config['base_source'], 'source_files': len(expected),
          'source_sync_sha256': hashlib.sha256(raw).hexdigest(), 'complete_source_preflight_and_patch_ns': sync_ns,
          'argv': argv, 'conditional_cli_argv': cli, 'required_core_tests': required,
          'production_ttl_or_budget_changed': False, 'automatic_retries': 0, 'adoption': 'NO_ADOPTION',
          'old_source_and_original_failure_evidence_untouched': True, 'independent_science_n': 0,
          'deployed_profile': 'same complete inherited native source with two explicit owner borrowing and conversion repairs',
          'previous_compile_failure': {'job': '1a256817baa-e37d-1d1f2', 'returncode': 101,
              'wall_ns': 65647537662, 'test_execution_started': False, 'original_retained': True},
          'same_warmed_source_path_after_terminal_failure': True,
          'ordinary_tool_opt_in_executed_by_this_gate': False,
          'unmerged_batch_and_later_gen3_codec_included': False,
          'test_phase': 'new frozen source before fix/fmt; actual normal and Tool runs remain separate',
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
