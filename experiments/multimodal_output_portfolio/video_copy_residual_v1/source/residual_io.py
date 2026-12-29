"""Create-only private output, preserving primary write and cleanup errors."""
import hashlib
import os
from pathlib import Path

WRITTEN = 0
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024


def write_new(path, raw):
    global WRITTEN
    path = Path(path)
    if not isinstance(raw, bytes) or len(raw) > MAX_FILE_BYTES or WRITTEN + len(raw) > MAX_TOTAL_BYTES:
        raise ValueError('frozen private output byte cap')
    fd = None; primary = None
    record = dict(path=str(path),requested_bytes=len(raw),written_bytes=0,cleanup_errors=[])
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while record['written_bytes'] < len(raw):
            pos = record['written_bytes']
            size = os.write(fd, raw[pos:pos+65536])
            if size <= 0:
                raise OSError('nonpositive output write')
            record['written_bytes'] += size; WRITTEN += size
        os.fsync(fd)
        if os.fstat(fd).st_size != len(raw):
            raise ValueError('written size mismatch')
    except BaseException as error:
        primary = error
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    record['cleanup_errors'].append(dict(type=type(error).__name__,message=str(error)))
    if primary is not None:
        primary.io_record = record
        raise primary
    return dict(record,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
