"""Execute the original frozen 101-job RR NDU/proper-risk study exactly once."""

import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import threading
import time
import traceback

ROOT = Path('/home/qq/HeptaRuntimeTasks/ndu-rr-constrained-training-b388-ai395-v2')
CV = Path('/home/qq/HeptaRuntimeTasks/ndu-media-cv-b388-ai395-cross-profile-v1')
INPUT = Path('/home/qq/HeptaRuntimeTasks/ndu-media-cv-b388-linux-v2/admitted')
RR = Path('/home/qq/HeptaRuntimeTasks/ndu-neural-positive-rr-b388-ai395-v1')
TRAINING = Path('/home/qq/HeptaRuntimeTasks/ndu-actor-information-qualification-b388-ai395-v1/training-v5')
SOURCE = ROOT / 'candidate'
SOURCE_SHA = 'a5a917d63b7584baa67efe8678b8316f2bdf4d7da1496201220f9d80fdaeae5f'
PROTOCOL_SHA = 'd2d8932dfcd00ac29719ee0ad250d9aec29c21c90253f15295d41868534989e3'
REGISTRATION_SHA = 'a0621e6bf57508aff41472b9a4377604554a127cc1377793dcab7067adf88517'
POPULATION_SHA = 'b3f8c8e2c6fbe50b34ee3a73ce3b0bd50734970910f3c3151e2977ccba87905f'
BUNDLE_SHA = '1f78b332d06bc629750088ba749e8f82d2047636510cd86417f3afa687b13d20'
BUNDLE_BYTES = 87252
BUNDLE_MEMBERS = 32
BUNDLE_EXPANDED_BYTES = 2717801
RECOVERY_REFERENCE_SHA = '477106d53a62daaf5f7d1de3914ec959e8a86c40e49238e0652a281115926116'
WORKERS = 2
GIB = 1024**3
EXPECTED_ENV = {'python': '3.14.4', 'torch': '2.13.0+rocm10.0.0',
                'numpy': '2.5.2', 'Pillow': '12.3.0'}
RR_PINS = {
    'RESULTS.json': 'b49d079367c119799fbe999eb847370e4a1f7f65fcc22d98b38610bb235da820',
    'ADMISSION.json': '501bd972ac6c12f7cf55472e41941b0626b804e0542ecc75bd57680466517ba4',
    'COMPONENTS.json': 'aced19c93eedbb15bdc0dd21735e3503a140a8978d838c6f179c7f7ea021b488',
    'ALL_PREDRAWN_SHAPES.json': '8402a8d8260fd37306f5717f63d35547f465bbed57c9ce842995202d2ac82967',
}
CV_PINS = {
    'RESULTS.json': '9cad17a20fcbaf5a1ddc8729294aa9fc0840ed2af2e02c7a4a71783137b49ec6',
    'ADMISSION.json': '09945e9cc39d594ea8de00b13a79783912e2a4bf1dbb5212de9ad5f5a15e0135',
    'COMPONENTS.json': '42fe3f35fd105a56718bdb44c09118921bf4f2e963301ec75e7f790db0fccfa9',
    'KERNEL_V5_QUALIFICATION.json': '1981624d7c9bb88366e201ac10e13fda30a2d6ff8da8c022d27061ab34017efe',
}
ENV = dict(os.environ)
ENV.update(CUDA_VISIBLE_DEVICES='', HIP_VISIBLE_DEVICES='', MKL_NUM_THREADS='1',
           OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
START = time.time()
LOCK = threading.RLock()
STOP_NEW = threading.Event()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def verify_source(directory, manifest, expected):
    require(sha(directory / manifest) == expected, 'Source manifest mismatch: ' + str(directory))
    declared = read(directory / manifest)['files']
    members = list(directory.rglob('*'))
    require(not any(path.is_symlink() for path in members), 'Aliased scientific source')
    require({p.relative_to(directory).as_posix() for p in members if p.is_file()} == set(declared) | {manifest},
            'Incomplete or augmented frozen source: ' + str(directory))
    for name, expected_file in declared.items():
        require(sha(directory / name) == expected_file, 'Frozen source member changed: ' + name)


STATE = {
    'schema': 'hepta.actual-RR-NDU-risk-101-job.platform.v2',
    'request_id': 'ndu-rr-constrained-training-b388-ai395-v2',
    'backend': 'HeptaRuntime AI395 Linux CPU; private Linux fallback, not cloud',
    'entry_sha256': sha(Path(__file__)), 'source_manifest_sha256': SOURCE_SHA,
    'protocol_sha256': PROTOCOL_SHA, 'registration_sha256': REGISTRATION_SHA,
    'population_sha256': POPULATION_SHA, 'workers': WORKERS,
    'registered_jobs': 101, 'registered_training_runs': 8, 'registered_endpoints': 9,
    'registered_candidate_roots': 9252, 'registered_original_reference_paths': 12,
    'registered_encoder_calls': 2325, 'registered_autograd_calls': 975,
    'registered_optimizer_updates': 960, 'registered_nominal_comparisons': 64,
    'no_scientific_draw_by_wrapper': True, 'no_temporary_neural_smoke': True,
    'automatic_retry': False, 'historical_unknown_jobs_replayed': False,
    'all_raw_originals_retained': True, 'complete': False, 'scientific_complete': False,
    'phase': 'platform_admission', 'jobs': {}, 'controls': {},
    'started_unix': START, 'journal_sequence': 0,
}


def persist(event=None):
    with LOCK:
        if event is not None:
            STATE['journal_sequence'] += 1
            row = {'sequence': STATE['journal_sequence'], 'observed_unix': time.time(), **event}
            with (ROOT / 'DISPATCH_JOURNAL.jsonl').open('a') as stream:
                stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
        STATE['elapsed_seconds'] = time.time() - START
        path = ROOT / 'STATUS.json.new'
        with path.open('w') as stream:
            json.dump(STATE, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(path, ROOT / 'STATUS.json')


def immutable_sources():
    verify_source(SOURCE, 'SOURCE_MANIFEST.json', SOURCE_SHA)
    for directory, manifest, digest in (
        (CV / 'admitted/v5/source', 'NUMERICAL_SOURCE_MANIFEST.json',
         'a48728f2f56c1599d4b5f312a7cc62d1809a296a7d39e1fd96bd3bf50093799e'),
        (CV / 'admitted/v5/candidate', 'SOURCE_MANIFEST.json',
         '13b9de4dce9e297a264d1725526b26d3c7e8422f41949af061dc8c9fcb3705e3'),
        (RR / 'candidate', 'SOURCE_MANIFEST.json',
         'd5b7d2eb2d4eedcc678141ec49f00f9813c30016da2bc62d198fe6f4df950536'),
        (TRAINING, 'SOURCE_MANIFEST.json',
         'cb5cefaf269814ce595b644c35b9da1a3272965960ed5bb040b2a013309f130d')):
        verify_source(directory, manifest, digest)
    require(sha(SOURCE / 'RECOVERY_REFERENCE.json') == RECOVERY_REFERENCE_SHA,
            'Original30-step recovery reference changed')
    require(sha(SOURCE / 'PROTOCOL.json') == PROTOCOL_SHA
            and sha(SOURCE / 'REGISTRATION.json') == REGISTRATION_SHA, 'Registered study changed')


def base_arguments():
    return ['--source', str(CV / 'admitted/v5/source'),
            '--cv-source', str(CV / 'admitted/v5/candidate'),
            '--rr-source', str(RR / 'candidate'), '--training-source', str(TRAINING),
            '--ancestors', str(INPUT / 'ancestors'), '--data', str(INPUT / 'data'),
            '--rr-qualification', str(RR / 'rr-output')]


def archive_files(token, roots):
    members = []
    for directory in roots:
        if not directory.exists():
            continue
        for path in sorted(directory.rglob('*')):
            require(not path.is_symlink() and (path.is_file() or path.is_dir()), 'Aliased output artifact')
            if path.is_file():
                members.append(path)
    require(len(members) == len(set(members)), 'Duplicate archive member')
    # Regular files remain unchanged; only export containers are split.
    batches, current, weight = [], [], 0
    for path in members:
        cost = ((path.stat().st_size + 511) // 512) * 512 + 4096
        require(cost <= 768 * 1048576, 'One original artifact exceeds this registered export part size')
        if current and weight + cost > 768 * 1048576:
            batches.append(current)
            current, weight = [], 0
        current.append(path)
        weight += cost
    if current:
        batches.append(current)
    rows = []
    for index, batch in enumerate(batches):
        path = ROOT / 'archives' / f'{token}.part-{index:03d}.tar.gz'
        with tarfile.open(path, 'x:gz', compresslevel=1) as package:
            for member in batch:
                package.add(member, arcname=member.relative_to(ROOT).as_posix(), recursive=False)
        require(path.stat().st_size <= GIB, 'Export part exceeds official one-GiB collection limit')
        rows.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path),
                     'part_index': index, 'part_count': len(batches), 'member_files': len(batch),
                     'original_bytes': sum(p.stat().st_size for p in batch), 'at_most_1_GiB': True,
                     'raw_originals_retained': True})
    require(sum(row['member_files'] for row in rows) == len(members), 'Archive omitted original files')
    return rows


def mark_blocked(job, reason):
    with LOCK:
        if job['job_id'] not in STATE['jobs']:
            STATE['jobs'][job['job_id']] = {'state': 'not_started', 'reason': reason}
            persist({'event': 'registered_job_not_started', 'job_id': job['job_id'], 'reason': reason})


def run_job(job):
    name, role = job['job_id'], job['role']
    if STOP_NEW.is_set():
        mark_blocked(job, 'earlier_failure_in_original_study')
        return False
    token = name.replace('/', '__')
    runtime = ROOT / 'runtime' / token
    runtime.mkdir(parents=True, exist_ok=False)
    output = ROOT / 'blocks' / name
    output.parent.mkdir(parents=True, exist_ok=True)
    require(not output.exists(), 'A scientific job cannot be resumed or overwritten')
    command = [sys.executable, '-B', str(SOURCE / 'study_runner.py'), *base_arguments(),
               '--job-id', name, '--output', str(output)]
    if role != 'PREFLIGHT':
        require(STATE.get('bridge_verified') is True, 'No actual bridge qualification')
        command += ['--bridge-qualification', str(ROOT / 'blocks/PREFLIGHT')]
    if job['previous'] is not None:
        require(STATE['jobs'][job['previous']]['state'] == 'complete', 'Incomplete original predecessor')
        command += ['--predecessor', str(ROOT / 'blocks' / job['previous'])]
    if role in ('FIT', 'CONFIRMATION'):
        require(STATE.get('all_endpoints_frozen') is True, 'Missing complete nine-model freeze')
        command += ['--freeze', str(ROOT / 'freeze')]
    if role == 'CONFIRMATION':
        require(STATE.get('FIT_selection_frozen') is True, 'Missing all18 FIT selection freeze')
        command += ['--selection', str(ROOT / 'selection')]
    launched = time.time()
    receipt = {'job_id': name, 'role': role, 'command': command, 'previous': job['previous'],
               'registered_cases': len(job['cases']), 'start_unix': launched,
               'automatic_retry': False, 'state': 'launch_intent', 'scientific_complete': False}
    write(runtime / 'LAUNCH.json', receipt)
    with LOCK:
        STATE['jobs'][name] = {'state': 'running', 'start_unix': launched, 'output': str(output)}
    persist({'event': 'scientific_launch_once', 'job_id': name, 'role': role,
             'previous': job['previous'], 'start_unix': launched})
    try:
        with (runtime / 'stdout.log').open('xb') as stdout, (runtime / 'stderr.log').open('xb') as stderr:
            child = subprocess.run(command, cwd=SOURCE, env=ENV, stdout=stdout, stderr=stderr,
                                   check=False, timeout=1800)
        receipt['exit_code'] = child.returncode
        require(child.returncode == 0, 'Original scientific job failed; no automatic retry')
        result = read(output / 'RESULTS.json')
        require(result['job_id'] == name and len(result['cases']) == len(job['cases']), 'Incomplete original cases')
        pins = result['source_pins']
        require(pins['source_manifest_sha256'] == SOURCE_SHA and pins['protocol_sha256'] == PROTOCOL_SHA
                and pins['population_sha256'] == POPULATION_SHA, 'Result source binding differs')
        require((output / 'ALL_FILES.json').is_file() and not (output / 'FAILED.json').exists(), 'Failed or uninventoried prefix')
        counts = result['counts']
        shapes = read(output / 'ALL_PREDRAWN_SHAPES.json')
        require(counts == shapes['counts'] and shapes['all_this_job_auxiliary_shapes_precede_every_new_model_call'],
                'Original pre-model shape ownership differs')
        for operation in ('encode', 'shared', 'stop', 'decoder', 'emission', 'delivery',
                          'target_readback', 'kernel_loss', 'autograd', 'gradient_clip', 'optimizer_step'):
            require(result['actual_operations'].get(operation + '_attempt', 0)
                    == result['actual_operations'].get(operation + '_returned', 0) == counts[operation],
                    'Incomplete actual operation: ' + operation)
        if role == 'PREFLIGHT':
            require(result['status'] == 'complete_registered_RR_proper_risk_bridge_qualification'
                    and result['actual_autograd_calls'] == 15 and result['actual_optimizer_updates'] == 0
                    and counts['delivery'] == 27 and counts['shared'] == 81 and counts['encode'] == 15,
                    'Actual full bridge qualification did not pass')
            zero = read(output / 'ZERO_UPDATE_RESTORED.json')
            require(result['zero_update_checkpoint_qualification_sha256'] == sha(output / 'ZERO_UPDATE_RESTORED.json')
                    and zero['status'] == 'complete_actual_zero_update_safe_checkpoint_roundtrip'
                    and zero['source_pins'] == pins and zero['actual_second_instance_restore'] is True
                    and zero['weights_only_load_remains_true'] is True and zero['safe_globals_extended'] is False
                    and zero['all_environment_version_metadata_builtin_str'] is True
                    and zero['checkpoint_sha256'] == sha(output / 'ZERO_UPDATE.pt')
                    and zero['checkpoint_receipt_sha256'] == sha(output / 'ZERO_UPDATE.json')
                    and len(zero['optimizer_step_counts']) == 55 and set(zero['optimizer_step_counts'].values()) == {0}
                    and zero['new_forward_paths'] == zero['new_autograd_calls'] == zero['new_optimizer_updates'] == 0
                    and result['actual_operations']['restore_attempt'] == result['actual_operations']['restore_returned'] == 1,
                    'Actual safe zero-update checkpoint/Adam/dual restore gate failed')
            receipt['zero_update_checkpoint_qualification_sha256'] = sha(output / 'ZERO_UPDATE_RESTORED.json')
        elif role == 'TRAIN':
            require(result['status'] == 'complete_registered_NDU_training_block'
                    and result['actual_optimizer_updates'] == result['actual_autograd_calls'] == 15
                    and result['completed_updates'] == 15 * (job['block'] + 1), 'Wrong complete training prefix')
            require(sha(output / 'FINAL.pt') == result['final_checkpoint_sha256']
                    and sha(output / 'FINAL.json') == result['final_receipt_sha256']
                    and sha(output / 'RESTORED.json') == result['restored_receipt_sha256'],
                    'Original model/Adam/dual payload or actual restore receipt differs')
            require(read(output / 'RESTORED.json')['actual_second_instance_restore'] is True, 'No actual full restore')
            original = read(SOURCE / 'RECOVERY_REFERENCE.json')['original_failed_training_prefixes']
            if name in original:
                replay = read(output / 'ORIGINAL_FAILED_PREFIX_PARITY.json')
                require(result['original_failed_prefix_parity_sha256'] == sha(output / 'ORIGINAL_FAILED_PREFIX_PARITY.json')
                        and replay['status'] == 'all15_original_failed_prefix_updates_replayed_exactly'
                        and replay['original_reference_sha256'] == RECOVERY_REFERENCE_SHA
                        and replay['job_id'] == name and replay['replayed_updates'] == 15
                        and replay['original_final_receipt_sha256'] == original[name]['final_receipt_sha256']
                        and replay['all_raw_and_clipped_full_gradient_tensor_hashes_equal'] is True
                        and replay['all_model_Adam_dual_transitions_and_scalar_bits_equal'] is True
                        and replay['original15_updates_still_count_as_failed_study_cost'] is True
                        and replay['original_failure_reclassified_as_success'] is False,
                        'The metadata-only recovery changed an original completed scientific update')
                receipt['original_failed_prefix_parity_sha256'] = sha(output / 'ORIGINAL_FAILED_PREFIX_PARITY.json')
            else:
                require(result['original_failed_prefix_parity_sha256'] is None,
                        'An unregistered prefix was relabeled as historical replay')
        else:
            require(result['status'] == 'complete_registered_NDU_' + role + '_block'
                    and result['actual_autograd_calls'] == result['actual_optimizer_updates'] == 0,
                    'Wrong complete fixed-endpoint evaluation')
        receipt.update(state='complete', scientific_complete=True, counts=counts,
                       result_sha256=sha(output / 'RESULTS.json'), inventory_sha256=sha(output / 'ALL_FILES.json'),
                       science_wall_seconds=result['wall_seconds'], science_cpu_seconds=result['cpu_seconds'])
    except BaseException as error:
        STOP_NEW.set()
        receipt.update(state='failed', error={'class': type(error).__name__, 'message': str(error),
                                             'traceback': traceback.format_exc()})
    finally:
        receipt['ended_scientific_unix'] = time.time()
        for label in ('stdout', 'stderr'):
            path = runtime / (label + '.log')
            receipt[label + '_sha256'] = sha(path) if path.is_file() else None
        try:
            receipt['archives'] = archive_files(token, [output, runtime])
        except BaseException as error:
            STOP_NEW.set()
            receipt.update(state='evidence_packaging_failed', packaging_error={
                'class': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()})
        receipt['end_unix'] = time.time()
        receipt['elapsed_seconds_including_archive'] = time.time() - launched
        write(runtime / 'EXECUTION.json', receipt)
        with LOCK:
            STATE['jobs'][name] = {'state': receipt['state'], 'scientific_complete': receipt['scientific_complete'],
                                  'runtime_receipt_sha256': sha(runtime / 'EXECUTION.json'),
                                  'result_sha256': receipt.get('result_sha256'),
                                  'start_unix': launched, 'end_unix': receipt['end_unix']}
        persist({'event': 'scientific_job_terminal', 'job_id': name, 'role': role,
                 'state': receipt['state'], 'scientific_complete': receipt['scientific_complete'],
                 'result_sha256': receipt.get('result_sha256')})
        print(json.dumps({'job_id': name, 'state': receipt['state'],
                          'elapsed_seconds': receipt['elapsed_seconds_including_archive']}), flush=True)
    return receipt['state'] == 'complete'


def batch(jobs, label):
    require(not STOP_NEW.is_set(), 'An original failure prevents the next phase')
    STATE['phase'] = label
    persist({'event': 'stage_started', 'stage': label, 'registered_jobs': [j['job_id'] for j in jobs]})
    pending, cursor, outcomes = {}, 0, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        while cursor < len(jobs) or pending:
            while cursor < len(jobs) and len(pending) < WORKERS and not STOP_NEW.is_set():
                job = jobs[cursor]
                cursor += 1
                pending[pool.submit(run_job, job)] = job
            if not pending:
                break
            done, _ = concurrent.futures.wait(pending, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in done:
                job = pending.pop(future)
                try:
                    outcomes.append(future.result())
                except BaseException as error:
                    STOP_NEW.set()
                    with LOCK:
                        STATE['jobs'][job['job_id']] = {'state': 'platform_exception', 'error': {
                            'class': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}}
                    persist({'event': 'scientific_launch_or_platform_exception', 'job_id': job['job_id']})
                    outcomes.append(False)
        for job in jobs[cursor:]:
            mark_blocked(job, 'earlier_failure_in_original_stage')
    complete = len(outcomes) == len(jobs) and all(outcomes)
    persist({'event': 'stage_all_terminal', 'stage': label, 'all_registered_jobs_complete': complete})
    require(complete, 'Incomplete original stage; no later study phases may run')


def control(name, command, timeout):
    require(not STOP_NEW.is_set(), 'An original failure prevents a control phase')
    runtime = ROOT / 'runtime' / name
    runtime.mkdir(parents=True, exist_ok=False)
    receipt = {'name': name, 'command': command, 'start_unix': time.time(),
               'new_forward_paths': 0, 'automatic_retry': False, 'complete': False}
    write(runtime / 'LAUNCH.json', receipt)
    STATE['phase'] = name
    persist({'event': 'control_launch_once', 'name': name})
    try:
        with (runtime / 'stdout.log').open('xb') as stdout, (runtime / 'stderr.log').open('xb') as stderr:
            process = subprocess.run(command, cwd=SOURCE, env=ENV, stdout=stdout, stderr=stderr,
                                     check=False, timeout=timeout)
        receipt['exit_code'] = process.returncode
        require(process.returncode == 0, 'Original complete-population control failed: ' + name)
        receipt['complete'] = True
    except BaseException as error:
        STOP_NEW.set()
        receipt['error'] = {'class': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
        raise
    finally:
        receipt['end_unix'] = time.time()
        for label in ('stdout', 'stderr'):
            file = runtime / (label + '.log')
            receipt[label + '_sha256'] = sha(file) if file.is_file() else None
        write(runtime / 'EXECUTION.json', receipt)
        STATE['controls'][name] = {'complete': receipt['complete'], 'start_unix': receipt['start_unix'],
                                  'end_unix': receipt['end_unix'], 'receipt_sha256': sha(runtime / 'EXECUTION.json')}
        persist({'event': 'control_terminal', 'name': name, 'complete': receipt['complete']})


error = None
registered = []
require(not any((ROOT / name).exists() for name in
                ('PLATFORM_ONCE_CLAIM.json', 'STATUS.json', 'EXECUTION.json',
                 'DISPATCH_JOURNAL.jsonl', 'blocks', 'candidate', 'archives')),
        'This identity has prior effects and may not be resumed')
write(ROOT / 'PLATFORM_ONCE_CLAIM.json', {'entry_sha256': STATE['entry_sha256'],
      'claimed_unix': time.time(), 'automatic_retry_or_resume': False})
try:
    os.umask(0o077)
    resources = {r.split(':')[0]: r.split(':', 1)[1].strip() for r in Path('/proc/meminfo').read_text().splitlines()}
    disk = os.statvfs(ROOT)
    available = int(resources['MemAvailable'].split()[0]) * 1024
    free = disk.f_bavail * disk.f_frsize
    require(available >= 16 * GIB and free >= 128 * GIB and disk.f_favail >= 3000000,
            'Actual two-worker memory/disk/inode admission is insufficient')
    STATE['admission_resources'] = {'available_memory_bytes': available, 'free_bytes': free,
                                  'free_inodes': disk.f_favail, 'logical_cpus': os.cpu_count(), 'load': os.getloadavg()}
    bundle = ROOT / 'RR_CONSTRAINED_TRAINING_SOURCE_V2.tar.xz'
    require(bundle.stat().st_size == BUNDLE_BYTES and sha(bundle) == BUNDLE_SHA, 'Frozen source archive differs')
    with tarfile.open(bundle, 'r:xz') as package:
        members = package.getmembers()
        names = [m.name for m in members]
        require(len(members) == len(set(names)) == BUNDLE_MEMBERS and sum(m.size for m in members) == BUNDLE_EXPANDED_BYTES,
                'Frozen scientific package membership changed')
        for member in members:
            path = Path(member.name)
            require(member.isfile() and not path.is_absolute() and '..' not in path.parts,
                    'Unsafe or nonregular frozen package member')
        SOURCE.mkdir(exist_ok=False)
        package.extractall(SOURCE, filter='data')
    immutable_sources()
    for directory, pins in ((RR / 'rr-output', RR_PINS), (CV / 'v5-output', CV_PINS)):
        for name, digest in pins.items():
            require(sha(directory / name) == digest, 'Original same-runtime qualification changed: ' + name)
    require(sha(RR / 'independent-audit-v1/REVIEW.json')
            == 'a759f000806368c4633b8d18215c932e0a3d6db38f575e42cd2230fe631fffd2',
            'Original full147-vector independent readback changed')
    require(sha(INPUT / 'data/RESULTS.json')
            == 'f2525114a7c3aba5db0641f71969b08569e915f79351b56d23799179cbe8c076', 'Original data qualification changed')
    import numpy as np
    import torch
    import PIL
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    actual = {'python': platform.python_version(), 'torch': str(torch.__version__), 'numpy': str(np.__version__), 'Pillow': str(PIL.__version__)}
    require(actual == EXPECTED_ENV, 'Actual original qualified AI395 environment changed')
    qualified = read(RR / 'rr-output/RESULTS.json')
    require(qualified['environment'] == {'python': actual['python'], 'torch': actual['torch'],
            'numpy': actual['numpy'], 'device': 'cpu', 'dtype': 'float64', 'threads': 1}
            and qualified['pillow'] == actual['Pillow'], 'Actual runtime differs from full RR qualification')
    STATE['actual_environment'] = actual
    STATE['interpreter'] = sys.executable
    STATE['qualification_pins'] = RR_PINS
    STATE['numerical_v5_qualification_pins'] = CV_PINS
    registration = read(SOURCE / 'REGISTRATION.json')
    registered = registration['jobs']
    require(registration['all_jobs'] == len(registered) == len({j['job_id'] for j in registered}) == 101
            and registration['protocol_sha256'] == PROTOCOL_SHA
            and registration['population_sha256'] == identity(registered) == POPULATION_SHA,
            'Complete original registration differs')
    preflight = [j for j in registered if j['role'] == 'PREFLIGHT']
    training = [j for j in registered if j['role'] == 'TRAIN']
    fit = [j for j in registered if j['role'] == 'FIT']
    confirmation = [j for j in registered if j['role'] == 'CONFIRMATION']
    require((len(preflight), len(training), len(fit), len(confirmation)) == (1, 64, 18, 18), 'Wrong stage population')
    require(len({j['run']['run_id'] for j in training}) == 8, 'Wrong eight-run population')
    (ROOT / 'archives').mkdir(exist_ok=False)
    write(ROOT / 'REGISTERED_JOB_MAP.json', {j['job_id']: str(ROOT / 'blocks' / j['job_id']) for j in registered})
    persist({'event': 'all_sources_same_environment_and_original_qualifications_admitted',
             'source_sha256': SOURCE_SHA, 'population_sha256': POPULATION_SHA, 'actual_environment': actual})
    batch(preflight, 'actual_combined_gradient_bridge_qualification')
    STATE['bridge_verified'] = True
    STATE['bridge_sha256'] = sha(ROOT / 'blocks/PREFLIGHT/RESULTS.json')
    STATE['zero_update_checkpoint_qualification_sha256'] = sha(ROOT / 'blocks/PREFLIGHT/ZERO_UPDATE_RESTORED.json')
    persist({'event': 'actual_safe_zero_update_roundtrip_and15_gradient27_output_bridge_passed',
             'sha256': STATE['bridge_sha256'],
             'zero_update_checkpoint_qualification_sha256': STATE['zero_update_checkpoint_qualification_sha256']})
    for layer in range(8):
        rows = [j for j in training if j['block'] == layer]
        require(len(rows) == 8, 'Missing training arm or seed')
        batch(rows, f'complete_all_eight_training_runs_layer_{layer}')
        persist({'event': 'all_eight_original_training_prefixes_complete', 'completed_updates_per_run': 15 * (layer + 1)})
        if layer == 0:
            historical = read(SOURCE / 'RECOVERY_REFERENCE.json')['original_failed_training_prefixes']
            require(len(historical) == 2, 'Original failed-prefix population changed')
            replay_rows = {key: sha(ROOT / 'blocks' / key / 'ORIGINAL_FAILED_PREFIX_PARITY.json') for key in historical}
            STATE['all30_original_failed_updates_exact_replay_verified'] = True
            persist({'event': 'both_original15update_prefixes_exactly_replayed_and_safely_restored',
                     'parity_receipts': replay_rows, 'new_independent_samples_claimed_for_these30_updates': False})
    mapping = {j['job_id']: str(ROOT / 'blocks' / j['job_id']) for j in training}
    write(ROOT / 'TRAINING_BLOCKS.json', mapping)
    control('freeze_all_nine_endpoints', [sys.executable, '-B', str(SOURCE / 'freeze_endpoints.py'),
            *base_arguments(), '--blocks', str(ROOT / 'TRAINING_BLOCKS.json'),
            '--bridge-qualification', str(ROOT / 'blocks/PREFLIGHT'), '--output', str(ROOT / 'freeze')], 1800)
    frozen = read(ROOT / 'freeze/FROZEN.json')
    require(frozen['status'] == 'all_nine_original_endpoints_frozen_before_FIT'
            and len(frozen['all_training_blocks']) == 64 and len(frozen['endpoints']) == 9
            and frozen['actual_full_training_model_Adam_dual_restores'] == 8 and frozen['training_updates'] == 960
            and frozen['new_forward_paths'] == frozen['new_autograd_calls'] == frozen['new_optimizer_updates'] == 0
            and frozen['FIT_or_confirmation_results_read'] is False, 'Full original endpoint freeze failed')
    STATE['all_endpoints_frozen'] = True
    STATE['freeze_sha256'] = sha(ROOT / 'freeze/FROZEN.json')
    persist({'event': 'all64_training_terminal_and_nine_endpoint_freeze_verified', 'sha256': STATE['freeze_sha256']})
    batch(fit, 'all_nine_frozen_endpoints_complete18_FIT')
    write(ROOT / 'FIT_BLOCKS.json', {j['job_id']: str(ROOT / 'blocks' / j['job_id']) for j in fit})
    control('complete_FIT_selection', [sys.executable, '-B', str(SOURCE / 'select_fit.py'),
            '--rr-source', str(RR / 'candidate'), '--freeze', str(ROOT / 'freeze'),
            '--blocks', str(ROOT / 'FIT_BLOCKS.json'), '--output', str(ROOT / 'selection')], 3600)
    selection = read(ROOT / 'selection/SELECTION.json')
    require(selection['status'] == 'complete_registered_FIT_selection_before_confirmation'
            and len(selection['FIT_blocks']) == 18 and selection['all_nine_endpoints_retained'] is True
            and selection['confirmation_results_read'] is False and selection['candidate_accepted_or_deployed'] is False
            and selection['feasibility_or_improvement_certified'] is False, 'Full original FIT selection failed')
    STATE['FIT_selection_frozen'] = True
    STATE['selection_sha256'] = sha(ROOT / 'selection/SELECTION.json')
    persist({'event': 'all18_FIT_terminal_and_selection_frozen_before_every_confirmation', 'sha256': STATE['selection_sha256']})
    batch(confirmation, 'all_nine_frozen_endpoints_complete18_confirmation')
    require(all(STATE['jobs'][j['job_id']]['state'] == 'complete' for j in registered), 'Missing original job')
    write(ROOT / 'ALL_BLOCKS.json', {j['job_id']: str(ROOT / 'blocks' / j['job_id']) for j in registered})
    control('complete101_original_evidence_analysis', [sys.executable, '-B', str(SOURCE / 'study_analysis.py'),
            '--rr-source', str(RR / 'candidate'), '--freeze', str(ROOT / 'freeze'),
            '--selection', str(ROOT / 'selection'), '--blocks', str(ROOT / 'ALL_BLOCKS.json'),
            '--output', str(ROOT / 'analysis')], 7200)
    result = read(ROOT / 'analysis/RESULTS.json')
    require(result['status'] == 'complete_registered_actual_RR_NDU_training_study'
            and len(result['all101_jobs']) == 101 and len(result['all_endpoint_order']) == 9
            and len(result['all_nine_confirmation_means']) == 9 and len(result['all64_nominal_paired_comparisons']) == 64,
            'Incomplete original nine-endpoint or64-comparison analysis')
    actual_counts = result['actual_population_counts']
    for name, value in {'candidate_roots': 9252, 'original_references': 12, 'encode': 2325,
                        'autograd': 975, 'optimizer_step': 960}.items():
        require(actual_counts[name] == value, 'Complete actual study count differs: ' + name)
    require(result['joint_NDU_risk_gate_executed_or_candidate_accepted'] is False
            and result['new_neural_calls_by_analysis'] == 0, 'Study is not an acceptance or deployment gate')
    immutable_sources()
    STATE.update(scientific_complete=True, analysis_result_sha256=sha(ROOT / 'analysis/RESULTS.json'),
                 analysis_array_sha256=sha(ROOT / 'analysis/ALL_ENDPOINTS_AND_BOOTSTRAP.npz'),
                 actual_population_counts=actual_counts)
except BaseException as caught:
    error = caught
    STOP_NEW.set()
    STATE['error'] = {'class': type(caught).__name__, 'message': str(caught), 'traceback': traceback.format_exc()}
    for job in registered:
        mark_blocked(job, 'original_incomplete_study_no_replacement_or_later_phase')
    persist({'event': 'original_failed_prefix_retained', 'error': STATE['error']})
finally:
    STATE['phase'] = 'retaining_all_original_scientific_and_platform_evidence'
    persist()
    try:
        if (ROOT / 'archives').exists():
            archives = []
            for job in registered:
                path = ROOT / 'runtime' / job['job_id'].replace('/', '__') / 'EXECUTION.json'
                if path.is_file():
                    archives.extend(read(path).get('archives', []))
            # These directories contain all job execution receipts and every control output.
            archives.extend(archive_files('ALL_PLATFORM_RECEIPTS_AND_CONTROL_OUTPUTS',
                                         [ROOT / 'runtime', ROOT / 'freeze', ROOT / 'selection', ROOT / 'analysis']))
            write(ROOT / 'OUTPUT_ARCHIVES.json', {'scientific_complete': STATE['scientific_complete'],
                  'packages': archives, 'raw_original_directories_retained': True,
                  'source_population_geometry_and_inputs_unmodified_for_export': True})
            STATE['output_archives_sha256'] = sha(ROOT / 'OUTPUT_ARCHIVES.json')
            STATE['all_archives_at_most_1_GiB'] = all(row['at_most_1_GiB'] for row in archives)
            STATE['complete'] = STATE['scientific_complete'] and STATE['all_archives_at_most_1_GiB']
    except BaseException as packaging_error:
        STATE['packaging_error'] = {'class': type(packaging_error).__name__, 'message': str(packaging_error),
                                    'traceback': traceback.format_exc()}
        STATE['complete'] = False
        if error is None:
            error = packaging_error
    STATE['phase'] = 'complete' if STATE['complete'] else 'failed_original_prefix_retained'
    persist({'event': 'study_terminal', 'complete': STATE['complete'], 'scientific_complete': STATE['scientific_complete']})
    write(ROOT / 'EXECUTION.json', STATE)
    print(json.dumps({'phase': STATE['phase'], 'complete': STATE['complete'],
                      'elapsed_seconds': STATE['elapsed_seconds'],
                      'scientific_complete': STATE['scientific_complete']}, sort_keys=True), flush=True)
if error is not None:
    raise error
if not STATE['complete']:
    raise RuntimeError('Complete original registered study or evidence archive did not finish')
