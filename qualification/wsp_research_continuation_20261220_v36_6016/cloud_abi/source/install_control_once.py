"""SOURCE ONLY: one fixed manage-control publication, no provider or account API.

The original pinned dispatcher's validators remain authoritative. Preparation
and registration never import the SDK, open account ledgers, or execute jobs.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from types import ModuleType

TASK = Path('/home/qian-qi/wsp601614-colab-chunk-stage-abi-release-20261220-v1/source-cache')
REGISTRY = Path('/home/qian-qi/.config/hepta-colab/release-map.json')
DISPATCHER = Path('/home/qian-qi/.hepta-colab-releases/private-inputs-phase-chunks-stage-v1/release_dispatcher.py')
TARGET = Path('/home/qian-qi/.hepta-colab-releases/private-inputs-phase-chunks-stage-abi-v2')
PREPARED = TASK.parent / 'prepare_execution_v1'
REGISTERED = TASK.parent / 'registered_readback_execution_v1'
BASE_REGISTRY_SHA = 'e677b2f18d1cb9a95f8cafd802b69324d00bc1d97278cc890371734863dcca71'
CANDIDATE_SHA = 'f21a77fe04f205897b59ae18de266b5b238c51f8d33f80b89990f7673801dce2'
DISPATCHER_SHA = 'e9b28803bd7a83dcbc9524fb98dbdc5c586c0d9c7f84a8ff9bffe1f3f471dbba'
CONTROL_SHA = '5d7aa62c7224db0e9b69c6f7f38cae4d533e137f1d90d12454b0c266fd5d1711'
PAYLOAD_PINS = {'stage_registered_runner.py': (8658, '123960b146bd9d5131f55cd8123432114b4f452cef15dbeb70c7af2ee1de5d54')}

BASE_REGISTRY_BYTES = 19457
CANDIDATE_BYTES = 19465
QUAL_READY_SHA = '53d6b88ccb7d05e4aa34c4251bfd3ff96e3a25c08321c4e01b16ba7bc7b04377'
QUAL_TEST_SHA = '554934a7551a5f5a7b90db0d041713c56aaf35867ad9d02cd97f88510d39d31a'
QUAL_PROTOCOL_SHA = '2f51fecf176e39810273b0cf96130d0aee53126dfb884c869b51016eb3899eec'
QUAL_CASES = ('test_01_new_control_reads_exact_registered_chunk_job', 'test_02_new_control_reads_retained_legacy_job', 'test_03_new_control_reads_retained_sink_job', 'test_04_changed_retained_adapter_is_not_auto_admitted', 'test_05_changed_control_chunk_adapter_is_not_auto_admitted')
ACCOUNT_SOURCE = Path('/home/qian-qi/.config/hepta-colab/accounts.json')
ACCOUNT_BYTES = 1133
ACCOUNT_SHA = '6b06355469ca6ba3f6d8dcfe7efc9832bde4be0775f6bbbfaa954497f4e5c2c6'


class PublicationError(Exception):
    """Fixed public codes only; never arbitrary file contents."""


def need(value, code):
    if not value:
        raise PublicationError(code)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'


def identity(info):
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


@contextmanager
def bootstrap_parent(path):
    need(path == DISPATCHER, 'BOOTSTRAP_PATH_DENIED')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open('/', flags)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            need(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022, 'BOOTSTRAP_PARENT_UNSAFE')
        yield fd, path.name
    finally:
        os.close(fd)


def load_dispatcher():
    with bootstrap_parent(DISPATCHER) as (parent, name):
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                 and before.st_uid in (0, os.geteuid()) and not before.st_mode & 0o022
                 and before.st_size == 25699, 'DISPATCHER_FILE_UNSAFE')
            raw = b''
            while len(raw) <= 25699:
                block = os.read(fd, 25700 - len(raw))
                if not block:
                    break
                raw += block
            after = os.fstat(fd)
            current = os.stat(name, dir_fd=parent, follow_symlinks=False)
            need(identity(before) == identity(after) == identity(current), 'DISPATCHER_CHANGED')
            need(len(raw) == 25699 and sha(raw) == DISPATCHER_SHA, 'DISPATCHER_PIN_MISMATCH')
        finally:
            os.close(fd)
    module = ModuleType('pinned_stage_publication_dispatcher')
    module.__file__ = str(DISPATCHER)
    sys.modules[module.__name__] = module
    exec(compile(raw, str(DISPATCHER), 'exec'), module.__dict__)
    return module


def exact_file(dispatcher, path, count, digest, *, private=True):
    raw = dispatcher._read_file(path, private=private, limit=count)
    need(len(raw) == count and sha(raw) == digest, 'INPUT_PIN_MISMATCH')
    return raw


def decode(dispatcher, raw):
    value = json.loads(raw, object_pairs_hook=dispatcher._unique_object)
    need(isinstance(value, dict), 'OBJECT_REQUIRED')
    return value


def load_maps(dispatcher):
    before = exact_file(dispatcher, REGISTRY, BASE_REGISTRY_BYTES, BASE_REGISTRY_SHA)
    candidate_bytes = exact_file(dispatcher, TASK / 'CANDIDATE_RELEASE_MAP.json', CANDIDATE_BYTES, CANDIDATE_SHA)
    current, candidate = decode(dispatcher, before), decode(dispatcher, candidate_bytes)
    dispatcher._routing_map(current)
    dispatcher._routing_map(candidate)
    need(current.get('schema') == candidate.get('schema') == 2, 'SCHEMA2_REQUIRED')
    need({k: v for k, v in current.items() if k != 'control'} ==
         {k: v for k, v in candidate.items() if k != 'control'}, 'UNRELATED_REGISTRY_CHANGED')
    need(current['job_registry'] == candidate['job_registry']
         and len(current['job_registry']['releases']) == 10, 'SCIENTIFIC_REGISTRY_CHANGED')
    closure = candidate['control']
    need(closure['directory'] == str(TARGET) and closure['sha256'] == CONTROL_SHA
         and len(closure['files']) == 17, 'CONTROL_IDENTITY_CHANGED')
    need(set(PAYLOAD_PINS) == {'stage_registered_runner.py'}, 'PAYLOAD_SET_CHANGED')
    need({k: v for k, v in current['control'].items() if k not in ('directory','label','files','sha256')} ==
         {k: v for k, v in closure.items() if k not in ('directory','label','files','sha256')},
         'CONTROL_BASE_OR_SDK_IDENTITY_CHANGED')
    for name, (_, digest) in PAYLOAD_PINS.items():
        need(closure['files'][name] == digest, 'PAYLOAD_IDENTITY_CHANGED')
    unchanged = set(closure['files']) - set(PAYLOAD_PINS)
    need(len(unchanged) == 16 and all(current['control']['files'].get(name) == closure['files'][name]
                                    for name in unchanged), 'UNCHANGED_CLOSURE_CHANGED')
    return before, current, candidate_bytes, candidate


def make_private_directory(dispatcher, path):
    with dispatcher._parent(path, private=True) as (parent, name):
        os.mkdir(name, mode=0o700, dir_fd=parent)
        os.fsync(parent)
        fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        try:
            info = os.fstat(fd)
            need(info.st_uid == os.geteuid() and not info.st_mode & 0o077, 'NEW_DIRECTORY_UNSAFE')
        except BaseException:
            os.close(fd)
            raise
        return fd


def new_file(parent, name, data):
    need(isinstance(name, str) and '/' not in name and name not in ('', '.', '..'), 'LEAF_NAME_REQUIRED')
    fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=parent)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and not before.st_mode & 0o077, 'NEW_FILE_UNSAFE')
        view = memoryview(data)
        while view:
            count = os.write(fd, view)
            need(count > 0, 'SHORT_WRITE')
            view = view[count:]
        os.fsync(fd)
        after = os.fstat(fd)
        need(after.st_size == len(data) and os.pread(fd, len(data) + 1, 0) == data, 'NEW_FILE_READBACK_FAILED')
    finally:
        os.close(fd)
    os.fsync(parent)
    return {'bytes': len(data), 'sha256': sha(data)}


def new_json(parent, name, value):
    return new_file(parent, name, canonical(value))


def error_record(exc):
    row = {'exception_module': type(exc).__module__, 'exception_class': type(exc).__name__}
    if isinstance(exc, PublicationError):
        row['fixed_error_code'] = str(exc)
    return row


def load_qualification(dispatcher):
    """Bind only the five new completed offline cases to this exact closure."""
    request = dispatcher._json_file(TASK / 'INSTALL_REQUEST_FROZEN.json')
    need(request.get('schema') == 'wsp-colab-control-chunk-abi-create-only-request-v1'
         and request.get('status') == 'READY_FOR_SEPARATE_PARENT_ADMISSION'
         and request.get('source_copy_count') == 17
         and request.get('registry_writes') == 0
         and request.get('control_closure_sha256') == CONTROL_SHA
         and request.get('expected_registry_sha256') == BASE_REGISTRY_SHA,
         'INSTALL_REQUEST_NOT_READY')
    pin = request.get('qualification_acceptance')
    need(isinstance(pin, dict) and set(pin) == {'bytes', 'sha256'}
         and type(pin['bytes']) is int and 0 < pin['bytes'] <= 262144
         and isinstance(pin['sha256'], str) and dispatcher.HEX.fullmatch(pin['sha256']),
         'QUALIFICATION_PIN_REQUIRED')
    raw = exact_file(dispatcher, TASK / 'QUALIFICATION_ACCEPTANCE.json', pin['bytes'], pin['sha256'])
    accepted = decode(dispatcher, raw)
    need(accepted.get('schema') == 'wsp-colab-chunk-stage-abi-functional-acceptance-v1'
         and accepted.get('status') == 'FIVE_NEW_OFFLINE_CASES_QUALIFIED'
         and accepted.get('control_closure_sha256') == CONTROL_SHA
         and accepted.get('tested_ready_sha256') == QUAL_READY_SHA
         and accepted.get('test_source_sha256') == QUAL_TEST_SHA
         and accepted.get('protocol_sha256') == QUAL_PROTOCOL_SHA
         and accepted.get('source_only_v1_preserved_unexecuted') is True,
         'FUNCTIONAL_QUALIFICATION_INVALID')
    expected_names = {'RESULT.json','EXECUTION_RECEIPT.json','CHILD_PROFILE.json',
        'CASE_ACTIVITY.jsonl','CHILD_SOURCE_PINS_VERIFIED.json','PARENT_SOURCE_PINS_VERIFIED.json',
        'PROTOCOL_FROZEN.json','stdout.txt','stderr.txt'}
    pins = accepted.get('evidence_files')
    need(isinstance(pins, dict) and set(pins) == expected_names, 'QUALIFICATION_EVIDENCE_SET_INVALID')
    evidence = {}
    for name, item in pins.items():
        need(isinstance(item, dict) and set(item) == {'bytes','sha256'}
             and type(item['bytes']) is int and 0 <= item['bytes'] <= 262144
             and isinstance(item['sha256'], str) and dispatcher.HEX.fullmatch(item['sha256']),
             'QUALIFICATION_EVIDENCE_PIN_INVALID')
        evidence[name] = exact_file(dispatcher, TASK / 'qualification' / name,
                                    item['bytes'], item['sha256'])
    result = decode(dispatcher, evidence['RESULT.json'])
    receipt = decode(dispatcher, evidence['EXECUTION_RECEIPT.json'])
    profile = decode(dispatcher, evidence['CHILD_PROFILE.json'])
    parent = decode(dispatcher, evidence['PARENT_SOURCE_PINS_VERIFIED.json'])
    child = decode(dispatcher, evidence['CHILD_SOURCE_PINS_VERIFIED.json'])
    protocol = decode(dispatcher, evidence['PROTOCOL_FROZEN.json'])
    need(result.get('schema') == 'hepta-chunk-stage-abi-new-functional-result-v1'
         and result.get('successful') is True and result.get('expected_cases') == 5
         and result.get('cases_started') == 5
         and result.get('case_statuses') == {name: 'passed' for name in QUAL_CASES}
         and result.get('failure_count') == result.get('error_count') == 0
         and result.get('old_15_7_6_11_12_8_route7_tests_executed') == 0
         and result.get('real_sdk_initialized') is False
         and result.get('real_network_or_account_calls') == result.get('scientific_code_executions') == 0
         and result.get('all_frozen_source_pins_unchanged_after') is True,
         'NEW_CASE_RESULTS_INVALID')
    need(receipt.get('child_launch_attempts') == 1 and receipt.get('child_returncode') == 0
         and receipt.get('timeout') is False and receipt.get('child_exit_observed') is True
         and receipt.get('parent_error') is None and receipt.get('launch_error') is None
         and receipt.get('source_pins_before') is True and receipt.get('source_pins_after') is True
         and receipt.get('child_cpu_soft_hard_seconds') == [5,6]
         and receipt.get('child_wall_limit_seconds') == 15
         and receipt.get('child_as_bytes') == 268435456, 'FUNCTIONAL_RECEIPT_INVALID')
    need(profile.get('cpu_limits') == [5,6] and profile.get('as_limits') == [268435456]*2
         and profile.get('core_limits') == [0,0] and len(profile.get('affinity',[])) == 1
         and type(profile.get('nice')) is int and profile['nice'] >= 15,
         'FUNCTIONAL_PROFILE_INVALID')
    need(parent.get('ready_sha256') == QUAL_READY_SHA and child.get('all_match') is True
         and parent.get('files') == child.get('files')
         and parent.get('external_source_roots') == child.get('external_source_roots'),
         'FUNCTIONAL_SOURCE_BINDING_INVALID')
    source_files = {row['name'][7:]: row['sha256'] for row in child['files']
                    if row['name'].startswith('source/')}
    candidate = decode(dispatcher, exact_file(dispatcher, TASK / 'CANDIDATE_RELEASE_MAP.json',
                                             CANDIDATE_BYTES, CANDIDATE_SHA))
    need(source_files == candidate['control']['files'] and len(source_files) == 17,
         'QUALIFIED_PRODUCTION_CLOSURE_CHANGED')
    need(sha(evidence['PROTOCOL_FROZEN.json']) == QUAL_PROTOCOL_SHA
         and tuple(protocol.get('cases',[])) == QUAL_CASES, 'QUALIFIED_PROTOCOL_CHANGED')
    rows = [decode(dispatcher, line) for line in evidence['CASE_ACTIVITY.jsonl'].splitlines()]
    need(len(rows) == 15, 'CASE_ACTIVITY_LENGTH_INVALID')
    for index, name in enumerate(QUAL_CASES):
        group = rows[3*index:3*index+3]
        need([r.get('case') for r in group] == [name]*3
             and [r.get('transition') for r in group] == ['STARTED','FIXTURE_RETAINED','TERMINAL']
             and group[2].get('status') == 'passed'
             and type(group[1].get('bytes')) is int and 0 < group[1]['bytes'] <= 8 << 20
             and dispatcher.HEX.fullmatch(group[1].get('sha256','')), 'CASE_ACTIVITY_INVALID')
    return {'bytes': len(raw), 'sha256': sha(raw), 'case_count': 5,
            'evidence_files': pins, 'qualified_source_files': source_files}


def prepare_release_once(dispatcher):
    """Create-only seventeen-file closure; registry is read-only throughout."""
    out = target_fd = None
    copied = []
    stage = 'PREFLIGHT'
    try:
        qualification = load_qualification(dispatcher)
        account_before = exact_file(dispatcher, ACCOUNT_SOURCE, ACCOUNT_BYTES, ACCOUNT_SHA)
        before, current, candidate_raw, candidate = load_maps(dispatcher)
        dispatcher._verify_release(current['control'])
        payload = {}
        for name, (count, digest) in PAYLOAD_PINS.items():
            payload[name] = exact_file(dispatcher, TASK / 'payload' / name, count, digest)
        for name, digest in candidate['control']['files'].items():
            if name not in payload:
                body = dispatcher._read_file(Path(current['control']['directory']) / name)
                need(sha(body) == digest, 'UNCHANGED_SOURCE_PIN_MISMATCH')
                payload[name] = body
        need(set(payload) == set(candidate['control']['files']), 'PAYLOAD_CLOSURE_INCOMPLETE')
        out = make_private_directory(dispatcher, PREPARED)
        new_json(out, 'PREPARE_CLAIM.json', {
            'schema': 'wsp-colab-control-create-only-claim-v1',
            'target': str(TARGET), 'expected_registry_sha256': BASE_REGISTRY_SHA,
            'candidate_registry_sha256': CANDIDATE_SHA, 'control_closure_sha256': CONTROL_SHA,
            'qualification': qualification, 'source_files': 17, 'registry_writes': 0,
            'scientific_executions': 0, 'SDK_imports': 0, 'account_ledger_reads': 0})
        stage = 'TARGET_CREATE'
        target_fd = make_private_directory(dispatcher, TARGET)
        stage = 'COPY_SOURCE'
        for name in sorted(payload):
            observed = new_file(target_fd, name, payload[name])
            copied.append({'name': name, **observed})
        stage = 'VERIFY_FULL_CLOSURE'
        dispatcher._verify_release(candidate['control'])
        after = dispatcher._read_file(REGISTRY, private=True, limit=262144)
        need(before == after, 'REGISTRY_CHANGED_DURING_PREPARATION')
        need(exact_file(dispatcher, ACCOUNT_SOURCE, ACCOUNT_BYTES, ACCOUNT_SHA) == account_before,
             'ACCOUNT_IDENTITY_SOURCE_CHANGED')
        stage = 'PREPARED'
        result = {'schema': 'wsp-colab-control-prepared-result-v1', 'status': 'PREPARED_NOT_REGISTERED',
                  'target': str(TARGET), 'control_closure_sha256': CONTROL_SHA,
                  'registry_before_sha256': sha(before), 'registry_after_sha256': sha(after),
                  'candidate_registry_sha256': sha(candidate_raw), 'copied': copied,
                  'qualification': qualification, 'full_original_release_validator_passed': True,
                  'registry_writes': 0, 'scientific_executions': 0, 'SDK_imports': 0,
                  'account_ledger_reads': 0, 'automatic_retry': False}
        pin = new_json(out, 'PREPARED_RESULT.json', result)
        print(json.dumps({'status': result['status'], 'result': pin, 'copied': len(copied)}))
        return 0
    except Exception as exc:
        failure = {'schema': 'wsp-colab-control-prepare-failure-v1', 'status': 'FAILED',
                   'stage': stage, 'copied': copied, 'error': error_record(exc),
                   'registry_writes': 0, 'automatic_retry': False,
                   'partial_target_retained': target_fd is not None}
        if out is not None:
            new_json(out, 'PREPARE_FAILURE.json', failure)
        print(json.dumps(failure, sort_keys=True))
        return 2
    finally:
        if target_fd is not None:
            os.close(target_fd)
        if out is not None:
            os.close(out)


def verify_registered_once(dispatcher):
    """Read back publication done by h.binary_write; this code never registers."""
    out = None
    try:
        qualification = load_qualification(dispatcher)
        account_before = exact_file(dispatcher, ACCOUNT_SOURCE, ACCOUNT_BYTES, ACCOUNT_SHA)
        request = dispatcher._json_file(TASK / 'REGISTERED_READBACK_REQUEST_FROZEN.json')
        need(request.get('schema') == 'wsp-colab-control-registered-readback-request-v1'
             and request.get('status') == 'READY_FOR_SEPARATE_PARENT_ADMISSION',
             'REGISTERED_READBACK_NOT_READY')
        proof = {}
        for field, path in (('prepared_result', PREPARED / 'PREPARED_RESULT.json'),
                            ('publication_tool_receipt', TASK / 'H_BINARY_WRITE_RECEIPT.json')):
            pin = request.get(field)
            need(isinstance(pin, dict) and set(pin) == {'bytes', 'sha256'}
                 and type(pin['bytes']) is int and 0 < pin['bytes'] <= 262144
                 and isinstance(pin['sha256'], str) and dispatcher.HEX.fullmatch(pin['sha256']),
                 'PUBLICATION_EVIDENCE_PIN_REQUIRED')
            raw = exact_file(dispatcher, path, pin['bytes'], pin['sha256'])
            proof[field] = {'bytes': len(raw), 'sha256': sha(raw)}
            if field == 'prepared_result':
                prepared = decode(dispatcher, raw)
                need(prepared.get('status') == 'PREPARED_NOT_REGISTERED'
                     and prepared.get('target') == str(TARGET)
                     and prepared.get('control_closure_sha256') == CONTROL_SHA
                     and len(prepared.get('copied', [])) == 17
                     and prepared.get('full_original_release_validator_passed') is True,
                     'PREPARED_RESULT_INVALID')
        base_raw = exact_file(dispatcher, TASK / 'BASE_RELEASE_MAP.json', BASE_REGISTRY_BYTES, BASE_REGISTRY_SHA)
        candidate_raw = exact_file(dispatcher, TASK / 'CANDIDATE_RELEASE_MAP.json', CANDIDATE_BYTES, CANDIDATE_SHA)
        base, candidate = decode(dispatcher, base_raw), decode(dispatcher, candidate_raw)
        dispatcher._routing_map(base)
        dispatcher._routing_map(candidate)
        need(base['job_registry'] == candidate['job_registry'], 'SCIENTIFIC_REGISTRY_CHANGED')
        before = exact_file(dispatcher, REGISTRY, CANDIDATE_BYTES, CANDIDATE_SHA)
        current = decode(dispatcher, before)
        dispatcher._routing_map(current)
        need(current == candidate and current['control']['directory'] == str(TARGET)
             and current['control']['sha256'] == CONTROL_SHA, 'REGISTERED_CONTROL_CHANGED')
        dispatcher._verify_release(current['control'])
        after = exact_file(dispatcher, REGISTRY, CANDIDATE_BYTES, CANDIDATE_SHA)
        need(before == after, 'REGISTRY_CHANGED_DURING_READBACK')
        need(exact_file(dispatcher, ACCOUNT_SOURCE, ACCOUNT_BYTES, ACCOUNT_SHA) == account_before,
             'ACCOUNT_IDENTITY_SOURCE_CHANGED')
        result = {'schema': 'wsp-colab-control-registered-readback-result-v1',
                  'status': 'REGISTERED_BYTES_AND_CLOSURE_VERIFIED',
                  'registry_sha256': sha(after), 'control_closure_sha256': CONTROL_SHA,
                  'scientific_job_registry_value_unchanged': True,
                  'original_dispatcher_full_release_validator_passed': True,
                  'qualification': qualification, 'publication_evidence_pins': proof,
                  'publication_receipt_semantics': 'separately reviewed tool receipt; not reconstructed here',
                  'registry_writes_by_this_program': 0, 'SDK_imports': 0,
                  'account_ledger_reads': 0, 'scientific_executions': 0,
                  'automatic_retry': False, 'automatic_rollback': False}
        out = make_private_directory(dispatcher, REGISTERED)
        pin = new_json(out, 'REGISTERED_READBACK_RESULT.json', result)
        print(json.dumps({'status': result['status'], 'result': pin}))
        return 0
    except Exception as exc:
        failure = {'status': 'REGISTERED_READBACK_FAILED', 'error': error_record(exc),
                   'registry_writes_by_this_program': 0, 'automatic_retry': False,
                   'automatic_rollback': False}
        if out is not None:
            new_json(out, 'REGISTERED_READBACK_FAILURE.json', failure)
        print(json.dumps(failure, sort_keys=True))
        return 2
    finally:
        if out is not None:
            os.close(out)


def main():
    need(Path(__file__).absolute() == TASK / 'install_control_once.py', 'FROZEN_SOURCE_PATH_REQUIRED')
    need(len(sys.argv) == 2 and sys.argv[1] in ('prepare', 'verify-registered'), 'FIXED_ACTION_REQUIRED')
    os.umask(0o077)
    import resource
    import signal
    for kind, value in ((resource.RLIMIT_CPU, (10, 12)),
                        (resource.RLIMIT_AS, (268435456, 268435456)),
                        (resource.RLIMIT_FSIZE, (8388608, 8388608)),
                        (resource.RLIMIT_NOFILE, (64, 64)), (resource.RLIMIT_CORE, (0, 0))):
        resource.setrlimit(kind, value)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    def alarm(_number, _frame):
        raise PublicationError('IO_WALL_LIMIT')
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(60)
    try:
        dispatcher = load_dispatcher()
        return prepare_release_once(dispatcher) if sys.argv[1] == 'prepare' else verify_registered_once(dispatcher)
    finally:
        signal.alarm(0)


if __name__ == '__main__':
    raise SystemExit(main())
