"""Identity-checked sealed ELF with durable requests and raw export returns."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
from core import EXP, PHI_SYMBOL, SYMBOL, phi_oracle, oracle

ORACLES = {EXP.SYMBOL: EXP.oracle, PHI_SYMBOL: phi_oracle, SYMBOL: oracle}


def pin(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, item):
    raw = (json.dumps(item, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())


def load(path, expected):
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise RuntimeError('Linux x86-64 required')
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('native image SHA256 differs')
    fd = os.memfd_create('hcsn-phi-qualified', os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError('short ELF write')
            view = view[written:]
        fcntl.fcntl(fd, getattr(fcntl, 'F_ADD_SEALS', 1033), 15)
        if fcntl.fcntl(fd, getattr(fcntl, 'F_GET_SEALS', 1034)) & 15 != 15:
            raise RuntimeError('missing native image seal')
        library = ctypes.CDLL('/proc/self/fd/'+str(fd))
        for name in ORACLES:
            function = getattr(library, name)
            function.argtypes = [ctypes.c_uint64]*(2 if name == SYMBOL else 1)
            function.restype = ctypes.c_uint64
        return fd, library
    except BaseException:
        os.close(fd)
        raise


class NativeCalls:
    def __init__(self, image, digest, directory):
        self.fd, self.library = load(image, digest)
        self.journal = (Path(directory)/'NATIVE_RETURNS.jsonl').open('xb')
        self.counts = {name: 0 for name in ORACLES}

    def retain(self, row):
        self.journal.write((json.dumps(row, sort_keys=True, separators=(',', ':'))+'\n').encode())
        self.journal.flush(); os.fsync(self.journal.fileno())

    def call(self, name, words):
        expected = ORACLES[name](*words)
        sequence = sum(self.counts.values())
        self.retain(dict(sequence=sequence, kind='request', function=name, words=list(words)))
        raw = getattr(self.library, name)(*words)
        self.retain(dict(sequence=sequence, kind='returned', raw_u64=raw))
        self.counts[name] += 1
        bounds = raw >> 32, raw & ((1 << 32)-1)
        if bounds != expected:
            raise ArithmeticError('native return differs from integer oracle: '+str((name, words, bounds, expected)))
        return bounds

    def close(self, status):
        try:
            self.retain(dict(kind='terminal', status=status, returned_exports=self.counts))
        finally:
            self.journal.close(); os.close(self.fd)
