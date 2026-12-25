"""One frozen audit of saved Gram/patch words; zero Actor or graph DP execution."""
from fractions import Fraction as F
from pathlib import Path
import argparse
import ctypes
import gzip
import hashlib
import json
import os
import resource
import signal
import sys
import tempfile
import time
import zipfile

sys.dont_write_bytecode = True
import bound_core as C
import qualification

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'run'
IMMUTABLE_BYTES = 0


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(path, value, compressed=False):
    global IMMUTABLE_BYTES
    raw = encoded(value)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError('fixed logical artifact bound')
    if compressed:
        raw = gzip.compress(raw, compresslevel=9, mtime=0)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError('fixed stored artifact bound')
    if IMMUTABLE_BYTES + len(raw) > 12 * 1024 * 1024:
        raise ValueError('fixed cumulative immutable artifact bound')
    fd, temporary = tempfile.mkstemp(prefix='.pending-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary, path)
        sync_dir(path.parent)
        IMMUTABLE_BYTES += len(raw)
    finally:
        os.unlink(temporary)
    return pin(raw)


def snapshot(path, value):
    raw = encoded(value)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError('fixed summary bound')
    fd, temporary = tempfile.mkstemp(prefix='.summary-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, path); sync_dir(path.parent)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def interrupted(signum, frame):
    raise TimeoutError('frozen bounded audit signal')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--parent-pid', type=int, required=True)
    args = parser.parse_args()
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != args.parent_pid:
        raise RuntimeError('exact audit parent-death binding failed')
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, interrupted)
    signal.signal(signal.SIGXCPU, interrupted)
    signal.alarm(40)
    if len(os.sched_getaffinity(0)) != 1:
        raise RuntimeError('single CPU required')
    OUT.mkdir(mode=0o700)
    (OUT / 'events').mkdir(mode=0o700)
    (OUT / 'arms').mkdir(mode=0o700)
    sync_dir(OUT); sync_dir(ROOT)
    cpu, wall = time.process_time(), time.monotonic()
    state = {'schema': 'hepta-schur-to-ndu-saved-matrix-audit-v1', 'completed': False,
             'phase': 'created', 'active_bounds': {}, 'completed_arms': 0,
             'scalar_counter_domain': 'preparation',
             'arms': {}, 'artifacts': {}, 'original_Actor_DP_gradient_new_world_calls': [0] * 4,
             'new_candidate_parameters_entropy_native_solver_calls': [0] * 5,
             'per_state_hidden_features_regenerated': 0,
             'actual_per_state_leverage_or_margin_available': False,
             'policy_quality_adoption_or_stochastic_NDU_claim': False,
             'counter_scope': 'Completed exact scalar summation terms and factor work; not model forwards,optimizer gradients,or hardware FLOPs.',
             'physical_compute_price': 'unknown', 'automatic_retries': 0}
    sequence = 0

    def phase(name, bounds):
        nonlocal sequence
        state.update(phase=name, active_bounds=bounds)
        if state['scalar_counter_domain'] == 'synthetic':
            state['synthetic_counters'] = dict(C.COUNTS)
        elif state['scalar_counter_domain'] == 'saved_matrix':
            state['actual_counters'] = dict(C.COUNTS)
        put(OUT / 'events' / ('%04d.json' % sequence), state)
        sequence += 1
        snapshot(OUT / 'SUMMARY.json', state)

    try:
        phase('verify_frozen_source_and_inputs', {'metadata_reads_only': [0, 1]})
        freeze = json.loads((ROOT / 'SOURCE_FREEZE.json').read_bytes())
        for name, identity in freeze['files'].items():
            if pin((ROOT / name).read_bytes()) != identity:
                raise ValueError('frozen file changed')
        protocol = json.loads((ROOT / 'PROTOCOL.json').read_bytes())
        state['protocol'] = pin((ROOT / 'PROTOCOL.json').read_bytes())
        state['scalar_counter_domain'] = 'synthetic'
        phase('synthetic_algebra_qualification', {'synthetic_fixture_batch': [0, 1], 'original_model_calls': [0, 0]})
        q = qualification.run()
        state['artifacts']['QUALIFICATION.json'] = put(OUT / 'QUALIFICATION.json', q)
        state['synthetic_counters'] = dict(C.COUNTS)
        state['synthetic_qualification_passed'] = True
        C.COUNTS.clear()
        state['scalar_counter_domain'] = 'saved_matrix'
        phase('decode_saved_matrices', {'saved_matrix_closure_decodes': [0, 1]})
        with zipfile.ZipFile(ROOT / 'INPUT.private.zip') as archive:
            if len(archive.namelist()) != len(protocol['input_members']) or set(archive.namelist()) != set(protocol['input_members']):
                raise ValueError('exact input closure')
            data = {}
            for name, identity in protocol['input_members'].items():
                raw = archive.read(name)
                if pin(raw) != identity:
                    raise ValueError('original input member changed')
                data[name] = json.loads(raw)
        selection = data['SELECTION.json']
        G = C.f64_matrix(selection['Gram'], 48, 48)
        H = C.f64_matrix(selection['regularized_Gram'], 48, 48)
        if any(G[i][i] <= 0 for i in range(48)):
            raise ValueError('positive stored Gram diagonal required')
        lower = C.checked(min(G[i][i] for i in range(48)) / (1 << 21))
        barrier = data['CANDIDATES_FROZEN_BEFORE_AUDIT.json']
        if {key: barrier['selection'][key] for key in ['bytes', 'sha256']} != protocol['input_members']['SELECTION.json']:
            raise ValueError('original pre-audit Gram identity')
        if set(barrier['patches']) != set(protocol['arm_order']):
            raise ValueError('original complete arm inventory')
        weights = {}
        for name in protocol['arm_order']:
            member = 'patches/' + name + '.private.json'
            expected = barrier['patches'][name]['patch']
            if {key: expected[key] for key in ['bytes', 'sha256']} != protocol['input_members'][member]:
                raise ValueError('original pre-audit patch pin')
            item = data[member]
            if item['schema'] != 'e6-W2-replacement-v1' or item['base_raw_sha256'] != protocol['original_model_raw_sha256']:
                raise ValueError('original patch model binding')
            if item['arithmetic'] != 'NumPy float64':
                raise ValueError('original numerical model declaration')
            weights[name] = C.f64_matrix(item['w2'], 4, 48)
        parent = weights['parent_f64']
        state['decoded_complete_saved_arms'] = len(weights)
        state['fixed_lower'] = C.public_json(lower)
        phase('exact_fixed_lower_factorization', {'factorizations': [0, 1], 'pivots': [0, 48],
                                                  'reconstruction_terms': [0, 19600]})

        def checkpoint(pivots):
            if pivots % 8 == 0:
                state['observed_completed_pivots'] = pivots
                phase('exact_fixed_lower_factorization', {'remaining_pivots': [0, 48 - pivots],
                                                          'reconstruction_terms': [0, 19600]})

        L, pivots = C.lower_bound_factor(H, lower, checkpoint)
        C.verify_factor(H, lower, L, pivots)
        state['artifacts']['FACTOR.private.json.gz'] = put(OUT / 'FACTOR.private.json.gz', C.exact_json(
            {'lower': lower, 'L': L, 'positive_pivots': pivots,
             'matrix_input': protocol['input_members']['SELECTION.json'],
             'meaning': 'Exact saved-H minus fixed lower times I equals L diag(pivots) L^T.'}), compressed=True)
        state['exact_fixed_lower_certified'] = True
        for name in protocol['arm_order']:
            phase('arm_' + name, {'head_energy_records': [0, 1], 'energy_summation_terms': [0, 9216]})
            delta = [[C.checked(a - b) for a, b in zip(row, reference)]
                     for row, reference in zip(weights[name], parent)]
            row_energies = C.energies(delta, H)
            certificate = C.full_box_certificate(row_energies, lower, 48)
            if name == 'parent_f64' and any(row_energies):
                raise AssertionError('exact parent edit is zero')
            certificate.update(arm=name, reference='parent_f64',
                               patch=protocol['input_members']['patches/' + name + '.private.json'])
            artifact = 'arms/' + name + '.json'
            state['artifacts'][artifact] = put(OUT / artifact, C.public_json(certificate))
            state['arms'][name] = C.public_json(certificate)
            state['completed_arms'] += 1
            phase('arm_complete_' + name, {})
        if (state['completed_arms'] != 14 or C.COUNTS['factorizations_completed'] != 1 or
                C.COUNTS['factor_reconstructions_completed'] != 1 or
                C.COUNTS['head_energy_records_completed'] != 14 or
                C.COUNTS['energy_summation_terms'] != 129024 or
                C.COUNTS['factor_reconstruction_terms'] != 19600 or
                C.COUNTS['square_root_enclosures_completed'] != 14):
            raise AssertionError('complete fixed audit inventory')
        state['completed'] = True
        phase('complete', {})
    except BaseException as error:
        state.update(completed=False, failure_type=type(error).__name__)
    finally:
        signal.alarm(0); signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        if state['scalar_counter_domain'] == 'synthetic':
            state['synthetic_counters'] = dict(C.COUNTS)
        elif state['scalar_counter_domain'] == 'saved_matrix':
            state['actual_counters'] = dict(C.COUNTS)
        state.update(audit_window_CPU_seconds=time.process_time() - cpu,
                     audit_window_wall_seconds=time.monotonic() - wall,
                     immutable_artifact_bytes_before_result=IMMUTABLE_BYTES,
                     max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        try:
            put(OUT / 'RESULT.json', state)
        except BaseException as error:
            state.update(completed=False, result_persistence_failed=True, persistence_failure_type=type(error).__name__)
        finally:
            snapshot(OUT / 'SUMMARY.json', state)
    print(json.dumps({'completed': state['completed'], 'completed_arms': state['completed_arms'],
                      'audit_window_CPU_seconds': state['audit_window_CPU_seconds']}, sort_keys=True))
    return 0 if state['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
