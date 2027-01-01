"""Read existing public Rust test evidence only; no candidate, compiler or Git."""
from pathlib import Path
import difflib
import hashlib
import json
import re

OUT = Path(__file__).resolve().parent
ACTUAL = Path('/tmp/ndu-runtime-ca8ebade3ce1/moment_history_rust_readback_v1')
MIRROR = Path('/workspace/scratch/ca8ebade3ce1/runtime_compute/moment_history_rust_readback_v1')
SOURCE = Path('/tmp/ndu-root-ca8ebade3ce1/moment_history_adapter_source_v1')
PEER = Path('/tmp/ndu-natural-ca8ebade3ce1/moment_history_adapter_source_review_v1/INDEPENDENT_SOURCE_REVIEW_V1.json')
PREFIX = 'codex-rs/hepta-bellman-operator/src/'
NAMES = ('lib.rs', 'research_moment_graph.rs', 'research_moment_graph_input.rs',
         'research_moment_graph_tests.rs', 'research_moment_history_types.rs',
         'stochastic_finite_ndu.rs')
TESTS = (
    'ambiguous_observation_and_action_labels_refuse_without_a_policy',
    'assembly_and_recursion_share_one_budget_and_cancellation',
    'loss_rate_is_multiplied_by_delta_exactly_once',
    'original_count_cap_and_nonzero_bindings_remain_required',
    'paid_information_and_observed_history_change_the_complete_policy',
    'semantic_labels_are_bound_even_when_the_numeric_law_is_unchanged',
    'zero_mass_does_not_hide_an_illegal_terminal',
)
BASE = '50e89500d0c1b33963646dd19b5f794614865ff4'
JOB = '1a2ca2da7c7-13a23-b16'
CHECKS = []
INPUTS = {}


def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('not a regular non-symlink: ' + str(path))
    data = path.read_bytes()
    INPUTS[str(path)] = identity(data)
    return data


def document(path):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    return json.loads(read(path), object_pairs_hook=pairs)


def check(name, passed, observed=None):
    CHECKS.append({'name': name, 'passed': bool(passed), 'observed': observed})


def pin(name, path, expected):
    actual = identity(read(path))
    check(name, actual == {key: expected[key] for key in ('bytes', 'sha256')}, actual)


def dump(name, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    with (OUT / name).open('xb') as stream:
        stream.write(data)


def main():
    check('nine_original_test_files', len(list(ACTUAL.iterdir())) == 9)
    check('nineteen_recovered_public_files', sum(p.is_file() for p in MIRROR.rglob('*')) == 19)
    q = document(ACTUAL / 'TEST_RECEIPT_V1.json')
    run = document(ACTUAL / 'RUN_FREEZE_V1.json')
    supervision = document(ACTUAL / 'SUPERVISION_V1.json')
    before = document(ACTUAL / 'SOURCE_BEFORE_V1.json')
    after = document(ACTUAL / 'SOURCE_AFTER_V1.json')
    resources = [document(ACTUAL / ('RESOURCE_' + part + '_V1.json')) for part in ('BEFORE', 'AFTER')]
    frozen = document(MIRROR / 'format_evidence/FORMATTED_SOURCE_FREEZE_V1.json')
    status = document(MIRROR / 'PUBLIC_H_STATUS_V1.json')
    host = document(MIRROR / 'host.stdout.log')
    pin('test_receipt_root_pin', ACTUAL / 'TEST_RECEIPT_V1.json', {
        'bytes': 1478, 'sha256': 'ff94a47e67744206b8fc91b4109ae46956f6daa9726bcea607e35c4914b94924'})
    pin('safe_authoritative_projection_pin', MIRROR / 'PUBLIC_H_STATUS_V1.json', {
        'bytes': 530, 'sha256': '01e45910f730d8aa627cc574d16c1cad114b882e1367569cfb738b2ff8d0d160'})
    pin('host_stdout_pin', MIRROR / 'host.stdout.log', {
        'bytes': 540, 'sha256': '3a49cfc67e5e06d54f594a23a2f0588050d5f5d56984ce1335bbe6a7602789dc'})
    check('host_stderr_empty', read(MIRROR / 'host.stderr.log') == b'')
    pin('receipt_stdout_identity', ACTUAL / 'just_test.stdout.log', q['stdout'])
    pin('receipt_stderr_identity', ACTUAL / 'just_test.stderr.log', q['stderr'])
    pin('root_stderr_pin', ACTUAL / 'just_test.stderr.log', {
        'bytes': 22263, 'sha256': 'e394576864ca62212593a6f43cee4571ad702af85b9cd3216776087500e59678'})
    check('receipt_passed_without_primary', q['passed'] is True and q['primary_error'] is None)
    check('unique_invocation_no_retry_ref_change', q['test_invocations'] == run['test_invocations'] == status['unique_test_invocations'] == 1
          and run['automatic_retries'] == q['remote_ref_updates'] == run['remote_ref_updates'] == 0
          and status['scientific_retry'] is False)
    check('safe_status_success', status['job_id'] == JOB and status['state'] == 'succeeded' and status['exit_code'] == 0)
    check('command_same', q['command'] == run['argv'] == ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-bellman-operator'])
    check('supervision_embedded_exact', q['supervision'] == supervision)
    for key in ('passed', 'complete_tree_quiescent', 'subreaper_readback'):
        check('supervision_' + key, supervision[key] is True)
    check('supervision_zero_not_timeout', supervision['scientific_exit_code'] == 0 and supervision['scientific_timeout'] is False and supervision['error'] is None)
    check('all_reaped_leader_zero', supervision['all_reaped'] == [{'pid': supervision['scientific_leader_pid'], 'returncode': 0}])
    check('quiescence_cleanup_records', supervision['cleanup']['complete'] is True and supervision['cleanup']['killed_pids'] == []
          and supervision['adopted_descendants'] == [] and supervision['leader_left_descendants'] is False)
    check('supervisor_exact_version_pin', run['supervisor'] == {'bytes': 10622, 'sha256': 'acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048'})
    check('host_receipt_link', host['receipt'] == identity(read(ACTUAL / 'TEST_RECEIPT_V1.json')))
    for key in ('stdout', 'stderr', 'elapsed_seconds', 'passed'):
        check('host_same_' + key, host[key] == q[key])
    check('host_exit_and_quiescence', host['test_exit_code'] == 0 and host['complete_tree_quiescent'] is True)
    check('time_limits', supervision['scientific_deadline_seconds'] == run['limits']['test_tree_seconds'] == 540
          and run['limits']['h_outer_seconds'] == 600 and 0 < supervision['scientific_seconds'] <= q['elapsed_seconds'] < 540)
    for key in ('entry_pins', 'repository_basis', 'head', 'git_status'):
        check('recorded_before_after_' + key, before[key] == after[key])
    projected_sources = [{k: row[k] for k in ('path', 'bytes', 'sha256')} for row in before['source_files']]
    check('recorded_after_exact_identity_schema', all(set(row) == {'path', 'bytes', 'sha256'} for row in after['source_files']))
    check('recorded_before_after_source_identities', projected_sources == after['source_files'])
    check('actual_base_commit', before['head'] == run['base_commit'] == frozen['base_commit'] == BASE)
    check('recorded_preservation_flags', all(x is True for x in (q['basis_unchanged'], q['source_unchanged'], after['basis_unchanged'], after['source_unchanged'])))
    check('recorded_entries_and_basis_counts', len(before['entry_pins']) == 3 and len(before['repository_basis']) == 5)
    check('recorded_cargo_lock_pin', before['repository_basis'][0] == {
        'path': 'codex-rs/Cargo.lock', 'bytes': 419825, 'sha256': '7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a'})
    check('git_status_six_only_recorded', len(before['git_status'].splitlines()) == 6
          and {line[3:] for line in before['git_status'].splitlines()} == {PREFIX + n for n in NAMES})
    check('single_thread_environment', all(run['env_updates'][k] == '1' for k in ('CARGO_BUILD_JOBS', 'NEXTEST_TEST_THREADS', 'RUST_TEST_THREADS'))
          and run['env_updates']['RUSTUP_TOOLCHAIN'] == '1.96.0')
    pin('run_to_formatted_freeze', MIRROR / 'format_evidence/FORMATTED_SOURCE_FREEZE_V1.json', run['formatted_source_freeze'])
    check('original_source_freeze_binding', identity(read(SOURCE / 'SOURCE_FREEZE_V1.json'))['sha256'] == frozen['parent_source_freeze_sha256']
          == 'c7a3a37e70071a3bbaeda99cea5678c75b0ee72f0dc2a005ae1c16e3d85809ea')
    check('original_source_peer_binding', identity(read(PEER))['sha256'] == frozen['peer_sha256']
          == '0cd7514c5a56b289228bbd8396fa76fb5d6077b40acdd4a3f839c63c744b0f14')
    check('formatted_original_status_retained', frozen['status'] == 'FORMATTED_NOT_COMPILED_OR_TESTED' and frozen['compiler_calls'] == frozen['tests'] == 0)
    check('six_formatted_records_exact', before['source_files'] == frozen['files'] and {r['path'] for r in frozen['files']} == {PREFIX + n for n in NAMES})
    for row in frozen['files']:
        path = row['path']; name = Path(path).name
        original = read(SOURCE / 'proposed' / path)
        formatted = read(MIRROR / 'formatted' / path)
        patch = read(MIRROR / 'format_evidence/format_diffs' / (name + '.patch'))
        check(name + ':old_pin', identity(original) == row['before'])
        check(name + ':formatted_pin', identity(formatted) == {k: row[k] for k in ('bytes', 'sha256')})
        check(name + ':line_count', len(formatted.decode().splitlines()) == row['lines'])
        check(name + ':diff_pin', identity(patch) == row['diff'])
        expected = ''.join(difflib.unified_diff(original.decode().splitlines(keepends=True), formatted.decode().splitlines(keepends=True),
                    fromfile='source_v1/proposed/' + path, tofile='formatted/' + path)).encode()
        check(name + ':exact_unified_diff', patch == expected)
        check(name + ':changed_flag', (original != formatted) is row['format_changed'])
    for part, file in (('version', '02_rustfmt_version'), ('just_fmt', '03_just_fmt')):
        check(part + ':return_zero', frozen[part]['returncode'] == 0)
        pin(part + ':stdout', MIRROR / 'format_evidence' / (file + '.stdout.log'), frozen[part]['stdout'])
    pin('just_fmt_stderr', MIRROR / 'format_evidence/03_just_fmt.stderr.log', frozen['just_fmt']['stderr'])
    check('rustfmt_version_literal', read(MIRROR / 'format_evidence/02_rustfmt_version.stdout.log') == b'rustfmt 1.9.0-stable (ac68faa20c 2026-05-25)\n')
    tests_source = read(MIRROR / 'formatted' / PREFIX / 'research_moment_graph_tests.rs').decode()
    declared = re.findall(r'#\[test\]\s*fn\s+(\w+)\(', tests_source)
    check('seven_declared_test_functions', len(declared) == 7 and set(declared) == set(TESTS))
    log = read(ACTUAL / 'just_test.stderr.log').decode()
    matches = re.findall(r'^\s*PASS\s+\[\s*([0-9.]+)s\]\s+\(\s*(\d+)/(\d+)\)\s+(\S+)\s+(\S+)\s*$', log, re.M)
    check('130_pass_lines', len(matches) == 130)
    check('pass_ordinals_1_to_130', [int(x[1]) for x in matches] == list(range(1, 131)))
    check('pass_total_and_crate', all(x[2] == '130' and x[3] == 'codex-hepta-bellman-operator' for x in matches))
    check('test_names_unique', len({x[4] for x in matches}) == 130)
    prefix = 'research_moment_graph::tests::'
    observed_new = [x for x in matches if x[4].startswith(prefix)]
    check('seven_new_pass_names', {x[4] for x in observed_new} == {prefix + n for n in TESTS} and len(observed_new) == 7)
    check('new_pass_ordinals', [int(x[1]) for x in observed_new] == list(range(88, 95)))
    check('starting_line', bool(re.search(r'^\s*Starting 130 tests across 1 binary\s*$', log, re.M)))
    check('summary_130_0skip', bool(re.search(r'^\s*Summary \[\s*0\.753s\] 130 tests run: 130 passed, 0 skipped\s*$', log, re.M)))
    check('compile_time_line', 'Finished `test` profile [unoptimized + debuginfo] target(s) in 52.44s' in log)
    check('no_failure_skip_status_lines', re.search(r'^\s*(FAIL|TIMEOUT|SKIP|ABORT|LEAK)\s+\[', log, re.M) is None)
    check('unused_imbl_warning_retained', 'warning: patch `imbl v6.1.0' in log and 'was not used in the crate graph' in log)
    for i, resource in enumerate(resources):
        label = 'resource_' + ('before' if i == 0 else 'after')
        check(label + ':affinity', resource['affinity'] == run['limits']['single_affinity'] == supervision['affinity'] == [0])
        check(label + ':as', resource['rlimit_as'] == supervision['per_process_rlimit_as'] == [17179869184, 17179869184])
        cg = resource['cgroup']
        check(label + ':job_cgroup', cg['available'] is True and cg['path'].endswith('/hepta-runtime-job-' + JOB + '.service'))
        check(label + ':own_membership', cg['own_pid_member'] is True and cg['own_pid'] == supervision['supervisor_pid'] and str(cg['own_pid']) in cg['cgroup.procs'].splitlines())
        check(label + ':memory_cpu_limits', cg['memory.max'] == '2147483648' and cg['cpu.max'] == '100000 100000')
        events = dict(line.split() for line in cg['memory.events'].splitlines())
        check(label + ':recorded_memory_events_zero', all(value == '0' for value in events.values()) and events['oom_kill'] == '0')
        check(label + ':current_not_above_cap', 0 <= int(cg['memory.current']) <= int(cg['memory.max']))
    check('same_resource_cgroup', resources[0]['cgroup']['path'] == resources[1]['cgroup']['path'])
    check('before_file_limit', resources[0]['rlimit_fsize'] == [1073741824, 1073741824])
    check('after_fsize_not_reported', 'rlimit_fsize' not in resources[1])
    for path, old in list(INPUTS.items()):
        check('readonly_input_unchanged:' + path, identity(Path(path).read_bytes()) == old)
    report = {
        'schema': 'hepta.natural.moment-history-actual-readonly-metadata.v2',
        'status': 'PASS_READONLY' if all(row['passed'] for row in CHECKS) else 'FAIL_READONLY',
        'check_count': len(CHECKS), 'failed_checks': [r for r in CHECKS if not r['passed']],
        'checks': CHECKS, 'inputs': [{'path': p, **v} for p, v in sorted(INPUTS.items())],
        'test_results': {'total': len(matches), 'new_names': [x[4] for x in observed_new], 'skipped_recorded': 0},
        'observed_times_seconds': {'compiler_log': 52.44, 'nextest_log': 0.753,
            'supervision': supervision['scientific_seconds'], 'wrapper': q['elapsed_seconds']},
        'scope': {'new_tests_or_compilations': 0, 'candidate_imports': 0, 'science_calls': 0,
            'new_remote_or_git_calls': 0, 'private_control_read': False,
            'source_diff_method': 'stdlib exact unified diff plus separate manual reading',
            'locks_entries_scope': 'before/after recorded pins; their raw remote bytes were not locally reread',
            'process_scope': 'existing supervision ECHILD/quiescence record, not a new live process inspection',
            'authority_scope': 'already-received H safe projection; original private status not accessed',
            'resource_scope': 'supervisor own-job cgroup before/after; current is not peak; no continuous sampling or direct leader membership sample'},
    }
    dump('METADATA_REVIEW_V2.json', report)
    print(json.dumps({'status': report['status'], 'checks': len(CHECKS), 'failures': report['failed_checks'],
                      'input_files': len(INPUTS), 'output': str(OUT / 'METADATA_REVIEW_V2.json')}, ensure_ascii=False))
    return 0 if report['status'] == 'PASS_READONLY' else 1


if __name__ == '__main__':
    raise SystemExit(main())
