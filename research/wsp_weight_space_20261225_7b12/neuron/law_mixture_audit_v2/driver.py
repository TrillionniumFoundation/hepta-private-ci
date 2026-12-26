"""Single frozen scalar audit with bounded work and persistent failure phases."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import sys
import time

sys.dont_write_bytecode = True
import actual
import core
import pmf_codec
import qualification

ROOT = Path(__file__).resolve().parent


def portable(value, private=False):
    if type(value) is F:
        core.checked(value)
        if private:
            return {'signed_numerator_hex': ('-' if value < 0 else '') + format(abs(value.numerator), 'x'),
                    'denominator_hex': format(value.denominator, 'x')}
        return pmf_codec.record(value)
    if type(value) is dict: return {key: portable(item, private) for key, item in value.items()}
    if type(value) in (list, tuple): return [portable(item, private) for item in value]
    return value


def save(path, value, private=False):
    raw = (json.dumps(portable(value, private), sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    if len(raw) >= 4 << 20: raise ValueError('fixed single-artifact extent exceeded')
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def stop(signum, frame):
    raise TimeoutError('frozen saved-PMF scalar audit budget')


def run():
    start, wall = time.process_time(), time.monotonic()
    out = ROOT / 'run'; out.mkdir(mode=0o700)
    state = {'schema': 'hepta-complete-law-mixture-scalar-audit-v1', 'completed': False,
             'real_scalar_audit_started': False, 'synthetic_qualification_completed': False,
             'new_Actor_DP_gradient_world_policy_parameter_entropy_native_solver_calls': [0] * 9,
             'original_gate_or_owner_scope_changed': False, 'fresh_confirmation': False,
             'known_laws_both_previously_exposed': True, 'physical_compute_price': 'unknown',
             'law_mixture_semantics': 'one fixed whole law per episode; theta weights learned',
             'scope': 'old first development world, frozen root policy mixture only'}

    def phase(name, bounds):
        state['phase'] = name; state['active_work_bounds'] = bounds
        state['scalar_call_starts_at_checkpoint'] = dict(core.COUNTS)
        save(out / 'SUMMARY.json', state)

    try:
        phase('verify_frozen_source_and_saved_inputs', {})
        freeze = json.loads((ROOT / 'SOURCE_FREEZE.json').read_text())
        for name, expected in freeze['files'].items():
            raw = (ROOT / name).read_bytes()
            if {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} != expected:
                raise ValueError('source or input differs from execution freeze')
        protocol = json.loads((ROOT / 'PROTOCOL.json').read_text())
        state['protocol_sha256'] = hashlib.sha256((ROOT / 'PROTOCOL.json').read_bytes()).hexdigest()
        phase('predeclared_synthetic_qualification', {'synthetic_qualification': [0, 1], 'real_PMF_queries': [0, 0]})
        result = qualification.run()
        state['qualification'] = save(out / 'QUALIFICATION.json', result)
        state['synthetic_qualification_completed'] = True
        state['synthetic_scalar_calls_started'] = dict(core.COUNTS)
        core.COUNTS.clear()
        state['real_scalar_audit_started'] = True
        certificate = actual.execute(ROOT, protocol, state, phase)
        phase('exact_certificate_persistence', {'private_certificate_writes': [0, 1]})
        state['exact_certificate'] = save(out / 'CERTIFICATE.private.json', certificate, private=True)
        state['phase'] = 'complete'; state['active_work_bounds'] = {}
        state['completed'] = True
    except BaseException as error:
        state['completed'] = False
        state['failure'] = {'kind': type(error).__name__, 'message': str(error)[:500]}
    finally:
        signal.alarm(0); signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        if state['real_scalar_audit_started']: state['real_scalar_calls_started'] = dict(core.COUNTS)
        else: state['unfinished_synthetic_scalar_calls_started'] = dict(core.COUNTS)
        state['CPU_seconds'] = time.process_time() - start
        state['wall_seconds'] = time.monotonic() - wall
        state['max_RSS_KiB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        try: save(out / 'RESULT.json', state)
        except BaseException as error:
            state['completed'] = False; state['result_write_failure'] = type(error).__name__
        try: save(out / 'SUMMARY.json', state)
        except BaseException: pass
    print(json.dumps({key: state[key] for key in ['completed', 'phase', 'CPU_seconds', 'wall_seconds']}, sort_keys=True))
    return 0 if state['completed'] else 1


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU, (20, 24))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    signal.signal(signal.SIGXCPU, stop); signal.signal(signal.SIGALRM, stop); signal.alarm(30)
    raise SystemExit(run())
