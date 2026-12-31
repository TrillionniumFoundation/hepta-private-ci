"""SOURCE_ONLY entry. Native execution is reserved for a separately reviewed owner."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import stat
import sys
import time
import types

BOOT_CLEANUP = []


def bootstrap_read(path):
    fd, primary = None, None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid not in (0, os.geteuid())
                or before.st_mode & 0o022 or before.st_nlink != 1 or before.st_size > 4 << 20):
            raise ValueError('source admission regular-file contract')
        chunks, total = [], 0
        while True:
            part = os.read(fd, 65536)
            if not part:
                break
            total += len(part)
            if total > 4 << 20:
                raise ValueError('source admission read cap')
            chunks.append(part)
        fields = lambda st: [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
                             st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]
        if fields(before) != fields(os.fstat(fd)) or fields(before) != fields(os.stat(path, follow_symlinks=False)):
            raise ValueError('source changed during admission')
        raw = b''.join(chunks)
        result = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'metadata': fields(before)}
    except BaseException as exc:
        primary = (exc, exc.__traceback__)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as exc:
                if primary is None:
                    primary = (exc, exc.__traceback__)
                else:
                    BOOT_CLEANUP.append({'stage': 'source.close', 'type': type(exc).__name__})
    if primary is not None:
        raise primary[0].with_traceback(primary[1])
    return raw, result


def admit(root, expected):
    if not sys.flags.dont_write_bytecode or not sys.flags.isolated:
        raise ValueError('exact isolated -I -B launcher required')
    if any(os.environ.get(k) for k in ('LD_PRELOAD', 'LD_AUDIT')):
        raise ValueError('unexpected dynamic injection environment')
    raw, freeze_ident = bootstrap_read(root / 'SOURCE_FREEZE.json')
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('source freeze binding')
    freeze = json.loads(raw)
    verified, before = {}, {'SOURCE_FREEZE.json': freeze_ident}
    for name, pinned in freeze['files'].items():
        rel = PurePosixPath(name)
        if rel.is_absolute() or '..' in rel.parts or str(rel) != name:
            raise ValueError('canonical frozen relative source path')
        data, ident = bootstrap_read(root / name)
        if any(ident[k] != pinned[k] for k in ('bytes', 'sha256')):
            raise ValueError('full frozen source identity: ' + name)
        verified[name], before[name] = data, ident
    order = ('body_menu', 'head_math', 'head_contract', 'body_io',
             'body_proposals', 'body_endpoints', 'body_run')
    for name in order:
        if name in sys.modules:
            raise ValueError('unexpected preloaded scientific module')
        module = types.ModuleType(name)
        module.__file__ = str(root / ('source/' + name + '.py'))
        sys.modules[name] = module
        # Execute exactly the verified bytes; no pyc or second source open.
        exec(compile(verified['source/' + name + '.py'], module.__file__, 'exec'), module.__dict__)
    if BOOT_CLEANUP:
        raise RuntimeError('source close failure retained')
    return before


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--source-root', required=True)
    p.add_argument('--inputs', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--source-freeze-sha256', required=True)
    args = p.parse_args()
    root, inputs, output = map(Path, (args.source_root, args.inputs, args.output))
    if not all(x.is_absolute() for x in (root, inputs, output)):
        raise ValueError('absolute owned paths required')
    source_before = admit(root, args.source_freeze_sha256)
    from body_menu import SCHEMA, MAX_SECONDS, RESULT_BYTES, FINAL_RECEIPT_BYTES, STDOUT_BYTES, FILE_LIMIT
    from body_io import Errors, Disk, read_regular, json_bytes, diagnostic
    from body_endpoints import recommendation
    import body_run
    errors = Errors()
    started = time.monotonic_ns()
    output.mkdir(mode=0o700)
    disk = Disk(output, errors, started + MAX_SECONDS * 1_000_000_000)
    state = body_run.state()
    input_after, source_after = {}, {}
    try:
        body_run.run(disk, inputs, state)
    except BaseException as exc:
        errors.capture(exc, state['progress']['stage'])
    finally:
        for name, before in state['input_before'].items():
            try:
                _, after = read_regular(inputs / name, FILE_LIMIT, errors)
                input_after[name] = after
                if before != after:
                    raise ValueError('input identity changed: ' + name)
            except BaseException as exc:
                errors.capture(exc, 'input-after:' + name, True)
        for name, before in source_before.items():
            try:
                _, after = read_regular(root / name, FILE_LIMIT, errors)
                source_after[name] = after
                if before != after:
                    raise ValueError('source identity changed: ' + name)
            except BaseException as exc:
                errors.capture(exc, 'source-after:' + name, True)
        for name, before in list(disk.seals.items()):
            try:
                _, after = read_regular(disk.path(name), FILE_LIMIT, errors)
                if after != before:
                    raise ValueError('sealed output changed: ' + name)
            except BaseException as exc:
                errors.capture(exc, 'output-after:' + name, True)
    rows = state['rows']
    valid = len(rows) == 8 and all(row['status'] == 'EVALUATED' for row in rows)
    complete = valid and errors.primary is None and not errors.cleanup
    compact_rows = []
    for row in rows:
        compact = {'index': row['index'], 'status': row['status'],
                   'full_summary': disk.seals.get('C' + str(row['index']) + '.summary.json')}
        if row['status'] == 'EVALUATED':
            compact.update(comparison_status=row['comparison']['status'],
                           gain_interval=row['comparison']['gain_interval'],
                           eligible=row['comparison']['eligible'],
                           changed_body_words=row['proposal']['changed_body_words'])
        compact_rows.append(compact)
    result = {'schema': SCHEMA, 'complete': complete, 'menu_attempted_completely': len(rows) == 8,
              'all_outputs_valid': valid, 'primary': errors.primary, 'cleanup': errors.cleanup,
              'counts': state['counts'], 'analytic_work': state['work'], 'candidates': compact_rows,
              'failure_prefix': state['progress'],
              'recommendation': recommendation(rows) if complete else {'candidate_index': None, 'adopted': False},
              'source_before': source_before, 'source_after': source_after,
              'input_before': state['input_before'], 'input_after': input_after,
              'ordinary_artifacts_before_result': dict(disk.seals),
              'ordinary_bytes_reserved_or_written': disk.ordinary,
              'elapsed_nanoseconds': time.monotonic_ns() - started,
              'normal_provider_status': 'separate normal owner and collection receipt required',
              'whole_segment_hessian_qualified': False, 'global_optimum_claim': False,
              'semantic_generalization_claim': False, 'runtime_cost_advantage_claim': False}
    result_pin, final_pin, final_errors = None, None, []
    try:
        result_pin = disk.json('RESULT.json', result, final=True, maximum=RESULT_BYTES)
    except BaseException as exc:
        errors.capture(exc, 'final-result-write')
        final_errors.append(diagnostic(exc, 'final-result-write'))
    final = {'schema': SCHEMA + '.final', 'complete_before_final_writes': complete,
             'result': result_pin, 'primary': errors.primary, 'cleanup': errors.cleanup,
             'final_errors': final_errors, 'requires_complete_outer_stdout_and_exit_zero': True}
    try:
        final_pin = disk.json('FINAL.json', final, final=True, maximum=FINAL_RECEIPT_BYTES)
    except BaseException as exc:
        errors.capture(exc, 'final-receipt-write')
        final_errors.append(diagnostic(exc, 'final-receipt-write'))
    okay = complete and not final_errors and errors.primary is None and not errors.cleanup
    line = json_bytes({'complete': okay, 'result': result_pin, 'final': final_pin,
                       'primary': errors.primary, 'cleanup': errors.cleanup, 'final_errors': final_errors})
    if len(line) > STDOUT_BYTES:
        raise ValueError('final stdout reserved cap')
    try:
        offset = 0
        while offset < len(line):
            n = os.write(1, line[offset:])
            if not 0 < n <= len(line) - offset:
                raise OSError('invalid stdout short write')
            offset += n
    except BaseException as exc:
        errors.capture(exc, 'final-stdout')
        try:
            disk.json('STDOUT_FAILURE.json', {'primary': errors.primary, 'cleanup': errors.cleanup},
                      final=True, maximum=STDOUT_BYTES)
        except BaseException as cleanup:
            errors.capture(cleanup, 'stdout-failure-file', True)
        return 1
    return 0 if okay else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as error:
        emergency = {'complete': False, 'bootstrap_or_final_error_type': type(error).__name__,
                     'source_cleanup': BOOT_CLEANUP}
        try:
            os.write(2, json.dumps(emergency, sort_keys=True).encode() + b'\n')
        except BaseException:
            pass
        raise SystemExit(1)
