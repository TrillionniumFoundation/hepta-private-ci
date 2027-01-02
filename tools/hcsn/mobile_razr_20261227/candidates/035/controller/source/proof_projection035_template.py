"""Pure HOST projection of one actual completed signed 035 verification."""
import copy
import hashlib
import json
import stat
import types
from pathlib import Path

GATE = None


def need(ok, why):
    if not ok:
        raise RuntimeError('PROJECTION035_' + why)


def read_ref(row):
    need(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}, 'closed file pin')
    path = Path(row['path'])
    before = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1, 'regular file')
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
         and len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256'], 'unchanged pin')
    return raw


def ref(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def verify_actual035(request):
    need(type(GATE) is dict, 'actual gate has not been frozen')
    raw = read_ref(GATE)
    gate = types.ModuleType('projection035_original_gate')
    gate.__file__ = GATE['path']
    exec(compile(raw, GATE['path'], 'exec'), gate.__dict__)
    original = gate.verify_actual035(request)
    proof = copy.deepcopy(original)
    observed = {k: read_ref(proof['actual_refs'][k]) for k in ('build_result', 'sign_result', 'signing_input')}
    signed = json.loads(observed['sign_result'])
    config = json.loads(observed['signing_input'])
    completion = proof['completion_refs']
    for row in completion.values():
        read_ref(row)
    proof['actual_refs'].update(completion)
    commands = [row for row in signed['commands'] if row['label'] == 'signed-certificate']
    need(len(commands) == 1 and commands[0]['returncode'] == 0
         and commands[0]['network_disabled'] is True, 'original signature command')
    command = commands[0]
    proof['signature_verification'] = {
        'evidence_source': 'actual_passed_functional035_signer_signed-certificate_command',
        'new_verification_invocation': False, 'sign_result_ref': proof['actual_refs']['sign_result'],
        'tool': {k: config['tools']['apksigner'][k] for k in ('path', 'bytes', 'sha256')},
        'java': {k: config['tools']['java'][k] for k in ('path', 'bytes', 'sha256')},
        'stdout': {'bytes': command['stdout_bytes'], 'sha256': command['stdout_sha256']},
        'stderr': {'bytes': command['stderr_bytes'], 'sha256': command['stderr_sha256']},
        'exit_code': 0, 'timed_out': False, 'certificate_sha256': signed['certificate_sha256'],
        'apk_sha256': proof['product']['apk']['sha256']}
    for key, before in observed.items():
        need(read_ref(proof['actual_refs'][key]) == before, 'evidence changed')
    for row in completion.values():
        read_ref(row)
    need(read_ref(GATE) == raw, 'gate changed')
    proof['controller_projection_source'] = ref(Path(__file__).resolve())
    proof['controller_projection_phone_operations'] = 0
    need({k: proof[k] for k in original} == {**original, 'actual_refs': proof['actual_refs']},
         'original fields preserved except completion refs')
    return proof
