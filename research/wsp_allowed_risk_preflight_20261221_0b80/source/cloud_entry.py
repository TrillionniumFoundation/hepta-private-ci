"""One formal private Colab child, no subprocess, no retries, no allocation."""
from pathlib import Path
import hashlib
import json
import os
import resource
import sys
import sysconfig
import time
import traceback
import zipfile

START = time.monotonic()
WORK = Path.cwd().resolve()
ROOT = WORK / 'risk_preflight'
INPUTS = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT']).resolve()
SOURCE = Path(__file__).resolve()
ATTESTATION = Path(os.environ['HEPTA_PRIVATE_INPUT_ATTESTATION']).resolve()
STDLIB = Path(sysconfig.get_path('stdlib')).resolve()
EVENTS = []
ARTIFACT_NAMES = {'risk_preflight_result.zip', 'risk_preflight_receipt.json'}


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def audit(event, args):
    if event != 'open':
        return
    if isinstance(args[0], int):
        raise ValueError('undeclared descriptor open')
    p = Path(args[0]).resolve()
    mode, flags = args[1] or '', args[2]
    writing = any(c in str(mode) for c in 'wax+') or bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
    own_output = p.is_relative_to(ROOT) or p.parent == WORK and p.name in ARTIFACT_NAMES
    allowed = own_output if writing else own_output or p.is_relative_to(INPUTS) or p.is_relative_to(STDLIB) or p in {SOURCE, ATTESTATION}
    EVENTS.append({'path': str(p), 'writing': writing, 'allowed': allowed})
    if not allowed:
        raise ValueError('entry undeclared open: ' + str(p))


def private_write(path, raw):
    with Path(path).open('xb') as stream:
        stream.write(raw)


sys.addaudithook(audit)
os.umask(0o077)
sys.set_int_max_str_digits(50000)
status, failure, protocol_sha = 1, None, None
try:
    protocol_raw = (INPUTS / 'PREFLIGHT_PROTOCOL_FROZEN.json').read_bytes()
    protocol_sha = hashlib.sha256(protocol_raw).hexdigest()
    protocol = json.loads(protocol_raw)
    if {protocol['artifact'], protocol['receipt_artifact']} != ARTIFACT_NAMES:
        raise ValueError('fixed artifact namespace')
    if identity(SOURCE.read_bytes()) != protocol['files']['cloud_entry.py']:
        raise ValueError('entry source identity')
    attestation = json.loads(ATTESTATION.read_bytes())
    if attestation['schema'] != 'hepta-colab-private-input-attestation-v1' or attestation['all_file_bytes_verified_before_child'] is not True:
        raise ValueError('official input attestation required')
    if attestation['router_binding']['task_id'] != protocol['request_id']:
        raise ValueError('task binding')
    ROOT.mkdir(mode=0o700, exist_ok=False)
    private_write(ROOT / 'PREFLIGHT_PROTOCOL_FROZEN.json', protocol_raw)
    for name, pin in protocol['files'].items():
        raw = SOURCE.read_bytes() if name == 'cloud_entry.py' else (INPUTS / name).read_bytes()
        if identity(raw) != pin:
            raise ValueError('source or manifest identity: ' + name)
        private_write(ROOT / name, raw)
    manifest = json.loads((ROOT / 'PREFLIGHT_INPUTS.json').read_bytes())
    archive_path = INPUTS / protocol['allowed_archive']['name']
    raw_archive = archive_path.read_bytes()
    if identity(raw_archive) != {k: protocol['allowed_archive'][k] for k in ('bytes', 'sha256')}:
        raise ValueError('allowed package identity')
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(manifest['inputs']):
            raise ValueError('allowed package namespace')
        for name in names:
            path = Path(name)
            if path.is_absolute() or '..' in path.parts or not name.startswith('inputs/'):
                raise ValueError('allowed package path')
            raw = archive.read(name)
            if identity(raw) != manifest['inputs'][name]:
                raise ValueError('allowed package member identity')
            target = ROOT / path
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            private_write(target, raw)
    code = (ROOT / 'preflight.py').read_bytes()
    namespace = {'__name__': 'risk_preflight_module', '__file__': str(ROOT / 'preflight.py')}
    exec(compile(code, str(ROOT / 'preflight.py'), 'exec'), namespace)
    context = {'wall_started_monotonic': START, 'cpu_seconds_before_main': time.process_time(),
               'wall_seconds_before_main': time.monotonic() - START,
               'entry_open_events': EVENTS.copy(), 'official_input_attestation': attestation}
    status = namespace['main'](ROOT, protocol_sha, context)
except BaseException as exc:
    failure = {'type': type(exc).__name__, 'message': str(exc), 'frames': [
        {'path': frame.f_code.co_filename, 'line': line, 'function': frame.f_code.co_name}
        for frame, line in traceback.walk_tb(exc.__traceback__)]}

cpu, wall = time.process_time(), time.monotonic() - START
artifact_path = WORK / 'risk_preflight_result.zip'
artifact = identity(artifact_path.read_bytes()) if artifact_path.is_file() else None
receipt = {'schema': 'allowed-risk-preflight-cloud-receipt-v1', 'protocol_sha256': protocol_sha,
           'completed': status == 0 and failure is None and cpu <= 45 and wall <= 60,
           'exit_status_before_receipt': status, 'failure': failure,
           'cpu_seconds_before_receipt': cpu, 'wall_seconds_before_receipt': wall,
           'artifact': artifact, 'python': sys.version, 'uname': list(os.uname()),
           'actual_limits': {name: list(resource.getrlimit(getattr(resource, 'RLIMIT_' + name)))
                             for name in ('CPU', 'AS', 'FSIZE', 'NOFILE', 'CORE')},
           'nice': os.nice(0), 'affinity': sorted(os.sched_getaffinity(0)),
           'entry_open_events_through_artifact_hash': EVENTS.copy(),
           'actor_calls': 0, 'value_DP': 0, 'risk_oracles': 0, 'new_worlds': 0,
           'no_retry': True, 'one_scientific_process': True}
private_write(WORK / 'risk_preflight_receipt.json', jb(receipt))
print(json.dumps({'completed': receipt['completed'], 'protocol_sha256': protocol_sha,
                  'cpu_seconds_after_receipt': time.process_time(),
                  'wall_seconds_after_receipt': time.monotonic() - START,
                  'artifact': artifact}), flush=True)
raise SystemExit(0 if receipt['completed'] else 1)
