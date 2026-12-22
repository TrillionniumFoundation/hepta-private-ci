from pathlib import Path, PurePosixPath
import hashlib, json, os, re, subprocess, tarfile

R = Path('/private/tmp/hepta-dependency-maintenance-d01ae8c518bc-v1')
P = R / 'final-delivery-v1'
OUT = Path('/private/tmp/hepta-dependencies-root-check-d01ae8c518bc-v1')
OUT.mkdir(exist_ok=False)
PUB = Path('/private/tmp/hepta-trace-publish-d01ae8c518bc')
env = dict(os.environ, GIT_DIR=str(PUB / 'repo.git'), GIT_NO_LAZY_FETCH='1',
    GIT_ALTERNATE_OBJECT_DIRECTORIES='/private/tmp/hepta-source-closure-deps-d01ae8c518bc/repo.git/objects')

def need(value, message):
    if not value:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

def pinned(path, identity):
    raw = path.read_bytes()
    need(sha(raw) == identity, 'identity changed: ' + str(path))
    return raw

def git_show(ref, name):
    result = subprocess.run(['/usr/bin/git', 'show', ref + ':' + name], env=env, capture_output=True, timeout=60)
    need(result.returncode == 0, 'missing fixed Git object: ' + name)
    return result.stdout

manifest_raw = pinned(P / 'PACKAGE_MANIFEST.json', '24d9c64cf58e2e5d91335a0cd281999e05d195855a13b22d496233ebf3cc9bd2')
manifest = json.loads(manifest_raw)
need(len(manifest['files']) == 153, 'package count')
expected = {x['path']: x for x in manifest['files']}
need(len(expected) == 153, 'duplicate package path')
expected['PACKAGE_MANIFEST.json'] = {'bytes': len(manifest_raw), 'sha256': sha(manifest_raw)}
archive = R / 'hepta-dependency-maintenance-final-d01ae8c518bc-v1.tar.gz'
archive_raw = pinned(archive, 'b9eaf64127b62b2eb3d580833a881ad10b80c2901318ab8704d5b076edb3e364')
need(len(archive_raw) == 1387227, 'archive size')
seen = set()
with tarfile.open(archive, 'r:gz') as tar:
    for member in tar.getmembers():
        path = PurePosixPath(member.name)
        need(not path.is_absolute() and '..' not in path.parts and path.parts[0] == 'final-delivery-v1', 'archive path')
        if member.isdir():
            continue
        need(member.isfile() and not member.issym() and not member.islnk(), 'nonregular archive member')
        name = '/'.join(path.parts[1:])
        need(name in expected and name not in seen, 'unexpected archive member')
        data = tar.extractfile(member).read()
        need(len(data) == expected[name]['bytes'] and sha(data) == expected[name]['sha256'], 'archive member identity')
        need((P / name).read_bytes() == data and not (P / name).is_symlink(), 'archive/disk mismatch')
        seen.add(name)
need(seen == set(expected), 'incomplete archive')

source = json.loads(pinned(P / 'SOURCE_MANIFEST.json', '95786dfcb6405a06e74fef83c5a3e78bfd9da5f212db4381d5ff208a50c98f49'))
names = {x['path'] for x in source['files']}
need(names == {'MODULE.bazel.lock', 'codex-rs/Cargo.toml', 'codex-rs/Cargo.lock', 'package.json', 'pnpm-lock.yaml'}, 'source scope')
application = OUT / 'isolated-apply'
application.mkdir()
for item in source['files']:
    name = item['path']
    for side in ['before', 'after']:
        data = pinned(P / side / name, item[side]['sha256'])
        need(len(data) == item[side]['bytes'] and blob(data) == item[side]['git_blob'], 'source identity: ' + name)
    need(git_show('249acc029a2519d4f7a28aeeea83adc916b5efea', name) == (P / 'before' / name).read_bytes(), 'published C345 baseline differs')
    need((R / 'source' / name).read_bytes() == (P / 'after' / name).read_bytes(), 'sealed source changed')
    target = application / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((P / 'before' / name).read_bytes())
patch = pinned(P / 'dependency-maintenance.patch', 'aed932c8abde887f1b2584812f4ac83918e2e1972677b54f641975378307d0a3')
apply_env = {k: v for k, v in os.environ.items() if k not in ['GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE']}
for args in [['apply', '--check'], ['apply']]:
    result = subprocess.run(['/usr/bin/git'] + args, cwd=application, env=apply_env, input=patch, capture_output=True, timeout=60)
    need(result.returncode == 0, 'isolated patch application: ' + result.stderr.decode())
for name in names:
    need((application / name).read_bytes() == (P / 'after' / name).read_bytes(), 'applied bytes differ')

cargo_before = (P / 'before/codex-rs/Cargo.toml').read_bytes()
cargo_after = (P / 'after/codex-rs/Cargo.toml').read_bytes()
line = re.findall(rb'(?m)^gix = .*$', cargo_before)
need(len(line) == 1 and b'"0.83.0"' in line[0] and b'default-features = false' in line[0] and b'features = ["sha1"]' in line[0], 'gix manifest line')
need(cargo_after == cargo_before.replace(line[0], line[0].replace(b'"0.83.0"', b'"0.90.0"')), 'unrelated Cargo change')
package_before = json.loads((P / 'before/package.json').read_bytes())
package_after = json.loads((P / 'after/package.json').read_bytes())
need(package_before['resolutions']['semver'] == '^7.7.1' and package_after['resolutions']['semver'] == '^7.8.6', 'semver override')
package_before['resolutions']['semver'] = '^7.8.6'
need(package_before == package_after, 'other package.json values changed')
bazel_before = json.loads((P / 'before/MODULE.bazel.lock').read_bytes())
bazel_after = json.loads((P / 'after/MODULE.bazel.lock').read_bytes())
fact_key = '@@rules_rs+//rs:extensions.bzl%crate'
old_facts = bazel_before['facts'].pop(fact_key)
new_facts = bazel_after['facts'].pop(fact_key)
need(bazel_before == bazel_after, 'Bazel change outside Cargo crate facts')
added_facts, removed_facts = sorted(set(new_facts)-set(old_facts)), sorted(set(old_facts)-set(new_facts))
need(len(added_facts) == 47 and len(removed_facts) == 59, 'Bazel fact counts')
need(all(old_facts[k] == new_facts[k] for k in set(old_facts)&set(new_facts)), 'unreported in-place fact mutation')
reference = json.loads((P / 'evidence/takeover-v1/SAME_VERSION_EDGE_MANIFEST_REVIEW_V2.json').read_bytes())
need(len(reference['records']) == 13 and not reference['missing_sections'], 'edge review scope')
for record in reference['records']:
    path = P / 'reference-manifests' / (record['name']+'-'+record['version']) / 'Cargo.toml'
    data = pinned(path, record['sha256']).decode()
    need(all(section in data for section in record['sections']), 'requirement section differs')

inputs = json.loads((P / 'evidence/takeover-v1/FINAL_COMBINED_DEPENDENCY_INPUTS_V1.json').read_bytes())
need(len(inputs['entries']) == 239, 'dependency input count')
different = []
for item in inputs['entries']:
    name = item['path']
    data = (R / 'source' / name).read_bytes()
    need(len(data) == item['bytes'] and sha(data) == item['sha256'] and blob(data) == item['actual_git_blob'], 'current dependency input differs')
    if item['actual_git_blob'] != item['expected_git_blob']:
        different.append(name)
need(sorted(different) == sorted(inputs['intentional_differences']) == ['codex-rs/Cargo.lock', 'codex-rs/Cargo.toml'], 'dependency input differences')
context = json.loads((P / 'TESTED_SOURCE_CONTEXT.json').read_bytes())
for item in context['files']:
    data = (P / 'tested-source' / item['path']).read_bytes()
    need(sha(data) == item['sha256'] and blob(data) == item['git_blob'] and git_show(source['apply_base'], item['path']) == data, 'tested consumer source differs')
need(len(context['files']) == 24, 'consumer context count')
jobs = Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs')
qualification = json.loads((P / 'QUALIFICATION_LEDGER.json').read_bytes())
case_checks = []
for test, filename, receipt_name in zip(qualification['tests'], ['git-utils-gate-v2.log', 'yaml-wrapper-gate-v1.log'], ['GIT_UTILS_GATE_V2.json', 'YAML_WRAPPER_GATE_V1.json']):
    status = json.loads((jobs / test['job_id'] / 'exit.json').read_bytes())
    need(status['exit_code'] == 0 and not status.get('cancelled') and not status.get('timed_out'), 'test authority')
    log = pinned(P / 'evidence/takeover-v1' / filename, test['original_log_sha256'])
    text = re.sub(r'\x1b\[[0-9;]*m', '', log.decode())
    actual = re.findall(r'\bPASS\s+\[[^\]]+\]\s+(?:\(\s*\d+\s*/\s*\d+\)\s+)?(\S+\s+\S+)', text)
    declared = [re.sub(r'^\(\s*\d+\s*/\s*\d+\)\s+', '', x) for x in test['observed_pass_cases']]
    need(len(actual) == len(set(actual)) == test['pass_count'] and set(actual) == set(declared), 'complete console PASS set')
    need(test['runner_summary'] in text, 'default skip summary')
    receipt = json.loads((P / 'evidence/takeover-v1' / receipt_name).read_bytes())
    need(receipt['source_before'] == receipt['source_after'], 'tested source changed')
    case_checks.append({'job': test['job_id'], 'passes': len(actual), 'default_skipped': test['default_skip_count'],
                        'log_sha256': sha(log), 'source_pins': len(receipt['source_before']), 'cases': sorted(actual)})
yaml_receipt = json.loads((P / 'evidence/takeover-v1/YAML_WRAPPER_GATE_V1.json').read_bytes())
need(len(yaml_receipt['source_after']) == 630, 'YAML source count')
for name, item in yaml_receipt['source_after'].items():
    data = (R / 'source' / name).read_bytes()
    need(len(data) == item['bytes'] and sha(data) == item['sha256'], 'YAML source differs')
other = []
for job, expected_exit in [('1a29c3ccd60-d253-7fe2', 1), ('1a29c47c851-d253-80d4', 101), ('1a29c49097f-d253-80ed', 1), ('1a29c5ee02c-d253-82f7', 0), ('1a29c6f5790-d253-84d7', 0), ('1a29c6febe7-d253-84f0', 0), ('1a29c43383a-d253-8072', 0), ('1a29c8245e3-d253-86a6', 0)]:
    raw_status = (jobs / job / 'exit.json').read_bytes()
    status = json.loads(raw_status)
    need(status['exit_code'] == expected_exit and not status.get('cancelled') and not status.get('timed_out'), 'other authority: ' + job)
    other.append({'job': job, 'exit_code': expected_exit, 'exit_sha256': sha(raw_status)})
bazel = json.loads((P / 'evidence/takeover-v1/BAZEL_LOCK_UPDATE_V2.json').read_bytes())
need(bazel['exit_code'] == 0 and bazel['source_before'] == bazel['source_after'] and bazel['non_output_inputs_unchanged'], 'final Bazel input/result')
final_lock = next(x['after']['sha256'] for x in source['files'] if x['path'] == 'codex-rs/Cargo.lock')
need(bazel['source_after']['codex-rs/Cargo.lock']['sha256'] == final_lock, 'final Bazel Cargo identity')
need(sha((R / 'source/codex-rs/hepta-agentd/Cargo.toml').read_bytes()) == source['c1_agentd_manifest_sha256'], 'C1 Agentd manifest')
lock = (P / 'after/codex-rs/Cargo.lock').read_text()
agentd = next(x for x in lock.split('[[package]]') if '\nname = "codex-hepta-agentd"\n' in x)
need(' "tracing-subscriber",\n' in agentd, 'C1 lock dev edge')
report = {'schema': 'hepta.dependencies.root-check.v1', 'archive_sha256': sha(archive_raw),
    'package_members': len(seen), 'package_manifest_sha256': sha(manifest_raw), 'exact_archive_to_disk_bytes': True,
    'five_path_isolated_apply_matches': True, 'published_c345_baseline_matches': True,
    'source_manifest_sha256': sha((P / 'SOURCE_MANIFEST.json').read_bytes()),
    'dependency_inputs_checked': 239, 'consumer_files_checked': 24, 'yaml_source_files_checked': 630,
    'gix_only_root_cargo_change': True, 'semver_only_package_resolution_change': True,
    'c1_tracing_subscriber_edge_preserved': True, 'same_version_edge_manifests_checked': 13,
    'bazel_added_facts': added_facts, 'bazel_removed_facts': removed_facts,
    'actual_test_cases': case_checks, 'other_job_statuses': other, 'new_functional_runs': 0,
    'native_windows_or_linux_qualified': False,
    'online_update_original_job_now_located': '1a29c3ccd60-d253-7fe2',
    'checker_sha256': sha(Path(__file__).read_bytes())}
(OUT / 'ROOT_DEPENDENCY_CHECK.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if k not in ['actual_test_cases', 'bazel_added_facts', 'bazel_removed_facts']}, indent=2))
print(json.dumps({'report_sha256': sha((OUT / 'ROOT_DEPENDENCY_CHECK.json').read_bytes())}))
