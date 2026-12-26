"""Unchanged durable IO functions from the completed saved-matrix audit."""
import gzip
import hashlib
import json
import os
import tempfile

IMMUTABLE_BYTES = 0


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(path, value, compressed=False):
    global IMMUTABLE_BYTES
    raw = encoded(value)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError('fixed logical artifact bound')
    if compressed:
        raw = gzip.compress(raw, compresslevel=9, mtime=0)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError('fixed stored artifact bound')
    if IMMUTABLE_BYTES + len(raw) > 12 * 1024 * 1024:
        raise ValueError('fixed cumulative immutable artifact bound')
    fd, temporary = tempfile.mkstemp(prefix='.pending-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary, path)
        sync_dir(path.parent)
        IMMUTABLE_BYTES += len(raw)
    finally:
        os.unlink(temporary)
    return pin(raw)


def snapshot(path, value):
    raw = encoded(value)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError('fixed summary bound')
    fd, temporary = tempfile.mkstemp(prefix='.summary-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, path); sync_dir(path.parent)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
