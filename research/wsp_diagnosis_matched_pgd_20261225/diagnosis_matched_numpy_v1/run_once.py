"""Single bounded local fallback; separate NumPy revision, no Torch import."""
import os
import sys
import time
import signal
import resource
from pathlib import Path
import json
import hashlib

START_CPU = time.process_time()
START_WALL = time.perf_counter()
PROGRAM = Path(__file__).resolve().parent
assert len(sys.argv) == 4, 'input-root prior-v2-science-root new-result-root'
INPUTS = Path(sys.argv[1]).resolve()
PRIOR_RESULTS = Path(sys.argv[2]).resolve()
RESULTS = Path(sys.argv[3]).resolve()
RESULTS.mkdir(exist_ok=False)
for key in ['OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    assert os.environ.get(key) == '1', 'ONE_BLAS_THREAD_REQUIRED'
if hasattr(os, 'sched_getaffinity'):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.nice(10)
resource.setrlimit(resource.RLIMIT_CPU, (500, 550))
resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024 * 1024, 1536 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024 * 1024, 32 * 1024 * 1024))


def timed_out(signum, frame):
    raise TimeoutError('FIXED_540_SECOND_WALL_LIMIT')


signal.signal(signal.SIGALRM, timed_out)
signal.alarm(540)
import numpy as np
from io_utils import dump, sha, utc
from qualify_numpy import run as qualify
from science import validate_inputs, fit_case
from cached_quality import run as cached_quality

activity = {'started_at_utc': utc(), 'phase': 'preflight',
            'completed_synthetic_updates': 0, 'completed_real_updates': 0,
            'new_model_calls': 0, 'new_Torch_updates': 0, 'new_direct_solves': 0,
            'completed_cases': 0, 'inflight': None, 'completed': False}


def persist():
    dump(RESULTS / 'PROGRESS.json', activity)


try:
    persist()
    prefreeze = json.loads((PROGRAM / 'ENVIRONMENT_PREFREEZE.json').read_text())
    assert sys.version == prefreeze['python'] and np.__version__ == prefreeze['numpy']
    assert sys.executable == prefreeze['executable']
    assert 'torch' not in sys.modules
    freeze = json.loads((PROGRAM / 'EXECUTION_FREEZE.json').read_text())
    for entry in freeze['program_files']:
        path = PROGRAM / entry['path']
        assert path.stat().st_size == entry['bytes']
        assert sha(path.read_bytes()) == entry['sha256']
    for entry in freeze['input_files']:
        path = INPUTS / entry['path']
        assert path.stat().st_size == entry['bytes']
        assert sha(path.read_bytes()) == entry['sha256']
    protocol = json.loads((PROGRAM / 'PROTOCOL.json').read_text())
    assert protocol['steps_per_domain'] == 1024 and protocol['real_update_ceiling'] == 6144
    environment = {'at_utc': utc(), 'python': sys.version, 'numpy': np.__version__,
                   'executable': sys.executable,
                   'affinity': sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None,
                   'thread_environment': {k: os.environ[k] for k in protocol['thread_variables']},
                   'runtime_is_colab': False, 'Torch_imported': False,
                   'source_freeze_SHA256': sha((PROGRAM / 'EXECUTION_FREEZE.json').read_bytes()),
                   'protocol_SHA256': sha((PROGRAM / 'PROTOCOL.json').read_bytes()),
                   'limits': {'CPU_soft': 500, 'CPU_hard': 550, 'wall_seconds': 540,
                              'address_space_bytes': 1536 * 1024 * 1024,
                              'file_bytes': 32 * 1024 * 1024}}
    dump(RESULTS / 'ENVIRONMENT_BINDING.json', environment)
    activity['phase'] = 'synthetic_qualification'
    persist()

    def qualification_progress(event):
        activity['completed_synthetic_updates'] = event['qualification_updates_completed']
        activity['inflight'] = event
        persist()

    qualification = qualify(progress=qualification_progress)
    dump(RESULTS / 'SYNTHETIC_QUALIFICATION.json', qualification)
    activity['completed_synthetic_updates'] = qualification['synthetic_updates']
    activity['inflight'] = None
    activity['phase'] = 'all_real_input_bridges'
    persist()
    prepared, input_bridge = validate_inputs(PROGRAM, INPUTS, protocol, RESULTS)
    dump(RESULTS / 'INPUT_BRIDGES.json', input_bridge)
    fits = []
    for item in prepared:
        fits.append(fit_case(INPUTS, RESULTS, item, activity, persist))
        activity['completed_cases'] += 1
        persist()
        print(json.dumps({'case_completed': fits[-1]['case'],
                          'real_updates': activity['completed_real_updates']}), flush=True)
    assert activity['completed_real_updates'] == 6144
    assert activity['completed_synthetic_updates'] == 128
    seal = {'sealed_at_utc': utc(), 'all_6144_updates_complete': True,
            'candidates': {fit['case']: {name: {
                'candidate_JSON_SHA256': sha((RESULTS / fit['case'] / (name + '.json')).read_bytes()),
                'candidate_NPZ_SHA256': value['artifact_SHA256'],
                'full_state_NPZ_SHA256': value['full_state_artifact_SHA256'],
                'tensor_identity': value['full_model_tensor_byte_gate']['candidate_tensor_identity']}
                for name, value in fit['candidates'].items()} for fit in fits},
            'validation_predictions_reopened_before_seal': False,
            'test_predictions_reopened_before_seal': False,
            'earlier_v2_validation_and_test_exposure_disclosed': True}
    seal_sha = dump(RESULTS / 'CANDIDATE_SEAL.json', seal)
    activity['phase'] = 'strict_byte_cache_audit'
    persist()
    quality = cached_quality(protocol, PRIOR_RESULTS, fits, RESULTS, seal_sha)
    assert 'torch' not in sys.modules
    summary = {'completed': True, 'cases': 3, 'final_candidates': 6,
               'actual_synthetic_updates': 128, 'actual_real_numpy_PGD_updates': 6144,
               'new_direct_solves': 0, 'new_Adam_updates': 0, 'new_Torch_updates': 0,
               'new_model_calls': 0, 'new_feature_calls': 0,
               'unchanged_original_Torch_PGD_status': 'NOT_EXECUTED',
               'qualification': qualification,
               'input_bridges': input_bridge,
               'fit_result_files': [x['case'] + '/FIT_RESULT.json' for x in fits],
               'candidate_seal_SHA256': seal_sha,
               'cached_quality_SHA256': sha((RESULTS / 'CACHED_QUALITY.json').read_bytes()),
               'cached_quality_CPU_seconds': quality['CPU_seconds'],
               'cached_quality_wall_seconds': quality['wall_seconds'],
               'prior_F32_predictions_reused_only_after_all_tensor_byte_identity': True}
    dump(RESULTS / 'RESULT.json', summary)
    activity.update(completed=True, phase='complete', inflight=None)
except BaseException as error:
    import traceback
    activity.update(completed=False, phase='failed', error_type=type(error).__name__, error=str(error))
    dump(RESULTS / 'FAILURE.json', {'at_utc': utc(), 'activity': activity,
                                  'traceback': traceback.format_exc(),
                                  'no_automatic_retry': True})
    raise
finally:
    signal.alarm(0)
    activity['ended_at_utc'] = utc()
    activity['CPU_seconds'] = time.process_time() - START_CPU
    activity['wall_seconds'] = time.perf_counter() - START_WALL
    activity['maximum_RSS_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    persist()
    dump(RESULTS / 'RUN_RECEIPT.json', activity)
