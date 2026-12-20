"""Read-only audit of the saved NDU engineering artifact; never runs its code."""
import argparse
import hashlib
import json
import pathlib
import re
import stat
import xml.etree.ElementTree as ET
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
EXPECTED_SHA = 'e352baeb56933f87eb70ced7ba7816db034324456fae7125cd3e5215da5c7626'
SOURCE = 'c55ae4afb97681fba69ea9114c91cb8082e2d5ed'
EVENT = '77696042899cf0fdbc6d043714536d7ee03b38ce'
BASE = '6c7b8adfd8470c8162ac7da665708b3c2ba331b0'
CHECKS = []


def check(name, condition):
    CHECKS.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise AssertionError(name)


def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()}


def same_identity(name, actual, expected):
    check(name, all(actual[k] == expected[k] for k in ('bytes', 'sha256', 'git_blob')))


def apply_unified(original, lines, reverse=False):
    old = original.decode().splitlines(keepends=True)
    out = []
    pos = 0
    i = 0
    hunks = 0
    while i < len(lines):
        match = re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@.*\n', lines[i])
        if not match:
            i += 1
            continue
        a, n, b, m = (int(x) if x is not None else 1 for x in match.groups())
        start, count, new_count = (b - 1, m, n) if reverse else (a - 1, n, m)
        check('patch hunk ordered', start >= pos)
        out.extend(old[pos:start])
        pos = start
        i += 1
        consumed = produced = 0
        while i < len(lines) and lines[i][:1] in (' ', '+', '-'):
            prefix, payload = lines[i][0], lines[i][1:]
            if reverse:
                prefix = {'+': '-', '-': '+', ' ': ' '}[prefix]
            if prefix in (' ', '-'):
                check('patch context exact', pos < len(old) and old[pos] == payload)
                pos += 1
                consumed += 1
            if prefix in (' ', '+'):
                out.append(payload)
                produced += 1
            i += 1
        check('patch hunk counts', consumed == count and produced == new_count)
        hunks += 1
    out.extend(old[pos:])
    return ''.join(out).encode(), hunks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=pathlib.Path, default=ROOT / 'ORIGINALS.zip')
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / 'FULL_ARTIFACT_AUDIT.json')
    args = parser.parse_args()
    packed = args.archive.read_bytes()
    check('archive exact bytes and sha256', len(packed) == 2324497 and hashlib.sha256(packed).hexdigest() == EXPECTED_SHA)
    with zipfile.ZipFile(args.archive) as z:
        infos = z.infolist()
        check('645 unique regular members', len(infos) == 645 == len({i.filename for i in infos}))
        check('expanded bound', sum(i.file_size for i in infos) == 9116822)
        data = {}
        for info in infos:
            check('safe member ' + info.filename, not info.is_dir() and not info.filename.startswith('/') and '..' not in pathlib.PurePosixPath(info.filename).parts and not info.flag_bits & 1 and not stat.S_ISLNK(info.external_attr >> 16))
            data[info.filename] = z.read(info)
            check('full CRC read ' + info.filename, len(data[info.filename]) == info.file_size)
    ids = {n: identity(b) for n, b in data.items()}
    manifest = json.loads(data['gate/artifact_manifest.json'])['files']
    check('manifest 638', len(manifest) == 638)
    for name, expected in manifest.items():
        same_identity('manifest ' + name, ids['gate/' + name], expected)
    outer = {'GATE_ORIGINAL_LOG_INDEX.json', 'gate/artifact_manifest.json', 'setup/rustup.stderr', 'setup/rustup.stdout', 'workflow_context.json', 'workflow_metadata.sha256', 'workflow_steps.json'}
    check('complete manifest scope', set(data) - {'gate/' + n for n in manifest} == outer)
    for row in data['workflow_metadata.sha256'].decode().splitlines():
        digest, name = row.split(None, 1)
        check('outer metadata digest ' + name.rsplit('/', 1)[-1], hashlib.sha256(data[name.rsplit('/', 1)[-1]]).hexdigest() == digest)
    context = json.loads(data['workflow_context.json'])
    check('workflow event/source/base binding', context == {'sha': EVENT, 'run_id': '50556593614', 'run_attempt': '1', 'source_commit': SOURCE, 'format_base': BASE, 'history_base': BASE})
    steps = json.loads(data['workflow_steps.json'])
    check('workflow seven captured steps success', len(steps) == 7 and all(x['outcome'] == x['conclusion'] == 'success' for x in steps.values()))
    report = json.loads(data['gate/execution_receipt.json'])
    check('receipt identity', report['source_commit'] == SOURCE and report['engineering_event_sha'] == EVENT and report['format_base'] == report['history_base'] == BASE)
    check('gate and phases pass', all(report[k] is True for k in ['gate_passed', 'tests_passed', 'fix_exit_zero', 'fmt_exit_zero', 'test_source_unchanged', 'final_capture_complete', 'junit_original_complete']))
    check('authority and execution scope preserved', report['postprocessed_content_tested'] is False and report['scientific_trial'] is False and report['production_authority'] is False and report['gate_command_replays'] == 0)
    commands = report['commands']
    check('50 commands recorded', len(commands) == 50)
    for i, cmd in enumerate(commands):
        check('command completed ' + cmd['label'], cmd['exit_code'] == 0 and cmd['state'] == 'completed' and cmd['group_absent'] is True)
        stem = f"gate/logs/{i:02d}_{cmd['label']}"
        check('command original ' + stem, json.loads(data[stem + '.json']) == cmd)
        for stream in ('stdout', 'stderr'):
            info = cmd[stream]
            same_identity('command ' + stream, ids['gate/' + info['path']], info)
    phase_positions = [next(i for i, c in enumerate(commands) if c['label'] == label) for label in ('just_test', 'just_fix', 'just_fmt')]
    check('test fix fmt sequence', phase_positions == sorted(phase_positions) and len(set(phase_positions)) == 3)
    for label, phase in report['phases'].items():
        check('phase matches command ' + label, phase == next(c for c in commands if c['label'] == label))
    pins = report['verified_pins']
    check('80 verified identities with 78 source', len(pins) == 80 and sum(x['scope'] == 'source' for x in pins) == 78)
    source_pins = {p['path']: p for p in pins if p['scope'] == 'source'}
    for pin in pins:
        same_identity('pin ' + pin['path'], ids['gate/' + pin['scope'] + '/' + pin['path']], pin)
    expected_changed = ['codex-rs/hepta-ndu/src/signed32_monotone_step_shadow_tests.rs']
    snapshots = {}
    for stage in ('before_test', 'after_test', 'after_fix', 'after_fmt', 'final'):
        prefix = 'gate/stages/' + stage + '/'
        snapshot = json.loads(data[prefix + 'snapshot.json'])
        check('snapshot receipt exact ' + stage, snapshot == report['snapshots'][stage])
        check('78 snapshot paths ' + stage, set(snapshot['files']) == set(source_pins))
        changed = []
        for path, pair in snapshot['files'].items():
            same_identity('snapshot source preimage', pair['before'], source_pins[path])
            same_identity('snapshot complete bytes ' + stage + '/' + path, ids[prefix + 'files/' + path], pair['after'])
            if pair['before'] != pair['after']:
                changed.append(path)
        check('exact changed paths ' + stage, sorted(changed) == (expected_changed if stage in ('after_fmt', 'final') else []))
        check('snapshot declared changes ' + stage, snapshot['tracked_changed'] == sorted(changed) and snapshot['untracked'] == [])
        same_identity('snapshot patch ' + stage, ids[prefix + 'source.patch'], snapshot['patch'])
        check('clean status agrees ' + stage, bool(changed) == bool(data[prefix + 'status.nul']))
        if not changed:
            check('empty earlier patch ' + stage, data[prefix + 'source.patch'] == b'')
        snapshots[stage] = snapshot
    check('fmt and final identical snapshots', snapshots['after_fmt'] == snapshots['final'])
    patch = data['gate/stages/final/source.patch']
    check('fmt and final identical patches', patch == data['gate/stages/after_fmt/source.patch'])
    sections = patch.decode().split('diff --git ')[1:]
    check('one patch section', len(sections) == 1)
    total_hunks = 0
    postimages = []
    for section in sections:
        lines = section.splitlines(keepends=True)
        old_path, new_path = lines[0].strip().split()
        check('patch exact expected path', old_path[2:] == new_path[2:] and old_path[2:] in expected_changed)
        path = old_path[2:]
        old = data['gate/source/' + path]
        new = data['gate/stages/final/files/' + path]
        applied, hunks = apply_unified(old, lines[1:])
        reversed_data, reverse_hunks = apply_unified(new, lines[1:], True)
        check('forward full-file reconstruction ' + path, applied == new)
        check('reverse full-file reconstruction ' + path, reversed_data == old and reverse_hunks == hunks)
        total_hunks += hunks
        postimages.append({'path': path, 'before': identity(old), 'after': identity(new), 'hunks': hunks})
    check('exact nine hunks', total_hunks == 9)
    junit = ET.fromstring(data['gate/junit.xml'])
    cases = list(junit.iter('testcase'))
    check('194 unique passing JUnit cases', len(cases) == 194 and len({(c.get('classname'), c.get('name')) for c in cases}) == 194 and all(not any(c.find(t) is not None for t in ('error', 'failure', 'skipped')) for c in cases))
    check('XML root agrees', all(junit.get(k) == v for k, v in {'tests': '194', 'skipped': '0', 'failures': '0', 'errors': '0'}.items()))
    required = report['junit']['required_tests']
    check('55 required with old nine monotone and eight signed32 tests', len(required) == 55 and sum('monotone_yz_step_shadow::tests::' in n for n in required) == 9 and sum('signed32_monotone_step_shadow::tests::' in n for n in required) == 8)
    for name, recorded in required.items():
        matches = [c for c in cases if c.get('name') == name or c.get('name', '').split('::')[-1] == name]
        check('unique actual required case ' + name, len(matches) == 1 and matches[0].attrib == recorded['attributes'] and [c.tag for c in matches[0]] == recorded['child_tags'])
    log_index = json.loads(data['GATE_ORIGINAL_LOG_INDEX.json'])
    check('complete normal log original index', log_index['complete'] and log_index['transport_verified'] and log_index['source_commit'] == SOURCE and len(log_index['files']) == 5)
    for item in log_index['files']:
        same_identity('log original identity ' + item['file'], ids[item['file']], item)
        cursor = 0
        for chunk in item['chunks']:
            check('log chunk contiguous', chunk['offset'] == cursor)
            part = data[item['file']][cursor:cursor + chunk['bytes']]
            check('log chunk bytes and SHA', len(part) == chunk['bytes'] and hashlib.sha256(part).hexdigest() == chunk['sha256'])
            cursor += chunk['bytes']
        check('log original total', cursor == item['bytes'])
    result = {'schema': 'hepta.ndu-signed32-monotone-saved-gate-local-audit.v1', 'status': 'PASS', 'archive': identity(packed), 'archive_members': len(data), 'expanded_bytes': sum(map(len, data.values())), 'manifest_files': len(manifest), 'source_commit': SOURCE, 'engineering_event': EVENT, 'run_id': '50556593614', 'job_id': '155997288084', 'commands': len(commands), 'snapshots': 5, 'source_paths_per_snapshot': 78, 'junit_passed': len(cases), 'required_passed': len(required), 'old_monotone_passed': 9, 'new_signed32_passed': 8, 'phases': {k: {'exit_code': v['exit_code'], 'elapsed_seconds': v['elapsed_seconds']} for k, v in report['phases'].items()}, 'postimages': postimages, 'postprocessed_content_tested': False, 'tests_or_science_rerun': False, 'current_branch_mutated': False, 'checks_passed': len(CHECKS), 'checks': CHECKS, 'member_identities': ids}
    out = args.output
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('checks', 'member_identities', 'postimages')}, ensure_ascii=False))
    print(json.dumps({'report': str(out), 'identity': identity(out.read_bytes()), 'postimages': postimages}, ensure_ascii=False))


if __name__ == '__main__':
    main()
