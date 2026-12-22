from pathlib import Path
import hashlib
import json
import os
import re
import subprocess

R = Path('/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc')
OUT = Path('/private/tmp/hepta-9c12-root-check-d01ae8c518bc-v1')
OUT.mkdir(exist_ok=False)


def need(value, message):
    if not value:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def pinned(path, digest):
    raw = path.read_bytes()
    need(sha(raw) == digest, 'identity changed: ' + str(path))
    return raw


def tree_digest(entries):
    tree = {}
    for item in entries:
        path = Path(item['path'])
        need(not path.is_absolute() and '..' not in path.parts, 'unsafe source path')
        parent = tree
        for component in path.parts[:-1]:
            parent = parent.setdefault(component, {})
            need(isinstance(parent, dict), 'file/directory collision')
        need(path.name not in parent, 'duplicate source path')
        parent[path.name] = (item['mode'], item['blob'])

    def digest(node):
        records = []
        for name, value in sorted(node.items(),
                                  key=lambda kv: kv[0].encode() + (b'/' if isinstance(kv[1], dict) else b'')):
            mode, oid = ('40000', digest(value)) if isinstance(value, dict) else value
            records.append(mode.encode() + b' ' + name.encode() + b'\0' + bytes.fromhex(oid))
        raw = b''.join(records)
        return hashlib.sha1(b'tree ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    return digest(tree)


base_raw = pinned(R / 'BASE_SOURCE_MANIFEST.json', '11a9356ee2254a8b445de2142329eebde4c285c76e77bc8605bfed14ee793a94')
tested_raw = pinned(R / 'gate-source-attempt3/FULL_SOURCE_MANIFEST.json', 'f4b94a6a96837d1497724cbc395a87f86c0ec50498dd16b4d22bcf7dcb19c6c4')
final_raw = pinned(R / 'final-source/FULL_SOURCE_MANIFEST.json', '3c2d20c1afaa2f7c7474554c47edd13123d9cb2a3bd5b9d51b1ab17064630a6e')
base, tested, final = map(json.loads, (base_raw, tested_raw, final_raw))
maps = [{x['path']: x for x in document[key]} for document, key in
        [(base, 'entries'), (tested, 'files'), (final, 'files')]]
B, T, F = maps
for document, records in [(base, base['entries']), (tested, tested['files']), (final, final['files'])]:
    need(tree_digest(records) == document['tree'], 'independent whole tree reconstruction')
    codex = [{**x, 'path': x['path'][len('codex-rs/'):]} for x in records if x['path'].startswith('codex-rs/')]
    need(tree_digest(codex) == document['codex_tree'], 'independent codex tree reconstruction')
need(len(B) == 13594 and len(T) == len(F) == 13603, 'full source counts')
need(set(T) == set(F) and set(B) <= set(F), 'source membership changed unexpectedly')
checked_bytes = 0
for name, entry in F.items():
    path = R / 'source' / name
    raw = os.readlink(path).encode() if entry['mode'] == '120000' else path.read_bytes()
    need(len(raw) == entry['bytes'] and sha(raw) == entry['sha256'] and blob(raw) == entry['blob'],
         'actual final source mismatch: ' + name)
    if entry['mode'] != '120000':
        mode = '100755' if path.stat().st_mode & 0o111 else '100644'
        need(mode == entry['mode'], 'source executable mode differs: ' + name)
    checked_bytes += len(raw)

changes = sorted(name for name in F if name not in B or F[name] != B[name])
freeze = json.loads(pinned(R / 'final-source/FREEZE.json', 'e2e457a0562cc3205ce4dba3ca69fadaa0b0a80ddcc38374d5a7be89a781b68c'))
need(changes == sorted(x['path'] for x in freeze['changed_files']) and len(changes) == 17,
     'final changes differ from exact 17-path source set')
for name in changes:
    raw = (R / 'final-source/changed-source' / name).read_bytes()
    need(sha(raw) == F[name]['sha256'], 'frozen source copy differs: ' + name)

fmt = json.loads(pinned(R / 'fmt-v1/RESULT.json', 'f946fb7353295c813a8f367da5e62d95a0f05a51b2707806e687a6fa2674bd44'))
method_path = 'codex-rs/hepta-agentd/src/shared_ridge_descendant_sources.rs'
method_before = (R / 'fix-v1/before' / method_path).read_bytes()
method_after = (R / 'fix-v1/after' / method_path).read_bytes()
old = b'rows.values().map(|row| row.training_row()).collect()'
new = b'rows.values().map(crate::shared_ridge_rows::AuthenticatedRidgeRowV1::training_row).collect()'
need(method_before.count(old) == 1 and method_after == method_before.replace(old, new),
     'Clippy change is not the single reviewed method reference')
need(sha(method_before) == T[method_path]['sha256'], 'Clippy input is not tested source')
unrelated = 'codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs'
need(F[unrelated] == T[unrelated] == B[unrelated], 'unrelated Clippy edit not restored')
need(len(fmt['generated_command_plan']) == 15 and len(fmt['mapping']) == 13,
     'formatter scope differs')
formatter = Path(fmt['rustfmt_binary'])
need(sha(formatter.read_bytes()) == fmt['rustfmt_sha256'], 'formatter changed')
config_candidates = [R / 'source/codex-rs/rustfmt.toml', R / 'source/codex-rs/.rustfmt.toml']
config = next((p for p in config_candidates if p.is_file() and sha(p.read_bytes()) == fmt['rustfmt_config_sha256']), None)
need(config is not None, 'formatter config identity missing')
reproduced = []
for entry in fmt['mapping']:
    name = entry['path']
    before = pinned(R / 'fmt-v1/before' / name, entry['before_sha256'])
    expected = pinned(R / 'fmt-v1/after' / name, entry['after_sha256'])
    need(before == method_after if name == method_path else sha(before) == T[name]['sha256'],
         'formatter input is not tested/mechanical source: ' + name)
    target = OUT / 'reformatted' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(before)
    command = [str(formatter), '--edition', '2024', '--config',
               'imports_granularity=Item,skip_children=true', '--config-path', str(config), '--', str(target)]
    result = subprocess.run(command, cwd=target.parent, capture_output=True, timeout=30)
    need(result.returncode == 0 and target.read_bytes() == expected, 'formatter replay mismatch: ' + name)
    need(sha(expected) == F[name]['sha256'], 'formatter output is not final source: ' + name)
    reproduced.append({'path': name, 'sha256': sha(expected), 'stderr': result.stderr.decode()})
formatted = {x['path'] for x in fmt['mapping']}
need({name for name in T if T[name] != F[name]} == formatted, 'unexpected tested/final difference')

job_root = Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs')
jobs = [('1a29c21bd22-d253-7e38', 100, 58, 61), ('1a29c370495-d253-7f6c', 0, 62, 62)]
case_checks = []
cases_document = json.loads(pinned(R / 'GATE_CASES_V1.json', 'e451ac5150e28b20ad8b06d26bebf505b8db52804008a31d2472786c268a4f2c'))
for index, (job_id, expected_exit, passed, ran) in enumerate(jobs):
    path = job_root / job_id
    exit_data = json.loads((path / 'exit.json').read_bytes())
    need(exit_data['exit_code'] == expected_exit and not exit_data.get('cancelled') and not exit_data.get('timed_out'),
         'actual job terminal status mismatch')
    raw = (path / 'stdout.log').read_bytes()
    text = re.sub(r'\x1b\[[0-9;]*m', '', raw.decode())
    pattern = rf'\bPASS \[\s*[\d.]+s\]\s+\(\s*\d+/{ran}\)\s+(\S+) (\S+)'
    passes = re.findall(pattern, text)
    need(len(passes) == len(set(passes)) == passed, 'actual unique PASS cases differ')
    attempt = cases_document['attempt2' if index == 0 else 'attempt3']
    need(len(attempt['cases']) == ran, 'JUnit-derived run count differs')
    if index == 1:
        need(set(passes) == {(x['classname'], x['name']) for x in attempt['cases']}, 'console/JUnit case set differs')
        need('62 tests run: 62 passed, 2 skipped' in text, 'console skip count not retained')
    case_checks.append({'job': job_id, 'exit_code': expected_exit, 'run_cases': ran,
                        'unique_passes': passed, 'stdout_sha256': sha(raw),
                        'exit_sha256': sha((path / 'exit.json').read_bytes())})

receipt = {
    'schema': 'hepta.runtime-owner.root-installation-check.v1',
    'source_tree': final['tree'], 'codex_tree': final['codex_tree'],
    'tested_tree': tested['tree'], 'source_paths_checked': len(F),
    'source_bytes_checked': checked_bytes,
    'source_manifest_sha256': sha(final_raw), 'changed_source_paths': changes,
    'independently_reconstructed_three_whole_trees_and_codex_trees': True,
    'rustfmt_reproduced': reproduced,
    'single_clippy_method_reference_verified': True,
    'unrelated_clippy_edits_restored': True,
    'actual_gate_cases': case_checks,
    'new_functional_runs': 0,
    'checker_sha256': sha(Path(__file__).read_bytes()),
}
(OUT / 'ROOT_INSTALLATION_CHECK.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({k: v for k, v in receipt.items() if k != 'rustfmt_reproduced'}, indent=2))
