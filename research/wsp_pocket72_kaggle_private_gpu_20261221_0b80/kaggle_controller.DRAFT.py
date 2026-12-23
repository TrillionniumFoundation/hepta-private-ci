"""One newly owned Kaggle child; no authentication or provider calls here."""
import hashlib
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import time
from kaggle_contract import (EVENT, PROFILE_NAME, RESOURCE_NAME, SUPERVISION_NAME, NATIVE_INPUT_NAME,
    BUNDLE_NAME, ATTEMPT_NAME, LOCK_NAME, INPUT_AFTER_NAME, STREAMS, PUBLISH_NAMES, PUBLISH_TOTAL,
    STREAM_CAP, RECEIPT_CAP, complete_inventory, native_binding, resource_pass, need, pin)
from kaggle_io import jb, unique, read, new_file, fsync_dir, names_bounded, copy_input_inventory, verify_inventory
from kaggle_result import science_bundle
import kaggle_resources as gr


class Interrupted(Exception):
    pass


def lower(kind, soft, hard):
    old_soft, old_hard = resource.getrlimit(kind)
    if old_hard != resource.RLIM_INFINITY: hard = min(hard, old_hard)
    if old_soft != resource.RLIM_INFINITY: soft = min(soft, old_soft)
    resource.setrlimit(kind, (min(soft, hard), hard))
    return list(resource.getrlimit(kind))


def child_command(framework, spec):
    # -I discards PYTHONPATH, the script directory and user site. Full local source
    # bytes are rechecked before importing any of this newly written framework.
    prefix = """import hashlib,os,stat,sys
from pathlib import Path
root=Path(FRAMEWORK)
for name,want in FILES.items():
 fd=os.open(root/name,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd)
  if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=want['bytes'] or before.st_size>65536:raise ValueError('CHILD_SOURCE_EXTENT')
  with os.fdopen(fd,'rb',closefd=False) as f:raw=f.read(before.st_size+1)
  after=os.fstat(fd)
  if len(raw)!=before.st_size or hashlib.sha256(raw).hexdigest()!=want['sha256'] or any(getattr(before,k)!=getattr(after,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')):raise ValueError('CHILD_SOURCE_IDENTITY')
 finally:os.close(fd)
sys.path.insert(0,str(root))
from kaggle_child import main
main(PROTOCOL_PIN)
"""
    code = prefix.replace('FRAMEWORK', repr(str(framework))).replace('FILES', repr(spec['framework_files']))
    code = code.replace('PROTOCOL_PIN', repr(spec['protocol_pin']))
    need(len(code.encode()) <= 16384, 'FIXED_CHILD_BOOTSTRAP_CAP')
    return [sys.executable, '-I', '-B', '-c', code]


def child_environment():
    # No provider/account credentials or HF tokens are forwarded by this wrapper.
    names = ('PATH', 'HOME', 'LANG', 'LC_ALL', 'LD_LIBRARY_PATH', 'CUDA_VISIBLE_DEVICES',
             'SSL_CERT_FILE', 'SSL_CERT_DIR', 'REQUESTS_CA_BUNDLE')
    result = {}
    for name in names:
        if name in os.environ:
            value = os.environ[name]
            need(type(value) is str and len(value.encode()) <= 8192, 'CHILD_ENVIRONMENT_CAP')
            result[name] = value
    result.update(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1',
                  OPENBLAS_NUM_THREADS='1', TOKENIZERS_PARALLELISM='false')
    return result


def root_identity(child, monitor):
    row = gr.gpu_parse_stat(gr.gpu_read(Path('/proc') / str(child.pid) / 'stat', 4096))
    need(row['pid'] == row['pgrp'] == row['session'] == child.pid, 'POPEN_NEW_SESSION_IDENTITY')
    if monitor['root_start_ticks'] is not None:
        need(row['start_ticks'] == monitor['root_start_ticks'], 'ROOT_PID_REUSED')
    monitor['root_start_ticks'] = row['start_ticks']


def owned_sample(child, monitor):
    return gr.gpu_sample_group(child.pid, monitor['root_start_ticks'])


def stop_owned(child, monitor):
    """Only the PGID created by this Popen. Unknown identity never authorizes kill."""
    first = owned_sample(child, monitor)
    remaining_at_cleanup = bool(first['members'])
    signals = []
    for sig in (signal.SIGTERM, signal.SIGKILL):
        sample = owned_sample(child, monitor)
        if not sample['members']:
            break
        if monitor['root_start_ticks'] is None:
            root_identity(child, monitor)
        need(type(monitor['root_start_ticks']) is int and monitor['root_start_ticks'] > 0,
             'OWNERSHIP_UNKNOWN_NO_GROUP_SIGNAL')
        try:
            os.killpg(child.pid, sig); signals.append(int(sig))
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            child.poll()
            if not owned_sample(child, monitor)['members']: break
            time.sleep(0.025)
    code = child.poll()
    if code is None:
        try: code = child.wait(timeout=0.25)
        except subprocess.TimeoutExpired: pass
    final = owned_sample(child, monitor)
    stopped = code is not None and not final['members']
    return {'remaining_at_cleanup': remaining_at_cleanup, 'signals_sent': signals,
            'cloud_execution_stopped': stopped, 'cloud_process_group_alive': bool(final['members']),
            'child_exit_code': code}


def supervise(child, monitor, streams, started):
    selector = selectors.DefaultSelector()
    try:
        for name, handle in zip(STREAMS, (child.stdout, child.stderr)):
            os.set_blocking(handle.fileno(), False); selector.register(handle, selectors.EVENT_READ, name)
        root_identity(child, monitor)
        next_sample = 0.0
        while selector.get_map() or child.poll() is None:
            now = time.monotonic()
            need(now - started < gr.GPU_PROFILE['wall_seconds'], 'SCIENTIFIC_CHILD_WALL_LIMIT')
            need(time.process_time() < 10, 'SUPERVISOR_CPU_LIMIT')
            if now >= next_sample:
                reason = gr.gpu_monitor_step(monitor, child.pid)
                need(reason is None, reason or 'GROUP_SAMPLE_FAILURE')
                next_sample = now + gr.GPU_PROFILE['sample_interval_seconds']
            for key, _ in selector.select(0.05):
                name = key.data; row = streams[name]
                block = os.read(key.fileobj.fileno(), 16384); row['read_calls'] += 1
                if not block:
                    row['eof'] = True; selector.unregister(key.fileobj); continue
                row['seen_bytes'] += len(block)
                room = STREAM_CAP - len(row['prefix'])
                row['prefix'].extend(block[:room])
                if len(block) > room:
                    row['truncated'] = True
                    raise ValueError('SCIENTIFIC_STREAM_CAP')
        need(child.wait(timeout=0.25) == 0, 'SCIENTIFIC_CHILD_EXIT_NONZERO')
    finally:
        selector.close()


def main(spec, start_wall, start_cpu):
    output = Path.cwd()
    root = Path('/tmp') / EVENT
    framework, work, inputs = (root / name for name in ('framework', 'work', 'inputs'))
    need(output == Path('/kaggle/working') and output.resolve() == output
         and framework.resolve() == framework, 'FIXED_NEW_BATCH_PATHS')
    need(names_bounded(output, 2) == {NATIVE_INPUT_NAME, LOCK_NAME}, 'INITIAL_PRIVATE_OUTPUT_AXIS')
    need(spec['event'] == EVENT and spec['profile'] == gr.GPU_PROFILE
         and gr.GPU_PROFILE['name'] == PROFILE_NAME, 'BOUND_NEW_PROFILE')
    parent_limits = None; child = None; binding = None; resource_ok = False; input_ok = False
    failures = []; bundle = None; published = {}; native = None; before = None
    monitor = gr.gpu_monitor_initial(); monitor.update(binding=None, reason=None)
    streams = {name: {'prefix': bytearray(), 'seen_bytes': 0, 'read_calls': 0,
                      'eof': False, 'truncated': False} for name in STREAMS}
    child_usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    def interrupted(signum, _): raise Interrupted('SIGNAL_' + str(signum))
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGALRM): signal.signal(signum, interrupted)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 170 - (time.monotonic() - start_wall)))
    try:
        need('torch' not in sys.modules and time.process_time() < 10, 'SUPERVISOR_BEFORE_TORCH_AND_CPU')
        mount = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
        attest_path = Path(os.environ['HEPTA_PRIVATE_INPUT_ATTESTATION'])
        need(mount.is_absolute() and mount.resolve(strict=True) == mount
             and mount.is_relative_to('/kaggle/input') and attest_path == output / NATIVE_INPUT_NAME,
             'NATIVE_MOUNT_AND_ATTESTATION_PATH')
        native_raw = read(attest_path, RECEIPT_CAP)
        native = unique(native_raw)
        protocol_raw = read(mount / 'SCIENCE_PROTOCOL.json', RECEIPT_CAP, spec['protocol_pin'])
        protocol = unique(protocol_raw)
        need(protocol['event'] == EVENT and protocol['status'] == 'FROZEN_APPROVED_ONCE', 'SCIENCE_FROZEN')
        binding = native_binding(native, protocol, pin(protocol_raw)); monitor['binding'] = binding
        inventory = complete_inventory(protocol, spec['protocol_pin'])
        before = copy_input_inventory(mount, inputs, inventory)
        new_file(work / NATIVE_INPUT_NAME, native_raw, RECEIPT_CAP)
        monitor['accounting_preflight'] = gr.gpu_monitor_preflight()
        argv = child_command(framework, spec)
        monitor['child_argv_sha256'] = hashlib.sha256(jb(argv)).hexdigest()
        monitor['popen_attempts'] = 1
        child_started = time.monotonic()
        child = subprocess.Popen(argv, cwd=work, env=child_environment(), start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True)
        monitor['popen_returned'] = 1; monitor['owned_pid'] = child.pid
        # These limits deliberately occur AFTER Popen. They are not inherited as
        # an unusable finite CUDA VA limit or 11-second hard limit by the GPU child.
        parent_limits = {'CPU': lower(resource.RLIMIT_CPU, 10, 11),
            'AS': lower(resource.RLIMIT_AS, 256 << 20, 256 << 20),
            'FSIZE': lower(resource.RLIMIT_FSIZE, 3 << 20, 3 << 20),
            'NOFILE': lower(resource.RLIMIT_NOFILE, 64, 64), 'CORE': lower(resource.RLIMIT_CORE, 0, 0)}
        supervise(child, monitor, streams, child_started)
    except BaseException as exc:
        failures.append({'phase': 'attempt', 'class': type(exc).__name__, 'code': str(exc)[:512]})
        monitor['reason'] = type(exc).__name__ + ':' + str(exc)[:256]
    finally:
        # Leave a final hard Python alarm through cleanup/publication. A provider
        # kill or failure here can still leave only partial output and is not PASS.
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 180 - (time.monotonic() - start_wall)))
        if child is not None:
            monitor['child_wall_before_cleanup_seconds'] = time.monotonic() - child_started
            try:
                ending = stop_owned(child, monitor); monitor.update(ending)
                if ending['remaining_at_cleanup'] and monitor['reason'] is None:
                    monitor['reason'] = 'OWNED_DESCENDANTS_REQUIRED_CLEANUP'
                need(ending['cloud_execution_stopped'], 'OWNED_GROUP_STOP_UNCONFIRMED')
            except BaseException as exc:
                monitor['cloud_execution_stopped'] = False; monitor['cloud_process_group_alive'] = None
                failures.append({'phase': 'cleanup', 'class': type(exc).__name__, 'code': str(exc)[:512]})
                monitor['reason'] = monitor['reason'] or 'CLEANUP_UNCONFIRMED'
            finally:
                for handle in (child.stdout, child.stderr):
                    try: handle.close()
                    except OSError as exc: failures.append({'phase': 'pipe_close', 'class': type(exc).__name__})
        else:
            monitor.update(popen_returned=0, cloud_execution_stopped=True,
                           cloud_process_group_alive=False, child_exit_code=None)
    monitor['output_truncated'] = any(row['truncated'] or not row['eof'] for row in streams.values())
    monitor['streams'] = {}
    for name, row in streams.items():
        raw = bytes(row.pop('prefix'))
        monitor['streams'][name] = {**row, 'stored': pin(raw)}
        published[name] = new_file(output / name, raw, STREAM_CAP)
    published[SUPERVISION_NAME] = new_file(output / SUPERVISION_NAME, jb(monitor), RECEIPT_CAP)
    post = {'schema': 'hepta-kaggle-sixff-input-postcheck-v1', 'event': EVENT,
            'binding': binding, 'passed': False, 'before_copy_files': before}
    try:
        need(native is not None and before is not None, 'BEFORE_INPUTS_NOT_COMPLETE')
        need(read(output / NATIVE_INPUT_NAME, RECEIPT_CAP) == native_raw, 'NATIVE_ATTESTATION_CHANGED')
        post['after_files'] = verify_inventory(mount, inputs, inventory)
        need(post['after_files'] == before, 'ORIGINAL_AND_COPIED_INPUTS_CHANGED')
        post['passed'] = input_ok = True
    except BaseException as exc:
        post['error_class'] = type(exc).__name__; post['code'] = str(exc)[:512]
        failures.append({'phase': 'input_postcheck', 'class': type(exc).__name__, 'code': str(exc)[:512]})
    published[INPUT_AFTER_NAME] = new_file(output / INPUT_AFTER_NAME, jb(post), RECEIPT_CAP)
    for name, cap in ((RESOURCE_NAME, RECEIPT_CAP), (BUNDLE_NAME, 2 << 20)):
        try:
            if not (work / name).exists(): continue
            raw = read(work / name, cap, private=True)
            published[name] = new_file(output / name, raw, cap)
            if name == RESOURCE_NAME:
                resource_pass(unique(raw), monitor, gr.GPU_PROFILE, binding, gr.gpu_ram_policy)
                resource_ok = True
            else:
                bundle = science_bundle(raw)
        except BaseException as exc:
            failures.append({'phase': name, 'class': type(exc).__name__, 'code': str(exc)[:512]})
    child_usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    reaped_cpu = sum(child_usage_after[:2]) - sum(child_usage_before[:2])
    parent_budget_ok = (time.process_time() < 10 and time.monotonic() - start_wall < 180
                        and 0 <= reaped_cpu <= gr.GPU_PROFILE['group_cpu_sample_limit_seconds'])
    actual_names = names_bounded(output, len(PUBLISH_NAMES))
    need(actual_names <= PUBLISH_NAMES - {ATTEMPT_NAME}, 'NO_UNREGISTERED_OUTPUTS')
    for name in (NATIVE_INPUT_NAME, LOCK_NAME):
        published[name] = pin(read(output / name, RECEIPT_CAP))
    need(sum(row['bytes'] for row in published.values()) <= PUBLISH_TOTAL - RECEIPT_CAP, 'PUBLICATION_RESERVE')
    accepted = (not failures and resource_ok and input_ok and parent_budget_ok and bundle is not None
                and bundle['science_completed'] and bundle['new_epoch_repeat_qualification_passed'])
    attempt = {'schema': 'hepta-kaggle-sixff-attempt-v1', 'event': EVENT, 'binding': binding,
        'framework_files': spec['framework_files'], 'protocol': spec['protocol_pin'],
        'science_qualification_passed': accepted, 'failures': failures, 'bundle_validation': bundle,
        'resource_passed': resource_ok, 'input_postcheck_passed': input_ok, 'parent_budget_passed': parent_budget_ok,
        'published_except_attempt': published, 'profile': gr.GPU_PROFILE, 'parent_rlimits_after_popen': parent_limits,
        'parent_cpu_before_bootstrap': start_cpu, 'parent_cpu_before_attempt_receipt': time.process_time(),
        'parent_cpu_delta_before_attempt_receipt': time.process_time() - start_cpu,
        'parent_maxrss_bytes_before_receipt': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        'reaped_child_cpu_seconds': reaped_cpu,
        'reaped_children_maxrss_bytes': child_usage_after.ru_maxrss * 1024,
        'wall_seconds_before_attempt_receipt': time.monotonic() - start_wall,
        'provider_COMPLETE_is_not_scientific_pass': True, 'parent_plus_child_CPU_is_not_one_hard_total': True,
        'sampled_RSS_is_not_hard_cgroup': True, 'provider_monetary_cost_unknown': True,
        'unpriced_NDU_or_accuracy_claimed': False, 'production_adoption': False,
        'same_historical_ROCm_epoch': False, 'private_work_root_automatic_deletion': False}
    new_file(output / ATTEMPT_NAME, jb(attempt), RECEIPT_CAP)
    final_names = names_bounded(output, len(PUBLISH_NAMES))
    need(final_names == actual_names | {ATTEMPT_NAME}
         and sum((output / name).stat().st_size for name in final_names) <= PUBLISH_TOTAL, 'FINAL_PUBLICATION_TOTAL')
    fsync_dir(output)
    print(jb({'event': EVENT, 'attempt_receipt': pin(read(output / ATTEMPT_NAME, RECEIPT_CAP)),
              'science_qualification_passed': accepted, 'parent_CPU_after_fsync': time.process_time(),
              'wall_after_fsync': time.monotonic() - start_wall}).decode(), end='', flush=True)
    need(time.process_time() < 10 and time.monotonic() - start_wall < 180, 'FINAL_POSTFLUSH_BUDGET')
    # Normal wrapper return makes small diagnostics collectable. The distinct
    # saved resource and science fields, not this return, decide qualification.
