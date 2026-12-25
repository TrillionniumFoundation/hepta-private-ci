"""Normal kernel image handles; zero scientific inputs, calls, or permissions changes."""
from pathlib import Path
import errno
import hashlib
import json
import os
import re
import resource
import stat
import time

KEY = 'wsp601614-mapped-fd-identity-diagnostic-v101'
OLD_KEY = 'wsp601614-v98-image-identity-diagnostic-v99'
NAMES = ('BOOT.json', 'FD_RECORDS.jsonl', 'RESULT.json', 'FINALIZATION.json')
MAX_FILE, MAX_READ, MAX_MAP_FILES = 256 << 20, 768 << 20, 16


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def meta(s):
    return {'dev': s.st_dev, 'dev_major': os.major(s.st_dev), 'dev_minor': os.minor(s.st_dev),
            'ino': s.st_ino, 'size': s.st_size, 'mode': s.st_mode, 'nlink': s.st_nlink,
            'mtime_ns': s.st_mtime_ns, 'ctime_ns': s.st_ctime_ns,
            'regular': stat.S_ISREG(s.st_mode)}


def error(exc):
    return {'type': type(exc).__name__, 'errno': getattr(exc, 'errno', None),
            'message': str(exc)[:1000]}


def encoded(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))+'\n').encode()


def run(old_status, cloud_pin):
    out = Path.cwd()/KEY
    out.mkdir(mode=0o700, exist_ok=False)
    original = Path.cwd()/OLD_KEY
    raw_stat = Path('/proc/self/stat').read_bytes()
    need(len(raw_stat) <= 8192, 'bounded own process metadata')
    ticks = int(raw_stat.decode().rsplit(')', 1)[1].split()[19])
    hz = os.sysconf('SC_CLK_TCK')
    def age():
        return time.clock_gettime(time.CLOCK_BOOTTIME)-ticks/hz
    def budget(final=False):
        need(time.process_time() <= (9.5 if final else 8) and age() <= (28 if final else 25),
             'unchanged absolute process CPU/wall bound')
    counts = {'proc_exe_attempts': 0, 'map_files_attempts': 0,
              'content_bytes_read': 0, 'complete_pairs': 0, 'byte_equal_pairs': 0,
              'permission_denials': 0, 'normal_open_errors': 0}
    pins, written = {}, 0
    def put(name, value):
        nonlocal written
        need(name in NAMES and name not in pins, 'one frozen output path')
        raw = value if type(value) is bytes else encoded(value)
        need(len(raw) <= 4 << 20 and written+len(raw) <= 4 << 20, 'new four-artifact aggregate cap')
        fd = os.open(str(out/name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view[:65536]); need(n > 0, 'complete output write'); view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        need((out/name).read_bytes() == raw, 'full owned output readback')
        pins[name] = pin(raw); written += len(raw)
        return pins[name]
    def maps_now():
        fd = os.open('/proc/self/maps', os.O_RDONLY | os.O_NOFOLLOW)
        try:
            chunks, total = [], 0
            while True:
                b = os.read(fd, min(65536, (1 << 20)+1-total))
                if not b: break
                chunks.append(b); total += len(b)
                need(total <= 1 << 20, 'bounded complete current maps')
            return b''.join(chunks)
        finally:
            os.close(fd)
    def read_piece(fd, amount):
        chunks, left = [], amount
        while left:
            budget()
            b = os.read(fd, left)
            need(bool(b), 'complete fixed opened-image contents')
            counts['content_bytes_read'] += len(b)
            need(counts['content_bytes_read'] <= MAX_READ, 'both streams aggregate content cap')
            chunks.append(b); left -= len(b)
        return b''.join(chunks)

    put('BOOT.json', {'schema': 'v101-normal-image-fd-boot-v1', 'key': KEY,
        'cloud': cloud_pin, 'process': {'pid': os.getpid(), 'start_ticks': ticks},
        'prior_unchanged_inventory_diagnostic_status': old_status,
        'scientific_inputs': 0, 'LP_calls': 0, 'Actor_calls': 0,
        'normal_permissions_only': True, 'permission_denial_stops_subsequent_attempts': True,
        'new_explicit_diagnostic_contract_not_V98_admission_replacement': True})
    journal_fd = os.open(str(out/'FD_RECORDS.jsonl'), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    journal_size, journal_hash, records = 0, hashlib.sha256(), []
    def retain(row):
        nonlocal journal_size
        raw = encoded(row)
        need(journal_size+len(raw) <= 3 << 20, 'complete per-target metadata journal cap')
        view = memoryview(raw)
        while view:
            n = os.write(journal_fd, view[:65536]); need(n > 0, 'complete journal record'); view = view[n:]
        os.fsync(journal_fd)
        journal_size += len(raw); journal_hash.update(raw); records.append(row)

    def compare(target):
        counts[target['kind']+'_attempts'] += 1
        row, actual_fd, named_fd = dict(target), None, None
        denied, fatal = False, None
        try:
            budget()
            before_maps = maps_now()
            row['maps_before'] = pin(before_maps)
            if target['kind'] == 'map_files':
                need(target['original_map_line'] in before_maps.decode().splitlines(),
                     'selected original mapping remains present before open')
            row['readlink_before'] = os.readlink(target['kernel_path'])
            # This deliberate ordinary follow is only for the two explicit
            # kernel handle namespaces, never arbitrary caller symlinks.
            actual_fd = os.open(target['kernel_path'], os.O_RDONLY | os.O_CLOEXEC)
            actual_before = os.fstat(actual_fd)
            row['image_fd_before'] = meta(actual_before)
            row['named_lstat'] = meta(os.lstat(target['named_path']))
            resolved = str(Path(target['named_path']).resolve(strict=True))
            row['resolved_named_path'] = resolved
            named_fd = os.open(resolved, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
            named_before = os.fstat(named_fd)
            row['named_fd_before'] = meta(named_before)
            for s in (actual_before, named_before):
                need(stat.S_ISREG(s.st_mode) and 0 < s.st_size <= MAX_FILE, 'bounded ordinary opened image')
            need(counts['content_bytes_read']+actual_before.st_size+named_before.st_size+2 <= MAX_READ,
                 'two full streams plus two one-byte EOF probes fit fixed total')
            actual_sha, named_sha = hashlib.sha256(), hashlib.sha256()
            actual_left, named_left = actual_before.st_size, named_before.st_size
            equal = actual_left == named_left
            while actual_left or named_left:
                an, nn = min(65536, actual_left), min(65536, named_left)
                a = read_piece(actual_fd, an) if an else b''
                b = read_piece(named_fd, nn) if nn else b''
                actual_sha.update(a); named_sha.update(b); equal = equal and a == b
                actual_left -= an; named_left -= nn
            actual_eof = os.read(actual_fd, 1)
            counts['content_bytes_read'] += len(actual_eof)
            named_eof = os.read(named_fd, 1)
            counts['content_bytes_read'] += len(named_eof)
            row['EOF_probe_returned_bytes'] = {'actual_image':len(actual_eof), 'named_file':len(named_eof)}
            need(counts['content_bytes_read'] <= MAX_READ, 'all actual EOF bytes charged to unchanged cap')
            need(not actual_eof and not named_eof, 'both EOF probes observed; no image content growth')
            row['image_fd_after'] = meta(os.fstat(actual_fd))
            row['named_fd_after'] = meta(os.fstat(named_fd))
            row['named_stat_after'] = meta(os.stat(resolved, follow_symlinks=False))
            row['resolved_named_path_after'] = str(Path(target['named_path']).resolve(strict=True))
            row['readlink_after'] = os.readlink(target['kernel_path'])
            after_maps = maps_now(); row['maps_after'] = pin(after_maps)
            stable = (row['image_fd_before'] == row['image_fd_after']
                      and row['named_fd_before'] == row['named_fd_after'] == row['named_stat_after']
                      and row['readlink_before'] == row['readlink_after']
                      and row['resolved_named_path'] == row['resolved_named_path_after'])
            if target['kind'] == 'map_files':
                stable = stable and target['original_map_line'] in after_maps.decode().splitlines()
                fields = target['original_map_fields']
                maj, minor = (int(s, 16) for s in fields[3].split(':', 1))
                inode = int(fields[4])
                row['image_fd_matches_original_map_tuple'] = (
                    os.major(actual_before.st_dev) == maj and os.minor(actual_before.st_dev) == minor
                    and actual_before.st_ino == inode)
                row['named_fd_matches_original_map_tuple'] = (
                    os.major(named_before.st_dev) == maj and os.minor(named_before.st_dev) == minor
                    and named_before.st_ino == inode)
            row.update(complete_streams=True, stable_handles_and_selected_mapping=stable,
                       actual_image={'bytes': actual_before.st_size, 'sha256': actual_sha.hexdigest()},
                       named_file={'bytes': named_before.st_size, 'sha256': named_sha.hexdigest()},
                       exact_stream_bytes_equal=equal,
                       content_and_stability_pass=equal and stable)
            counts['complete_pairs'] += 1
            counts['byte_equal_pairs'] += int(equal and stable)
        except OSError as exc:
            row['normal_kernel_or_file_error'] = error(exc)
            counts['normal_open_errors'] += 1
            denied = exc.errno in (errno.EPERM, errno.EACCES)
            counts['permission_denials'] += int(denied)
            row['permission_denial_stops_remaining_probes'] = denied
        except BaseException as exc:
            row['terminal_error'] = error(exc); fatal = exc
        finally:
            if named_fd is not None: os.close(named_fd)
            if actual_fd is not None: os.close(actual_fd)
        retain(row)
        if fatal is not None: raise fatal
        return denied

    fatal, stopped_on_denial, completed = None, False, False
    selected, map_rows, original_result_pin = [], 0, None
    try:
        need(old_status == 0, 'unchanged inventory observation completed normally first')
        prior_raw = (original/'RESULT.json').read_bytes()
        need(len(prior_raw) <= 4 << 20, 'bounded previous diagnostic result')
        prior = json.loads(prior_raw); original_result_pin = pin(prior_raw)
        need(prior['diagnostic_completed'] and prior['original_inventory_calls'] == 1,
             'one completed current-process original inventory observation')
        raw = (original/'ORIGINAL_MAPS.txt').read_bytes()
        need(len(raw) <= 1 << 20, 'bounded original map capture')
        lines = raw.decode('utf-8', 'strict').splitlines()
        need(len(lines) <= 8192, 'bounded original map rows')
        # sys.executable is a named-file role only; proc/self/exe is the handle.
        import sys
        exe = os.path.realpath(sys.executable)
        need(exe.startswith('/'), 'absolute original interpreter path')
        selected.append({'kind': 'proc_exe', 'kernel_path': '/proc/self/exe', 'named_path': exe})
        seen = set()
        for ordinal, line in enumerate(lines):
            fields = line.split(None, 5)
            if len(fields) != 6 or not fields[5].startswith('/'): continue
            map_rows += 1
            path = fields[5]
            if path.endswith(' (deleted)') or path in seen: continue
            seen.add(path)
            if len(selected) > MAX_MAP_FILES: continue
            need(re.fullmatch(r'[0-9a-f]+-[0-9a-f]+', fields[0]) is not None,
                 'kernel-provided mapping range only')
            selected.append({'kind': 'map_files',
                'kernel_path': '/proc/self/map_files/'+fields[0],
                'named_path': path, 'original_ordinal': ordinal, 'original_map_line': line,
                'original_map_fields': fields})
        for target in selected:
            if compare(target):
                stopped_on_denial = True
                break
        budget()
        completed = True
    except BaseException as exc:
        fatal = error(exc)
    finally:
        os.fsync(journal_fd); os.close(journal_fd)
    journal = (out/'FD_RECORDS.jsonl').read_bytes()
    need(len(journal) == journal_size and hashlib.sha256(journal).hexdigest() == journal_hash.hexdigest(),
         'full completed normal-fd prefix readback')
    pins['FD_RECORDS.jsonl'] = pin(journal); written += len(journal)
    try:
        budget()
    except BaseException as exc:
        completed = False
        if fatal is None: fatal = error(exc)
    result = {'schema': 'v101-normal-image-fd-diagnostic-result-v1',
        'key': KEY, 'diagnostic_completed': completed, 'error': fatal,
        'original_inventory_observation_result': original_result_pin,
        'selected_targets': selected, 'absolute_file_map_rows_in_prior_capture': map_rows,
        'first16_distinct_non_deleted_paths_only': True,
        'attempts': len(records), 'stopped_on_permission_denial': stopped_on_denial,
        'full_runtime_image_qualification_claimed': False,
        'original_admission_gate_changed': False, 'scientific_inputs': 0,
        'LP_calls': 0, 'Actor_calls': 0, 'permissions_or_capabilities_changed': False,
        'counts': counts, 'artifacts': dict(pins),
        'CPU_before_result': time.process_time(), 'child_wall_before_result': age()}
    result_pin = put('RESULT.json', result)
    budget(True)
    final_pin = put('FINALIZATION.json', {'schema': 'v101-normal-image-fd-finalization-v1',
        'result': result_pin, 'diagnostic_completed': completed,
        'all_completed_record_bytes_read_back': True,
        'CPU': time.process_time(), 'child_wall': age()})
    budget(True)
    print(json.dumps({'key': KEY, 'completed': completed, 'result': result_pin,
                      'finalization': final_pin, 'counts': counts,
                      'CPU_through_final_readback': time.process_time(),
                      'child_wall_through_final_readback': age()}, sort_keys=True))
    return 0 if completed else 2
