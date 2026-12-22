from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import time
import xml.etree.ElementTree as ET

START = time.perf_counter()
BASE = Path('/private/tmp/hepta-detached-readout-fit-d01ae8c518bc-v1')
R = BASE / 'c6-detached-readout-fit-final-v1'
SOURCE = BASE / 'source'
OUT = Path('/private/tmp/hepta-c6-root-check-d01ae8c518bc-v1')
OUT.mkdir(exist_ok=False)
JOBS = Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs')

def need(value, message):
    if not value:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

def pin(path, identity):
    raw = path.read_bytes()
    need(sha(raw) == identity, 'pin mismatch: ' + str(path))
    return raw

def tree_digest(entries):
    root = {}
    for item in entries:
        path = PurePosixPath(item['path'])
        need(not path.is_absolute() and '..' not in path.parts, 'unsafe source path')
        node = root
        for part in path.parts[:-1]:
            node = node.setdefault(part, {})
            need(isinstance(node, dict), 'file-directory collision')
        need(path.name not in node, 'duplicate source path')
        node[path.name] = (item['mode'], item['blob'])
    def digest(node):
        records = []
        for name, value in sorted(node.items(), key=lambda kv: kv[0].encode() + (b'/' if isinstance(kv[1], dict) else b'')):
            mode, oid = ('40000', digest(value)) if isinstance(value, dict) else value
            records.append(mode.encode() + b' ' + name.encode() + b'\0' + bytes.fromhex(oid))
        raw = b''.join(records)
        return hashlib.sha1(b'tree ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    return digest(root)

manifest_raw = pin(R / 'PACKAGE_MANIFEST.json', '2a0d296331dd17f6ca2f7013655f11ef76a4e460b9c43e8db5cbc267017eb401')
manifest = json.loads(manifest_raw)
members = {item['path']: item for item in manifest['files']}
need(len(members) == len(manifest['files']) == 129, 'sealed package count')
package_paths = set()
for path in R.rglob('*'):
    need(not path.is_symlink(), 'symlink in package')
    if path.is_file():
        package_paths.add(path.relative_to(R).as_posix())
need(package_paths == set(members) | {'PACKAGE_MANIFEST.json'}, 'package member set')
for name, item in members.items():
    p = PurePosixPath(name)
    need(not p.is_absolute() and '..' not in p.parts, 'unsafe package path')
    raw = pin(R / name, item['sha256'])
    need(len(raw) == item['bytes'], 'package length: ' + name)

archive = BASE / 'c6-detached-readout-fit-final-v1.tar.gz'
archive_raw = pin(archive, '5ad7b2bc9d085161f1f1d6b8fc5f5c65ce86cb29bf6a710783c0bf9b1a05685c')
need(len(archive_raw) == 5639353, 'archive length')
with tarfile.open(archive, 'r:gz') as tar:
    seen = set()
    archive_entries = tar.getmembers()
    directory_entries = 0
    layouts = set()
    allowed_directories = {'.', ''}
    for member_name in package_paths:
        allowed_directories.update(str(parent) for parent in PurePosixPath(member_name).parents)
    for entry in archive_entries:
        name = entry.name
        path = PurePosixPath(name)
        need(not path.is_absolute() and '..' not in path.parts, 'unsafe archive path')
        if path.parts and path.parts[0] == R.name:
            name = PurePosixPath(*path.parts[1:]).as_posix()
            layouts.add('package-root-prefix')
        elif entry.isfile():
            layouts.add('flat')
        if entry.isdir():
            need(name in allowed_directories, 'unexpected archive directory')
            directory_entries += 1
            continue
        need(entry.isfile(), 'unexpected nonregular C6 archive member: ' + name)
        need(name not in seen and name in package_paths, 'archive member identity')
        seen.add(name)
        raw = tar.extractfile(entry).read()
        need(raw == (R / name).read_bytes() and len(raw) == entry.size, 'archive to disk bytes')
    need(seen == package_paths and len(layouts) == 1, 'complete consistent archive coverage')

source_documents = []
for name in ['C345_PARENT_FULL_SOURCE_MANIFEST.json', 'BASELINE_FULL_SOURCE_MANIFEST.json',
             'gate-attempt1/FULL_SOURCE_MANIFEST.json', 'gate-attempt2/FULL_SOURCE_MANIFEST.json',
             'final-source-v1/FULL_SOURCE_MANIFEST.json']:
    raw = pin(R / name, members[name]['sha256'])
    document = json.loads(raw)
    entries = document['files']
    need(tree_digest(entries) == document['tree'], 'whole tree: ' + name)
    codex = [{**x, 'path': x['path'][9:]} for x in entries if x['path'].startswith('codex-rs/')]
    need(tree_digest(codex) == document['codex_tree'], 'codex tree: ' + name)
    source_documents.append(document)
maps = [{x['path']: x for x in d['files']} for d in source_documents]
C, B, T1, T2, F = maps
need(len(C) == len(B) == 13630 and len(T1) == len(T2) == len(F) == 13632, 'source path counts')
need(set(C) == set(B) and set(B) <= set(T1) and set(T1) == set(T2) == set(F), 'source membership')
assembly = json.loads((R / 'SOURCE_ASSEMBLY_V1.json').read_bytes())
need({name for name in B if B[name] != C[name]} == {x['path'] for x in assembly['dependency_files']}, 'five dependency overlay')
for item in assembly['dependency_files']:
    need(C[item['path']]['sha256'] == item['before_sha256'] and B[item['path']]['sha256'] == item['after_sha256'], 'dependency bytes')
fixture_path = 'codex-rs/hepta-agentd/tests/support/shared_ridge_detached_fit.rs'
need([name for name in T1 if T1[name] != T2[name]] == [fixture_path], 'V1/V2 fixture-only repair')
freeze = json.loads((R / 'final-source-v1/FREEZE.json').read_bytes())
changed = sorted(name for name in F if name not in B or F[name] != B[name])
need(changed == sorted(x['path'] for x in freeze['changed_files']) and len(changed) == 8, 'eight changed sources')
need(source_documents[-1]['tree'] == freeze['tree'] and source_documents[-1]['codex_tree'] == freeze['codex_tree'], 'final freeze tree')
need(freeze['codex_tree'] == '41ad1330a70f779c4076d122af4e04ab439872fb', 'expected final code tree')
checked_bytes = 0
for name, item in F.items():
    path = SOURCE / name
    raw = os.readlink(path).encode() if item['mode'] == '120000' else path.read_bytes()
    need(len(raw) == item['bytes'] and sha(raw) == item['sha256'] and blob(raw) == item['blob'], 'actual full source: ' + name)
    if item['mode'] != '120000':
        need(('100755' if path.stat().st_mode & 0o111 else '100644') == item['mode'], 'actual source mode')
    checked_bytes += len(raw)
need(checked_bytes == 216286214, 'full source byte count')
for name in changed:
    need((R / 'final-source-v1/after' / name).read_bytes() == (SOURCE / name).read_bytes(), 'after bytes')
    if name in B:
        pin(R / 'final-source-v1/before' / name, B[name]['sha256'])
for label, mapping in [('candidate-v1', T1), ('candidate-v2', T2)]:
    candidate = json.loads((R / label / 'MANIFEST.json').read_bytes())
    need({x['path'] for x in candidate['files']} == set(changed), 'candidate scope')
    for item in candidate['files']:
        pin(R / label / 'source' / item['path'], mapping[item['path']]['sha256'])

publication = 'codex-rs/hepta-agentd/src/shared_ridge_readout_publication.rs'
before = (R / 'candidate-v2/source' / publication).read_bytes()
expected = before.replace(b'Err(RidgeReadoutErrorV1::Pending.into())', b'Err(RidgeReadoutErrorV1::Pending)').replace(
    b'Err(RidgeReadoutErrorV1::Conflict.into())', b'Err(RidgeReadoutErrorV1::Conflict)')
need(expected == (R / 'fmt-attempt1/before' / publication).read_bytes() == (SOURCE / publication).read_bytes(), 'two exact identity conversion removals')
before = (R / 'candidate-v2/source' / fixture_path).read_bytes()
commented = (R / 'fmt-attempt1/before' / fixture_path).read_bytes()
labels = re.compile(rb'/\*[A-Za-z_][A-Za-z_0-9]*\*/ ?')
need(labels.sub(b'', before) == labels.sub(b'', commented), 'argument-label-only change')
unrelated = 'codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs'
need(B[unrelated] == T1[unrelated] == T2[unrelated] == F[unrelated], 'unrelated Clippy change reverted')
formatter = Path('/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin/rustfmt')
config = SOURCE / 'codex-rs/rustfmt.toml'
if not config.is_file():
    config = SOURCE / 'codex-rs/.rustfmt.toml'
need(config.is_file(), 'rustfmt config')
fmt = json.loads((R / 'fmt-attempt1/RESULT.json').read_bytes())
need(len(fmt['changes']) == 2, 'two formatter transformations')
reformats = []
for item in fmt['changes']:
    name = item['path']
    raw = pin(R / 'fmt-attempt1/before' / name, item['before_sha256'])
    target = OUT / 'reformatted' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    result = subprocess.run([str(formatter), '--edition', '2024', '--config', 'imports_granularity=Item,skip_children=true',
        '--config-path', str(config), '--', str(target)], capture_output=True, timeout=30)
    need(result.returncode == 0 and target.read_bytes() == (SOURCE / name).read_bytes(), 'actual formatter reproduction: ' + name)
    reformats.append({'path': name, 'sha256': sha(target.read_bytes()), 'stderr': result.stderr.decode()})
need({name for name in T2 if T2[name] != F[name]} == {publication, fixture_path, 'codex-rs/hepta-agentd/src/shared_ridge_readout_detached.rs'}, 'mechanical final delta scope')

def run(args, cwd=None):
    r = subprocess.run(args, cwd=cwd, capture_output=True, timeout=90)
    need(r.returncode == 0, repr((args, r.returncode, r.stderr.decode(errors='replace'))))
    return r

patch_checks = []
for label, names in [('complete', ['INSTALL.patch']), ('two-stage', ['stage1-production.patch', 'stage2-tests.patch'])]:
    work = OUT / ('apply-' + label)
    shutil.copytree(R / 'final-source-v1/before', work)
    for name in names:
        patch = R / 'final-source-v1' / name
        run(['/usr/bin/git', 'apply', '--check', str(patch)], work)
        run(['/usr/bin/git', 'apply', str(patch)], work)
    for name in changed:
        need((work / name).read_bytes() == (SOURCE / name).read_bytes(), 'independently applied patch bytes')
    patch_checks.append(label)

ledger = json.loads((R / 'CASE_LEDGER_DERIVED_FROM_LOG_V1.json').read_bytes())
need(ledger['schema'] == 'hepta.c6.case-ledger.DERIVED_FROM_LOG.v1' and ledger['single_run_85_pass_claim'] is False, 'derived provenance label')
case_runs = []
pattern = re.compile(r'^\s*(?:TRY\s+(\d+)\s+)?(PASS|FAIL)\s+\[\s*([0-9.]+)s\]\s+\([^)]*\)\s+(\S+)\s+(\S+)\s*$')
for index, (label, job, expected_exit, expected_count, expected_pass, expected_skip) in enumerate([
    ('gate-attempt1', '1a29c9ae7c6-d253-8926', 100, 85, 84, 4),
    ('gate-attempt2', '1a29caafb19-d253-8a44', 0, 1, 1, 88),
]):
    folder = R / label
    start = json.loads((folder / 'START.json').read_bytes())
    result = json.loads((folder / 'RESULT.json').read_bytes())
    raw = pin(folder / 'gate.log', result['log_sha256'])
    need(not result['source_changes'] and result['exit_code'] == expected_exit, 'actual gate source/exit')
    need(start['manifest_sha256'] == sha((folder / 'FULL_SOURCE_MANIFEST.json').read_bytes()) == result['source_manifest_sha256'], 'test source manifest binding')
    need(start['tree'] == source_documents[index + 2]['tree'], 'test tree binding')
    clean = re.sub(r'\x1b\[[0-9;]*m', '', raw.decode())
    attempts = {}
    for number, line in enumerate(clean.splitlines(), 1):
        match = pattern.fullmatch(line)
        if match:
            attempt, outcome, seconds, binary, name = match.groups()
            key = (binary, name, int(attempt or 1))
            data = {'outcome': outcome, 'seconds': seconds}
            need(key not in attempts or attempts[key] == data, 'repeated summary conflict')
            attempts[key] = data
    latest = {}
    for key, value in sorted(attempts.items()):
        latest[key[:2]] = value
    need(len(latest) == expected_count and sum(x['outcome'] == 'PASS' for x in latest.values()) == expected_pass, 'independent actual case counts')
    need(re.search(r'Summary\s+\[[^]]+\]\s+' + str(expected_count) + r' tests? run: ' + str(expected_pass) + r' passed', clean), 'actual summary')
    need(str(expected_skip) + ' skipped' in clean, 'actual skipped count')
    run_id = re.search(r'Nextest run ID ([0-9a-f-]+)', clean).group(1)
    parsed = ledger['gate1' if index == 0 else 'gate2']
    need(parsed['run_id'] == run_id and len(parsed['attempts']) == len(attempts), 'derived ledger actual run')
    need({(x['binary'], x['name'], x['attempt']): {'outcome': x['outcome'], 'seconds': x['seconds']} for x in parsed['attempts']} == attempts, 'derived ledger full attempt set')
    exit_raw = (JOBS / job / 'exit.json').read_bytes()
    status = json.loads(exit_raw)
    need(status['exit_code'] == expected_exit and not status.get('timed_out') and not status.get('cancelled'), 'runtime gate authority')
    worker = (JOBS / job / 'stdout.log').read_bytes()
    need(any(json.loads(line) == result for line in worker.splitlines() if line.startswith(b'{') and line.endswith(b'}')), 'worker result linkage')
    case_runs.append({'job': job, 'run_id': run_id, 'exit_code': expected_exit, 'distinct_cases': expected_count,
        'passed': expected_pass, 'reported_skipped': expected_skip, 'attempts': len(attempts),
        'log_sha256': sha(raw), 'worker_stdout_sha256': sha(worker), 'exit_sha256': sha(exit_raw),
        'latest': {' '.join(k): v for k, v in latest.items()}})
first_failed = {name for name, value in case_runs[0]['latest'].items() if value['outcome'] == 'FAIL'}
need(first_failed == set(case_runs[1]['latest']) and case_runs[0]['attempts'] == 86, 'one failed case and two failed attempts')
union = {**case_runs[0]['latest'], **case_runs[1]['latest']}
need(len(union) == 85 and all(x['outcome'] == 'PASS' for x in union.values()), 'last observed qualification union')
xml_raw = (R / 'gate-attempt2/native-junit.xml').read_bytes()
xml = ET.fromstring(xml_raw)
cases = xml.findall('.//testcase')
need(len(cases) == 1 and xml.attrib['uuid'] == case_runs[1]['run_id'], 'second native XML identity')
need(cases[0].attrib['classname'] + ' ' + cases[0].attrib['name'] in first_failed, 'second native case')
need(not cases[0].findall('failure') and not cases[0].findall('error'), 'second native pass')
need(not (R / 'gate-attempt1/native-junit.xml').exists(), 'first native JUnit is unavailable')
other_authority = []
for label, job in [('fix-attempt1', '1a29cb4cf06-d253-8b1c'), ('fmt-attempt1', '1a29cbab610-d253-8ba0')]:
    result = json.loads((R / label / 'RESULT.json').read_bytes())
    raw = (JOBS / job / 'exit.json').read_bytes()
    status = json.loads(raw)
    need(status['exit_code'] == result['exit_code'] == 0 and not status.get('timed_out') and not status.get('cancelled'), 'postprocess actual exit')
    other_authority.append({'job': job, 'exit_code': 0, 'exit_sha256': sha(raw)})
links = []
for name in ['README.md', 'C6_DETACHED_FIT_REPORT_20261221_ZH.md']:
    for target in re.findall(r'\]\(([^)]+)\)', (R / name).read_text()):
        if '://' in target or target.startswith('#'):
            continue
        relative = target.split('#')[0]
        need(relative in package_paths, 'report link missing: ' + target)
        links.append(relative)
receipt = {'schema': 'hepta.c6.root-final-check.v1', 'package_manifest_sha256': sha(manifest_raw),
    'archive_sha256': sha(archive_raw), 'archive_regular_files': len(seen), 'archive_total_entries': len(archive_entries), 'archive_directories': directory_entries, 'archive_layout': sorted(layouts), 'exact_tar_to_disk_bytes': True,
    'independently_reconstructed_source_trees': len(source_documents), 'source_count': len(F), 'source_bytes': checked_bytes,
    'source_tree': freeze['tree'], 'codex_tree': freeze['codex_tree'], 'changed_source_paths': changed,
    'V1_V2_production_byte_identical': True, 'V1_V2_only_changed_test': fixture_path,
    'exact_identity_into_removals': 2, 'test_argument_comment_change_only': True, 'unrelated_clippy_reverted': True,
    'rustfmt_sha256': sha(formatter.read_bytes()), 'rustfmt_config_sha256': sha(config.read_bytes()), 'actual_formatter_reproductions': reformats,
    'independent_patch_application': patch_checks, 'gate_cases': case_runs, 'distinct_last_passed_cases': len(union),
    'single_run_85_pass_claim': False, 'gate1_native_junit_available': False, 'gate2_native_junit_sha256': sha(xml_raw),
    'other_authority': other_authority, 'local_links_checked': len(links), 'functional_reruns': 0,
    'model_or_training_runs': 0, 'checker_sha256': sha(Path(__file__).read_bytes()), 'wall_seconds': time.perf_counter() - START}
(OUT / 'ROOT_C6_FINAL_CHECK.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({k: v for k, v in receipt.items() if k not in ['gate_cases', 'actual_formatter_reproductions']}, indent=2))
