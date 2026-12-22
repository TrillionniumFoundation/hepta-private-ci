from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET

R = Path('/private/tmp/hepta-ridge-descendant-combination-d01ae8c518bc')
OUT = Path('/private/tmp/hepta-c345-root-check-d01ae8c518bc-v2')
OUT.mkdir(exist_ok=False)


def need(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def pinned(path, digest):
    raw = path.read_bytes()
    need(sha(raw) == digest, 'identity changed: ' + str(path))
    return raw


def tree_digest(entries):
    root = {}
    for item in entries:
        path = Path(item['path'])
        need(not path.is_absolute() and '..' not in path.parts, 'unsafe manifest path')
        node = root
        for component in path.parts[:-1]:
            node = node.setdefault(component, {})
            need(isinstance(node, dict), 'file/directory collision')
        need(path.name not in node, 'duplicate manifest path')
        node[path.name] = (item['mode'], item['blob'])

    def digest(node):
        records = []
        for name, value in sorted(node.items(), key=lambda kv: kv[0].encode() + (b'/' if isinstance(kv[1], dict) else b'')):
            mode, oid = ('40000', digest(value)) if isinstance(value, dict) else value
            records.append(mode.encode() + b' ' + name.encode() + b'\0' + bytes.fromhex(oid))
        raw = b''.join(records)
        return hashlib.sha1(b'tree ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    return digest(root)


pins = [
    ('BASE_SOURCE_MANIFEST.json', '3c2d20c1afaa2f7c7474554c47edd13123d9cb2a3bd5b9d51b1ab17064630a6e'),
    ('gate-source-libs-attempt1/FULL_SOURCE_MANIFEST.json', '4afd903d9a4fe81bc3940e67fa71a849c2be770da0b66883e6356ed2c03f4cb4'),
    ('gate-source-agentd-attempt1/FULL_SOURCE_MANIFEST.json', '1f374c7c4fe0f8d179d82ffba006b4ae40d561e0ab8d45df3891700e74853acd'),
    ('postprocess/fix-v1/FULL_SOURCE_MANIFEST.json', '1096231a6a21359cec7c749f5d30712505808b9a25e01670477b9f4c5e35f6bc'),
    ('final-source/FULL_SOURCE_MANIFEST.json', 'd8af1ffa67749e6ab24ba70386674119da2b2b1763e9c7cf82dc20f5ec02acea'),
]
documents = [json.loads(pinned(R / path, identity)) for path, identity in pins]
maps = [{entry['path']: entry for entry in document['files']} for document in documents]
B, L, T, X, F = maps
for document in documents:
    records = document['files']
    need(tree_digest(records) == document['tree'], 'independent whole tree reconstruction')
    codex = [{**item, 'path': item['path'][9:]} for item in records if item['path'].startswith('codex-rs/')]
    need(tree_digest(codex) == document['codex_tree'], 'independent codex tree reconstruction')
need(len(B) == 13603 and len(L) == 13624 and len(T) == len(X) == len(F) == 13630, 'source counts')
need(set(B) <= set(L) <= set(T) and set(T) == set(X) == set(F), 'source path membership')
library_to_agentd = sorted(name for name in T if name not in L or T[name] != L[name])
need(all(name.startswith('codex-rs/hepta-agentd/') for name in library_to_agentd),
     'library inputs changed after the successful library gate')

checked_bytes = 0
for name, item in F.items():
    path = R / 'source' / name
    raw = os.readlink(path).encode() if item['mode'] == '120000' else path.read_bytes()
    need(len(raw) == item['bytes'] and sha(raw) == item['sha256'] and blob(raw) == item['blob'],
         'actual source bytes differ: ' + name)
    if item['mode'] != '120000':
        need(('100755' if path.stat().st_mode & 0o111 else '100644') == item['mode'], 'mode differs: ' + name)
    checked_bytes += len(raw)
freeze = json.loads(pinned(R / 'final-source/FREEZE.json', '67bfdc0022b6369e88fa21fcbc3ed54da1c844a3e61977618e49183fbc00d34f'))
changes = sorted(name for name in F if name not in B or B[name] != F[name])
need(changes == sorted(item['path'] for item in freeze['changed_files']) and len(changes) == 41, 'final 41-path scope')
need(freeze['tree'] == documents[-1]['tree'] and freeze['codex_tree'] == documents[-1]['codex_tree'], 'freeze tree identity')
for name in changes:
    pinned(R / 'final-source/changed-source' / name, F[name]['sha256'])
patch = pinned(R / 'final-source/combined-source.patch', 'b37f30a2aa74b456b9e72efe1f6ad7eed6df0422daa5cf7006931b401668cbf0')
need(len(patch) == 294154, 'patch size')

fix = json.loads(pinned(R / 'postprocess/fix-v1/RESULT.json', 'b30734817d6ad19213f6619ea5ff55630e90062831ebf1fd8f662b36597754c4'))
reviewed_removals = {
    'codex-rs/hepta-agentd/tests/support/shared_ridge_readout_artifact_v3.rs': [
        (b'use codex_hepta_learning_artifacts::*;\n', b''),
        (b'use codex_hepta_learning_ledger::*;\n', b''),
    ],
    'codex-rs/hepta-agentd/tests/support/shared_ridge_registered_adoption.rs': [
        (b'RegisteredRidgeReadoutErrorV1, RegisteredRidgeReadoutOwnerV1,', b'RegisteredRidgeReadoutErrorV1,'),
    ],
}
need(len(fix['changes']) == 3 and fix['retained_changes'] == 2 and fix['reverted_unrelated_changes'] == 1,
     'scoped Clippy result scope')
for name, replacements in reviewed_removals.items():
    before = pinned(R / 'postprocess/fix-v1/before' / name, T[name]['sha256'])
    after = pinned(R / 'postprocess/fix-v1/after-retained' / name, X[name]['sha256'])
    expected = before
    for old, new in replacements:
        need(expected.count(old) == 1, 'unexpected import removal count: ' + name)
        expected = expected.replace(old, new)
    need(after == expected, 'change beyond the three reviewed unused imports: ' + name)
need({name for name in T if T[name] != X[name]} == set(reviewed_removals), 'unexpected retained Clippy change')
unrelated = 'codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs'
need(B[unrelated] == T[unrelated] == X[unrelated] == F[unrelated], 'unrelated edit not restored')

fmt = json.loads(pinned(R / 'postprocess/fmt-v1/RESULT.json', 'f2ccb90fdcdfa54a0535786116c8fce782e9ce35968e380cf09d3df9206e0545'))
formatter = Path(fmt['rustfmt_path'])
pinned(formatter, fmt['rustfmt_binary_sha256'])
need(sorted(fmt['selected_paths']) == changes and len(fmt['actual_formatter_commands']) == 41,
     'formatter selected paths')
formatted = {item['path'] for item in fmt['changes']}
need(len(formatted) == 24 and {name for name in X if X[name] != F[name]} == formatted, 'formatter changed paths')
config = R / 'source/codex-rs/rustfmt.toml'
if not config.is_file():
    config = R / 'source/codex-rs/.rustfmt.toml'
need(config.is_file() and sha(config.read_bytes()) == T['codex-rs/' + config.name]['sha256'], 'formatter config input')
reproduced = []
for item in fmt['changes']:
    name = item['path']
    before = pinned(R / 'postprocess/fmt-v1/before' / name, X[name]['sha256'])
    after = pinned(R / 'postprocess/fmt-v1/after-retained' / name, F[name]['sha256'])
    plan = [command for command in fmt['actual_formatter_commands'] if command['args'][-1] == str(R / 'source' / name)]
    need(len(plan) == 1 and plan[0]['args'] == ['rustfmt', '--edition', '2024', '--config',
         'imports_granularity=Item,skip_children=true', '--', str(R / 'source' / name)], 'formatter command differs')
    target = OUT / 'reformatted' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(before)
    result = subprocess.run([str(formatter), '--edition', '2024', '--config',
        'imports_granularity=Item,skip_children=true', '--config-path', str(config), '--', str(target)],
        cwd=target.parent, capture_output=True, timeout=30)
    need(result.returncode == 0 and target.read_bytes() == after, 'formatter reproduction differs: ' + name)
    reproduced.append({'path': name, 'sha256': sha(after), 'stderr': result.stderr.decode()})

job_root = Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs')
gate_records = []
for label, job, count, skips, result_pin, document in [
    ('libs-attempt1', '1a29c5ce1ac-d253-82c1', 429, 0,
     'eef74a56c7c953bf0f17e726b20962a9507aa2eacad489cbd24f834e9d749942', documents[1]),
    ('agentd-attempt1', '1a29c6a70d7-d253-8441', 79, 4,
     'd479254cd91948cf311947bdc4fec121ecc25f36bdb149e0c609772abd72343d', documents[2]),
]:
    status_raw = (job_root / job / 'exit.json').read_bytes()
    status = json.loads(status_raw)
    need(status['exit_code'] == 0 and not status.get('cancelled') and not status.get('timed_out'), 'gate authority differs')
    result = json.loads(pinned(R / ('gate-' + label) / 'RESULT.json', result_pin))
    need(result['exit_code'] == 0 and not result['source_mismatches'] and result['tree'] == document['tree'], 'gate source/exit')
    log = pinned(R / ('gate-' + label) / 'gate.log', result['log_sha256'])
    xml = pinned(R / ('gate-' + label) / 'junit.xml', result['junit_sha256'])
    cases = ET.fromstring(xml).findall('.//testcase')
    need(len(cases) == count and all(not (case.findall('failure') + case.findall('error') + case.findall('skipped')) for case in cases),
         'JUnit run/result count differs')
    junit_set = {(case.attrib['classname'], case.attrib['name']) for case in cases}
    need(len(junit_set) == count, 'duplicate JUnit cases')
    text = re.sub(r'\x1b\[[0-9;]*m', '', log.decode())
    expression = rf'\bPASS \[\s*[\d.]+s\]\s+\(\s*\d+/{count}\)\s+(\S+) (\S+)'
    passes = re.findall(expression, text)
    need(len(passes) == len(set(passes)) == count and set(passes) == junit_set, 'console/JUnit case identity mismatch')
    need(f'{count} tests run: {count} passed' in text and f'{skips} skipped' in text, 'console summary differs')
    worker_raw = (job_root / job / 'stdout.log').read_bytes()
    worker_text = re.sub(r'\x1b\[[0-9;]*m', '', worker_raw.decode())
    worker_passes = re.findall(expression, worker_text)
    # The original gate runner stores the full console in gate.log and prints
    # START, RESULT, and only its bounded tail to the durable worker stdout.
    # Verify that binding instead of inventing a complete stdout case stream.
    worker_lines = worker_raw.splitlines(keepends=True)
    leading = []
    split = 0
    for index, line in enumerate(worker_lines):
        try:
            leading.append(json.loads(line))
        except (ValueError, TypeError):
            split = index
            break
    need(result in leading, 'worker RESULT does not bind the complete gate log')
    tail = b''.join(worker_lines[split:])
    need(bool(tail) and (log.endswith(tail) or (tail.endswith(b'\n') and log.endswith(tail[:-1]))),
         'worker console tail differs from the complete gate log')
    need(bool(worker_passes) and set(worker_passes) <= junit_set, 'worker tail includes unmatched cases')
    gate_records.append({'job': job, 'exit_code': 0, 'tests_passed': count, 'default_skipped_helpers': skips,
        'tree': document['tree'], 'codex_tree': document['codex_tree'], 'gate_log_sha256': sha(log),
        'junit_sha256': sha(xml), 'worker_stdout_sha256': sha(worker_raw), 'exit_sha256': sha(status_raw),
        'worker_stdout_is_bounded_tail': True, 'worker_tail_pass_cases': len(worker_passes),
        'cases': sorted(junit_set)})

other_jobs = []
for job, expected_exit in [('1a29c5ffbb5-d253-8318', 2), ('1a29c62603f-d253-835a', 101),
                           ('1a29c6d9477-d253-84a1', 0), ('1a29c726258-d253-8530', 0)]:
    raw = (job_root / job / 'exit.json').read_bytes()
    status = json.loads(raw)
    need(status['exit_code'] == expected_exit and not status.get('cancelled') and not status.get('timed_out'), 'other authority differs')
    other_jobs.append({'job': job, 'exit_code': expected_exit, 'exit_sha256': sha(raw)})
need(json.loads(pinned(R / 'qualification-summary-v1/RETAINED_SUCCESS_OUTPUTS.json',
     '37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570')) == [], 'retained stdout scope changed')

receipt = {'schema': 'hepta.readout-descendant.root-installation-check.v1',
    'source_tree': documents[-1]['tree'], 'codex_tree': documents[-1]['codex_tree'],
    'source_paths_checked': len(F), 'source_bytes_checked': checked_bytes,
    'changed_source_paths': changes, 'source_manifest_sha256': pins[-1][1],
    'independently_reconstructed_whole_and_codex_trees': len(documents),
    'library_to_agentd_changed_paths': library_to_agentd,
    'three_unused_import_removals_verified': True, 'unrelated_clippy_changes_restored': True,
    'rustfmt_config_sha256': sha(config.read_bytes()), 'rustfmt_reproduced': reproduced,
    'actual_gate_cases': gate_records, 'other_jobs': other_jobs,
    'new_functional_runs': 0, 'successful_child_stdout_and_database_artifacts_retained': False,
    'qualification_scope': 'actual tests assert child-process identities and original-file reopen; original successful child stdout/PID values/temporary databases were not retained',
    'checker_sha256': sha(Path(__file__).read_bytes())}
(OUT / 'ROOT_INSTALLATION_CHECK.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({key: value for key, value in receipt.items() if key not in ['rustfmt_reproduced', 'actual_gate_cases']}, indent=2))
print(json.dumps({'gate_counts': [{'job': item['job'], 'tests_passed': item['tests_passed'], 'skipped': item['default_skipped_helpers']} for item in gate_records]}))
