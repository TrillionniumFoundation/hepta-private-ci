"""One original-input, current-checkpoint CPU epoch. No optimizer or GPU use."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import types

EVENT = 'wsp0b80-pocket72-rog-cpu-sixff-v1'
INPUTS = Path('/home/qian-qi/wsp0b80-pocket72-rog-cpu-sixff-inputs-v1')
ROOT = Path('/home/qian-qi') / EVENT
PUBLIC = Path('/home/qian-qi/wsp0b80-pocket72-rog-cpu-public-completion-v1')
INSTALL = Path('/home/qian-qi/wsp0b80-pocket72-rog-cpu-wheel-install-v3')

def need(ok, code):
    if not ok: raise ValueError(code)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def initial_read(path, cap, digest, extent=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == 1000
             and not before.st_mode & 0o022 and before.st_size <= cap
             and (extent is None or before.st_size == extent), 'CONTROL_REGULAR_EXTENT')
        raw = stream.read(cap + 1); after = os.fstat(stream.fileno())
    need(all(getattr(before,k) == getattr(after,k) for k in
             ('st_dev','st_ino','st_size','st_mode','st_uid','st_gid','st_nlink','st_mtime_ns','st_ctime_ns'))
         and len(raw) == before.st_size and sha(raw) == digest, 'CONTROL_EXACT_BYTES')
    return raw

def alarm(*_): raise TimeoutError('ORIGINAL_180_SECOND_CPU_EVENT')

def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (240, 241))
    resource.setrlimit(resource.RLIMIT_AS, (8 << 30,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, alarm); signal.alarm(180)
    need(len(sys.argv) == 2 and sys.flags.no_site and sys.flags.isolated
         and os.geteuid() == 1000, 'ISOLATED_OPERATOR_ARGV')
    raw = initial_read(INPUTS / 'SCIENCE_PROTOCOL.json', 65536, sys.argv[1])
    p = json.loads(raw)
    source = sys.orig_argv[sys.orig_argv.index('-c') + 1].encode()
    need(p['event'] == EVENT and p['status'] == 'FROZEN_APPROVED_ONCE'
         and p['controller_files']['run_once.py'] == {'bytes': len(source), 'sha256': sha(source)},
         'EXACT_SOURCE_AND_PROTOCOL')
    modules = {}
    for name in ('cpu_event_io', 'cpu_admission'):
        pin = p['controller_files'][name + '.py']
        body = initial_read(INPUTS / (name + '.py'), 32768, pin['sha256'], pin['bytes'])
        module = types.ModuleType(name); module.__file__ = str(INPUTS / (name + '.py'))
        exec(compile(body, module.__file__, 'exec'), module.__dict__); modules[name] = module
    io = modules['cpu_event_io']; admission = modules['cpu_admission']
    os.umask(0o077); ROOT.mkdir(mode=0o700, exist_ok=False); io.fsync_dir(ROOT.parent)
    io.new_file(ROOT / 'SOURCE.py', source); io.new_file(ROOT / 'PROTOCOL.json', raw)
    io.new_file(ROOT / 'START.json', io.jb({'event': EVENT, 'pid': os.getpid(),
        'source_sha256': sha(source), 'protocol_sha256': sha(raw), 'Torch_imported': 'torch' in sys.modules}))
    os.chdir(ROOT); sys.dont_write_bytecode = True
    before = after = None; failure = None; science_report = None
    ledger = {'source_pack_verified': False, 'private_input_files_verified': 0,
              'public_dependency_bindings_verified': False, 'overlay_precheck': None,
              'overlay_postcheck': None, 'scientific_entry_started': 0, 'scientific_entry_returned': 0,
              'forbidden_network_or_process_events': [], 'cleanup_deletions': 0}
    try:
        before = admission.snapshot(); io.new_file(ROOT / 'ADMISSION_OBSERVED.json', io.jb(before))
        accepted = admission.admit(before); io.new_file(ROOT / 'ADMISSION_RESULT.json', io.jb(accepted))
        public = json.loads(io.read_pin(PUBLIC / 'RESULT.json', p['prepared_public_binding']['result'], 128 << 10))
        installed = json.loads(io.read_pin(INSTALL / 'RESULT.json', p['installed_binding']['result'], 65536))
        need(public['complete'] is True and public['failure'] is None
             and public['closure_is_two_distinct_events'] is True
             and public['protocol_sha256'] == p['prepared_public_binding']['protocol_sha256']
             and installed['complete'] is True and installed['failure'] is None
             and installed['protocol_sha256'] == p['installed_binding']['protocol_sha256'],
             'ACTUAL_SUCCESSFUL_ASSET_AND_OVERLAY_BINDINGS')
        manifest_raw = io.read_pin(INSTALL / 'OVERLAY_MANIFEST.json', p['installed_binding']['manifest'], 8 << 20)
        overlay_manifest = json.loads(manifest_raw)
        ledger['public_dependency_bindings_verified'] = True
        ledger['overlay_precheck'] = io.verify_overlay(INSTALL / 'site', overlay_manifest)
        for name, pin in p['private_files'].items():
            need(Path(name).name == name, 'PRIVATE_INPUT_BASENAME')
            io.read_pin(INPUTS / name, pin, 512 << 10)
            ledger['private_input_files_verified'] += 1
        source_root = ROOT / 'source'
        io.unpack_source(INPUTS / 'SOURCE_PACK.zip', source_root, p['source_pack_inventory'])
        ledger['source_pack_verified'] = True
        # -I -S excluded inherited PYTHONPATH/user-site/.pth; add only these declared roots.
        sys.path[:0] = [str(source_root), str(INSTALL / 'site'),
            '/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/wheel_cp314_v2/pkg',
            '/usr/lib/python3/dist-packages']
        os.environ.update(OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2',
            NUMEXPR_NUM_THREADS='2', MALLOC_ARENA_MAX='2', PYTHONDONTWRITEBYTECODE='1',
            HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', USE_TF='0', USE_FLAX='0',
            TOKENIZERS_PARALLELISM='false', CUDA_VISIBLE_DEVICES='-1',
            HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='-1')
        def audit(event, args):
            if event in ('socket.connect', 'socket.connect_ex', 'socket.bind', 'socket.getaddrinfo',
                         'subprocess.Popen', 'os.posix_spawn', 'os.fork', 'os.forkpty'):
                if len(ledger['forbidden_network_or_process_events']) < 32:
                    ledger['forbidden_network_or_process_events'].append(event)
                raise RuntimeError('CPU_EVENT_NETWORK_AND_CHILD_PROCESS_FORBIDDEN')
        sys.addaudithook(audit)
        io.new_file(ROOT / 'PRE_SCIENCE_BOUNDARY.json', io.jb({'ledger': ledger,
            'Torch_imported': 'torch' in sys.modules, 'sys_path_declared_prefix': sys.path[:4]}))
        import science_entry
        ledger['scientific_entry_started'] += 1
        science_entry.main(p, INPUTS, source_root)
        ledger['scientific_entry_returned'] += 1
        # Main returns normally even when it recorded a negative science outcome.
        report_path = ROOT / 'scientific-output' / 'RESULT.json'
        need(report_path.stat().st_size <= 256 << 10, 'SCIENCE_REPORT_SIZE')
        science_report = json.loads(report_path.read_bytes())
        need(science_report['event'] == EVENT and science_report['science_completed'] is True
             and science_report['failure'] is None
             and science_report['new_epoch_repeat_qualification_passed'] is True
             and all(science_report['ledger'][key] == 6 for key in
                     ('full_model_started', 'full_model_returned', 'observers_completed',
                      'derived_raw_softmax_started', 'derived_raw_softmax_returned')),
             'ACTUAL_SIX_CALL_COMPLETION_AND_CPU_REPEAT_GATE')
        ledger['overlay_postcheck'] = io.verify_overlay(INSTALL / 'site', overlay_manifest)
        need(ledger['overlay_postcheck'] == ledger['overlay_precheck'], 'OVERLAY_BYTES_CHANGED')
        for name, pin in p['private_files'].items(): io.read_pin(INPUTS / name, pin, 512 << 10)
        for row in p['source_pack_inventory']: io.read_pin(source_root / row['name'], row, 128 << 10)
        cache = io.cache_snapshot(ROOT / 'owned-caches')
        io.new_file(ROOT / 'CACHE_TERMINAL_INVENTORY.json', io.jb(cache))
        need(not ledger['forbidden_network_or_process_events'], 'FORBIDDEN_EVENT_WAS_ATTEMPTED')
    except BaseException as exc:
        failure = {'class': type(exc).__name__, 'message': str(exc)[:1024]}
    try:
        after = admission.snapshot(); io.new_file(ROOT / 'RESOURCE_AFTER.json', io.jb(after))
        delta = admission.compare(before, after) if before is not None else None
    except BaseException as exc:
        delta = None
        if failure is None: failure = {'class': type(exc).__name__, 'message': str(exc)[:1024]}
    result = {'schema': 'hepta-pocket72-rog-cpu-event-v1', 'event': EVENT, 'passed': failure is None,
        'failure': failure, 'ledger': ledger, 'resource_delta': delta,
        'science_report_sha256': sha((ROOT / 'scientific-output' / 'RESULT.json').read_bytes())
            if science_report is not None else None,
        'actual_current_adapter_only': True, 'parent_model_comparison': False,
        'historical_ROCm_mismatch_is_diagnostic_only': True, 'production_adoption': False,
        'no_parameter_edits_or_fitting': True, 'no_model_quality_improvement_claim': True,
        'CPU_before_result': time.process_time(), 'wall_before_result': time.monotonic() - started,
        'maxRSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'children_CPU_seconds': resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
        'Python_spawn_audit_is_not_a_native_code_security_sandbox': True,
        'original_Pocket_and_cloud_failures_retained': True}
    pin = io.new_file(ROOT / 'RESULT.json', io.jb(result)); io.fsync_dir(ROOT); io.fsync_dir(ROOT.parent)
    print(json.dumps({'event': EVENT, 'passed': result['passed'], 'failure': failure, 'result': pin,
        'CPU_after_fsync': time.process_time(), 'wall_after_fsync': time.monotonic() - started,
        'resource_delta': delta}, sort_keys=True), flush=True)
    need(failure is None and time.process_time() < 240 and time.monotonic() - started < 180,
         'FINAL_DURABLE_SUCCESS_AND_POSTFLUSH_BUDGET')

if __name__ == '__main__': main()
