"""Bind the existing repository resolver's complete V8 pair before offline Cargo."""
import hashlib
import os
from pathlib import Path
import stat
import time
import source_guard as guard

MIB = 1024**2
NAMES = {
    'RUSTY_V8_ARCHIVE': ('librusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.a.gz', 512 * MIB),
    'RUSTY_V8_SRC_BINDING_PATH': ('src_binding_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.rs', 16 * MIB),
}
CHECKSUM_NAME = 'rusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.sha256'


def signature(state):
    return {'dev': state.st_dev, 'ino': state.st_ino, 'mode': stat.S_IMODE(state.st_mode),
            'bytes': state.st_size, 'mtime_ns': state.st_mtime_ns}


def pin(path, cap, deadline):
    before = path.lstat()
    guard.require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= cap,
                  'bounded regular V8 input')
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        guard.require(signature(os.fstat(fd)) == signature(before), 'V8 same opened input')
        digest, count = hashlib.sha256(), 0
        while True:
            guard.require(time.monotonic() < deadline, 'bounded V8 identity read')
            block = os.read(fd, MIB)
            if not block:
                break
            count += len(block)
            guard.require(count <= cap, 'V8 identity stream capacity')
            digest.update(block)
        guard.require(count == before.st_size and signature(os.fstat(fd)) == signature(before)
                      and signature(path.lstat()) == signature(before), 'stable complete V8 input')
    finally:
        os.close(fd)
    return {'path': str(path), 'bytes': count, 'sha256': digest.hexdigest(),
            'signature': signature(before)}


def bind(environment):
    deadline = time.monotonic() + 30
    root = Path(environment['TMPDIR']).resolve(strict=True) / 'codex-package'
    paths = {}
    for name, (basename, _) in NAMES.items():
        value = environment.get(name)
        guard.require(isinstance(value, str) and value and not any(c in value for c in '\r\n\0'),
                      'complete explicit V8 environment')
        path = Path(value)
        guard.require(path.is_absolute() and path == path.resolve(strict=True)
                      and path.is_relative_to(root) and path.name == basename,
                      'original official V8 path in this task cache')
        paths[name] = path
    guard.require(len({path.parent for path in paths.values()}) == 1, 'same V8 release pair')
    checksum_path = next(iter(paths.values())).parent / CHECKSUM_NAME
    checksum_raw = guard.read(checksum_path, 4096)
    checksums = {}
    for line in checksum_raw.decode('ascii').splitlines():
        pieces = line.split(maxsplit=1)
        guard.require(len(pieces) == 2, 'original complete checksum line')
        digest, name = pieces[0], pieces[1].strip()
        guard.require(len(digest) == 64 and all(c in '0123456789abcdef' for c in digest)
                      and name not in checksums, 'unique original V8 checksum')
        checksums[name] = digest
    guard.require(set(checksums) == {p.name for p in paths.values()}, 'exact V8 checksum pair')
    rows = {name: pin(path, NAMES[name][1], deadline) for name, path in paths.items()}
    for row in rows.values():
        guard.require(row['sha256'] == checksums[Path(row['path']).name], 'official V8 checksum match')
    checksum = pin(checksum_path, 4096, deadline)
    guard.require(checksum['sha256'] == guard.sha(checksum_raw), 'same checksum bytes during bind')
    return {'schema': 'hepta.selected-lifecycle.v8-binding.r0', 'inputs': rows,
            'checksum': checksum, 'checksum_content': checksum_raw.decode('ascii'),
            'resolver': 'scripts/hepta_ci_v8.py -> scripts/codex_package/v8.py',
            'no_compilation_in_binding': True}


def verify(evidence, environment):
    prior = guard.strict_json(guard.read(evidence / 'V8_INPUT_BINDING.json', MIB))
    guard.require(bind(environment) == prior, 'original checksum-bound V8 pair changed')
