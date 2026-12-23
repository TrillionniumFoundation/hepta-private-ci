"""One bounded original-guarded Pocket event; no fit, edits or production cutover.

CPU admission execs the same PID with the original HIP environment. The existing
flock stays open through process death. One original read-only systemctl check
precedes the lease. No new process group is made; H supervises the original one.
"""
import argparse
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
import types

HERE = Path(__file__).absolute().parent
START = time.monotonic()
IO = None
WRITER = None
LEDGER = {'full_model_started': 0, 'full_model_returned': 0, 'observers_completed': 0,
          'model_loader_started': 0, 'model_loader_returned': 0,
          'resident_constructor_started': 0, 'resident_constructor_returned': 0,
          'restore_current_child_started': 0, 'restore_current_child_returned': 0}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def source(name, pin):
    path = HERE/name
    need(Path(name).name == name and not path.is_symlink(), 'SOURCE_BASENAME')
    with path.open('rb') as f:
        raw = f.read(65537)
    need(len(raw) == pin['bytes'] <= 65536 and
         hashlib.sha256(raw).hexdigest() == pin['sha256'], 'ACTUAL_SOURCE_BYTES:'+name)
    return raw


def load_source(name, pin):
    raw = source(name, pin)
    module = types.ModuleType('wsp_'+name.replace('.', '_'))
    module.__file__ = str(HERE/name)
    exec(compile(raw, module.__file__, 'exec'), module.__dict__)
    return module


def arm_deadline(start):
    def expired(_signum, _frame):
        raise TimeoutError('WHOLE_EVENT_180_SECOND_DEADLINE')
    signal.signal(signal.SIGALRM, expired)
    remaining = 180-(time.monotonic()-start)
    need(remaining > 0, 'WHOLE_EVENT_DEADLINE_ALREADY_EXPIRED')
    signal.setitimer(signal.ITIMER_REAL, remaining)


def cpu_usage():
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    own = time.process_time()
    return {'self': own, 'reaped_children': child.ru_utime+child.ru_stime,
            'observed_total': own+child.ru_utime+child.ru_stime}


def bounded_setup():
    os.umask(0o077)
    need(platform.machine() == 'x86_64' and sys.byteorder == 'little' and
         platform.python_version() == '3.14.4' and os.geteuid() == 1000,
         'ORIGINAL_PLATFORM_PROFILE')
    resource.setrlimit(resource.RLIMIT_CPU, (240, 241))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    resource.setrlimit(resource.RLIMIT_FSIZE, (128*1024**2, 128*1024**2))
    allowed = sorted(os.sched_getaffinity(0))
    need(len(allowed) >= 2 and os.getpriority(os.PRIO_PROCESS, 0) >= 15,
         'TWO_ALLOWED_CPUS_AND_NICE15_REQUIRED')
    os.sched_setaffinity(0, allowed[:2])
    need(len(os.sched_getaffinity(0)) == 2, 'EXACT_TWO_CPU_AFFINITY')


def bootstrap(args):
    global IO
    protocol_path = Path(args.protocol)
    need(protocol_path.is_absolute() and protocol_path.resolve(strict=True) == protocol_path,
         'PROTOCOL_CANONICAL_PATH')
    with protocol_path.open('rb') as f:
        raw = f.read(131073)
    need(len(raw) <= 131072 and hashlib.sha256(raw).hexdigest() == args.protocol_sha256,
         'ACTUAL_PROTOCOL_BYTES')
    prelim = json.loads(raw)
    need(prelim['status'] == 'FROZEN_APPROVED_ONCE' and
         prelim['event'] == 'wsp0b80-pocket72-full-forward-v2', 'FROZEN_EVENT_REQUIRED')
    need(HERE == Path(prelim['event_root']) and sys.executable == prelim['original_paths']['python'],
         'PINNED_LOCATION_AND_INTERPRETER')
    source(Path(__file__).name, prelim['sources'][Path(__file__).name])
    IO = load_source('event_io.DRAFT.py', prelim['sources']['event_io.DRAFT.py'])
    protocol = IO.parse(raw)
    for name, pin in protocol['sources'].items():
        IO.read_bound(HERE/name, pin, 65536)
    admission = load_source('original_admission.DRAFT.py', protocol['sources']['original_admission.DRAFT.py'])
    capture = load_source('capture_saved_inputs.DRAFT.py', protocol['sources']['capture_saved_inputs.DRAFT.py'])
    plan = IO.parse(IO.read_bound(HERE/'INPUT_PLAN.DRAFT.json', protocol['input_plan_pin']))
    need(plan['adapter_sha256'] == protocol['adapter_pin']['sha256'], 'PLAN_ADAPTER_BINDING')
    return protocol, raw, admission, capture, plan


def package_metadata(protocol):
    site = Path(protocol['original_paths']['site_packages'])
    records = {}
    # Version and original METADATA pin, not a claim that every wheel byte is pinned.
    for name, pin in protocol['package_metadata'].items():
        dist = importlib.metadata.distribution(name)
        need(dist.version == pin['version'], 'PACKAGE_VERSION:'+name)
        path = Path(dist._path)/'METADATA'
        need(path.parent.parent == site, 'PACKAGE_SITE_ORIGIN:'+name)
        raw = IO.read_installed_metadata(path, pin)
        records[name] = {'version': dist.version, 'metadata_sha256': IO.sha(raw)}
    return records


def current_inputs(protocol, plan):
    paths = protocol['original_paths']
    candidate = IO.parse(IO.read_bound(Path(paths['candidate'])/'candidate.json',
                                      protocol['candidate_manifest_pin']))
    IO.read_bound(Path(paths['candidate'])/'adapter.safetensors', protocol['adapter_pin'], 16384)
    base_manifest = IO.parse(IO.read_bound(Path(paths['base'])/'base-manifest.json',
                                          protocol['base_manifest_pin']))
    need(candidate['candidate_id'] == protocol['candidate_id'] and
         candidate['base_id'] == protocol['base_id'] and
         candidate['adapter_sha256'] == plan['adapter_sha256'] and
         candidate['price_input_profile'] == 'LEGACY_RAW_CAUSAL_QUOTES_V1',
         'EXACT_CURRENT_CANDIDATE_TECHNICAL_IDENTITY')
    for row in plan['rows'].values():
        for group in ('inputs', 'references'):
            for descriptor in row[group].values():
                IO.read_bound(HERE/'inputs'/descriptor['name'], descriptor, 65536)
    return candidate, base_manifest


def base_metadata(protocol, manifest):
    root = Path(protocol['original_paths']['base'])
    records = {}
    for name, pin in manifest['files'].items():
        path = root/name
        need(not Path(name).is_absolute() and '..' not in Path(name).parts and
             path.resolve(strict=True) == path, 'BASE_PATH_NOT_CANONICAL')
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
             info.st_uid == os.geteuid() and not info.st_mode & 0o022 and
             info.st_size == pin['size'], 'BASE_FILE_METADATA')
        records[name] = IO.stamp(info)
    return records


def prepare(args, protocol, protocol_raw, admission, plan):
    global WRITER
    root = Path(protocol['output_directory'])
    need(root.parent == HERE and not root.exists() and not root.is_symlink(), 'FRESH_OUTPUT_REQUIRED')
    owner = HERE.lstat()
    need(stat.S_ISDIR(owner.st_mode) and owner.st_uid == os.geteuid() and
         not owner.st_mode & 0o077 and HERE.resolve(strict=True) == HERE, 'PRIVATE_EVENT_ROOT')
    root.mkdir(mode=0o700)
    WRITER = IO.Writer(root)
    WRITER.blob('PROTOCOL.json', protocol_raw)
    WRITER.json('START.json', {'event': protocol['event'], 'pid': os.getpid(),
                'phase': 'CPU_PREPARE', 'monotonic_start': START, 'ledger': LEDGER})
    budget = admission.cgroup(IO)
    config, original, guard, priority, hip = admission.originals(IO, protocol)
    need(original['require_worker_sandbox'] is True and original['automatic_trading'] is False,
         'ORIGINAL_RESEARCH_SANDBOX_REQUIRED')
    need(shutil.disk_usage(HERE).free >= original['filesystem_reserve_bytes'],
         'ORIGINAL_FILESYSTEM_RESERVE_REFUSED')
    LEDGER['original_resident_config_and_bootstrap_check_started'] = 1
    admission.resident_checks(IO, original)
    LEDGER['original_resident_config_and_bootstrap_check_returned'] = 1
    metadata = package_metadata(protocol)
    candidate, base_manifest = current_inputs(protocol, plan)
    first = admission.assessment(config, guard, priority)
    WRITER.json('ADMISSION_BEFORE_LEASE.json', first)
    need(first['admit_new_worker'] is True, 'ORIGINAL_ADMISSION_REFUSED')
    lock = Path(config['state_root'])/'heavy-worker.lock'
    lease, lease_stamp = admission.acquire_lease(IO, lock)
    # Kept open intentionally through exec and final process termination.
    os.set_inheritable(lease, True)
    second = admission.assessment(config, guard, priority)
    WRITER.json('ADMISSION_AFTER_LEASE.json', second)
    need(second['admit_new_worker'] is True, 'ORIGINAL_ADMISSION_RECHECK_REFUSED')
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1',
               HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', USE_TF='0',
               TOKENIZERS_PARALLELISM='false')
    for key in ('DEBUG_HIP_DYNAMIC_QUEUES', 'GPU_MAX_HW_QUEUES'):
        env.pop(key, None)
    env = hip.worker_environment(original, env)
    need('torch' not in sys.modules and 'numpy' not in sys.modules, 'CPU_PREPARE_IMPORTED_TORCH')
    handoff = {'pid': os.getpid(), 'start': START, 'lease_fd': lease,
               'lease_stamp': lease_stamp, 'protocol_sha256': args.protocol_sha256,
               'original_cgroup': budget, 'package_metadata': metadata,
               'source_exec_not_a_model_call': True,
               'pre_exec_ledger': dict(LEDGER),
               'candidate_id': candidate['candidate_id'],
               'base_metadata': base_metadata(protocol, base_manifest)}
    artifact = WRITER.json('EXEC_HANDOFF.json', handoff)
    command = [original['python'], '-I', '-B', str(Path(__file__).absolute()),
               '--phase', 'compute', '--protocol', args.protocol,
               '--protocol-sha256', args.protocol_sha256, '--handoff-sha256', artifact['sha256']]
    os.execve(original['python'], command, env)


def compute(args, protocol, admission, capture, plan):
    global START, WRITER
    root = Path(protocol['output_directory'])
    handoff = IO.parse(IO.read_bound(root/'EXEC_HANDOFF.json', {'sha256': args.handoff_sha256}, 65536))
    need(handoff['pid'] == os.getpid() and handoff['protocol_sha256'] == args.protocol_sha256,
         'SAME_PID_EXACT_EXEC_HANDOFF')
    START = handoff['start']
    arm_deadline(START)
    LEDGER.update(handoff['pre_exec_ledger'])
    WRITER = IO.Writer(root)
    lease = handoff['lease_fd']
    os.set_inheritable(lease, False)
    budget = admission.cgroup(IO)
    need(budget == handoff['original_cgroup'], 'CGROUP_CHANGED_ACROSS_EXEC')
    config, original, guard, priority, hip = admission.originals(IO, protocol)
    lock = Path(config['state_root'])/'heavy-worker.lock'
    need(admission.prove_lease(IO, lease, lock) == handoff['lease_stamp'], 'INHERITED_LEASE_IDENTITY')
    metadata = package_metadata(protocol)
    need(metadata == handoff['package_metadata'], 'PACKAGE_METADATA_CHANGED_ACROSS_EXEC')
    candidate, base_manifest = current_inputs(protocol, plan)
    need(base_metadata(protocol, base_manifest) == handoff['base_metadata'], 'BASE_METADATA_CHANGED_BEFORE_LOAD')
    context = hip.prepare_worker(original, 'train')
    need(context is not None and context['queue_flags'] ==
         {'DEBUG_HIP_DYNAMIC_QUEUES': None, 'GPU_MAX_HW_QUEUES': None}, 'ORIGINAL_HIP_AND_QUEUE_FLAGS')
    final_admission = admission.assessment(config, guard, priority)
    WRITER.json('ADMISSION_BEFORE_GPU.json', final_admission)
    need(final_admission['admit_new_worker'] is True and
         admission.prove_lease(IO, lease, lock) == handoff['lease_stamp'], 'FINAL_ORIGINAL_ADMISSION_REFUSED')
    paths = protocol['original_paths']
    readonly = [str(HERE), paths['guard_config'], paths['runtime'], paths['guard'],
                str(Path(paths['python']).parent.parent), paths['base'], paths['candidate'],
                config['original_config'], config['period_path'],
                config['value_priority']['plan_path'], str(lock), *context['readonly']]
    sandbox = importlib.import_module('sandbox')
    need(Path(sandbox.__file__).resolve() == Path(paths['runtime'])/'learn/sandbox.py', 'ORIGINAL_SANDBOX_ORIGIN')
    # Unused live sources are narrowed to this absent private path. Saved tensors
    # need neither an OMS/journal grant nor the original production export root.
    absent = str(HERE/'NO_LIVE_INPUT_ALLOWED')
    need(not os.path.lexists(absent), 'LIVE_PLACEHOLDER_MUST_BE_ABSENT')
    confinement = sandbox.enter({'output_dir': str(root), 'period_path': config['period_path'],
        'legacy_capture': absent, 'oms_path': absent, 'export_dir': str(HERE/'inputs'),
        'read_only_paths': readonly})
    WRITER.json('SANDBOX.json', confinement)
    need(all(confinement[k] is True for k in ('landlock_enforced', 'seccomp_enforced',
         'only_output_writable', 'socket_creation_denied', 'output_write_verified')),
         'ORIGINAL_CONFINEMENT_FAILED')
    hip.activate(context)
    LEDGER['torch_import_started'] = 1
    import torch
    LEDGER['torch_import_returned'] = 1
    initial_hip = hip.prove(context, 'AFTER_TORCH_BEFORE_MODEL')
    need(torch.__version__ == candidate['torch_version'] and
         torch.version.hip == candidate['rocm_version'], 'ACTUAL_TORCH_HIP_VERSION')
    torch.set_num_threads(2)
    torch.manual_seed(20261007)
    from laya_cell.model import load_verified_laya, worker_resource_usage
    from laya_cell.resident_model import ResidentDecisionCell
    from safetensors.torch import load_file
    torch.cuda.reset_peak_memory_stats()
    LEDGER['model_loader_started'] = 1
    raw, tokenizer, base_id = load_verified_laya(Path(paths['base']), base_manifest)
    LEDGER['model_loader_returned'] = 1
    need(base_id == protocol['base_id'], 'EXACT_BASE_LOGICAL_ID')
    LEDGER['resident_constructor_started'] = 1
    cell = ResidentDecisionCell(raw, base_id)
    LEDGER['resident_constructor_returned'] = 1
    LEDGER['restore_current_child_started'] = 1
    cell.restore_parent(load_file(str(Path(paths['candidate'])/'adapter.safetensors')))
    LEDGER['restore_current_child_returned'] = 1
    cell.train(False)
    properties = torch.cuda.get_device_properties(0)
    numeric = {'python': platform.python_version(), 'packages': metadata,
        'torch': str(torch.__version__), 'HIP': torch.version.hip,
        'gcn_arch': str(properties.gcnArchName), 'device_name': str(properties.name),
        'intraop_threads': torch.get_num_threads(), 'interop_threads': torch.get_num_interop_threads(),
        'default_dtype': str(torch.get_default_dtype()),
        'float32_matmul_precision': torch.get_float32_matmul_precision(),
        'autocast_cuda_enabled': torch.is_autocast_enabled('cuda'),
        'deterministic_algorithms_enabled': torch.are_deterministic_algorithms_enabled(),
        'cudnn_benchmark': torch.backends.cudnn.benchmark,
        'cudnn_deterministic': torch.backends.cudnn.deterministic,
        'cuda_matmul_allow_tf32': torch.backends.cuda.matmul.allow_tf32,
        'thread_environment': {name: os.environ.get(name) for name in
                               ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')},
        'seed': 20261007, 'mode': 'eval/no_grad', 'initial_HIP_proof': initial_hip,
        'actual_profile_observed_not_historical_epoch_proven': True}
    need(numeric['gcn_arch'].startswith('gfx1150') and numeric['intraop_threads'] == 2 and
         not numeric['autocast_cuda_enabled'], 'FIXED_NUMERIC_REQUIREMENTS')
    WRITER.json('NUMERIC_PROFILE.json', numeric)
    WRITER.json('MODEL_READY.json', {'ledger': dict(LEDGER), 'base_id': base_id,
                'candidate_id': candidate['candidate_id']})
    result = capture.capture(torch, cell, plan, HERE/'inputs', WRITER, LEDGER)
    final_hip = hip.prove(context, 'BEFORE_PUBLISH')
    need(admission.prove_lease(IO, lease, lock) == handoff['lease_stamp'], 'TERMINAL_LEASE_CHANGED')
    current_inputs(protocol, plan)
    need(base_metadata(protocol, base_manifest) == handoff['base_metadata'], 'BASE_METADATA_CHANGED_AFTER_LOAD')
    scratch = IO.scratch_snapshot(root/'gpu-tmp', 128*1024**2)
    usage = worker_resource_usage()
    need(usage['max_gpu_allocated_bytes'] <= 3*1024**3, 'GPU_ALLOCATOR_PEAK_ACCEPTANCE_CAP')
    passed = result['all_historical_word_checks_passed'] and result['all_repeat_word_checks_passed']
    report = {'event': protocol['event'], 'status': 'PASS' if passed else 'NOOP_QUALIFICATION_FAILED',
        'science_completed': True, 'comparison_passed': passed, 'capture': result,
        'resources': usage, 'kernel_cgroup': budget, 'scratch': scratch, 'final_HIP_proof': final_hip,
        'ledger': dict(LEDGER), 'wall_through_report': time.monotonic()-START,
        'CPU_through_report': cpu_usage(), 'model_accuracy_claimed': False,
        'production_adoption': False, 'WATCH226_used': False,
        'full_model_returned_scope': 'HOST_CALL_RETURN_ONLY',
        'device_completion_scope': 'SYNCHRONIZE_PLUS_OBSERVERS_COMPLETED',
        'lease_kept_until_process_death': True, 'original552_failed_status_unchanged': True}
    WRITER.json('RESULT.json', report)
    return 0 if passed else 2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=('prepare', 'compute'), required=True)
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--handoff-sha256')
    args = parser.parse_args()
    code = 1
    try:
        bounded_setup()
        arm_deadline(START)
        protocol, raw, admission, capture, plan = bootstrap(args)
        if args.phase == 'prepare':
            need(args.handoff_sha256 is None, 'NO_PREPARE_HANDOFF')
            prepare(args, protocol, raw, admission, plan)
        else:
            need(args.handoff_sha256 is not None, 'COMPUTE_HANDOFF_REQUIRED')
            code = compute(args, protocol, admission, capture, plan)
    except BaseException as error:
        failure = {'status': 'FAILED', 'error_type': type(error).__name__,
                   'error': str(error)[:4096], 'traceback': traceback.format_exc()[-16384:],
                   'phase': args.phase, 'ledger': dict(LEDGER),
                   'wall_before_failure_receipt': time.monotonic()-START,
                   'CPU_before_failure_receipt': cpu_usage(),
                   'no_automatic_retry': True}
        if WRITER is not None:
            try:
                WRITER.json('FAILURE_'+args.phase+'.json', failure, emergency=True)
            except BaseException as custody_error:
                failure['failure_custody_error'] = type(custody_error).__name__+':'+str(custody_error)[:1024]
        print(json.dumps(failure, sort_keys=True, allow_nan=False), flush=True)
        code = 1
    print(json.dumps({'event': 'wsp0b80-pocket72-full-forward-v2', 'terminal': True,
                      'exit_code_requested': code, 'ledger': LEDGER,
                      'CPU_before_terminal': cpu_usage(),
                      'wall_before_terminal': time.monotonic()-START}, sort_keys=True), flush=True)
    # Acceptance covers artifact fsync and terminal flush, not interpreter teardown.
    need(time.monotonic()-START <= 180 and cpu_usage()['observed_total'] <= 240,
         'POST_FLUSH_RESOURCE_ACCEPTANCE')
    signal.setitimer(signal.ITIMER_REAL, 0)
    raise SystemExit(code)


if __name__ == '__main__':
    main()
