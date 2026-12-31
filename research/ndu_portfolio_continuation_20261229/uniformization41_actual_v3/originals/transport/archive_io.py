"""After ECHILD only: byte-preserving, two bounded ZIP_STORED containers."""
import hashlib
import os
from pathlib import Path
import stat
import zipfile

from actions_io import Failure, bounded_read, identity, raw_json
from transport_binding import CAPS, require

ARCHIVE_NAMES = ('UNIFORMIZATION41_EVIDENCE_00.zip', 'UNIFORMIZATION41_EVIDENCE_01.zip')
DELIVERY_NAME = 'UNIFORMIZATION41_DELIVERY.json'
BODY_CAP = 31 * 1024 * 1024
ORIGINAL_CAP = CAPS['actual_bytes'] + CAPS['static_bytes']


def stage_inventory(root):
    rows, entries = [], 0
    for path in sorted(root.rglob('*')):
        entries += 1
        require(entries <= 512, 'STAGE_ENTRY_COUNT')
        mode = path.lstat().st_mode
        require(stat.S_ISDIR(mode) or stat.S_ISREG(mode), 'STAGE_REGULAR_OR_DIRECTORY')
        if stat.S_ISREG(mode):
            name = path.relative_to(root).as_posix()
            require(name.isascii() and len(name) <= 240 and '..' not in name.split('/'),
                    'STAGE_ARCHIVE_NAME')
            rows.append({'path': name, **identity(path)})
            require(len(rows) <= 256, 'STAGE_FILE_COUNT')
    require(sum(r['bytes'] for r in rows) <= ORIGINAL_CAP, 'STAGE_ORIGINAL_BYTES')
    return rows


def write_zip(root, destination, rows):
    failure = Failure()
    stream = archive = None
    try:
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            stream = os.fdopen(fd, 'wb')
        except BaseException as error:
            failure.remember('archive.fdopen', error)
            try:
                os.close(fd)
            except BaseException as later:
                failure.remember('archive.close_unwrapped_fd', later)
            failure.raise_first()
        archive = zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED, allowZip64=False)
        for row in rows:
            raw = bounded_read(root / row['path'])
            require(len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256'],
                    'ARCHIVE_MEMBER_BEFORE_EXACT')
            item = zipfile.ZipInfo(row['path'], date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_STORED
            item.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(item, raw)
    except BaseException as error:
        failure.remember('archive.write', error)
    finally:
        if archive is not None:
            try:
                archive.close()
            except BaseException as error:
                failure.remember('archive.close', error)
        if stream is not None:
            try:
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException as error:
                failure.remember('archive.flush', error)
            try:
                stream.close()
            except BaseException as error:
                failure.remember('archive.stream_close', error)
    failure.raise_first()
    result = identity(destination, CAPS['archive_file_bytes'])
    return {'name': destination.name, **result, 'members': rows,
            'member_bytes': sum(row['bytes'] for row in rows), 'empty_group': not rows}


def retain_archives(root, destination, failure, scientific, quiescent, started, elapsed):
    require(quiescent, 'ECHILD_REQUIRED_BEFORE_ARCHIVE')
    rows = stage_inventory(root)
    groups, current, bound = [], [], 4096
    for row in rows:
        size = row['bytes'] + 512 + 2 * len(row['path'])
        require(size <= BODY_CAP, 'ONE_MEMBER_ARCHIVE_BOUND')
        if current and bound + size > BODY_CAP:
            groups.append(current)
            current, bound = [], 4096
        current.append(row)
        bound += size
    groups.append(current)
    require(len(groups) <= 2, 'TWO_ARCHIVE_GROUP_BOUND')
    while len(groups) < 2:
        groups.append([])
    archived, errors = [], []
    for name, members in zip(ARCHIVE_NAMES, groups):
        try:
            archived.append(write_zip(root, destination / name, members))
        except BaseException as error:
            failure.remember('retention.' + name, error)
            errors.append({'name': name, 'complete': False})
    try:
        require(stage_inventory(root) == rows, 'ARCHIVE_ORIGINALS_AFTER_EXACT')
    except BaseException as error:
        failure.remember('retention.originals_after', error)
    all_files = sum(row['bytes'] for row in rows)
    archive_bytes = sum(row['bytes'] for row in archived)
    value = {'schema': 'hepta.uniformization41.delivery.v1', 'scientific_passed': scientific,
             'complete_tree_quiescent': quiescent,
             'passed_before_final_exit': failure.primary is None and scientific is True,
             'final_authoritative_exit_and_remote_readback_required': True,
             'archives': archived, 'incomplete_archives': errors,
             'original_files': len(rows), 'original_bytes': all_files,
             'archive_bytes': archive_bytes, 'delivery_bytes': 0,
             'source_launch_file_reserved_bytes': 262144,
             'platform_logs_reserved_bytes': CAPS['platform_log_reserved_bytes'],
             'host_text_reserved_bytes': CAPS['host_text_bytes'],
             'worker_bytes_including_delivery_and_reserves': 0,
             'collect_bytes_including_platform_log_reserve': 0,
             'maximum_worker_bytes': CAPS['worker_with_archives_bytes'],
             'maximum_collect_bytes': CAPS['collect_with_platform_logs_bytes'],
             'elapsed_before_delivery': elapsed, 'outer_started_monotonic': started,
             'zip_members_not_numerically_regenerated': True, **failure.record()}
    for _ in range(12):
        length = len(raw_json(value))
        worker = all_files + archive_bytes + length + 262144 + CAPS['host_text_bytes']
        collected = archive_bytes + length + CAPS['platform_log_reserved_bytes']
        if (value['delivery_bytes'] == length
                and value['worker_bytes_including_delivery_and_reserves'] == worker
                and value['collect_bytes_including_platform_log_reserve'] == collected):
            break
        value['delivery_bytes'] = length
        value['worker_bytes_including_delivery_and_reserves'] = worker
        value['collect_bytes_including_platform_log_reserve'] = collected
    else:
        raise ValueError('DELIVERY_SIZE_FIXPOINT')
    require(length <= CAPS['delivery_bytes'] and worker <= CAPS['worker_with_archives_bytes']
            and collected <= CAPS['collect_with_platform_logs_bytes'], 'INCLUSIVE_DELIVERY_CAP')
    raw = raw_json(value)
    fd = os.open(destination / DELIVERY_NAME,
                 os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    write_failure = Failure()
    try:
        view = memoryview(raw)
        while view:
            amount = os.write(fd, view)
            require(amount > 0, 'DELIVERY_SHORT_WRITE')
            view = view[amount:]
        os.fsync(fd)
    except BaseException as error:
        write_failure.remember('delivery.write', error)
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            write_failure.remember('delivery.close', error)
    write_failure.raise_first()
    actual = identity(destination / DELIVERY_NAME, CAPS['delivery_bytes'])
    require(actual['bytes'] == len(raw) and actual['sha256'] == hashlib.sha256(raw).hexdigest(),
            'DELIVERY_READBACK')
    return {'name': DELIVERY_NAME, **actual, 'archives': [
        {k: row[k] for k in ('name', 'bytes', 'sha256')} for row in archived]}
