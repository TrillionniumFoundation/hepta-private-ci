"""Seven hand-derived support tests; never open actual model or bank files."""
import argparse
import copy
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

PINS = {
    'path_audit_model.py': '3c9522b6f17755c75cbf12996fd8af6151d816edd15638c6fb94b340af3e6dba',
    'path_fixture.py': '846a95ef47f847419e57306d668275c247bb3f7313939bbe14c4f250ea7dc727',
}
CASES = (
    'strict_shared_child_support_has_hand_margins',
    'same_strict_model_does_not_validate_a_different_legal_policy',
    'equality_is_inconclusive_not_unique_optimality',
    'a_high_terminal_in_overlapping_support_is_retained',
    'successor_STOP_must_be_in_the_reachable_upper_bound',
    'changed_external_model_identity_rejected',
    'boolean_count_rejected',
)
OWN = ('stop_dominance.py', 'qualify_dominance.py', 'DERIVATION_ZH.md', 'PROTOCOL.json')
STAMP = ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink')


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def original(path):
    assert path.resolve() == path
    before = path.lstat()
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 131072
    raw = path.read_bytes()
    after = path.lstat()
    assert len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k) for k in STAMP)
    return raw, dict(identity(raw), stat={k: getattr(before, k) for k in STAMP})


def put(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    assert path.parent.resolve() == path.parent
    with path.open('xb') as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder-root', type=Path, required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert sys.flags.dont_write_bytecode and sys.flags.optimize == 0
    here = Path(__file__).resolve().parent
    decoder = args.decoder_root.absolute()
    output = args.output.absolute()
    assert output.resolve() == output and not output.exists()
    assert not output.is_relative_to(here) and not output.is_relative_to(decoder)
    manifest_raw, _ = original(here/'SOURCE_MANIFEST.json')
    assert identity(manifest_raw)['sha256'] == args.source_manifest_sha256
    manifest = json.loads(manifest_raw)
    assert set(manifest['files']) == set(OWN)
    paths = {name: here/name for name in (*OWN, 'SOURCE_MANIFEST.json')}
    paths.update({'decoder/'+name: decoder/name for name in PINS})
    words, before = {}, {}
    for name, path in paths.items():
        words[name], before[name] = original(path)
        if name in OWN:
            assert identity(words[name]) == manifest['files'][name]
        if name.startswith('decoder/'):
            assert identity(words[name])['sha256'] == PINS[name.split('/')[1]]
    protocol = json.loads(words['PROTOCOL.json'])
    assert protocol['qualification_case_order'] == list(CASES)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, raw in words.items():
        put(output/'source_before'/name, raw)
    put(output/'SOURCE_IDENTITIES_BEFORE.json', encoded(before))
    sys.path.insert(0, str(decoder))
    sys.path.insert(0, str(here))
    from path_audit_model import canonical, pair
    from path_fixture import fixture
    from stop_dominance import analyse_bytes
    fixture_value = fixture()
    base = fixture_value['model']
    ids = fixture_value['state_ids']
    checks, failure = [], None
    started = time.monotonic_ns()
    try:
        for index, name in enumerate(CASES):
            model = copy.deepcopy(base)
            if index == 2:
                for leaf in model['terminals']:
                    quality = F(37, 64) if leaf['key'] == 'child-stop' else F(1, 2)
                    leaf['quality'] = [pair(quality)] * 4
                    leaf['reward'] = pair(quality - F(*map(int, leaf['fee'])))
            if index in (3, 4):
                altered = 'child-text-0' if index == 3 else 'child-stop'
                for leaf in model['terminals']:
                    if leaf['key'] == altered:
                        leaf['quality'] = [['1', '1']] * 4
                        leaf['reward'] = pair(1 - F(*map(int, leaf['fee'])))
            raw = canonical(model)
            model_sha = identity(raw)['sha256']
            policy = {'model_identity': model_sha,
                      'rows': [[node['state_id'], [1, 1, 1, 1, 12]]
                               for node in sorted(model['nodes'], key=lambda row: row['state_id'])]}
            if index == 1:
                policy = copy.deepcopy(fixture_value['candidate_policy'])
            if index == 6:
                policy['rows'][0][1][0] = True
            expected_sha = '0' * 64 if index == 5 else model_sha
            folder = output/'cases'/('%02d' % (index + 1))
            put(folder/'MODEL.original.json', raw)
            put(folder/'POLICY.original.json', canonical(policy))
            put(folder/'REQUEST.json', encoded({'model_sha256': expected_sha, 'synthetic': True}))
            if index >= 5:
                try:
                    analyse_bytes(raw, expected_sha, policy, allow_synthetic=True)
                except ValueError:
                    put(folder/'REJECTION.original.txt', traceback.format_exc().encode())
                else:
                    raise AssertionError('The malformed request must be rejected')
                check = {'case': name, 'passed': True, 'expected_rejection': True}
            else:
                result = analyse_bytes(raw, expected_sha, policy, allow_synthetic=True)
                put(folder/'RESULT.original.json', canonical(result))
                rows = {row['state']: row for row in result['states']}
                margin = F(*map(int, result['minimum_support_margin']))
                if index in (0, 1):
                    assert result['status'] == 'strict_stop_dominance_proved'
                    assert margin == F(1, 16)
                    assert rows[ids['child']]['minimum_margin'] == ['1', '16']
                    assert all(rows[ids[key]]['minimum_margin'] == ['5', '64'] for key in ('left', 'right'))
                    assert result['supplied_policy_is_proved_unique_optimum'] is (index == 0)
                else:
                    assert result['status'] == 'sufficient_condition_inconclusive'
                    assert result['supplied_policy_is_proved_unique_optimum'] is None
                    assert margin == {2: F(0), 3: -F(11, 24), 4: -F(85, 192)}[index]
                if index in (0, 4):
                    for key in ('left', 'right'):
                        for bound in rows[ids[key]]['all_action_upper_bounds'][:-1]:
                            assert bound['terminal'] == 'child-stop' and len(bound['path']) == 2
                            if index == 4:
                                assert bound['upper'] == ['49', '64']
                assert result['public_states'] == 3 and result['conditional_atoms_checked'] == 27
                assert result['terminal_rewards_checked'] == 11 and result['refinement_comparisons'] == 12
                check = {'case': name, 'passed': True, 'expected_rejection': False}
            checks.append(check)
            put(output/'checks'/('%02d.json' % (index + 1)), encoded(check))
    except BaseException:
        failure = traceback.format_exc()
        put(output/'QUALIFICATION_FAILURE.original.txt', failure.encode())
    after = {}
    for name, path in paths.items():
        raw, after[name] = original(path)
        put(output/'source_after'/name, raw)
        if raw != words[name] or after[name] != before[name]:
            failure = 'Source changed: ' + name
            put(output/'SOURCE_POSTCHECK_FAILURE.original.txt', failure.encode())
            break
    put(output/'SOURCE_IDENTITIES_AFTER.json', encoded(after))
    content = {'schema': 'stop-support-qualification-pending-v1', 'passed': False,
               'finalization_pending': True, 'completed_cases': len(checks), 'cases': checks,
               'error': failure, 'source_manifest_sha256': args.source_manifest_sha256,
               'actual_natural_outcomes_or_bank_read': False, 'model_or_solver_executed': False,
               'wall_nanoseconds': time.monotonic_ns() - started}
    put(output/'QUALIFICATION_CONTENT.json', encoded(content))
    files = {p.relative_to(output).as_posix(): identity(p.read_bytes())
             for p in output.rglob('*') if p.is_file()}
    assert len(files) <= 94 and sum(v['bytes'] for v in files.values()) <= 15*1024**2
    manifest_output = encoded({'schema': 'stop-support-qualification-files-v1', 'files': files})
    put(output/'OUTPUT_MANIFEST.json', manifest_output)
    passed = failure is None and len(checks) == len(CASES) and before == after
    terminal = {'schema': 'stop-support-qualification-terminal-v1', 'passed': passed,
                'finalization_complete': True, 'actual_process_exit0_required': True,
                'content': identity(encoded(content)), 'manifest': identity(manifest_output),
                'source_manifest_sha256': args.source_manifest_sha256, 'completed_cases': len(checks)}
    put(output/'TERMINAL.json', encoded(terminal))
    print(json.dumps(terminal, sort_keys=True))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
