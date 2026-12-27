"""Observe one unchanged V98 inventory call; no input, solver, or Actor calls."""
from pathlib import Path
import hashlib
import importlib
import json
import os
import resource
import signal
import stat
import sys
import time

KEY = 'wsp601614-v98-image-identity-diagnostic-v99'
NAMES = ('BOOT.json', 'RESOURCE_LIMITS.json', 'IMPORT_ORDER.json',
         'ORIGINAL_MAPS.txt', 'MODULE_ORIGINS.json', 'ORIGINAL_INVENTORY_RESULT.json',
         'MAP_RECORDS.jsonl', 'MAPS_AFTER.txt', 'KERNEL_CONTEXT.json', 'MOUNTINFO.txt',
         'RESULT.json', 'FINALIZATION.json')
PER_FILE, TOTAL, MAX_ROWS = 4 << 20, 16 << 20, 8192


def need(ok, why):
    if not ok:
        raise ValueError(why)


def stat_record(s):
    return {'dev': s.st_dev, 'dev_major': os.major(s.st_dev),
            'dev_minor': os.minor(s.st_dev), 'ino': s.st_ino,
            'size': s.st_size, 'mode_type': stat.S_IFMT(s.st_mode),
            'regular': stat.S_ISREG(s.st_mode), 'symlink': stat.S_ISLNK(s.st_mode),
            'mtime_ns': s.st_mtime_ns, 'ctime_ns': s.st_ctime_ns,
            'nlink': s.st_nlink}


def err(e):
    return {'type': type(e).__name__, 'errno': getattr(e, 'errno', None),
            'message': str(e)[:1000]}


def run(source_root, self_resources, cloud_pin):
    # The caller has already applied lower-only resources before target imports.
    out = Path.cwd() / KEY
    out.mkdir(mode=0o700, exist_ok=False)
    cpu0, wall0 = time.process_time(), time.monotonic()
    pid = os.getpid()
    start_raw = Path('/proc/self/stat').read_bytes()
    need(len(start_raw) <= 8192, 'bounded actual process identity')
    ticks = int(start_raw.decode().rsplit(')', 1)[1].split()[19])
    hz = os.sysconf('SC_CLK_TCK')
    def child_wall():
        return time.clock_gettime(time.CLOCK_BOOTTIME) - ticks / hz
    def budget():
        need(time.process_time() <= 8 and child_wall() <= 25,
             'diagnostic cooperative absolute child CPU8/wall25')
    def final_budget():
        need(time.process_time() <= 9.5 and child_wall() <= 28,
             'diagnostic finalization absolute child CPU9.5/wall28')
    def deadline(signum, frame):
        raise TimeoutError('diagnostic child deadline')
    signal.signal(signal.SIGALRM, deadline)
    signal.signal(signal.SIGXCPU, deadline)
    signal.alarm(max(1, int(29 - child_wall())))
    pins, total_bytes = {}, 0
    def put(name, value):
        nonlocal total_bytes
        need(name in NAMES and name not in pins, 'one frozen output name')
        raw = value if isinstance(value, bytes) else (
            json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))+'\n').encode()
        need(len(raw) <= PER_FILE and total_bytes + len(raw) <= TOTAL,
             'self-imposed artifact extents')
        fd = os.open(str(out/name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            at = 0
            while at < len(raw):
                n = os.write(fd, raw[at:at+65536]); need(n > 0, 'complete output write'); at += n
            os.fsync(fd)
        finally:
            os.close(fd)
        need((out/name).read_bytes() == raw, 'complete output readback')
        pins[name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        total_bytes += len(raw)
        return pins[name]
    def proc_read(path, cap):
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            chunks, n = [], 0
            while True:
                b = os.read(fd, min(65536, cap + 1 - n))
                if not b: break
                chunks.append(b); n += len(b)
                need(n <= cap, 'bounded complete proc metadata')
            return b''.join(chunks)
        finally:
            os.close(fd)

    put('BOOT.json', {'schema': 'v99-runtime-map-diagnostic-boot-v1', 'key': KEY,
        'process': {'pid': pid, 'start_ticks': ticks, 'clock_ticks_per_second': hz},
        'cloud': cloud_pin, 'original_inventory_calls_planned': 1,
        'scientific_input_files': 0, 'LP_calls': 0, 'Actor_calls': 0,
        'worker_run_calls': 0, 'original_V98_replayed': False})
    put('RESOURCE_LIMITS.json', self_resources)
    imports, trace_state = [], {'maps_raw': None, 'first_exception': None,
                               'module_origins': None}
    original = None
    diagnostic_error = None
    record_count, first_row_disagreement = 0, None
    actual_original_calls = 0
    captured_code_file = None
    original_trace = sys.gettrace()
    try:
        need(original_trace is None, 'no existing trace function')
        need('HEPTA_PRIVATE_INPUT_ROOT' not in os.environ and
             'HEPTA_PRIVATE_INPUT_ATTESTATION' not in os.environ,
             'zero-private-input ordinary diagnostic job')
        # Same module and numeric preload order as V98 admitted_entry.run.
        entry = importlib.import_module('admitted_entry'); imports.append('admitted_entry')
        for n in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            os.environ[n] = '1'
        importlib.import_module('encodings.cp437'); imports.append('encodings.cp437')
        np = importlib.import_module('numpy'); imports.append('numpy')
        sp = importlib.import_module('scipy'); imports.append('scipy')
        linprog = importlib.import_module('scipy.optimize').linprog
        imports.append('scipy.optimize.linprog bound, never called')
        worker = importlib.import_module('job_a_worker')
        imports.append('job_a_worker definitions, run never called')
        fenv = entry.numeric_environment(); imports.append('numeric_environment actual getters')
        inv = importlib.import_module('runtime_inventory')
        captured_code_file = inv.inventory.__code__.co_filename
        need(str(Path(captured_code_file).resolve(strict=True)) == str(Path(source_root)/'runtime_inventory.py'),
             'actual unchanged inventory code origin')
        put('IMPORT_ORDER.json', {'completed': True, 'order': imports, 'numpy': np.__version__,
            'scipy': sp.__version__, 'fenv': fenv, 'numeric_or_worker_calls': 0,
            'trace_is_diagnostic_instrumentation_not_original_V98_execution': True})
        budget()
        def capture(frame, event, arg):
            if frame.f_code.co_filename != captured_code_file:
                return None
            name = frame.f_code.co_name
            if name not in ('inventory', 'file_identity', 'need'):
                return None
            loc = frame.f_locals
            if name == 'inventory':
                if trace_state['maps_raw'] is None and isinstance(loc.get('raw'), bytes):
                    raw = loc['raw']
                    need(len(raw) <= 1 << 20, 'same original complete maps cap')
                    trace_state['maps_raw'] = raw
                if trace_state['module_origins'] is None and 'executable' in loc:
                    origins = loc.get('module_origins', {})
                    need(len(origins) <= 8192, 'bounded module origin capture')
                    trace_state['module_origins'] = dict(origins)
            if event == 'exception' and name in ('inventory', 'file_identity') and trace_state['first_exception'] is None:
                typ, exc, unused_tb = arg
                item = {'function': name, 'line_number': frame.f_lineno, 'error': err(exc)}
                for key in ('line', 'path'):
                    if key in loc:
                        item[key] = loc[key] if type(loc[key]) is str else {'unexpected_type': type(loc[key]).__name__}
                for key in ('major', 'minor'):
                    if key in loc:
                        item[key] = loc[key] if type(loc[key]) is int else {'unexpected_type': type(loc[key]).__name__}
                if 'parts' in loc:
                    parts = loc['parts']
                    if type(parts) is list and all(type(x) is str for x in parts):
                        item['parts'] = parts
                    elif type(parts) is list and all(type(x) is bytes for x in parts):
                        # Before line parsing, this same original local holds raw
                        # proc-read chunks. Never place bytes directly in JSON.
                        item['parts_before_line_parse'] = [
                            {'bytes': len(x), 'sha256': hashlib.sha256(x).hexdigest()} for x in parts]
                    else:
                        item['parts_unexpected_type'] = type(parts).__name__
                for key in ('info', 'before', 'after'):
                    if key in loc and isinstance(loc[key], os.stat_result): item[key] = stat_record(loc[key])
                trace_state['first_exception'] = item
            return capture
        actual_original_calls = 1
        try:
            sys.settrace(capture)
            result = inv.inventory([source_root])
            original = {'passed': True, 'result': result, 'unchanged_function_called_once': True}
        except BaseException as e:
            original = {'passed': False, 'error': err(e),
                        'exact_first_inventory_exception': trace_state['first_exception'],
                        'unchanged_function_called_once': True}
        finally:
            sys.settrace(None)
        put('ORIGINAL_INVENTORY_RESULT.json', original)
        raw = trace_state['maps_raw']
        if raw is None:
            raise ValueError('original inventory did not reach its maps read; no substituted snapshot')
        put('ORIGINAL_MAPS.txt', raw)
        put('MODULE_ORIGINS.json', trace_state['module_origins'])
        lines = raw.decode('utf-8', 'strict').splitlines()
        need(len(lines) <= MAX_ROWS, 'bounded actual map rows')
        journal = out/'MAP_RECORDS.jsonl'
        fd = os.open(str(journal), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        journal_bytes = 0
        try:
            for ordinal, line in enumerate(lines):
                budget()
                fields = line.split(None, 5)
                row = {'ordinal': ordinal, 'raw_line': line, 'original_split': fields,
                       'original_absolute_file_predicate': len(fields) == 6 and fields[5].startswith('/')}
                if row['original_absolute_file_predicate']:
                    path = fields[5]
                    row['original_deleted_suffix'] = path.endswith(' (deleted)')
                    row['proc_octal_escape_present'] = any(x in path for x in ('\\040', '\\011', '\\012', '\\134'))
                    row['original_map_tuple'] = {'range': fields[0], 'perms': fields[1],
                        'offset_hex': fields[2], 'device_hex': fields[3], 'inode_decimal': fields[4],
                        'pathname_unmodified': path}
                    try:
                        row['lstat_original_path'] = stat_record(os.lstat(path))
                    except OSError as e:
                        row['lstat_original_path_error'] = err(e)
                    try:
                        resolved = str(Path(path).resolve(strict=True))
                        row['resolved_path'] = resolved
                        info = os.stat(resolved, follow_symlinks=False)
                        row['stat_resolved_nofollow'] = stat_record(info)
                        major, minor = (int(v, 16) for v in fields[3].split(':'))
                        predicates = {'regular': stat.S_ISREG(info.st_mode), 'positive_size': info.st_size > 0,
                            'inode_equal': info.st_ino == int(fields[4]),
                            'major_equal': os.major(info.st_dev) == major,
                            'minor_equal': os.minor(info.st_dev) == minor}
                        row['original_predicate_components_at_diagnostic_time'] = predicates
                        row['predicate_pass_at_diagnostic_time'] = all(predicates.values()) and not row['original_deleted_suffix']
                        if not row['predicate_pass_at_diagnostic_time'] and first_row_disagreement is None:
                            first_row_disagreement = ordinal
                        if stat.S_ISREG(info.st_mode):
                            image_fd = os.open(resolved, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                            try:
                                before = os.fstat(image_fd)
                                after = os.fstat(image_fd)
                                row['opened_path_fd_before'] = stat_record(before)
                                row['opened_path_fd_after'] = stat_record(after)
                                row['metadata_stable_across_fd_observation'] = stat_record(before) == stat_record(after)
                                row['path_stat_matches_opened_fd'] = stat_record(info) == stat_record(before)
                                row['file_content_read_by_diagnostic_probe'] = False
                            finally:
                                os.close(image_fd)
                    except (OSError, ValueError) as e:
                        row['path_probe_error'] = err(e)
                        if first_row_disagreement is None: first_row_disagreement = ordinal
                b = (json.dumps(row, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
                need(journal_bytes + len(b) <= PER_FILE and total_bytes+journal_bytes+len(b) <= TOTAL,
                     'complete journal artifact bounds')
                at = 0
                while at < len(b):
                    n = os.write(fd, b[at:]); need(n > 0, 'full row write'); at += n
                journal_bytes += len(b); record_count += 1
                if record_count % 32 == 0: os.fsync(fd)
            os.fsync(fd)
        finally:
            os.close(fd)
        journal_raw = journal.read_bytes()
        need(len(journal_raw) == journal_bytes and journal_raw.count(b'\n') == record_count,
             'full journal readback')
        pins['MAP_RECORDS.jsonl'] = {'bytes': len(journal_raw), 'sha256': hashlib.sha256(journal_raw).hexdigest()}
        total_bytes += len(journal_raw)
        put('MAPS_AFTER.txt', proc_read('/proc/self/maps', 1 << 20))
        mount = proc_read('/proc/self/mountinfo', 1 << 20)
        put('MOUNTINFO.txt', mount)
        put('KERNEL_CONTEXT.json', {'uname': list(os.uname()),
            'proc_version': proc_read('/proc/version', 8192).decode('utf-8', 'strict'),
            'mountinfo_contains_overlay_filesystem': b' - overlay ' in mount,
            'overlay_presence_does_not_prove_cause': True,
            'map_files_privileged_interface_used': False,
            'automatic_causal_diagnosis': False})
        budget()
    except BaseException as e:
        diagnostic_error = err(e)
    finally:
        if sys.gettrace() is not original_trace:
            sys.settrace(original_trace)
    # Prefixes remain original. Missing observations are explicitly empty/unavailable.
    for name in NAMES[:-2]:
        if name in pins: continue
        if (out/name).exists():
            b = (out/name).read_bytes()
            need(len(b) <= PER_FILE and total_bytes+len(b) <= TOTAL, 'retained bounded failure prefix')
            pins[name] = {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(), 'partial': True}
            total_bytes += len(b)
        else:
            put(name, {'unavailable': True, 'diagnostic_error': diagnostic_error} if name.endswith('.json') else b'')
    complete = diagnostic_error is None and record_count == len(trace_state['maps_raw'].decode().splitlines())
    result = {'schema': 'v99-runtime-map-diagnostic-result-v1', 'diagnostic_completed': complete,
        'diagnostic_error': diagnostic_error, 'original_inventory_calls': actual_original_calls,
        'original_inventory_passed': None if original is None else original['passed'],
        'actual_first_original_exception': trace_state['first_exception'],
        'first_later_row_disagreement_ordinal': first_row_disagreement,
        'maps_rows_observed': record_count, 'scientific_input_files': 0,
        'LP_calls': 0, 'Actor_calls': 0, 'worker_run_calls': 0,
        'new_runtime_observation_not_recovery_of_historical_V98_maps': True,
        'original_gate_unchanged': True, 'automatic_retry': False,
        'process': {'pid': pid, 'start_ticks': ticks}, 'artifacts': dict(pins),
        'cost_before_result': {'CPU': time.process_time(), 'child_wall': child_wall(),
            'entry_CPU': time.process_time()-cpu0, 'entry_wall': time.monotonic()-wall0,
            'max_rss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    result_pin = put('RESULT.json', result)
    finalized = False
    try:
        final_budget()
        final = {'schema': 'v99-runtime-map-finalization-v1', 'result': result_pin,
                 'all_previous_output_bytes_read_back': True,
                 'CPU': time.process_time(), 'child_wall': child_wall(),
                 'diagnostic_completed': complete}
        final_pin = put('FINALIZATION.json', final)
        final_budget()
        finalized = True
        print(json.dumps({'key': KEY, 'completed': complete, 'RESULT': result_pin,
                          'FINALIZATION': final_pin, 'CPU_through_final_readback': time.process_time(),
                          'child_wall_through_final_readback': child_wall()}, sort_keys=True))
    finally:
        # The actual controller exit is mandatory alongside RESULT/FINALIZATION.
        pass
    return 0 if complete and finalized else 2
