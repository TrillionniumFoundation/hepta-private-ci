from pathlib import Path
import base64
import gzip
import hashlib
import io
import json
import re
import shutil
import tarfile

ROOT = Path('/home/qian-qi/.local/share/hepta-cell-audit-043f/neuron-ready-bridge-v1')
OUT = ROOT / 'publication'
OUT.mkdir(exist_ok=True)
BASE = '99e6f229866c6291dd63bb34fa30d5ffb23a5ea5'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def record(path, relative=None):
    data = path.read_bytes()
    return {'path': relative or str(path.relative_to(OUT)), 'bytes': len(data),
            'sha256': digest(data), 'git_blob': blob(data)}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


final = json.loads((ROOT / 'final_source.json').read_text())
v5 = json.loads((ROOT / 'patch-v5.json').read_text())
assert final['base'] == BASE == v5['base']
prior = {f['path']: f for f in v5['files']}
sources = []
scanned = []
for f in final['files']:
    data = base64.b64decode(f['content_base64'], validate=True)
    assert digest(data) == f['sha256']
    assert blob(data) == f['git_blob']
    assert (ROOT / 'source' / f['path']).read_bytes() == data
    assert f['as_tested_sha256'] == f['post_clippy_sha256']
    row = {k: v for k, v in f.items() if k != 'content_base64'}
    row['base_sha256'] = prior[f['path']]['base_sha256']
    sources.append(row)
    scanned.append(('final_source/' + f['path'], data))
write_json(OUT / 'SOURCE_MANIFEST.json', {
    'base': BASE, 'base_codex_tree': v5['base_codex_tree'],
    'files': sources, 'count': len(sources),
    'as_tested_payload': 'sources/patch-v5.json.gz',
    'clippy_changed_patch_files': False,
    'final_changes_after_behavior_tests': 'Repository formatter only; no behavior tests rerun.'})

payload_records = []
for n in range(1, 6):
    raw = (ROOT / f'patch-v{n}.json').read_bytes()
    document = json.loads(raw)
    assert document['base'] == BASE
    target = OUT / 'sources' / f'patch-v{n}.json.gz'
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
    row = record(target)
    row['decoded_bytes'] = len(raw)
    row['decoded_sha256'] = digest(raw)
    payload_records.append(row)
    scanned.append((f'patch-v{n}.json', raw))
    for f in document['files']:
        data = base64.b64decode(f['content_base64'], validate=True)
        assert digest(data) == f['sha256']
        scanned.append((f'patch-v{n}/' + f['path'], data))

entries = {}
for name in ['PLAN.md', 'BASE_SOURCE_MANIFEST.json', 'post_clippy_hashes.json']:
    entries[name] = (ROOT / name).read_bytes()
for n in range(1, 6):
    name = f'GATE_PLAN_V{n}.json'
    entries[name] = (ROOT / name).read_bytes()
for dirname in ['validation-v1', 'validation-v2', 'validation-v3', 'validation-v4',
                'validation-v5', 'clippy-v1', 'format-v1', 'orchestration']:
    for path in sorted((ROOT / dirname).rglob('*')):
        if path.is_file():
            entries[str(path.relative_to(ROOT))] = path.read_bytes()
junit = ROOT / 'source/codex-rs/target/nextest/local/junit.xml'
if junit.is_file():
    entries['validation-v5/junit.xml'] = junit.read_bytes()
for name, data in entries.items():
    scanned.append(('evidence/' + name, data))

commands = {name: json.loads((ROOT / name / 'command.json').read_text())
            for name in ['validation-v1', 'validation-v2', 'validation-v3',
                         'validation-v4', 'validation-v5', 'clippy-v1', 'format-v1']}
versions = [
    {'revision': 'v1', 'commands': commands['validation-v1'],
     'outcome': 'Compilation stopped before tests: ambiguous assert_eq in new neuron test import.',
     'behavior_tests_ran': False},
    {'revision': 'v2', 'commands': commands['validation-v2'],
     'outcome': '103 passed, one new assertion failed. Actual input validation correctly rejected the invalid request before the later sequence check expected by the assertion.',
     'selected': 104, 'passed': 103, 'failed': 1, 'filtered': 332,
     'test_phase_seconds': 11.645,
     'selector_note': 'Substring filter also included 31 cell_journal tests beyond the planned 73. Automatic retry of the one failure is not a distinct test.',
     'agentd_behavior_tests_ran': False},
    {'revision': 'v3', 'commands': commands['validation-v3'],
     'outcome': 'Corrected neuron assertion passed 1/1. Actual Agentd crate compilation found missing exhaustive NeuronBridge error-class arm before Agentd behavior ran.',
     'neuron': {'selected': 1, 'passed': 1, 'filtered': 435, 'test_phase_seconds': 0.018},
     'agentd_behavior_tests_ran': False},
    {'revision': 'v4', 'commands': commands['validation-v4'],
     'outcome': 'Five affected pending/reconciliation regressions passed. Agentd test compilation then found an unavailable pretty_assertions import; std::assert_eq was used without adding a dependency.',
     'neuron': {'selected': 5, 'passed': 5, 'filtered': 432, 'test_phase_seconds': 0.030},
     'agentd_behavior_tests_ran': False},
    {'revision': 'v5', 'commands': commands['validation-v5'],
     'outcome': 'All ten Agentd integration tests passed; neuron behavior unchanged from successful V4 pending scope.',
     'agentd': {'selected': 10, 'passed': 10, 'failed': 0, 'filtered': 321,
                'test_phase_seconds': 2.932},
     'neuron_rerun': False}]

validation = {
    'schema': 'hepta.neuron-owner-ready.qualification.v1',
    'base': BASE,
    'base_codex_tree': v5['base_codex_tree'],
    'status': 'Required scoped behavior gates passed; repository fix and fmt passed.',
    'source_manifest': 'SOURCE_MANIFEST.json',
    'source_payloads': payload_records,
    'source_payload_format': 'gzip JSON of complete as-tested files with per-file SHA256 and base hashes; decompress and inspect, do not blindly apply to another tree.',
    'runtime': {'host': 'rog', 'provider': 'HeptaRuntime operator native',
                'accelerator': 'CPU only', 'requested_cpu_quota_percent': 200,
                'requested_nice': 10,
                'rustc': commands['validation-v5']['rustc'],
                'cargo': commands['validation-v5']['cargo'],
                'commands_use_actual_repository_just_recipes': True},
    'revision_results': versions,
    'new_distinct_tests_in_patch': {'neuron': 7, 'agentd': 10},
    'test_count_limit': 'Do not sum runs, automatic retries or filtered tests as additional independent tests. Original #8204 nineteen tests are separate and were not rerun here.',
    'fix': commands['clippy-v1'],
    'fmt': commands['format-v1'],
    'patch_source_changed_by_clippy': False,
    'behavior_tests_after_fix_or_fmt': False,
    'witness_timing_fixture_observation': {
        'execution_before_witness_us': 7088, 'witness_cas_ns': 915342,
        'commit_wall_us': 50262,
        'scope': 'One deterministic protocol fixture on a shared native host. Intervals have different boundaries; not additive and not a benchmark.'},
    'coverage_limit': [
        'Complete real crates, scoped selectors; not a full workspace or daemon/Fleet boot.',
        'Real provider build_plan, invocation validation, RunStart preparation, actual inference adapter, journal, file witness and same publication helper called by ordinary Ready.',
        'Model outputs and final RunStart currentness closure are explicit protocol fixtures, not a deployed external inference port.',
        'No sealed evaluation/cohort provenance migration or learned-policy efficacy/RSI claim.',
        'Host must retain unresolved pending ticket; no automatic daemon reconciliation loop or serialized capability added.'
    ]}
validation['total_recorded_command_wall_seconds'] = sum(
    x['seconds'] for value in commands.values() for x in value.get('results', [])) + sum(
    commands[name]['seconds'] for name in ['clippy-v1', 'format-v1'])
write_json(OUT / 'VALIDATION.json', validation)

readme = (ROOT / 'PUBLICATION_README.md').read_text()
readme += '''\n## Artifact layout\n\n- `SOURCE_MANIFEST.json` binds the exact base, as-tested and final formatted production/test sources.\n- `VALIDATION.json` records the bounded commands and all failed and successful iterations.\n- `sources/patch-v1.json.gz` through `patch-v5.json.gz` retain the complete original as-tested source payloads, including failed versions; each decoded payload has an independent SHA256.\n- `evidence.tar.gz` contains original plans, commands, stdout/stderr, final JUnit, executed wrappers and the unrelated Clippy auto-fixes that were restored. It contains no Cargo cache or build output tree.\n- `EVIDENCE_MANIFEST.json` records each archive member before compression. `MANIFEST.json` binds every published evidence file except itself.\n\nEach compressed blob remains below the repository's 512,000-byte policy threshold.\nArchive member names are relative and regular-file-only. When inspecting an archive,\nverify its hash and member list before extracting into a new empty directory.\n'''
(OUT / 'README.md').write_text(readme)

patterns = {
    'github_token': rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})',
    'aws_access_key': rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b',
    'private_key': rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----',
    'signed_query': rb'(?:[?&](?:X-Amz-Signature|X-Goog-Signature|Signature|sig)=)[^\s"\'<>]{16,}',
    'basic_auth_url': rb'https?://[^\s/@:]{2,}:[^\s/@]{8,}@',
    'bearer_header': rb'(?i)authorization\s*[:=]\s*["\']?bearer\s+[A-Za-z0-9_.-]{20,}'
}
for name in ['README.md', 'SOURCE_MANIFEST.json', 'VALIDATION.json']:
    scanned.append(('publication/' + name, (OUT / name).read_bytes()))
hits = []
for name, data in scanned:
    for rule, pattern in patterns.items():
        if re.search(pattern, data):
            hits.append({'path': name, 'rule': rule})
scan = {'scope': 'Final 26 source files, decoded source payloads for all five revisions, all original evidence members and publication text.',
        'items_scanned': len(scanned), 'bytes_scanned_including_revision_duplicates': sum(len(b) for _, b in scanned),
        'rules': list(patterns), 'candidate_hits': hits,
        'limitation': 'Bounded credential/signed-URL pattern scan, not a proof that arbitrary sensitive information is absent.'}
write_json(OUT / 'SCAN.json', scan)
assert not hits, hits

raw_tar = io.BytesIO()
manifest_entries = []
with tarfile.open(fileobj=raw_tar, mode='w', format=tarfile.USTAR_FORMAT) as archive:
    for name, data in sorted(entries.items()):
        assert not name.startswith('/') and '..' not in Path(name).parts
        info = tarfile.TarInfo(name)
        info.size = len(data)
        info.mtime = 0
        info.mode = 0o644
        archive.addfile(info, io.BytesIO(data))
        manifest_entries.append({'path': name, 'bytes': len(data), 'sha256': digest(data)})
(OUT / 'evidence.tar.gz').write_bytes(gzip.compress(raw_tar.getvalue(), compresslevel=9, mtime=0))
write_json(OUT / 'EVIDENCE_MANIFEST.json', {'archive': record(OUT / 'evidence.tar.gz'), 'members': manifest_entries})
files = [record(p) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name != 'MANIFEST.json']
assert all(f['bytes'] <= 512000 for f in files)
write_json(OUT / 'MANIFEST.json', {'base': BASE, 'files': files})
print(json.dumps({'publication': str(OUT), 'manifest': record(OUT / 'MANIFEST.json'),
                  'files': files, 'scan': scan,
                  'command_wall_seconds': validation['total_recorded_command_wall_seconds']}, indent=2))
