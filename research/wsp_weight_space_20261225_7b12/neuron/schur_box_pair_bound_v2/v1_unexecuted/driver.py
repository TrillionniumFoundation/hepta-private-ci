"""One fixed 14-head/210-pair saved-word audit; no new model or Gram work."""
from pathlib import Path
import argparse
import ctypes
import io
import json
import os
import resource
import signal
import sys
import time
import zipfile

sys.dont_write_bytecode = True
import box_core as C
import io_utils as I
import qualification

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'run'


def interrupted(signum, frame):
    raise TimeoutError('fixed box/pair audit signal')


def main():
    if not __debug__:
        raise RuntimeError('optimized Python is outside the frozen qualification contract')
    parser = argparse.ArgumentParser()
    parser.add_argument('--parent-pid', type=int, required=True)
    args = parser.parse_args()
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != args.parent_pid:
        raise RuntimeError('parent-death binding failed')
    resource.setrlimit(resource.RLIMIT_CPU, (5, 8))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, interrupted); signal.signal(signal.SIGXCPU, interrupted)
    signal.alarm(12)
    if len(os.sched_getaffinity(0)) != 1:
        raise RuntimeError('single CPU required')
    OUT.mkdir(mode=0o700)
    (OUT / 'events').mkdir(mode=0o700); (OUT / 'arms').mkdir(mode=0o700)
    I.sync_dir(OUT); I.sync_dir(ROOT)
    cpu, wall = time.process_time(), time.monotonic()
    state = {'schema': 'hepta-saved-Schur-box-action-pair-result-v1', 'completed': False,
             'phase': 'created', 'active_bounds': {}, 'counter_domain': 'metadata',
             'completed_arms': 0, 'artifacts': {}, 'arms': {},
             'new_Gram_feature_Actor_DP_gradient_world_parameter_entropy_calls': [0] * 8,
             'new_factorization_head_energy_native_optimizer_solver_calls': [0] * 5,
             'actual_state_gaps_or_floating_implementation_bounds_available': False,
             'NDU_quality_adoption_or_tight_reachable_domain_claim': False,
             'all_row_or_pair_extrema_simultaneously_attainable_claim': False,
             'physical_compute_price': 'unknown', 'automatic_retries': 0}
    event = 0

    def phase(name, bounds):
        nonlocal event
        state.update(phase=name, active_bounds=bounds)
        if state['counter_domain'] in ('synthetic', 'saved_words'):
            state[state['counter_domain'] + '_counters'] = dict(C.COUNTS)
        I.put(OUT / 'events' / ('%04d.json' % event), state)
        event += 1
        I.snapshot(OUT / 'SUMMARY.json', state)

    try:
        phase('frozen_metadata', {'metadata_reads_only': [0, 1]})
        freeze = json.loads((ROOT / 'SOURCE_FREEZE.json').read_bytes())
        for name, expected in freeze['files'].items():
            if I.pin((ROOT / name).read_bytes()) != expected:
                raise ValueError('frozen source/input changed')
        protocol = json.loads((ROOT / 'PROTOCOL.json').read_bytes())
        state['protocol'] = I.pin((ROOT / 'PROTOCOL.json').read_bytes())
        state['counter_domain'] = 'synthetic'
        phase('synthetic_box_secant_qualification', {'qualification_batches': [0, 1], 'original_model_calls': [0, 0]})
        q = qualification.run()
        state['artifacts']['QUALIFICATION.json'] = I.put(OUT / 'QUALIFICATION.json', q)
        state['synthetic_qualification_passed'] = True
        state['synthetic_counters'] = dict(C.COUNTS)
        C.COUNTS.clear(); state['counter_domain'] = 'saved_words'
        phase('verify_prior_complete_certificate_and_patches', {'saved_closure_reads': [0, 1]})
        raw = {}
        with zipfile.ZipFile(ROOT / 'INPUT.private.zip') as archive:
            if len(archive.namelist()) != 4 or set(archive.namelist()) != set(protocol['input_members']):
                raise ValueError('complete input member set')
            for name, identity in protocol['input_members'].items():
                data = archive.read(name)
                if I.pin(data) != identity:
                    raise ValueError('prior artifact identity')
                raw[name] = data
        prior = json.loads(raw['PRIOR_RESULT.json'])
        execution = json.loads(raw['PRIOR_EXECUTION.json'])
        prior_freeze = json.loads(raw['PRIOR_SOURCE_FREEZE.json'])
        if (execution['scientific_completed'] is not True or execution['returncode'] != 0 or
                execution['artifacts']['run/RESULT.json'] != I.pin(raw['PRIOR_RESULT.json']) or
                prior_freeze['files']['INPUT.private.zip'] != I.pin(raw['PRIOR_INPUT.private.zip']) or
                prior['protocol'] != prior_freeze['files']['PROTOCOL.json'] or
                prior['completed'] is not True or prior['active_bounds'] != {} or
                prior['completed_arms'] != 14 or prior['exact_fixed_lower_certified'] is not True or
                set(prior['arms']) != set(protocol['arm_order'])):
            raise ValueError('previous complete bound provenance')
        weights = {}
        with zipfile.ZipFile(io.BytesIO(raw['PRIOR_INPUT.private.zip'])) as archive:
            expected_names = {'SELECTION.json', 'CANDIDATES_FROZEN_BEFORE_AUDIT.json'}
            expected_names.update('patches/' + a + '.private.json' for a in protocol['arm_order'])
            if len(archive.namelist()) != 16 or set(archive.namelist()) != expected_names:
                raise ValueError('previous complete saved-patch closure')
            barrier = json.loads(archive.read('CANDIDATES_FROZEN_BEFORE_AUDIT.json'))
            if set(barrier['patches']) != set(protocol['arm_order']):
                raise ValueError('previous pre-audit arm inventory')
            for name in protocol['arm_order']:
                member = 'patches/' + name + '.private.json'
                data = archive.read(member)
                expected = barrier['patches'][name]['patch']
                if I.pin(data) != prior['arms'][name]['patch'] or I.pin(data) != {key: expected[key] for key in ['bytes', 'sha256']}:
                    raise ValueError('prior arm and original patch identity')
                item = json.loads(data)
                if (item['schema'] != 'e6-W2-replacement-v1' or
                        item['base_raw_sha256'] != protocol['original_model_raw_sha256'] or
                        item['arithmetic'] != 'NumPy float64'):
                    raise ValueError('original model and precision binding')
                weights[name] = C.f64_rows(item['w2'])
        state['reused_prior_certificate_verified'] = True
        state['decoded_original_patch_count'] = len(weights)
        parent = weights['parent_f64']
        for name in protocol['arm_order']:
            phase('arm_' + name, {'head_certificates': [0, 1], 'L1_terms': [0, 624],
                                  'Q80_roots': [0, 4], 'action_pairs': [0, 15]})
            delta = [[C.checked(a - b) for a, b in zip(row, reference)]
                     for row, reference in zip(weights[name], parent)]
            old = prior['arms'][name]
            energy = [C.from_record(x) for x in old['exact_row_energies']]
            leverage = C.from_record(old['uniform_tanh_box_leverage_upper'])
            if len(energy) != 4 or any(x < 0 for x in energy) or leverage <= 0:
                raise ValueError('previous exact energy domain')
            row_upper = [C.root_upper(C.checked(x * leverage)) for x in energy]
            old_common = C.from_record(old['uniform_legal_score_error_upper_Q80'])
            cert = C.certify(delta, row_upper, old_common)
            if name == 'parent_f64' and cert['refined_common_score_upper'] != 0:
                raise AssertionError('identity candidate must retain zero bound')
            cert.update(arm=name, reference='parent_f64', patch=old['patch'],
                        prior_complete_result=I.pin(raw['PRIOR_RESULT.json']),
                        common_upper_strictly_smaller=cert['refined_common_score_upper'] < old_common,
                        pair_bounds_strictly_smaller_than_prior_two_common=sum(
                            row['bound'] < 2 * old_common for row in cert['action_pairs'].values()))
            value = C.record(cert)
            artifact = 'arms/' + name + '.json'
            state['artifacts'][artifact] = I.put(OUT / artifact, value)
            state['arms'][name] = value; state['completed_arms'] += 1
            phase('arm_complete_' + name, {})
        if (state['completed_arms'] != 14 or C.COUNTS['L1_absolute_summation_terms'] != 8736 or
                C.COUNTS['L1_forms_completed'] != 182 or C.COUNTS['Q80_root_bounds_completed'] != 56 or
                C.COUNTS['action_pair_certificates_completed'] != 210):
            raise AssertionError('complete frozen actual algebra inventory')
        state['completed'] = True
        phase('complete', {})
    except BaseException as error:
        state.update(completed=False, failure_type=type(error).__name__)
    finally:
        signal.alarm(0); signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        if state['counter_domain'] in ('synthetic', 'saved_words'):
            state[state['counter_domain'] + '_counters'] = dict(C.COUNTS)
        state.update(audit_window_CPU_seconds=time.process_time() - cpu,
                     audit_window_wall_seconds=time.monotonic() - wall,
                     max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                     immutable_artifact_bytes_before_result=I.IMMUTABLE_BYTES)
        try:
            I.put(OUT / 'RESULT.json', state)
        except BaseException as error:
            state.update(completed=False, result_persistence_failed=True, persistence_failure_type=type(error).__name__)
        finally:
            I.snapshot(OUT / 'SUMMARY.json', state)
    print(json.dumps({'completed': state['completed'], 'completed_arms': state['completed_arms'],
                      'audit_window_CPU_seconds': state['audit_window_CPU_seconds']}, sort_keys=True))
    return 0 if state['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
