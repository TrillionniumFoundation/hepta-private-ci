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

TASK = Path('/home/qian-qi/.hepta-colab-functional-wsp601614-20261220-v2/installation_source')
REGISTRY = Path('/home/qian-qi/.config/hepta-colab/release-map.json')
DISPATCHER = Path('/home/qian-qi/.hepta-colab-releases/private-inputs-process-v1/release_dispatcher.py')
TARGET = Path('/home/qian-qi/.hepta-colab-releases/private-inputs-process-control-stage-observe-v2')
PREPARED = TASK.parent / 'install_prepare_execution_v1'
REGISTERED = TASK.parent / 'install_registered_readback_execution_v1'
BASE_REGISTRY_SHA = '65f82444a9db032f46ed329b7c1c2bfe61afe5992bff5b2151bbb2aba0174491'
CANDIDATE_SHA = '2953c8b87965b1856b573e12f855f9e42aa7f7785fb6dbc72ed974ef38c2e73d'
DISPATCHER_SHA = 'e9b28803bd7a83dcbc9524fb98dbdc5c586c0d9c7f84a8ff9bffe1f3f471dbba'
CONTROL_SHA = '12210d11ba08549d4354d42b494b8cf317d9fea9d1d478499b9923cc52f5c150'
PAYLOAD_PINS = {
    'manage_colab.py': (64865, 'ab43f4dd2beebaeb42a158558864f3645ada987405d1f269a4233e34ecb0b6c3'),
    'stage_control.py': (3659, '48e3f92af88019b928381497a63b70bb542d5d77dd055bb5fa11ee2d81dd852b'),
    'stage_observation.py': (10001, '80b74b7220da7dd75a63f033fd695d2eab8bd32787c40f516c009ca69cb44825'),
}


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
    before = dispatcher._read_file(REGISTRY, private=True, limit=262144)
    need(sha(before) == BASE_REGISTRY_SHA, 'REGISTRY_EXPECTED_VERSION_CONFLICT')
    candidate_bytes = exact_file(dispatcher, TASK / 'CANDIDATE_RELEASE_MAP.json', 14785, CANDIDATE_SHA)
    current, candidate = decode(dispatcher, before), decode(dispatcher, candidate_bytes)
    dispatcher._routing_map(current)
    dispatcher._routing_map(candidate)
    need(current.get('schema') == candidate.get('schema') == 2, 'SCHEMA2_REQUIRED')
    need(current['job_registry'] == candidate['job_registry'], 'SCIENTIFIC_REGISTRY_CHANGED')
    closure = candidate['control']
    need(closure['directory'] == str(TARGET) and closure['sha256'] == CONTROL_SHA
         and len(closure['files']) == 14, 'CONTROL_IDENTITY_CHANGED')
    need(set(PAYLOAD_PINS) <= set(closure['files']), 'PAYLOAD_SET_CHANGED')
    for name, (_, digest) in PAYLOAD_PINS.items():
        need(closure['files'][name] == digest, 'PAYLOAD_IDENTITY_CHANGED')
    unchanged = set(closure['files']) - set(PAYLOAD_PINS)
    need(len(unchanged) == 11 and all(current['control']['files'].get(name) == closure['files'][name]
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
    """Only a separately frozen, reviewed acceptance can bind completed cases.

    The current template is explicitly blocked and is not an admission. This
    file is not an authorizer: the parent still reviews the exact invocation.
    """
    request = dispatcher._json_file(TASK / 'INSTALL_REQUEST_FROZEN.json')
    need(request.get('schema') == 'wsp-colab-control-create-only-request-v1'
         and request.get('status') == 'READY_FOR_SEPARATE_PARENT_ADMISSION'
         and request.get('source_copy_count') == 14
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
    need(accepted.get('schema') == 'wsp-colab-control-functional-acceptance-v1'
         and accepted.get('status') == 'ALL_REQUIRED_ENTRY_CASES_QUALIFIED'
         and accepted.get('control_closure_sha256') == CONTROL_SHA
         and accepted.get('original_test_source_sha256') ==
         '78b142b43900ff982effa4f213f820ae9b7a84aa59e7c5ffc5a9f593051bd0d7'
         and accepted.get('old_failed_runs_preserved') is True,
         'FUNCTIONAL_QUALIFICATION_INVALID')
    expected = {
        'test_account_launcher_keeps_fixed_identity_override_guard',
        'test_actual_account_launcher_hands_off_to_full_manage_source',
        'test_actual_manage_main_uses_real_profile_contract_and_readonly_sqlite',
        'test_provision_account_mismatch_blocks_before_provider',
        'test_real_private_contract_requires_original_attestation_artifacts',
        'test_schema2_candidate_and_complete_fixture_release_route_correctly',
        'test_schema2_changed_source_and_binding_are_still_rejected',
        'test_unavailable_provider_preserves_original_unknown_without_remote_reads',
    }
    cases = accepted.get('case_evidence')
    need(isinstance(cases, dict) and set(cases) == expected
         and all(isinstance(row, dict) and row.get('outcome') == 'OK' for row in cases.values()),
         'ENTRY_CASE_COVERAGE_INCOMPLETE')
    return {'bytes': len(raw), 'sha256': sha(raw), 'case_count': len(cases)}


def prepare_release_once(dispatcher):
    """Create-only fourteen-file closure; registry is read-only throughout."""
    out = target_fd = None
    copied = []
    stage = 'PREFLIGHT'
    try:
        qualification = load_qualification(dispatcher)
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
            'qualification': qualification, 'source_files': 14, 'registry_writes': 0,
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
                     and len(prepared.get('copied', [])) == 14
                     and prepared.get('full_original_release_validator_passed') is True,
                     'PREPARED_RESULT_INVALID')
        base_raw = exact_file(dispatcher, TASK / 'BASE_RELEASE_MAP.json', 14565, BASE_REGISTRY_SHA)
        candidate_raw = exact_file(dispatcher, TASK / 'CANDIDATE_RELEASE_MAP.json', 14785, CANDIDATE_SHA)
        base, candidate = decode(dispatcher, base_raw), decode(dispatcher, candidate_raw)
        dispatcher._routing_map(base)
        dispatcher._routing_map(candidate)
        need(base['job_registry'] == candidate['job_registry'], 'SCIENTIFIC_REGISTRY_CHANGED')
        before = exact_file(dispatcher, REGISTRY, 14785, CANDIDATE_SHA)
        current = decode(dispatcher, before)
        dispatcher._routing_map(current)
        need(current == candidate and current['control']['directory'] == str(TARGET)
             and current['control']['sha256'] == CONTROL_SHA, 'REGISTERED_CONTROL_CHANGED')
        dispatcher._verify_release(current['control'])
        after = exact_file(dispatcher, REGISTRY, 14785, CANDIDATE_SHA)
        need(before == after, 'REGISTRY_CHANGED_DURING_READBACK')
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
    need(Path(__file__).absolute() == TASK / 'install_shared.py', 'FROZEN_SOURCE_PATH_REQUIRED')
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
